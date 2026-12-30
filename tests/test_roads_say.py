"""The guard audit/scripts/roads_say.py finds a drive or a start on a road our own layer has as closed to cars, and a level 2 road that reads "car OK" with
nothing to say so. Made-up roads, no network. Run: .venv/bin/python tests/test_roads_say.py"""
import os, sys
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import roads_say as G

line = lambda *c: LineString([(500000 + x, 4900000 + y) for x, y in c])
A, B, C = line((0, 0), (1000, 0)), line((0, 0), (0, 1000)), line((3000, 4), (4000, 4))
row = lambda g, cls, **k: {**dict(name=None, highway="track", fs_id=None, fs_level=None, surface=None, smoothness=None, fs_paved=False, geometry=g, cls=cls)} | k
ar = gpd.GeoDataFrame([row(A, "graded", name="Open Road"), row(B, "bike", name="Shut Road"), row(line((0, 0), (0, 900)), "bike", highway="cycleway", name="Path"), row(C, "bike", name="Under")], crs=32610)
facts = gpd.GeoDataFrame([dict(name="Hunt Road", highway="track", car="no", geometry=line((5000, 0), (6000, 0))), dict(name="Fine Road", highway="track", car="yes", geometry=line((7000, 0), (8000, 0)))], crs=32610)
shut = G.shut_roads(ar, facts)
assert sorted(shut["name"]) == ["Hunt Road", "Shut Road", "Under"]
seg = lambda *c: np.array([[500000 + a, 4900000 + b, 500000 + d, 4900000 + e] for a, b, d, e in c], float)
along = lambda x0, y0, x1, y1, n=10: seg(*[(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n) for i in range(n)])
run = lambda s: dict(G.driven_shut(s, shut, np.array([A, line((3000, 0), (4000, 0))], dtype=object)))
assert run(along(0, 0, 1000, 0)) == {}                                  # on the open road, though the shut one starts at its end
assert list(run(along(0, 0, 0, 1000))) == ["Shut Road"] and list(run(along(5000, 0, 6000, 0))) == ["Hunt Road"]
assert run(along(3000, 0, 4000, 0)) == {}                               # a shut road drawn 13 ft beside the one it drives
assert run(along(0, 0, 0, 100, 4)) == {} and G.driven_shut(np.zeros((0, 4)), shut, []) == []         # a crossing; no drives
lv = gpd.GeoDataFrame([row(A, "graded", fs_level=2.0, surface="gravel", name="Bad"), row(A, "graded", fs_level=2.0, smoothness="good"), row(A, "paved", fs_level=2.0, fs_paved=True), row(A, "paved", fs_level=2.0, name="Bad too"),
                       row(A, "high_clearance", fs_level=2.0), row(A, "graded", fs_level=3.0)], crs=32610)
assert G.level2(lv)["name"].tolist() == ["Bad", "Bad too"]
# a highway closed by the record of the forest road under its bridge, under its own name or the one the layer gave it; not by its own number, nor by a tag
FS = "closed to the public by the Forest Service"
hw = lambda i, name, highway="motorway", why=FS, fs="112", car="no": dict(osm_id=i, name=name, highway=highway, car=car, why=why, fs_id=fs, geometry=A)
big = gpd.GeoDataFrame([hw(1, "USFS road 112"), hw(2, "Blue Ridge Parkway", "secondary", "not open to cars in mid-July"), hw(3, None, "primary_link"), hw(4, "USFS road 112", "secondary"),
                        hw(5, "Forest Road 112", "secondary"), hw(6, "River Road", "secondary", "closed to cars in OpenStreetMap"), hw(7, "Hill Road", "tertiary"), hw(8, "Long Road", car="yes")], crs=32610)
assert G.cut_highways(big, {1: "I 64", 4: "FS 112"}).osm_id.tolist() == [1, 2, 3] and not len(G.cut_highways(big.iloc[:0], {}))
print("test_roads_say: OK")
