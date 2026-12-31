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


def read(reaches, waters, listed=None, line=None, state=()):
    """{sid: the classes (their names) that speak for it}, of reaches (sid, name, km2, points drawn downstream) and waters
    (Designation, Name, geometry, its row's own words). state: the reaches whose name only a state's lines give."""
    s = gpd.GeoDataFrame(dict(sid=[r[0] for r in reaches], name=[r[1] for r in reaches], area_km2=[r[2] for r in reaches]),
                         geometry=[LineString(r[3]) for r in reaches], crs=CRS)
    s["name_by"] = ["state" if x in state else None for x in s.sid]
    w = gpd.GeoDataFrame(dict(Designation=[x[0] for x in waters], Name=[x[1] for x in waters], Designation_Boundary=[x[3] if len(x) > 3 else None for x in waters],
                              broad=[x[2].geom_type == "Polygon" and len(x) > 4 for x in waters]), geometry=[x[2] for x in waters], crs=CRS)
    t = gpd.sjoin(s[["sid", "geometry"]].assign(geometry=s.buffer(BUF)), w[["Designation", "Name", "broad", "geometry"]], predicate="intersects")
    line = s.sid if line is None else pd.Series(line)
    ok = C.speaks(t, s, "sid", BUF, w, line, listed)
    return {k: sorted(v.Name) for k, v in C.fill(t[ok], s, "sid", BUF, w, line).groupby("sid")}


drawn = lambda *p: LineString(p).buffer(25)
# Muddy Creek runs east along y=0; Stub Creek comes from the north, in a long piece and a short one at its mouth
muddy = [("m1", "Muddy Creek", 90, [(-3000, 0), (0, 0)]), ("m2", "Muddy Creek", 99, [(0, 0), (3000, 0)])]
stub = [("s1", "Stub Creek", 8, [(0, 2000), (0, 90)]), ("s2", "Stub Creek", 9, [(0, 90), (0, 0)])]
line = drawn((-3000, 0), (3000, 0))
assert read(muddy + stub, [(GREEN, "Muddy Creek", line)]) == {"m1": ["Muddy Creek"], "m2": ["Muddy Creek"]}
# ... its own class stays on every piece, the short one at the mouth too, beside the river's
both = [(GREEN, "Muddy Creek", line), (CLASS_A, "Stub Creek", drawn((0, 2000), (0, 90)))]
assert read(muddy + stub, both) == {"m1": ["Muddy Creek"], "m2": ["Muddy Creek"], "s1": ["Stub Creek"], "s2": ["Stub Creek"]}
# a name that only the state's lines give is held to the letter: Dark Hollow Run's class, which touches the reach's mouth, is not Dry Hollow Run's
dry = [("d", "Dry Hollow Run", 9, [(0, 2000), (0, 0)])]
dark = lambda n: [(CLASS_A, n, drawn((-600, 30), (0, 30), (600, 30)))]
assert read(dry, dark("Dark Hollow Run"), state=("d",)) == {} and read(dry, dark("Dry Hollow"), state=("d",)) == {"d": ["Dry Hollow"]}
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

# ---- scraps: a side creek's list whose last piece lies over the river, on a reach of the river cut short there (Pheasanty Run's on 130 ft of the Cowpasture) ----
RUN = "Wild trout stream, class II (rainbow trout) (VA DWR)"
river = [("r1", "Cowpasture River", 490, [(-4000, 0), (-20, 0)]), ("r2", "Cowpasture River", 496, [(-20, 0), (20, 0)]), ("r3", "Cowpasture River", 497, [(20, 0), (4000, 0)])]
run = [("p1", "Pheasanty Run", 5, [(0, 3000), (0, 120)]), ("p2", "Pheasanty Run", 6, [(0, 120), (0, 0)])]
over = drawn((0, 3000), (0, 0), (120, 0))
assert read(river + run, [(RUN, "Pheasanty Run", over)]) == {"p1": ["Pheasanty Run"], "p2": ["Pheasanty Run"]}         # (its own mouth stays)
# ... under no name, where the run is drawn, and where it is too small for the map: the list's line goes up another way
assert set(read(river + run, [(RUN, "", over)])) == {"p1", "p2"}
assert read(river, [(RUN, "", over)]) == read(river, [(RUN, "Pheasanty Run", over)]) == {}
# ... the run's last piece under the river's name is still the run's mouth
assert set(read(river + [run[0], ("p2", "Cowpasture River", 6, [(0, 120), (0, 0)])], [(RUN, "Pheasanty Run", over)])) == {"p1", "p2"}
# ... the river's own list stays: by its name, whatever stands after it, and by a line that stays with the river, however short
piece = drawn((-150, 0), (150, 0))
for own_ in ("Cowpasture River", "Cowpasture River Upper 2", "Cowpasture River & Tributaries", "Bullpasture Section"):
    assert "r2" in read(river + run, [(RUN, own_, piece)]), own_
assert C.its_own("Nantahala River", "Nantahala River Arm of Fontana Lake") and not C.its_own("Murphy Creek", "Murphy Creek, North Fork")
assert not C.its_own("Little River", "Little River Tributaries") and not C.its_own("Back Creek", "Little Back Creek") and not C.its_own(None, "Back Creek")
# ... and a side creek's, along a quarter mile of the river or more
assert {"r2", "r3"} <= set(read(river + run, [(RUN, "Pheasanty Run", drawn((0, 3000), (0, 0), (2500, 0)))]))
# ... a population that runs up a creek from the river it flows into, not the river's line at the mouth
assert "p2" in read(river + [("p1", "Pheasanty Run", 5, [(0, 3000), (0, 380)]), ("p2", "Pheasanty Run", 6, [(0, 380), (0, 0)])], [(RUN, "", drawn((-4000, 0), (0, 0), (4000, 0)).union(drawn((0, 330), (0, 0))))])
# ... a list that speaks for side creeks holds on both pieces of one, as far as it is read there
TR = "Trout waters, class Tr (NC DEQ)"
assert {"p1", "p2"} <= set(read(river + run, [(TR, "Cowpasture River", drawn((-4000, 0), (0, 0), (0, 150), (0, 0), (4000, 0)))]))

# ---- a piece between two pieces of its creek that have the class ----
flat = [("f1", "Flat Creek", 20, [(0, 2000), (0, 1100)]), ("f2", "Flat Creek", 21, [(0, 1100), (0, 1000)]), ("f3", "Flat Creek", 22, [(0, 1000), (0, 900)]),
        ("f4", "Flat Creek", 23, [(0, 900), (0, 0)]), ("arm", None, 1, [(60, 1100), (60, 900)])]
off = drawn((0, 2000), (0, 1130), (54, 1100), (54, 900), (0, 870), (0, 0))      # the list's line, 54 m off ours along f2 and f3: along the side arm
YCT = "Yellowstone cutthroat trout population (range-wide assessment 2025)"
assert read(flat, [(YCT, "", off)]) == {k: [""] for k in ("f1", "f2", "f3", "f4", "arm")}
# ... the same where the line comes in parts that meet, but not where the list has two sections with a gap between them
parts = [(YCT, "", drawn((0, 2000), (0, 1130), (54, 1100))), (YCT, "", drawn((54, 1100), (54, 900), (0, 870), (0, 0)))]
assert {"f2", "f3"} <= set(read(flat, parts))
two = [(YCT, "", drawn((0, 2000), (0, 1130))), (YCT, "", drawn((0, 870), (0, 0)))]
assert set(read(flat, two)) == {"f1", "f4"}, read(flat, two)
# ... a braided river's line may lie well off ours and out of the 30 m, but a line that runs elsewhere is not the creek's
assert set(read(flat[:4], [(YCT, "", drawn((0, 2000), (0, 1130), (200, 1100), (200, 900), (0, 870), (0, 0)))])) == {"f1", "f2", "f3", "f4"}
assert set(read(flat[:4], [(YCT, "", drawn((0, 2000), (0, 1130), (2000, 1100), (2000, 900), (0, 870), (0, 0)))])) == {"f1", "f4"}
# ... also where it leaves ours 800 m above the gap (Flat Creek in Jackson: off along half of the piece above it)
long = [("f1", "Flat Creek", 20, [(0, 3000), (0, 1100)])] + flat[1:4]
assert set(read(long, [(YCT, "", drawn((0, 3000), (0, 1900), (200, 1850), (200, 900), (0, 870), (0, 0)))])) == {"f1", "f2", "f3", "f4"}
# ... on the creek's own name above and no name below: one list's class all the same; and a filled piece says so
assert read(flat[:4], [(YCT, "FLAT CREEK", drawn((0, 2000), (0, 1130), (200, 1100))), (YCT, "", drawn((200, 1100), (200, 900), (0, 870), (0, 0)))])["f3"] == [""]
# ... nor above the class's last piece, nor on a creek whose pieces above and below have other classes
assert set(read(flat, [(YCT, "", drawn((54, 940), (54, 900), (0, 870), (0, 0)))])) & {"f1", "f2"} == set()
assert not {"f2", "f3"} & set(read(flat, [(YCT, "", two[0][2]), (GREEN, "", two[1][2])]))
# ... nor a piece in a lake, nor from a catchment's area or a salmon list
s4 = gpd.GeoDataFrame(dict(sid=[r[0] for r in flat[:4]], name=[r[1] for r in flat[:4]]), geometry=[LineString(r[3]) for r in flat[:4]], crs=CRS)
w1 = gpd.GeoDataFrame(dict(Designation=[YCT], Name=[""], broad=[False]), geometry=[drawn((0, 2000), (0, 1130), (200, 1100), (200, 900), (0, 870), (0, 0))], crs=CRS)
t1 = gpd.GeoDataFrame(dict(sid=["f1", "f4"], index_right=[0, 0], Designation=YCT, Name="", broad=False), geometry=s4.geometry[[0, 3]].buffer(BUF).values, index=[0, 3], crs=CRS)
got = lambda t, s: sorted(C.fill(t, s, "sid", BUF, w1, s.sid).sid)
assert got(t1, s4) == ["f1", "f2", "f3", "f4"] and got(t1, s4.assign(in_lake=[False, True, False, False])) == ["f1", "f3", "f4"]
assert got(t1.assign(broad=True), s4) == got(t1.assign(_sal=True), s4) == ["f1", "f4"]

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
