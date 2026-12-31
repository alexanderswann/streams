"""An agency's empty cell is no name: NCWRC's list of trout lakes writes "<Null>", and one lake of w_nc was called that
(lakesources.agency_lakes, 05d_lakes.py; 2026-12-29). The lake stays, without a name."""
import os, re, sys
os.environ.setdefault("AREA", "w_nc")
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, HERE)
import geopandas as gpd
from shapely.geometry import box
import lakesources

B = [box(-83 + i / 10, 35, -82.99 + i / 10, 35.01) for i in range(4)]
lakesources._nc_impoundments = lambda: gpd.GeoDataFrame(dict(name=["Max Patch Pond", "<Null>", "None Such Lake", "Null"]), geometry=B, crs=4326)
g = lakesources.agency_lakes(["NC"], (-84, 34, -82, 36))
assert g.agency_name.tolist() == ["Max Patch Pond", None, "None Such Lake", None], g.agency_name.tolist()
assert len(g) == 4 and g.agency.eq("NCWRC").all() and g.agency_id.is_unique

# 05d_lakes.py names a lake from them: no name stays no name, and a second listed part adds only a name it has
src = open(f"{HERE}/05d_lakes.py").read()
ns = {"re": re, "key": lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())}
exec(re.search(r'^QUAL = .*?(?=^nn = )', src, re.S | re.M).group(0), ns)
assert ns["pick_name"](None, None) == (None, None) and ns["pick_name"]("Bee Tree Lake", None) == ("Bee Tree Lake", "GNIS")
assert ns["pick_name"](None, "Max Patch Pond") == ("Max Patch Pond", "agency")
join = re.search(r'" / "\.join\(n for n in \((?:.*?)\) if isinstance\(n, str\)\) or None', src).group(0).replace("lk.agency_name.iat[i]", "a").replace("r.agency_name", "b")
assert [eval(join, dict(a=a, b=b)) for a, b in (("A", "B"), ("A", None), (None, "B"), (None, None))] == ["A / B", "A", "B", None]
print("test_agency_lake_names: ok")
