"""stored.without_people: a land layer is stored without the names of the private people its cases belong to
(Alaska DNR's "customer" fields, 2026-12-28); everything else stays, a layer without such fields is untouched, and all ways
11g_stored.py reads features (layers; files, tables and stations) go through it before anything is written."""
import os, re, sys
os.environ.setdefault("AREA", "ne_ct")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
import geopandas as gpd
from shapely.geometry import Point
import stored

g = gpd.GeoDataFrame(dict(CASE_ID=["ADL 1"], CSTMRNM=["A PERSON"], CSTMRLSTNM=["PERSON"], cstmrfrstn=["A"], CSTMRMDDLN=[""],
                          CSTYPDSCRP=["EASEMENT"], customers=[3]), geometry=[Point(0, 0)], crs=4326)
k = stored.without_people(g)
assert list(k.columns) == ["CASE_ID", "CSTYPDSCRP", "customers", "geometry"], list(k.columns)
assert len(k) == 1 and k.crs == g.crs and "CSTMRNM" in g.columns
assert stored.without_people(None) is None
assert "PERSON" not in k.drop(columns="geometry").to_csv()
s = open(f"{R}/11g_stored.py").read()
reads = [m.end() for m in re.finditer(r"g, why = (?:stored\.read\(|\{\"file\": stored\.read_file)[^\n]*\n", s)]
assert len(reads) == 2 and all(s[e:].lstrip().startswith("g = stored.without_people(g)") for e in reads)
print("ok")
