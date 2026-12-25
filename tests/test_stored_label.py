"""Each layer of a service names its features from its own fields, and a nameless layer over the same ground doesn't hide
the name (Vermont's watersheds lost 4,319 names once all their layers were read whole, 2026-12-25)."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point, box
import stored

reaches = gpd.GeoDataFrame({"sid": ["a", "b", "c"]}, crs=32611, geometry=[
    LineString([(100, 100), (200, 100)]), LineString([(1100, 100), (1200, 100)]), LineString([(9000, 9000), (9100, 9000)])])
f = gpd.GeoDataFrame({
    "BASIN": ["Big Lake", None, None, None, None], "HU_10_NAME": [None, "Otter Creek", " ", None, None],
    "GNIS_Name": [None, None, None, "Halnon Brook", None], "FDate": [None, None, None, 1216725183000.0, 936489600000.0],
    "_layer": ["Lake Basin", "HUC", "HUC", "Streams", "Streams"]}, crs=32611, geometry=[
    box(0, 0, 5000, 5000), box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000),
    LineString([(150, 0), (150, 90)]), LineString([(1150, 50), (1150, 150)])])
assert stored._label(f).tolist() == ["", "Otter Creek", "", "Halnon Brook 2008", "1999"], stored._label(f).tolist()
a = stored.along(reaches, f).set_index("sid")
assert a["what"].to_dict() == {"a": "Otter Creek", "b": "1999", "c": ""}, a["what"].to_dict()
assert a.n.to_dict() == {"a": 3, "b": 3, "c": 0}, a.n.to_dict()

# one layer: as before, a year beside the name, and a feature with a year alone keeps it
g = gpd.GeoDataFrame({"FIRE_NAME": ["Station", None, "None"], "YEAR_": [2009, 2020, 2021]}, crs=32611,
                     geometry=[Point(0, 0), Point(1, 1), Point(2, 2)])
assert stored._label(g).tolist() == ["Station 2009", "2020", "2021"], stored._label(g).tolist()
g.index = [7, 7, 9]                                  # an index with doubles doesn't mix the rows
assert stored._label(g.assign(_layer=["x", "y", "x"])).tolist() == ["Station 2009", "2020", "2021"]
print("test_stored_label OK")
