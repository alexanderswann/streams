"""The flow models others publish, stored with a map's data, against the places somebody measured, beside the map's own figure:
    AREA=jackson python audit/scripts/flow_models.py <project>
    nwm      NOAA's National Water Model v3.0 (inventory row US-d40ce24d): the least of July to October's means, the middle of its years
    vic      the Forest Service's VIC flow metrics (US-69a64137): the least of July to October's long means
    nss      USGS's regional equations (StreamStats' NSS): the least week in two or ten years, brought to a usual low by handflow.STATS
    runoff   StreamCat's yearly runoff (US-04643792) against the measured yearly mean at gauges, beside the card's yearly mean
    sdam     EPA's stream duration field sites (US-038afffc): a creek its crews found year-round, seasonal or wet by rain only, and our flow class
A model's figure is of its NHDPlus V2 line at the place (within NEAR_M, of like drainage), brought to the place's own drainage. The
map's figure is with the place itself hidden, as audit/scripts/wv_low_flow.py's. "Level right": after the model's own middle miss is
taken off, so what is left is how well it orders the creeks.
2026-12-30, typical miss at every place (the map's with the place hidden, the model's as published): jackson 43 places, the map x1.45, nwm x2.19,
vic x1.95; central_vt 36, x1.43, x1.67, x1.56; lexington_va 480, x1.42, x1.90, x3.08 (its level right x1.67), and nss at 438 x1.69. No card takes
a model's figure. A table of the places goes to audit/tables/flow_models_<map>.csv.
"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, f"{HERE}/../../scripts"]
from state_flows import all_places, reaches
NEAR_M, LIKE = 60, np.log(1.35)
CFS_MM = 1 / (365.25 * 86400) * 1000 * 35.3147            # mm a year on a km2, in cfs
MONTHS = ("jul", "aug", "sep", "oct")


def said(e):
    """In words: the misses e = ln measured - ln estimate."""
    import handflow as H
    a = H.errors(e)
    return f"typically x{a[0]:.2f} off, estimate / measured x{a[1]:.2f}, rms {a[2]:.2f}"


def nwm_low(d):
    """The usual low by comid of nwm.py's table: each year's least month of July to October, the middle year."""
    low = d[[f"{m}_cfs" for m in MONTHS]].min(axis=1)
    return low.groupby(d.comid).median()


def vic_low(d):
    return d[[f"m{m}_hist" for m in MONTHS]].min(axis=1).groupby(d.comid).first()


def nss_low(d, stats):
    """The usual low by comid of flowmodels.py's equations: the statistics handflow.STATS can bring to it, the best known first."""
    d = d[d.stat.isin(list(stats)) & (d.value > 0)]
    d = d.assign(order=d.stat.map({k: i for i, k in enumerate(stats)}), low=d.value * np.exp(d.stat.map(stats).astype(float)))
    return d.sort_values("order").drop_duplicates("comid").set_index("comid").low


def on_lines(points, ln_ka, v2):
    """Per point its NHDPlus V2 line's row (-1: none): the nearest within NEAR_M whose drainage is like the place's."""
    import shapely
    out, d = np.full(len(points), -1), np.full(len(points), np.inf)
    i, j = shapely.STRtree(v2.geometry.values).query(points, predicate="dwithin", distance=NEAR_M)
    far = shapely.distance(np.asarray(points)[i], v2.geometry.values[j])
    for a, b, m in zip(i, j, far):
        if m < d[a] and abs(v2.ln_ka.iloc[b] - ln_ka[a]) < LIKE:
            out[a], d[a] = b, m
    return out


def against(name, est, model, mine):
    """The line of one model: its misses at the places, with its level put right, and the map's own there."""
    k = np.isfinite(model) & np.isfinite(est) & np.isfinite(mine)
    if k.sum() < 5:
        print(f"  {name}: {int(k.sum())} places, too few")
        return
    e, o = (est - model)[k], (est - mine)[k]
    print(f"  {name}: {int(k.sum())} places, {said(e)}\n    its level right: {said(e - np.median(e))}\n    the map's, the place hidden: {said(o)}; nearer: the map's {int((np.abs(o) < np.abs(e)).sum())} of {int(k.sum())}")


def duration(x, s, crs):
    """The field sites whose crew settled on a class, with the reach they stand on: within NEAR_M, of like drainage."""
    import geopandas as gpd, shapely
    x = x[x.raw_Determination_final.isin(["P", "I", "E"]) & (x.raw_DRNAREA_mi2 > 0)].drop_duplicates("src_id")
    ka = np.log(np.maximum(s.area_full_km2.to_numpy(float), .01))
    out, tree = [], shapely.STRtree(s.geometry.values)
    for w, p in zip(x.itertuples(), gpd.GeoSeries(gpd.points_from_xy(x.lon, x.lat), crs=4326).to_crs(crs)):
        j = tree.query(p, predicate="dwithin", distance=NEAR_M)
        j = j[np.abs(ka[j] - np.log(w.raw_DRNAREA_mi2 * 2.58999)) < LIKE]
        if len(j):
            r = s.iloc[j[np.argmin(shapely.distance(s.geometry.values[j], p))]]
            out.append(dict(site=w.src_id, sq_mi=w.raw_DRNAREA_mi2, found={"P": "year-round", "I": "seasonal", "E": "wet by rain only"}[w.raw_Determination_final],
                            flow=r["flow"], name=r["name"] if isinstance(r["name"], str) else None, low_cfs=r.low_cfs))
    return pd.DataFrame(out, columns=["site", "sq_mi", "found", "flow", "name", "low_cfs"])


def main(project):
    import geopandas as gpd
    import handflow as H
    from config import AREA, CRS as crs
    raw = f"{project}/data/raw/{AREA}/_shared"
    flow = f"{raw}/flow"
    read = lambda p, **k: pd.read_csv(p, low_memory=False, **k) if os.path.exists(p) else None
    s = reaches(project, AREA, crs)
    s["low_cfs"], s["low_cfs_dry"] = s.dry_cfs, s.dry_cfs_drought
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(crs)
    area = next(c for c in ("totdasqkm", "area_km2", "TotDASqKM", "area") if c in v2)
    v2["ln_ka"] = np.log(np.maximum(pd.to_numeric(v2[area], errors="coerce"), .01))
    path = pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    p = all_places(H, flow, v2, crs, s)
    r = H.features(s, path, p[p.kind.eq("gauge")])
    q = H.learned(s, r, H.on_reaches(p, r, s.geometry.values), flow)
    q = q[q.use & ~q.aside].reset_index(drop=True)
    g = H.gate(q)
    c = H.hidden(q, "place", g["trend"], g["line"], here=True) if g["trend"] or g["line"] else np.zeros(len(q))
    if g["learned"]:
        c = H.with_learned(q, np.clip(c, -H.MOST, H.MOST))
    mine, est = (q.ours + c).to_numpy(float), q.est.to_numpy(float)
    j = on_lines(q.geometry.values, q.ln_ka.to_numpy(float), v2)
    comid = np.where(j >= 0, v2.comid.astype("int64").to_numpy()[np.maximum(j, 0)], -1)
    more = np.where(j >= 0, q.ln_ka.to_numpy(float) - v2.ln_ka.to_numpy()[np.maximum(j, 0)], np.nan)
    print(f"{AREA}: {len(q)} places with a measured usual low, {int((j >= 0).sum())} on an NHDPlus line of like drainage, {int(q.kind.eq('gauge').sum())} of them gauges")
    t = q.drop(columns="geometry").assign(comid=comid, mine=mine)
    d = {"nwm": read(f"{flow}/nwm_summer.csv"), "vic": read(f"{flow}/stats/usfs_vic.csv.gz"), "nss": read(f"{raw}/models/nss_estimates.csv.gz")}
    for name, low in (("nwm", nwm_low), ("vic", vic_low), ("nss", lambda x: nss_low(x, H.STATS))):
        if d[name] is None:
            print(f"  {name}: not stored for this map")
            continue
        t[name] = np.log(np.maximum(low(d[name]).reindex(comid).to_numpy(float), H.FLOOR)) + more
        t.loc[t.comid < 0, name] = np.nan
        for who, k in (("every place", np.ones(len(t), bool)), ("no gauge", q.kind.ne("gauge").to_numpy(bool)), ("under 25 sq mi", (q.ka < 64.7).to_numpy(bool))):
            against(f"{name}, {who}", est[k], t[name].to_numpy(float)[k], mine[k])
    x = read(f"{flow}/stats/streamcat.csv.gz")
    if x is not None and "runoffws" in x:
        y = read(f"{flow}/gauges_daily.csv.gz", dtype={"site_no": str})
        w = q[q.kind.eq("gauge")]
        mean = y.groupby("site_no").cfs.mean().reindex(w.site).to_numpy(float)
        ran = pd.to_numeric(x.runoffws, errors="coerce").groupby(x.comid).first().reindex(comid[w.index]).to_numpy(float) * CFS_MM * w.ka.to_numpy(float)
        ours = pd.to_numeric(s.set_index("sid").q_ann_cfs).reindex(w.sid).to_numpy(float) if "q_ann_cfs" in s else np.full(len(w), np.nan)
        k = np.isfinite(ran) & (ran > 0) & (mean > 0) & (ours > 0)
        print(f"  runoff (the yearly mean at gauges): {int(k.sum())} places, {said(np.log(mean / ran)[k])}\n    the card's yearly mean (made from gauges too): {said(np.log(mean / ours)[k])}")
    x = read(f"{flow}/permanence_sdam_nese.csv.gz")
    if x is not None and len(x):
        for w in duration(x, s, crs).itertuples():
            print(f"  sdam, {w.sq_mi:.2f} sq mi, {w.found}: ours {w.flow} ({w.name or 'no name'}, low flow {w.low_cfs} cfs)")
    os.makedirs(f"{HERE}/../tables", exist_ok=True)
    t.to_csv(f"{HERE}/../tables/flow_models_{AREA}.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1])
