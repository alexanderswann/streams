"""Vermont's seasonally closed ponds: the listed ones alone, not every lake of their town (lakesources.py)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "central_vt")
import geopandas as gpd, pandas as pd
from shapely.geometry import box
import lakesources as L
T = "Seasonally closed water: fishing only from the second Saturday in April through October 31 (Vermont rule 10 V.S.A. App. 122, 6.1)"
sq = lambda x, y: box(x, y, x + 200, y + 200)
lk = gpd.GeoDataFrame({"name": ["Silver Lake", "Lake Dunmore", None, "Sterling Pond", "Silver Lake", "Perch Pond"], "agency_name": [None] * 5 + ["Zack Woods Pond"],
                       "rules": [T, f"Public Waters Rule: speed limit 5 mph; {T}; Special fishing regulations", T, T, None, None]},
                      geometry=[sq(1000, 1000), sq(3000, 1000), sq(5000, 5000), sq(10150, 5000), sq(50000, 50000), sq(6000, 6000)], crs=32618)
town = box(0, 0, 10000, 10000)
listed = gpd.GeoDataFrame({"match_name": ["Silver Lake", "Sterling Pond", "Zack Woods|Perch Pond"]}, geometry=[town] * 3, crs=32618)
assert [L.named_here(r, lk) for r in listed.itertuples()] == [[0], [3], [5]]           # (a pond on the town line; one by its other name; not the Silver Lake of another town)
r = L.vt_closed_only(lk, listed).rules
assert r[0] == T and r[3] == T and r[1] == "Public Waters Rule: speed limit 5 mph; Special fishing regulations" and pd.isna(r[2]) and pd.isna(r[4]), r.tolist()
assert not L.vt_closed_only(lk, None).rules.fillna("").str.contains("Seasonally").any()          # (the rule not read: nothing is called closed)
assert L.vt_closed_only(lk.assign(rules=None), listed).rules.isna().all()
# extras() hands the names on to 05d_lakes.py
keep = L.vt_closed_ponds, L._g, L.lakelists.read if hasattr(L, "lakelists") else None
src = open(L.__file__, encoding="utf-8").read()
assert '"match_name", "geometry") if c in q' in src
print("test_vt_closed_ponds: ok")
