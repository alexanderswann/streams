"""Whose class is it (classscope.py): a state's class speaks for the creek it is for, not for one that meets it; a list that speaks for
side creeks in its own words does (data/class_scope.csv)."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd, shapely
from shapely.geometry import LineString, box
import classscope as C

CRS, BUF = 32610, 30
GREEN, NR, CLASS_A = "Green Ribbon trout stream: 1-49 lb of trout a mile (WGFD)", "Wild trout stream: natural reproduction (PFBC)", "Class A wild trout stream (PFBC)"


def read(reaches, waters, listed=None, line=None):
    """{sid: the classes (their names) that speak for it}, of reaches (sid, name, km2, points drawn downstream) and waters
    (Designation, Name, geometry, its row's own words)."""
    s = gpd.GeoDataFrame(dict(sid=[r[0] for r in reaches], name=[r[1] for r in reaches], area_km2=[r[2] for r in reaches]),
                         geometry=[LineString(r[3]) for r in reaches], crs=CRS)
    w = gpd.GeoDataFrame(dict(Designation=[x[0] for x in waters], Name=[x[1] for x in waters], Designation_Boundary=[x[3] if len(x) > 3 else None for x in waters],
                              broad=[x[2].geom_type == "Polygon" and len(x) > 4 for x in waters]), geometry=[x[2] for x in waters], crs=CRS)
    t = gpd.sjoin(s[["sid", "geometry"]].assign(geometry=s.buffer(BUF)), w[["Designation", "Name", "broad", "geometry"]], predicate="intersects")
    ok = C.speaks(t, s, "sid", BUF, w, s.sid if line is None else pd.Series(line), listed)
    return {k: sorted(v.Name) for k, v in t[ok].groupby("sid")}


drawn = lambda *p: LineString(p).buffer(25)
# Muddy Creek runs east along y=0; Stub Creek comes from the north, in a long piece and a short one at its mouth
muddy = [("m1", "Muddy Creek", 90, [(-3000, 0), (0, 0)]), ("m2", "Muddy Creek", 99, [(0, 0), (3000, 0)])]
stub = [("s1", "Stub Creek", 8, [(0, 2000), (0, 90)]), ("s2", "Stub Creek", 9, [(0, 90), (0, 0)])]
line = drawn((-3000, 0), (3000, 0))
assert read(muddy + stub, [(GREEN, "Muddy Creek", line)]) == {"m1": ["Muddy Creek"], "m2": ["Muddy Creek"]}
# ... its own class stays on every piece, the short one at the mouth too, beside the river's
both = [(GREEN, "Muddy Creek", line), (CLASS_A, "Stub Creek", drawn((0, 2000), (0, 90)))]
assert read(muddy + stub, both) == {"m1": ["Muddy Creek"], "m2": ["Muddy Creek"], "s1": ["Stub Creek"], "s2": ["Stub Creek"]}
# a creek without a name, or one the list spells its own way, has the class drawn along it
own = drawn((0, 2000), (0, 0))
assert read(muddy + [("s", None, 9, [(0, 2000), (0, 0)])], [(CLASS_A, "UNT to Muddy Creek (RM 2.1)", own)]) == {"s": ["UNT to Muddy Creek (RM 2.1)"]}
assert read(stub, [(GREEN, "Stubb Fork of the Muddy", own)]) == {"s1": ["Stubb Fork of the Muddy"], "s2": ["Stubb Fork of the Muddy"]}
# ... and one whose words are all kinds of water ("Canyon Creek") by its very words, however short the piece
assert read([("c", "Canyon Creek", 5, [(0, 100), (0, 0)])], [(GREEN, "CANYON CREEK", drawn((0, 60), (0, 0)))]) == {"c": ["CANYON CREEK"]}
# a class that starts on the reach: 400 m of its 2,000, and no other reach there, is the creek's
assert read([("u", None, 5, [(0, 2000), (0, 0)])], [(CLASS_A, "Sandy Run", drawn((0, 400), (0, 0)))]) == {"u": ["Sandy Run"]}
# ... but a creek that runs 400 m beside the river before it joins reads the river's line there, not its own
beside = [("b", "Side Run", 5, [(-400, 1600), (-400, 45), (-40, 45), (0, 0)])]
assert "b" not in read(muddy + beside, [(GREEN, "Muddy Creek", line)])

# ---- a list that speaks for side creeks: those that flow into its water, not a river its water flows into ----
trib = [(NR, "Muddy Creek", line)]
assert read(muddy + stub, trib)["s2"] == ["Muddy Creek"] and "s1" not in read(muddy + stub, trib)
down = [("r1", "Snake River", 900, [(3000, 2000), (3000, 0)]), ("r2", "Snake River", 999, [(3000, 0), (3000, -2000)])]
assert not {"r1", "r2"} & set(read(muddy + down, trib))
# ... one drawn onto the river's line between its forks is a side creek too
assert read(muddy + [("lo", None, 0.3, [(1500, 400), (1500, 0)])], trib)["lo"] == ["Muddy Creek"]
# ... nor a creek the state's schedule lists itself, with another class
sched = gpd.GeoDataFrame({"list": ["natural reproduction (PFBC)"], "Name": ["Stub Creek"]}, geometry=[own], crs=CRS)
assert "s2" not in read(muddy + stub, trib, sched) and "s2" in read(muddy + stub, trib, sched.assign(list="class Tr (NC DEQ)"))
# ... a row's own words do the same: Virginia's section texts, California's rules
said = "Muddy Creek from its mouth upstream including all named and unnamed tributaries."
assert "s2" in read(muddy + stub, [(GREEN, "Muddy Creek", line, said)])
CA = "Heritage Trout Water"
area = box(-3000, -100, 2990, 1900)
got = read(muddy + stub + down, [(CA, "Muddy Creek", area, "Muddy Creek, including tributaries, upstream of the Snake River (Mono County).")])
assert set(got) == {"m1", "m2", "s1", "s2"}, got          # inside the area drawn, not the river below it
for text, yes in (("Kings River, from Pine Flat Lake upstream excluding tributaries (Fresno County).", False), ("Deep Creek, from A downstream to B.", False), (None, False),
                  ("South Fork Kern River watershed from its headwaters downstream", True), ("Golden Trout Creek drainage, including tributaries", True),
                  ("including Sharktooth Creek but excluding all other tributaries", False), ("River and all tributaries from Florence Lake", True)):
    assert C.tells(text) is yes, text

# ... creeks drawn 25 m to each side with a lake among them are no area: a reach that strays off the line is still theirs (CDFW's Fall River Complex)
mixed = shapely.MultiPolygon([box(-2000, 0, 0, 50), box(4000, 0, 5000, 1000)])
assert read([("f", "Bear Creek", 90, [(-1900, -20), (-900, 10), (-100, -20)])], [(CA, "Fall River Complex", mixed, "Fall River Complex, which consists of Bear Creek and Big Lake.")]) == {"f": ["Fall River Complex"]}

# ---- areas are read as before (patch_own), a link cut at a lake as the whole link it was ----
assert read(stub, [("Wild brook trout water", "", box(-50, -50, 50, 50), None, "area")]) == {"s1": [""], "s2": [""]} or read(stub, [("Wild brook trout water", "", box(-50, -50, 50, 200), None, "area")]) == {"s1": [""], "s2": [""]}
cut = [("a", None, 5, [(0, 1000), (0, 600)]), ("b", None, 5, [(0, 600), (0, 0)])]
assert read(cut, [(CLASS_A, "Sandy Run", drawn((0, 1000), (0, 0)))], line=["k", "k"]) == {"a": ["Sandy Run"], "b": ["Sandy Run"]}

# ---- the state's word that a creek holds no trout: over an area's or a side-creek rule's class, not over the creek's own trout water ----
u = pd.DataFrame(dict(sid=["a", "b", "c", "d"], label=["No trout present (WGFD stream class): Stub Creek"] * 3 + ["Cold-water aquatic life use (WY DEQ)"]))
w = pd.DataFrame(dict(sid=["a", "b", "c", "d"], _lbl=[False, True, False, False], _share=[0.1, 0.1, 0.9, 0.0], broad=[False, False, True, False]))
assert C.says_none(u, w, "sid") == {"a", "c"} and C.says_none(u, w.assign(broad=False), "sid") == {"a"}

# ---- the table: each list once, with its words, where they stand and when they were read ----
t = pd.read_csv(C.TABLE, dtype=str).fillna("")
assert t.side_creeks.isin(["yes", "no"]).all() and (t.words != "").all() and (t["where"] != "").all() and t["read"].str.match(r"\d{4}-\d\d-\d\d$").all() and t["list"].is_unique
for d, yes in (("Trout waters, class Tr (NC DEQ)", True), (NR, True), (CLASS_A, False), ("Class A wild trout stream (brook trout) (PFBC)", False), (GREEN, False),
               ("Catch and Release/Artificial Flies and Lures Only trout water (NCWRC)", True), ("Hatchery Supported trout water (NCWRC)", False), ("Delayed Harvest trout water (NCWRC)", False),
               ("Natural trout water, class VI (VA DEQ)", False), ("Wild trout stream, class II (VA DWR)", False), ("Designated use HQ-CWF: high quality-cold water fishes (PA DEP Chapter 93)", False)):
    assert C.side_creeks(d) is yes, d
assert C.unsaid([GREEN, "A new state's list: Mill Creek"]) == ["A new state's list"]
print("test_class_scope: ok")
