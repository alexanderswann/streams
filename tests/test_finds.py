"""How far a find of trout speaks (scripts/finds.py; 11_context.py's trout_attrs): not past a later survey that found none, DNA not
beside a survey of fish that found none, a catch with no exact place in no score, a creek's record not on one with a name like it."""
import ast, difflib, functools, os, re, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ.setdefault("AREA", "la")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import finds, nhdline, troutspecies, waternames, troutdata as T

x0, y0 = T._area_u.representative_point().coords[0]
def line(*p): return LineString([(x0 + x, y0 + y) for x, y in p])
def reaches(**k): return gpd.GeoDataFrame(dict(sid=list(k), name=[v[0] for v in k.values()]), geometry=[v[1] for v in k.values()], crs=T.CRS)
s = reaches(a=("Rock Run", line((0, 0), (1000, 0))), b=("Rock Run", line((1000, 0), (2500, 0))), c=("Rock Run", line((4000, 0), (2500, 0))),
            t=("Mill Run", line((1000, 0), (1000, 900))), d=("Rock Run", line((4300, 0), (4900, 0)))).assign(area_km2=5)
def rec(x, year, trout=True, kind="PFBC survey", water="Rock Run", label=None, y=0, comid=np.nan, brook=False):
    return dict(kind=kind, water=water, year=year, trout=trout, lake=False, wild_brook=brook, comid=comid, geometry=Point(x0 + x, y0 + y),
                label=label or f"{kind} {year} at {x}: " + ("brook trout" if trout else "no trout found"))
def recs(*r): return gpd.GeoDataFrame(list(r), geometry="geometry", crs=T.CRS)
def past(*r):
    ev = recs(*r)
    h = pd.DataFrame([dict(sid=k, e=i, year=v.year, trout=v.trout) for i, v in ev.iterrows() for k in
                      ("abcd" if pd.isna(v.comid) and v.water == "Rock Run" else "t" if pd.isna(v.comid) else "b")])
    m = finds.answered(s, h, ev, ~h.trout, h.trout)
    assert not m[~h.trout].any()
    return "".join(h.sid[m & h.e.eq(0)])
none = dict(trout=False)
assert past(rec(900, 2005), rec(1200, 2005, **none)) == "bcd"               # on the next piece: it and those beyond, over a lake's gap too
assert past(rec(900, 2005), rec(1200, 2004, **none)) == ""                  # an older one answers nothing
assert past(rec(900, 2005), rec(3000, 2019, **none)) == "cd"
assert past(rec(3000, 2005), rec(1200, 2019, **none)) == "ab"               # up the creek as down it
assert past(rec(900, 2005), rec(1000, 2019, y=400, water="Mill Run", **none)) == ""          # another creek's
assert past(rec(400, 2005), rec(800, 2005, **none)) == "bcd"                # on the find's own piece, on the way: the piece itself keeps it
assert past(rec(400, 2005), rec(100, 2005, **none)) == ""                   # behind it
assert past(rec(400, 2005), rec(430, 2005, **none)) == ""                   # at one place
assert past(rec(900, 2005, comid=7), rec(1200, 2005, **none)) == ""         # a record of an NHDPlus line is carried nowhere
assert past(rec(900, 2005), rec(1200, 2006, comid=7, **none)) == "bcd"
assert past(rec(900, 2005), rec(4600, 2005, **none)) == "d"
assert past(rec(4600, 2005), rec(3900, 2005, **none)) == "abc"

src = ast.parse(open(f"{R}/11_context.py").read())
want = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "STOCKED_KIND", "trout_attrs", "whole_area", "stream_size", "GENERIC", "SEEN", "DOC_NONE", "DNA_NONE", "NOT_EXACT"}
body = [n for n in src.body if getattr(n, "name", None) in want or isinstance(n, ast.Assign) and (getattr(n.targets[0], "id", None) in want or ast.unparse(n.targets[0]) in ("PATCH_RIVER_KM2", "(ARM_NEAR_M, ARM_RATIO, ARM_ALONG)"))]
def attrs(reach, *r, eye=()):
    ns = dict(brookpatches=__import__("brookpatches"), BROOK_RIVER_KM2=__import__("scoring").BROOK_RIVER_KM2, shapely=__import__("shapely"), gpd=gpd, stocked=__import__("stocked"), same_water=T.waternames.same_water, CRS=T.CRS, pd=pd, np=np, re=re, os=os, difflib=difflib, functools=functools, troutspecies=troutspecies, nhdline=nhdline, statestreams=__import__("statestreams"), finds=finds,
              troutdata=T, side_stream=waternames.side_stream, long_name=waternames.long_name, short_name=waternames.short_name, kept_finds=lambda s: (), state_of=lambda s: {}, CA=False, MAP_OUT="/nowhere", trout_ev=recs(*r), dna_ev=pd.DataFrame())
    exec(compile(ast.Module(body, []), "11_context", "exec"), ns)
    if eye:
        e = recs(*eye)
        ns["dna_ev"] = e.assign(species="trout", how="snorkel count", kind=ns["DNA_NONE"], trout=False)
    t = ns["trout_attrs"](reach).set_index("sid")
    # no raise without its record: whatever year of trout found the score takes, the card has a record of that year
    if "trout_found" in t:
        assert all(str(int(y)) in e for y, e in zip(t.trout_found, t.trout_ev) if pd.notna(y)), t[["trout_found", "trout_ev"]].to_dict("records")
    return t
assert (T.DOC_NONE, T.NOT_EXACT) == tuple(ast.literal_eval(n.value) for v in ("DOC_NONE", "NOT_EXACT") for n in body
                                          if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == v)
none = dict(trout=False, kind="PFBC" + T.DOC_NONE)
t = attrs(s, rec(900, 2020, brook=True), rec(1200, 2020, **none))
assert t.trout_found["a"] == t.brook_found["a"] == t.trout_survey["a"] == 2020 and t.trout_found[["b", "c"]].isna().all() and t.brook_found[["b", "c"]].isna().all()
assert t.trout_ev["b"] == "PFBC survey, none found 2020 at 1200: no trout found" and not isinstance(t.spp_found["b"], str) and t.trout_none["b"] == 2020
# on a stream of 50 sq mi or more a survey that names brook trout beside other trout and counts neither finds no brook trout water (the
# Snake River; 2026-12-30): a count of half or more does, and brook trout found alone; its words stay on the card
listed, half, few = ("PFBC survey 2020: " + x for x in ("brook trout, brown trout, cutthroat trout", "brook trout (12), brown trout (3)", "brook trout"))
for km2, want_ in ((5, (1, 1, 1)), (900, (0, 1, 1))):
    got = [attrs(s.assign(area_km2=km2), rec(900, 2020, brook=True, label=x)) for x in (listed, half, few)]
    alone = attrs(s.assign(area_km2=km2), rec(900, 2020, brook=True, kind=T.BKT_KIND, label="VA Dept. Wildlife Resources brook trout sample 2020: brook trout (31)"))
    assert pd.notna(alone.brook_found["a"]) == (km2 < 100) and alone.trout_found["a"] == 2020       # a table of brook trout alone: trout there, no share of them
    assert tuple(int(pd.notna(g.brook_found["a"])) for g in got) == want_ and all("brook trout" in g.trout_ev["a"] and "brook" in g.spp_found["a"] for g in got)
# DNA beside a survey of fish that found none, that year or later: both on the card, neither in the score; an older survey answers nothing
dna = dict(kind=T.DOC_DNA, label="DNA test for rainbow trout: found, 2018 (DWR)")
for y, found in ((2018, False), (2021, False), (2017, True)):
    t = attrs(s, rec(900, 2018, **dna), rec(950, y, **none))
    assert bool(t.trout_found["a"] == 2018) == found and "DNA test for rainbow trout: found, 2018" in t.trout_ev["a"] and "no trout found" in t.trout_ev["a"], (y, t)
    assert t.spp_found["a"] == "rainbow 2018"
t = attrs(s, rec(900, 2018, **dna), rec(950, 2018, **none), rec(100, 2016))         # another survey's find still counts
assert t.trout_found["a"] == 2016
t = attrs(s, rec(900, 2018, **dna), eye=[rec(950, 2019, trout=False)])               # a count by eye that saw none is a survey here too
assert pd.isna(t.trout_found["a"]) and attrs(s, rec(900, 2018), eye=[rec(950, 2019, trout=False)]).trout_found["a"] == 2018
# DNA drifts down from the creeks above: alone it raises water of 20 sq mi or less, tested there, where nets confirm it (finds.DNA_KM2);
# in a bigger stream it stands on the card and in the species, and raises nothing, nor does a test taken there raise the creek above
def by_size(a, b, *r, **k):
    return attrs(s[:2].assign(area_km2=[a, b]), *r, **k)
for kind in T.DNA_KINDS:
    d_ = {**dna, "kind": kind}
    for a_, b_, x, want in ((30, 51, 900, "ab"), (30, 60, 900, "a"), (30, 60, 1100, ""), (300, 310, 900, "")):
        t = by_size(a_, b_, rec(x, 2018, **d_))
        assert "".join(i for i, v in t.trout_found.items() if pd.notna(v)) == want, (kind, a_, b_, x, t.trout_found.to_dict())
        assert t.trout_ev.str.contains("DNA test for rainbow trout: found, 2018").all() and t.spp_found.eq("rainbow 2018").all()
assert by_size(300, 310, rec(900, 2018, **dna), rec(950, 2017)).trout_found.eq(2017).all()                  # a survey raises any river, by its own year
assert by_size(np.nan, 30, rec(900, 2018, **dna)).trout_found.isna().all()                                 # (a drainage we don't know is not a small one)
# the record the score takes is on the card, whatever else is newer (the White River's 2018 survey was hidden by two stocking lists and a catch)
t = attrs(s, rec(900, 2018, label="VT Fish & Wildlife fish sample 2018: rainbow trout"), *(rec(900, y, kind="VT stocking", label=f"stocking list {y}") for y in (2026, 2025, 2024)))
assert t.trout_found["a"] == 2018 and "fish sample 2018" in t.trout_ev["a"] and t.trout_ev["a"].count(" · ") == 3, t.trout_ev["a"]
# a catch with no exact place
t = attrs(s, rec(900, 2023, kind=T.NOT_EXACT, label="Brook trout caught 2023, somewhere on this water in Goshen (Vermont's Master Angler program)"))
assert "trout_found" not in t or t.trout_found.isna().all() and t.trout_survey.isna().all() and t.trout_ev["a"].startswith("Brook trout caught 2023")
# a stream known only as another's tributary: the unnamed reach it lies by, the smaller creek our map names there, never the creek it flows
# into (Little Rock Creek's tributary and Lost Bottom Creek's had spoken for the creeks themselves)
f = reaches(m=("Little Rock Creek", line((0, 0), (4000, 0))), u=(None, line((1000, 0), (1000, 900))), k=("Cooper Creek", line((3000, 0), (3000, 900))))
f["area_km2"] = [60, 2, 5]
said = lambda w, x, y, **k: attrs(f, dict(rec(x, 2020, water=w, **k), geometry=Point(x0 + x, y0 + y)))
def hears(t):
    return "".join(i for i, v in t.trout_found.items() if pd.notna(v)) if "trout_found" in t else ""
for w in ("Unnamed Tributary 1 of Little Rock Creek", "UT Little Rock Creek", "Little Rock Creek, No Name Tributary To", "Little Rock Creek Trib."):
    assert [hears(said(w, *p)) for p in ((1010, 400), (1100, 50), (2990, 500), (2000, 10))] == ["u", "u", "k", ""], (w, [hears(said(w, *p)) for p in ((1010, 400), (1100, 50), (2990, 500), (2000, 10))])
assert hears(said("Little Rock Creek", 1010, 400)) == "m" and hears(said("Little Rock Creek and tributaries", 1010, 400)) == "m"
assert hears(said("UNT 3 of Ryan's Bend", 2000, 10)) == ""                      # (a tributary of what our map can't say: no named creek)
# a name inside a longer one: the longer one's own creek takes the record where it is drawn, the river else ("San Gabriel River")
f = reaches(m=("Middle Fork American River", line((0, 0), (1000, 0))), n=("North Fork of Middle Fork American River", line((1000, 0), (1000, 900))))
r = rec(1000, 2012, y=500, water="North Fork of Middle Fork American River")
assert attrs(f, r).trout_found.dropna().index.tolist() == ["n"] and attrs(f[:1], r).trout_found.dropna().index.tolist() == ["m"]
# ... but a site that lies on a creek of nearly its name, away from the creek of its own name, is that creek's too (Vinegar Run on the map's
# Vineager Run; the Middle Prong's site on NHD's Little Pigeon River); where the two meet the record is its own creek's alone
for near, own in (("Vineager Run", "Vinegar Run"), ("Little Pigeon River", "Middle Prong Little Pigeon River")):
    f = reaches(m=(near, line((0, 0), (1000, 0))), n=(own, line((1000, 300), (2000, 300))))
    assert [attrs(f, rec(x, 2017, y=y, water=own)).trout_found.dropna().index.tolist() for x, y in ((900, 20), (900, 60), (1100, 290))] == [["m", "n"], ["n"], ["n"]], near
    f = reaches(m=(near, line((0, 0), (1000, 0))), n=(own, line((1000, 0), (2000, 0))))
    assert attrs(f, rec(990, 2017, y=5, water=own)).trout_found.dropna().index.tolist() == ["n"]
print("test_finds: ok")
