"""Which way along the water a nearby trout record lies (2026-12-30: "found 3 mi upstream" stood on creeks above the record, on every map).
    .venv/bin/python tests/test_record_which_way.py
The data's "u" says that the reach lies upstream of the record (spread.walk goes from the record), so the pages must say "downstream"."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
import geopandas as gpd
from shapely.geometry import LineString, Point
import spread, troutspecies

CRS = 32618
line = lambda y1, y0: LineString([(0, y1), (0, y0)])       # drawn downstream: from north to south, about 1.2 miles each
R = gpd.GeoDataFrame({"sid": list("abc"), "name": ["Test Creek"] * 3, "area_full_km2": [9.0, 9.5, 10.0], "water_aug": [14.0] * 3, "in_lake": [False] * 3},
                     geometry=[line(6000, 4000), line(4000, 2000), line(2000, 0)], crs=CRS)
E = gpd.GeoDataFrame({"kind": ["CT DEEP survey"], "water": ["Test Creek"], "year": [2020], "place": [""], "spp": [["brook"]], "kinds": [[]]},
                     geometry=[Point(1, 3000)], crs=CRS)
here, near, desc = spread.tiers(R, E)
B = troutspecies.CODE["brook"]
assert set(here) == {"b"}, here
assert re.fullmatch(rf"{B}:0:u\d+", near["a"]) and re.fullmatch(rf"{B}:0:d\d+", near["c"]), near       # a: above the record, c: below it

read = lambda f: open(f"{ROOT}/scripts/{f}", encoding="utf-8").read()
said = {f: re.findall(r'(\w+\[\d\]) === "u" \? "(\w+)" : "(\w+)"', read(f)) for f in ("map_filter.js", "map_shell.js", "map_rows.js")}
for f, w in said.items():
    assert w and all(x[1:] == ("downstream", "upstream") for x in w), (f, w)
others = [f for f in os.listdir(f"{ROOT}/scripts") if f.endswith((".js", ".html")) and f not in said and re.search(r'=== "u" \? "(?:up|down)stream"', read(f))]
assert not others, others
print("OK a record's way along the water, data and pages")
