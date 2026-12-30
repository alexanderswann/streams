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
assert L.vt_closed_only(lk, None).rules.equals(lk.rules)                 # (the rule not read: no pond is opened because a server is down)
assert not L.vt_closed_only(lk, listed.iloc[:0]).rules.fillna("").str.contains("Seasonally").any()          # (read, and none of them here)
r = L.vt_closed_only(lk, listed.assign(text=T)).rules                     # (Perch Pond, in the brackets of a listed name, had no word)
assert r[5] == T and r[0] == T and pd.isna(r[4]) and pd.isna(r[2]), r.tolist()
# the towns' outlines or the rule itself out of reach: by name, the town said; from the project's own dated list
def down(*a, **k):
    raise RuntimeError("down")
keep = L._g, L.netfetch.last_good, L.netfetch.note
L._g, L.netfetch.note = (lambda *a, **k: None), (lambda *a, **k: None)
L.netfetch.last_good = lambda *a, **k: ["Silver Lake, Leicester", "Perch Pond (Zack Woods Pond), Hyde Park"]
ll = tuple(lk.to_crs(4326).total_bounds)
q = L.vt_closed_ponds(ll)
assert q.match_name.tolist() == ["Silver Lake", "Perch Pond|Zack Woods Pond"] and q.text[0].startswith("Seasonally closed water, if this is the one in Leicester: fishing only"), q.text[0]
r = L.vt_closed_only(lk, q).rules
assert r[0] == T and "Seasonally" not in str(r[1]) and pd.isna(r[4]), r.tolist()
L.netfetch.last_good = down
q = L.vt_closed_ponds(ll)
assert len(q) > 30 and "(as of Dec 17, 2026)" in q.text[0] and "Sterling Pond" in set(q.match_name)
town_ = gpd.GeoDataFrame({"NAME": ["Leicester town"]}, geometry=[box(*ll)], crs=4326)
L._g = lambda *a, **k: town_.copy()
q = L.vt_closed_ponds(ll)
assert q.match_name.tolist() == ["Silver Lake"] and q.text[0].startswith("Seasonally closed water: fishing only"), q
L._g = lambda *a, **k: town_.assign(NAME="Nowhere town")
q = L.vt_closed_ponds(ll)
assert q is not None and len(q) == 0
L._g, L.netfetch.last_good, L.netfetch.note = keep
assert L.vt_closed_only(lk.assign(rules=None), listed).rules.isna().all() and L.vt_closed_only(lk.assign(rules=None), listed.assign(text=T)).rules.notna().tolist() == [True, False, False, True, False, True]
# extras() hands the names on to 05d_lakes.py
src = open(L.__file__, encoding="utf-8").read()
assert '"match_name", "geometry") if c in q' in src
print("test_vt_closed_ponds: ok")
