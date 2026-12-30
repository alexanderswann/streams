"""USGS's springs and sinking creeks beside NHD's springs (usgssprings.py; data/usgs_springs.csv): each once, in words that say which is which,
only inside the map, and nobody's name or address in the table. .venv/bin/python tests/test_usgs_springs.py"""
import csv, os, re, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
import geopandas as gpd
from shapely.geometry import Point, box
import usgssprings as U

CRS = 26917
at = lambda x, y: Point(250000 + x, 3940000 + y)
ll = lambda x, y: gpd.GeoSeries([at(x, y)], crs=CRS).to_crs(4326).iloc[0]
nhd = gpd.GeoDataFrame(dict(gnis_name=["Dunn Spring", None, None]), geometry=[at(0, 0), at(500, 0), at(2000, 0)], crs=CRS)
rows = [("spring", "Dunn Spring", ll(20, 0), "dye put into Moss sink came out here"), ("spring", "", ll(1000, 0), "groundwater spring seen by the field crews"),
        ("sink", "", ll(510, 0), "the creek loses all its water into the ground here"), ("spring", "Far Spring", ll(90000, 0), "")]
d = tempfile.TemporaryDirectory()
with open(f"{d.name}/t.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow("kind name lat lon note source url".split())
    w.writerows((k, n, p.y, p.x, t, "USGS", "x") for k, n, p, t in rows)
g = U.add(nhd, CRS, box(*at(-5000, -5000).coords[0], *at(5000, 5000).coords[0]), f"{d.name}/t.csv")
assert sorted(g.tip) == ["Dunn Spring: dye put into Moss sink came out here (USGS)", "Sinking creek: the creek loses all its water into the ground here (USGS)",
                         "Spring or seep (NHD)", "Spring or seep (NHD)", "Spring: groundwater spring seen by the field crews (USGS)"], sorted(g.tip)     # (a sink takes no spring's place)
assert g.crs == CRS and len(U.add(nhd, CRS, box(0, 0, 1, 1), f"{d.name}/t.csv")) == 3 and list(U.add(nhd, CRS, None, "/nowhere").tip) == ["Dunn Spring (spring, NHD)"] + ["Spring or seep (NHD)"] * 2
assert len(U.add(nhd.iloc[:0], CRS, box(*at(-5000, -5000).coords[0], *at(5000, 5000).coords[0]), f"{d.name}/t.csv")) == 3

t = list(csv.DictReader(open(U.TABLE)))
assert len(t) > 200 and {r["kind"] for r in t} == {"spring", "sink"} and all(r["source"].startswith("USGS") and r["url"].startswith("https://") for r in t)
assert not [r for r in t if re.search(r"@|\b\d{3}[-.]\d{3}[-.]\d{4}\b", " ".join(r.values()))]
assert all(24 < float(r["lat"]) < 50 and -125 < float(r["lon"]) < -66 for r in t) and os.path.getsize(U.TABLE) < 200_000
print("USGS springs: ok")
