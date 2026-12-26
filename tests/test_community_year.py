"""A site's fish samples of one year are one trout record, whatever order the source lists them in, and its latest year
with brook trout stays on the map when a later sample found other trout only (troutdata._community; w_nc's Armstrong
Creek, 2026-12-25: three samples in 1999, one with brook trout; two builds named different ones)."""
import os, sys
os.environ.setdefault("AREA", "w_nc")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
from shapely.geometry import Point
import troutdata as T

rows = [("a", 1997, "brown trout, rainbow trout, white sucker"), ("a", 1999, "brook trout, brown trout, rainbow trout"),
        ("a", 1999, "brown trout, white sucker"), ("a", 1999, "creek chub, white sucker"),
        ("b", 2001, "brook trout, creek chub"), ("b", 2010, "brown trout, creek chub"), ("b", 2012, "creek chub, white sucker"),
        ("c", 2005, "creek chub, white sucker"), ("c", 2005, "rainbow trout"), ("d", 2003, "creek chub")]
at = dict(a=Point(0, 0), b=Point(5000, 0), c=Point(9000, 0), d=Point(12000, 0))
want = {("NC DEQ fish sample 1999: brook trout, brown trout, rainbow trout", True, True),
        ("NC DEQ fish sample 2001: brook trout", True, True), ("NC DEQ fish sample 2010: brown trout", True, False),
        ("NC DEQ fish sample 2012: no trout (2 other species)", False, False),
        ("NC DEQ fish sample 1997: brown trout, rainbow trout", True, False),
        ("NC DEQ fish sample 2005: rainbow trout", True, False)}
seen = []
for seed in range(6):
    r = [rows, rows[::-1]][seed] if seed < 2 else pd.Series(rows).sample(frac=1, random_state=seed).tolist()
    s = gpd.GeoDataFrame(dict(water="X Creek", year=[x[1] for x in r], species=[x[2] for x in r]),
                         geometry=[at[x[0]] for x in r], crs=T.CRS, index=[0] * len(r))
    T._fish.clear()
    e = T._community(s, ["NC DEQ"] * len(r))
    got = set(zip(e.label, e.trout, e.wild_brook))
    assert got == want, sorted(got ^ want)
    assert len(T._fish[0]) == len(rows)          # every sample stays stored as it was taken
    at_a = e[[g.x == 0 for g in e.geometry]]
    seen.append(sorted(at_a.label))
assert all(x == seen[0] for x in seen)
assert T._brook_in("creek chub, brook trout") and not T._brook_in("brown trout, creek chub") and not T._brook_in("")
print("test_community_year: ok")
