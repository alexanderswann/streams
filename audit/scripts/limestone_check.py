"""Do the maps' limestone shares (11f_bedrock.py's carb_ws) agree with the water? Held to the creeks' measured alkalinity.

    AREA is not needed: .venv/bin/python audit/scripts/limestone_check.py [map ...] [--against <another output folder>]

Water off limestone or dolomite carries it: 100 mg/L of alkalinity and more (as calcium carbonate), against 10 to 30 off
sandstone, granite and lava. data/alkalinity_stations.csv.gz holds the median alkalinity of 7,871 stream stations on the
14 maps (Water Quality Portal: alkalinity, acid neutralizing capacity and bicarbonate, all years, read 2026-12-29), each
with the drainage of the reach it was placed on, so a rebuilt map's reach is found again by place and size.

Per map: the reaches with a reading, how many of the hard-water ones (HARD) show no limestone (under 10 %), how many of
those shown on limestone run soft (SOFT), the rank agreement, and the miss: alkalinity predicted from the share by a line
fitted to the other creeks (ten folds of creeks), the mean |ln((predicted + 10) / (measured + 10))|. This is the test a
finer geologic map has to pass to be read (geomaps.py): with --against, the other build's shares are held to the same
reaches, with the difference of the two misses and its 90 % range over the creeks. LA's hard water comes without
limestone (salts of its young marine rocks): read its row as no test.
"""
import glob, os, sys
import numpy as np, pandas as pd

ROOT = os.path.abspath(f"{os.path.dirname(os.path.realpath(__file__))}/../..")
STATIONS = f"{ROOT}/data/alkalinity_stations.csv.gz"
HARD, SOFT, LINE = 100.0, 25.0, 0.10
NEAR_M, TIMES = 150, 1.3             # a station's reach: within this, of its drainage within this many times


def miss(share, alk, creek, folds=10, seed=0):
    """Each reach's miss (module docstring), its creek left out of the line."""
    share, alk = np.asarray(share, float), np.asarray(alk, float)
    k = pd.factorize(np.asarray(creek))[0]
    fold = np.random.default_rng(seed).permutation(k.max() + 1)[k] % folds
    X, p = np.column_stack([np.ones(len(alk)), share]), np.full(len(alk), np.nan)
    for f in np.unique(fold):
        t, w = fold != f, np.ones((fold != f).sum())
        for _ in range(12):                                  # least squares of the relative miss
            b = np.linalg.lstsq(X[t] * w[:, None], alk[t] * w, rcond=None)[0]
            w = 1 / (np.maximum(X[t] @ b, 1) + 10)
        p[~t] = np.maximum(X[~t] @ b, 0)
    return np.abs(np.log((p + 10) / (np.maximum(alk, 0) + 10)))


def difference(a, b, creek, n=2000):
    """Mean of b - a with its 90 % range, creeks drawn with replacement."""
    g = pd.DataFrame(dict(d=np.asarray(b) - np.asarray(a), c=np.asarray(creek))).groupby("c").d.agg(["sum", "size"]).to_numpy(float)
    i = np.random.default_rng(0).integers(0, len(g), (n, len(g)))
    s = g[i, 0].sum(1) / g[i, 1].sum(1)
    return g[:, 0].sum() / g[:, 1].sum(), np.quantile(s, 0.05), np.quantile(s, 0.95)


def reaches(area, out):
    """The map's reaches with a station: sid, creek, alk (the median of its stations)."""
    import geopandas as gpd, shapely
    st = pd.read_csv(STATIONS).query("area == @area")
    t = pd.read_csv(f"{out}/{area}/stream_reaches_ranked.csv", usecols=["sid", "name", "area_full_km2"], low_memory=False).drop_duplicates("sid")
    g = pd.concat([gpd.read_file(p, columns=["sid"]) for p in glob.glob(f"{out}/{area}/*/streams_scored.gpkg")], ignore_index=True)
    crs = g.estimate_utm_crs()
    g = g.to_crs(crs).merge(t, on="sid").reset_index(drop=True)
    p = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(crs).values
    i, j = shapely.STRtree(g.geometry.values).query(p, predicate="dwithin", distance=NEAR_M)
    q = pd.DataFrame(dict(i=i, j=j, m=shapely.distance(p[i], g.geometry.values[j]),
                          r=np.abs(np.log(g.area_full_km2.to_numpy(float)[j] / st.km2.to_numpy(float)[i]))))
    q = q[q.r <= np.log(TIMES)].sort_values("m").drop_duplicates("i")
    d = pd.DataFrame(dict(sid=g.sid.to_numpy()[q.j], creek=g.name.to_numpy()[q.j], alk=st.alk.to_numpy()[q.i]))
    return d.groupby("sid").agg(creek=("creek", "first"), alk=("alk", "median")).reset_index()


def shares(area, out):
    return pd.concat([pd.read_csv(p, usecols=["sid", "carb_ws"]) for p in glob.glob(f"{out}/{area}/*/bedrock_streams.csv")]).drop_duplicates("sid").set_index("sid").carb_ws


def row(d, s):
    on, off = s >= LINE, s < LINE
    return {"reaches": len(d), "unknown": int(s.isna().sum()), f"over {HARD:.0f} mg/L": int((d.alk >= HARD).sum()),
            "of them shown none": int((off & (d.alk >= HARD)).sum()), "shown": int(on.sum()), f"of them under {SOFT:.0f}": int((on & (d.alk < SOFT)).sum()),
            "rank": round(s.corr(d.alk, "spearman"), 2) if s.nunique() > 1 else np.nan}


def main(areas, out, other):
    rows, all_ = [], []
    for a in areas:
        d = reaches(a, out)
        d["new"] = d.sid.map(shares(a, out))
        d["ck"] = a + "|" + d.creek.fillna(d.sid)
        r = dict(map=a, **row(d, d.new))
        ok = d.new.notna()
        if other:
            d["old"] = d.sid.map(shares(a, other))
            ok &= d.old.notna()
            ok &= (d.new >= 0.02) | (d.old >= 0.02)          # the reaches the two could tell apart
        d = d[ok].reset_index(drop=True)
        if d.ck.nunique() >= 15 and d.new.max() > 0:
            e = miss(d.new, d.alk, d.ck)
            r["miss"] = round(e.mean(), 3)
            if other:
                o = miss(d.old, d.alk, d.ck)
                m, lo, hi = difference(o, e, d.ck)
                r.update(n=len(d), creeks=d.ck.nunique(), before=round(o.mean(), 3), change=f"{m:+.3f} ({lo:+.3f} to {hi:+.3f})")
        rows.append(r)
        print(pd.DataFrame([r]).to_string(index=False), flush=True)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    a = sys.argv[1:]
    other = a[a.index("--against") + 1] if "--against" in a else None
    names = [x for x in a if not x.startswith("--") and x != other] or sorted(pd.read_csv(STATIONS, usecols=["area"]).area.unique())
    main(names, f"{ROOT}/output", other)
