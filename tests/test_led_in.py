# water a canal brings in below a gauge: the gauge no longer speaks for the creek there, and the words of wading count the canal's own
# record (West Fork Granite Creek, Jackson, 2026-12-31: a gauge of 9 cfs "measured here", with up to 396 cfs of the Snake coming in below it)
import os, sys, json, tempfile, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import todaylive as tl

x0, y0, d = -110.8, 43.6, 0.01                                       # a creek running south, 0.01 deg = 0.69 mi a stretch
P = [[x0, y0 - k * d] for k in range(7)]
lines = [[P[k], P[k + 1]] for k in range(6)]
feats = [dict(a=a, g=g, fl="") for a, g in ((40, "1"), (42, "1"), (45, None), (59, None), (70, None), (71, "2"))]
glist = {"1": ["1", "x", y0 - 0.2 * d, x0], "2": ["2", "x", y0 - 5.5 * d, x0]}

def run(mouth, record=True, feats=feats, end="last"):
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/_shared/flow"); os.makedirs(f"{t}/a")
        c = [LineString([[x0 + 2 * d, mouth], [x0 + d, mouth]]), LineString([[x0 + d, mouth], [x0, mouth]])]
        c = c if end == "last" else [LineString(q.coords[::-1]) for q in c]                 # (or a canal that takes water out)
        gpd.GeoDataFrame({"ftype": [336, 336, 460]}, geometry=c + [LineString(P)], crs=4326).to_file(f"{t}/a/nhd_flowlines.gpkg")
        if record:
            pd.DataFrame(dict(site_no=["9"], name=["c"], lat=[mouth], lon=[x0 + 1.5 * d], area_km2=[np.nan])).to_csv(f"{t}/_shared/flow/hand_sites.csv", index=False)
            day = pd.date_range("2001-07-01", "2001-08-25"); pd.DataFrame(dict(date=day.astype(str), cfs=[100.] * 31 + [200.] * 25)).to_csv(f"{t}/_shared/flow/daily_9.csv", index=False)
        return tl.led_in(f"{t}/_shared", feats, lines, glist)

r = run(y0 - 0.7 * d)                                                 # into the gauge's own stretch, below the gauge
assert sorted(r) == [0, 1, 2, 3], sorted(r)                           # down to 1.5 times the gauge's drainage, not on to the next gauge
v = r[0]
assert v[12] == 100 and v[14] == 200 and np.isnan(v[15]) and np.isnan(v[0]), v     # ten days of late August are too few, winter isn't known
assert sorted(run(y0 - 1.5 * d)) == [1, 2, 3]                         # into the next stretch: the gauge keeps its own
assert run(y0 - 0.1 * d) == {}                                        # above the gauge: the gauge has the canal's water in it
assert run(y0 - 0.7 * d, end="first") == {}                           # a canal that takes water out
r = run(y0 - 0.7 * d, record=False)
assert sorted(r) == [0, 1, 2, 3] and all(v is None for v in r.values()), r
lake = [dict(f, fl="lake") if k == 2 else f for k, f in enumerate(feats)]
assert sorted(run(y0 - 0.7 * d, feats=lake)) == [0, 1]

# the page says it
m = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_today.js"), encoding="utf-8").read()
assert "k === 7 ? `A canal may bring more water into this ${w}, and no gauge says how much.`" in m
print("ok")
