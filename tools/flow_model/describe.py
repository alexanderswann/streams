"""What describes a creek, the same way at a gauge and at a stretch: EPA StreamCat of its own basin, PRISM's monthly rain and
air there, and a simple year of water worked out from them. None of it was fitted to a gauge."""
import numpy as np, pandas as pd

BASIN = ["precip9120", "tmean9120", "tmin9120", "tmax9120", "precip_minus_evt", "elev", "wetindex", "clay", "sand", "om", "perm", "rckdep",
         "wtdep", "hydrlcond", "compstrgth", "cao", "sio2", "al2o3", "k2o"]
SURFACE = ["carbresid", "coastcrs", "alluvcoast", "colluvsed", "eolfine", "eolcrs", "extruvol", "glaclakecrs", "glaclakefine", "glactilclay",
           "glactilcrs", "glactilloam", "hydric", "noncarbresid", "silicic"]
LAND = ["pctow2019", "pctice2019", "pcthbwet2019", "pctwdwet2019", "pctcrop2019", "pcthay2019", "pctimp2019", "pcturbop2019", "pctgrs2019", "pctshrb2019"]
FITS = 1.5                      # a segment stands for a creek whose drainage is within this many times its own
PRISM = None                    # train.py sets it: the grid's file


def prism(lat, lon, _held={}):
    if not _held:
        _held.update(np.load(PRISM))
    r = ((_held["north"] - np.asarray(lat, float)) / _held["step"]).astype(int)
    c = ((np.asarray(lon, float) - _held["west"]) / _held["step"]).astype(int)
    ny, nx = _held["ppt"].shape[1:]
    ok = (r >= 0) & (r < ny) & (c >= 0) & (c < nx)
    r, c = np.clip(r, 0, ny - 1), np.clip(c, 0, nx - 1)
    return [np.where(ok, _held[v][:, r, c], np.nan) for v in ("ppt", "tmean")]


def water_year(rain, air):
    """What runs off each month (mm, 12 x n) and the snow on April 1, from the basin's monthly rain (mm) and air (deg C): snow
    and its melt, what the air draws (Thornthwaite), a soil of 150 mm, a slow store that gives three tenths a month"""
    n = rain.shape[1]
    days = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31.])[:, None]
    heat = (np.clip(air / 5, 0, None) ** 1.514).sum(0).clip(1)
    a = 6.75e-7 * heat ** 3 - 7.71e-5 * heat ** 2 + 1.792e-2 * heat + .49239
    light = np.array([.80, .89, .99, 1.10, 1.20, 1.25, 1.23, 1.14, 1.03, .92, .82, .77])[:, None]
    draw = 16 * light * (days / 30) * np.clip(10 * np.clip(air, 0, None) / heat, 0, None) ** a
    cold = np.clip((2.5 - air) / 5.5, 0, 1)
    snow, soil, store, out, april = np.zeros(n), np.full(n, 75.), np.full(n, 50.), np.zeros((12, n)), np.zeros(n)
    for _ in range(6):
        for m in range(12):
            if m == 3:
                april = snow.copy()
            snow = snow + rain[m] * cold[m]
            melt = np.minimum(snow, np.clip(air[m] + 1.5, 0, None) * days[m] * 2.6)
            snow = snow - melt
            wet = rain[m] * (1 - cold[m]) + melt
            quick = .08 * wet
            soil = soil + wet - quick
            soil = soil - np.minimum(draw[m] * np.clip(soil / 150, 0, 1), soil)
            over = np.clip(soil - 150, 0, None)
            soil, store = soil - over, store + over
            base = .3 * store
            store = store - base
            out[m] = quick + base
    return out, april


def basins(km2, comid, land, area):
    """each creek's own basin from StreamCat's rows by comid: its segment's whole basin where the sizes agree (0), the segment's
    own land where the creek is no bigger than that (1); where neither fits (2) the land beside it if the segment is a bigger
    river's, else the whole basin"""
    s, a = land.reindex(comid), area.reindex(comid)
    off = np.abs(np.log(a.wsareasqkm.values / km2))
    how = np.where(off < np.log(FITS), 0, np.where(km2 < FITS * np.maximum(a.catareasqkm.values, 1), 1, 2))
    how = np.where(np.isfinite(off), how, 2)
    whole = s[[c for c in s if c.endswith("ws")]].rename(columns=lambda c: c[:-2])
    own = s[[c[:-2] + "cat" for c in s if c.endswith("ws")]].rename(columns=lambda c: c[:-3])
    beside = (how == 1) | ((how == 2) & (a.wsareasqkm.values > km2))
    return whole.where(pd.Series(~beside, index=whole.index), own), how


def table(km2, lat, lon, x):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    get = lambda c: pd.to_numeric(x[c], errors="coerce").values.astype(float)
    t = {"la": np.log(np.maximum(np.asarray(km2, float), .03)), "lat": lat, "lon": lon}
    for c in BASIN:
        v = get(c)
        t[c] = np.log(np.maximum(v, .001)) if c in ("precip9120", "hydrlcond", "perm", "om") else v
    for c in SURFACE:
        t[c] = get("pct" + c)
    for c in LAND:
        t[c] = get(c)
    t["forest"] = get("pctconif2019") + get("pctdecid2019") + get("pctmxfst2019")
    t["conif"] = get("pctconif2019")
    rain, air = prism(lat, lon)                     # at the stretch, then brought to its basin's yearly rain and warmth
    rain = rain * (get("precip9120") / np.maximum(rain.sum(0), 1))
    air = air + (get("tmean9120") - air.mean(0))
    fill = lambda v: np.where(np.isfinite(v), v, np.nanmean(v, 1)[:, None])
    rain, air = fill(rain), fill(air)
    runs, april = water_year(rain, air)
    for m in range(12):
        t[f"wb{m + 1}"] = np.log(np.maximum(runs[m], .05))
    for m in (1, 4, 7, 8, 9, 10):
        t[f"p{m}"], t[f"t{m}"] = np.log(np.maximum(rain[m - 1], .5)), air[m - 1]
    t["wbyr"], t["swe4"] = np.log(np.maximum(runs.sum(0), 1)), april
    t["psum"] = np.log(rain[5:9].sum(0) / np.maximum(rain.sum(0), 1) + .01)
    return pd.DataFrame(t).astype("f4")
