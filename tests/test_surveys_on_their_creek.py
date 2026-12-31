"""Surveys that say which creek and not where on it (troutdata._on_creeks, 2026-12-30), on made-up creeks: on a creek whose two farthest
places are within 5 km a survey is a find wherever it was made; on a longer one the card tells it with its year and no score reads it
(ON_CREEK). A creek is known by its number (LLID: Idaho Fish and Game's planner), or by a name that is one creek's in its county or, by
the register of names, in its state. A list of waters is a list, stocked fish are stocked fish, and a creek cut at the map's edge is
never short. measuredwords.fish(): the card's words."""
import contextlib, io, os, sys
from types import SimpleNamespace as NS
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, box
import config, fishdocs, measuredwords as M, surveyfiles, troutdata as T

def quiet(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a, **k)
b = T._area_u.representative_point()
X, Y = b.x, b.y
T._area_u = box(X - 40000, Y - 40000, X + 40000, Y + 40000)
L = lambda *p: LineString([(X + a, Y + c) for a, c in p])
short, long_, edge, none = L((0, 0), (4000, 0)), L((0, 3000), (20000, 3000)), L((37000, 6000), (40000, 6000)), L((0, 9000), (3000, 9000))
nl = gpd.GeoDataFrame(dict(gnis_id=list("123"), gnis_name=["Alder Creek", "Bear Creek", "Cedar Creek"]), geometry=[short, long_, edge], crs=T.CRS)
nl["key"] = nl.gnis_name.map(T._wkey)
T._named_lines = lambda: nl

# ---- by its number: each species with the year a survey last saw it
ROW = dict(state="ID", county="", lake=0)
t = pd.DataFrame([ROW | dict(water=w, location_text=f"water page; LLID {i}", year=y, species=sp) for w, i, y, sp in (
    ("Alder Creek", "1110000430000", 2022, "Cutthroat Trout"), ("Alder Creek", "1110000430000", 2022, "Mottled Sculpin"), ("Alder Creek", "1110000430000", 2004, "Brook Trout"),
    ("Bear Cr", "1110001430001", 2021, "Rainbow Trout"), ("Bear Cr", "1110001430001", 2015, "Cutthroat Trout"), ("Bear Cr", "1110001430001", 2001, "Mottled Sculpin"),
    ("Unnamed Stream", "1110002430002", 2020, "Cutthroat Trout"), ("Clear Lake", "1110003430003", 2020, "Lake Trout"), ("Far Creek", "1110004430004", 2020, "Brook Trout"))])
t.loc[t.water.eq("Clear Lake"), "lake"] = 1
T._llid_lines = lambda ids: {k: v for k, v in {"1110000430000": short, "1110001430001": long_, "1110002430002": none}.items() if k in set(ids)}
T._fish.clear()
ev, left = T._creek_surveys(t, "IDFG", "survey", "idfg planner survey record")
e = pd.concat(ev, ignore_index=True)
assert set(left.water) == {"Clear Lake", "Far Creek"}, left                       # (a lake's, and one whose line isn't read, go on to the name)
a = e[e.water.eq("Alder Creek")].sort_values("year")
assert list(a.label) == ["IDFG survey 2004: brook trout", "IDFG survey 2022: cutthroat trout"] and set(a.kind) == {"IDFG survey"} and list(a.wild_brook) == [True, False], a
assert a.geometry.iat[0].distance(short) < 1 and len(a) == 2                      # one place speaks for all of it
q = e[e.water.eq("Bear Creek")]                                                   # (the map's own name of it)
assert set(q.kind) == {T.ON_CREEK} and set(q.label) == {"IDFG survey 2021: rainbow trout, place on this creek not given", "IDFG survey 2015: cutthroat trout, place on this creek not given"}
assert not q.wild_brook.any() and q.trout.all()
at = np.sort([p.x - X for p in q.geometry[q.year.eq(2021)]])
assert at[0] <= T.CATCH_NEAR_M and 20000 - at[-1] <= T.CATCH_NEAR_M and np.diff(at).max() <= T.CATCH_NEAR_M and all(p.distance(long_) < 1 for p in q.geometry)
u = e[e.water.eq("Unnamed tributary")]
assert len(u) >= 7 and set(u.kind) == {"IDFG survey"}                             # each of its reaches lies by one
f = pd.concat(T._fish, ignore_index=True)
assert set(f.kind) == {"idfg planner survey record", T.ON_CREEK} and "mottled sculpin" in set(f.species) and not f.full.any()     # every kind of fish is kept
assert T.why_no_find(T.ON_CREEK)

# ---- by its name
T._CTY_GEOM = gpd.GeoDataFrame(dict(NAME=["Pine", "Elm"], STUSPS=["CA", "CA"], STATEFP=["06", "06"]), geometry=[T._area_u, box(X - 90000, Y, X - 80000, Y + 9000)], crs=T.CRS)
getattr(T, "_STATE_GEOM", {}).clear()
T._NAMES = {T._wname(n): g.assign(kind="line").reset_index(drop=True) for n, g in nl.groupby("gnis_name")}
from collections import Counter
T._REGISTER.clear()
T._REGISTER["CA"] = Counter({("alder", ("creek",)): 1, ("bear", ("creek",)): 7})
rows = pd.DataFrame([dict(water=w, state="CA", county=c, year=2010, species="brook trout", lake=0) for w, c in (("Alder Creek", ""), ("Bear Creek", ""), ("Bear Creek", "Pine"))])
g, bad = quiet(T._place_by_name, rows)
assert not len(bad) and [(w, c, x is not None) for w, c, x in zip(g.water, g.county, g.line)] == [("Alder Creek", "", True), ("Bear Creek", "", False), ("Bear Creek", "Pine", True)], g

config.AREA_STATES = ("CA",)
base = dict.fromkeys(fishdocs.COLS, "") | dict(source_id="CA-1", state="CA", county="Pine", species="brown trout", found="yes", method="electrofishing", year=2010, wild_or_stocked="",
                                               surveyor="CDFW", title="A report", link="https://example.org/a")
t = pd.DataFrame([base | r for r in (dict(water="Alder Creek", count=12), dict(water="Alder Creek", species="stocked rainbow trout", wild_or_stocked="stocked"),
                                     dict(water="Bear Creek", fish_per_mile=1200), dict(water="Bear Creek", year=2008, method="the state's list of trout waters", species="brook trout"),
                                     dict(water="Bear Creek", year=2012, method="fish seen during a frog survey", species="rainbow trout"), dict(water="Cedar Creek"))])
t = t.assign(**{c: pd.to_numeric(t[c].replace("", None), errors="coerce") for c in fishdocs.NUMBERS})
fishdocs.read = lambda: t
T._fish.clear(), T._dna.clear()
e = pd.concat(quiet(T._documents, []), ignore_index=True).drop_duplicates(["water", "label"]).set_index("water").sort_index()
assert e.kind["Alder Creek"] == "CDFW survey" and e.label["Alder Creek"].startswith("CDFW electrofishing 2010: brown trout (12)"), e
assert e.loc["Bear Creek"].set_index("kind").label.to_dict() == {T.ON_CREEK: "CDFW electrofishing 2010: brown trout (1,200 a mile), place on this creek not given",
                                                                 T.DOC_LIST: "CDFW list of trout waters, 2008: brook trout"}, e.loc["Bear Creek"].to_dict("records")
assert np.isnan(e.loc["Bear Creek"].set_index("kind").year[T.DOC_LIST])           # (a list's year is no survey's)
assert e.kind["Cedar Creek"] == T.ON_CREEK                                        # cut at the map's edge: it may go on for miles
f = pd.concat(T._fish)
assert set(f[f.year.eq(2012)].kind) == {"report table (placed by water name)"}         # (fish only seen: the species line, as before)

# stocked fish alone: somewhere on a short creek, and on a long one no trout record at all
one = lambda w, line: T._on_creeks([T._creek_row(w, line, w, 2022, ["stocked brown trout"], "VA DWR", "boat electrofishing")])
s, = one("Alder Creek", short)
assert set(s.kind) == {"stocking (fish in a VA DWR survey)"} and s.somewhere.all() and s.label.iat[0] == "stocked trout caught in 2022: brown trout (VA DWR boat electrofishing)"
assert one("Bear Creek", long_) == []

# salmon and whitefish go to the species line, the latest year of each, on a long creek too
T._sal_ev.clear()
T._fish.clear()
assert T._on_creeks([T._creek_row("b", long_, "Bear Creek", y, sp, "USFWS", "redd survey") for y, sp in ((2021, ["atlantic salmon"]), (2024, ["atlantic salmon"]), (2019, ["mountain whitefish", "white sucker"]))]) == []
got = pd.concat(T._sal_ev).drop_duplicates("label")
assert set(T._fish[-1].label) == {"USFWS survey 2024", "USFWS survey 2021", "USFWS survey 2019"}         # (the card says who: "(USFWS)", never the method and its year)
assert list(got.label) == ["USFWS redd survey 2024: atlantic salmon", "USFWS redd survey 2019: mountain whitefish"] and set(got.kind) == {T.ON_CREEK} and not got.lake.any(), got.label.tolist()
T._sal_ev.clear()
# (and where the map has no name for the creek: the South Fork Snake's whitefish had gone from its card, 2026-12-30)
T._on_creeks([T._creek_row("b", long_, "South Fork (Bear Creek)", 2024, ["mountain whitefish"], "IDFG", "survey", named=False)])
assert len(T._sal_ev) == 1 and set(T._sal_ev[0].label) == {"IDFG survey 2024: mountain whitefish"}
T._sal_ev.clear()

# a list of kinds is told by a count of the same year only where the count names them all
rec = lambda kind, label, **k: T._ev(gpd.GeoDataFrame(dict(water=["Bear Creek"]), geometry=[long_.interpolate(3000)], crs=T.CRS), kind, "Bear Creek", 2025, True, label, lake=False, **k)
count = rec("IDFG survey", "IDFG electrofishing 2025: cutthroat trout (90 a mile), rainbow trout (4 a mile)")
for kinds, left in (("cutthroat trout, brown trout", 1), ("rainbow trout, cutthroat trout", 0)):
    lst = rec(T.ON_CREEK, f"FTR survey 2025: {kinds}").assign(aimed=True, near=float(T.CATCH_NEAR_M))
    assert len(T.told_once([count, lst])[1]) == left, kinds
    # (on a short creek too, where it is a find like any other: Moose Creek's cutthroat of 2005 beside five sites with brook trout alone)
    assert len(T.told_once([count, lst.assign(kind="FTR survey")])[1]) == left, kinds
# ... and another arm's count of that year tells nothing of it
arm = rec("IDFG survey", "IDFG survey 2025: brook trout").assign(aimed=True, near=float(T.CATCH_NEAR_M))
other = arm.set_geometry(arm.translate(2000)).drop(columns=["aimed", "near"])
assert [len(T.told_once([other.assign(water=w), arm.assign(water="South Fork Bear Creek")])[1]) for w in ("North Fork Bear Creek", "South Fork Bear Creek")] == [1, 0]

# no point of a creek stands in a lake it runs through, where the map draws no creek
T._NAMED_LAKES = gpd.GeoDataFrame(geometry=[long_.interpolate(long_.length / 2).buffer(4000)], crs=T.CRS)
at = T._on_creeks_points(long_)
assert at and not any(q.within(T._NAMED_LAKES.geometry.iloc[0]) for q in at)
T._NAMED_LAKES = gpd.GeoDataFrame(geometry=[], crs=T.CRS)

# the species line says "somewhere on this creek", on that creek's reaches alone: no reach where it was, no miles up or down, and a record with a place first
import spread
assert spread.ON_CREEK == T.ON_CREEK and spread.CREEK_M == T.CATCH_NEAR_M
at = lambda *xy: LineString([(x, y) for x, y in xy])
rs = gpd.GeoDataFrame(dict(sid=["up", "down", "side"], name=["Bear Creek", "Bear Creek", "Side Creek"], area_full_km2=[20., 30., 15.], water_aug=14., in_lake=False),
                      geometry=[at((0, 0), (1000, 0)), at((1000, 0), (2000, 0)), at((1000, 900), (1000, 0))], crs=T.CRS)
rc = gpd.GeoDataFrame(dict(kind=[T.ON_CREEK, T.ON_CREEK, "Idaho DEQ survey"], water="Bear Creek", year=[2025, 2022, 2016], place=None, spp=[{"brown"}, {"brown", "rainbow"}, {"rainbow"}],
                           kinds=[set()] * 3, label=["IDFG survey 2025: brown trout, place on this creek not given", "IDFG survey 2022: brown trout, rainbow trout", "Idaho DEQ fish sample 2016: rainbow trout"]),
                      geometry=[at((0, 0), (1000, 0)).centroid] * 2 + [at((1000, 0), (2000, 0)).centroid], crs=T.CRS)
here, near, desc = spread.tiers(rs, rc)
said = {k: {t.split(":")[0]: (desc[int(t.split(":")[1])], t.split(":")[2][0]) for t in v.split(",")} for k, v in near.items()}
assert here == {"down": "rainbow 2016"}, here
assert said["up"]["N"] == said["down"]["N"] == ("IDFG survey 2025, somewhere on this creek", "n") and "N" not in said.get("side", {}), said
off = rc.iloc[[0]].assign(water="Far Creek", geometry=[at((90000, 0), (90001, 0)).centroid]).set_crs(T.CRS, allow_override=True)     # (one off every drawn reach, the reaches' ids numbers)
assert [len(x) for x in spread.tiers(rs.assign(sid=[1, 2, 3]), gpd.GeoDataFrame(pd.concat([rc, off], ignore_index=True), crs=T.CRS))] == [1, 3, 3]
assert said["up"]["R"][0] == "Idaho DEQ survey 2016, Bear Creek" and said["up"]["R"][1] in "ud", said

# ---- the card's words
card = lambda near=None, **k: M.fish(NS(**({"near": near} | k)))
c = {"creek": (2022, "IDFG")}
assert card(c) == (M.CREEK, "a survey found trout on this creek in 2022, the place not given (IDFG)", "measured, found 2022")
assert card(c, trout_survey=2014)[1] == "a survey found trout in 2014; one of 2022 found them on this creek, the place not given (IDFG)"
assert card(c, trout_survey=2024)[1] == "a survey found trout in 2024"
assert card(c, trout_none=2005)[1] == "a survey found no trout in 2005; one of 2022 found trout on this creek, the place not given (IDFG)"
reach = gpd.GeoDataFrame(dict(sid=["a", "b", "c"], name=["Bear Creek", "Bear Creek", "Alder Creek"]), geometry=[L((0, 3000), (900, 3000)), L((19000, 3000), (20000, 3000)), short], crs=T.CRS)
fe = pd.concat([T._on_creeks([T._creek_row("b", long_, "Bear Creek", y, [sp], "IDFG", "survey")]) and T._fish[-1] for y, sp in ((2021, "rainbow trout"), (2015, "cutthroat trout"))])
got = M.surveyed(reach, gpd.GeoDataFrame(fe, crs=T.CRS))
assert got[0] == got[1] == {"creek": (2021, "IDFG")} and got[2] is None, got

# ---- the card's room: a survey with its place first, one with none in what is left, or when it is the newest of all
import finds
t = lambda *r: finds.told(pd.DataFrame([x[:2] for x in r], columns=["label", "year"]).astype({"year": float}), [x[2] for x in r])
assert t(("planner 2023", 2023, True), ("count 2021", 2021, False), ("count 2019", 2019, False), ("count 2017", 2017, False)) == ["count 2021", "count 2019", "count 2017", "planner 2023"]
assert t(("count 2025", 2025, False), ("planner 2023", 2023, True), ("count 2021", 2021, False), ("count 2019", 2019, False)) == ["count 2025", "count 2021", "count 2019"]
assert t(("planner 2023", 2023, True), ("planner 2011", 2011, True), ("count 2009", 2009, False), ("planner 2001", 2001, True)) == ["count 2009", "planner 2023", "planner 2011"]
assert t(("planner 2023", 2023, True), ("list", np.nan, False)) == ["list", "planner 2023"] and t() == []
assert T._who_says("Vermont DEC, with the department's account by stream", "account by stream") == "Vermont DEC, with the department's account by stream" and T._who_says("VDGIF", "list") == "VDGIF list"
print("test_surveys_on_their_creek: ok")
