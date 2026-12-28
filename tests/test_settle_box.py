"""The box the settling asks the servers for is the box 11g_stored.py asked for: the reaches and 3 km around, whatever
the units of the streams' file. In Alaska it was 3,000 degrees wide, the whole world (2026-12-28)."""
import os, sys, tempfile
import geopandas as gpd, numpy as np
from shapely.geometry import LineString, box
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(H, "audit", "scripts"), os.path.join(H, "scripts")]
import inventory_settle as st

for area, (w, s, e, n), crs in (("ak", (-151.865, 59.668, -148.882, 60.776), 26905), ("nc", (-83.9, 35.1, -82.2, 36.0), 26917)):
    for units in (4326, crs):
        with tempfile.TemporaryDirectory() as root:
            g = gpd.GeoDataFrame(dict(sid=["a", "b"]), crs=4326, geometry=[LineString([(w, s), (w + .1, s + .1)]), LineString([(e - .1, n - .1), (e, n)])])
            for i, r in enumerate(("one", "two")):
                os.makedirs(f"{root}/output/{area}/{r}")
                g.iloc[[i]].to_crs(units).to_file(f"{root}/output/{area}/{r}/streams_scored.gpkg")
            d = object.__new__(st.Data)
            d.root, d.boxes = root, {}
            got = np.array(list(map(float, d.box(area).split(","))))
            asked = gpd.GeoSeries([box(*g.to_crs(crs).total_bounds)], crs=crs).buffer(3000).to_crs(4326).total_bounds
            assert np.abs(got - asked).max() < 0.12 and got[0] < w and got[1] < s and got[2] > e and got[3] > n, (area, units, got, asked)
print("ok")
