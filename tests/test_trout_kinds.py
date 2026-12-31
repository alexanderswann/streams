"""What a record and a state's list say of each kind of trout, wild and stocked apart, and what stands behind a kind on a reach (scripts/troutkinds.py)."""
import os, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path[:0] = [R, os.path.join(R, "..", "tools", "trout_kinds")]
os.environ.setdefault("AREA", "lexington_va")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
import troutkinds as K

ALL = {"brook", "brown", "rainbow", "cutthroat"}
def r(kind, label, trout=True): return K.read(kind, label, trout)

# ---- records ----
x = r("CT DEEP survey", "CT DEEP sample 1993: stocked brook trout (1), wild brook trout (11)")
assert x["wild"] == {"brook": 11} and x["stocked"] == {"brook"} and x["tells"] == ALL - {"brook"}
x = r("PFBC survey", "PFBC fish sample 1999: brown trout (168), stocked brown trout (3)")
assert x["found"] == {"brown": 168} and x["stocked"] == {"brown"} and "brown" not in x["tells"]
x = r("CT DEEP survey", "CT DEEP sample 1991: stocked brown trout (186)")
assert not x["wild"] and not x["found"] and x["stocked"] == {"brown"}, "a stocked fish is no find of a wild one"
x = r("VA DWR stocking", "VA DWR stocked it 5x in 2026, last Dec 15, 2026 (Brook Trout, Brown Trout, Rainbow Trout, Tiger Trout): South River")
assert x["as"] == "stocking" and x["stocked"] == {"brook", "brown", "rainbow"} and not x["found"] and not x["tells"], "stocking is no evidence of wild trout"
x = r("iNaturalist", "iNaturalist 2013-08-17: brook trout")
assert x["as"] == "photo" and set(x["found"]) == {"brook"} and not x["wild"] and not x["tells"], "a photo can't tell wild from stocked, nor what else is there"
assert r("SRBC survey", "42SRBCWQ_WQX fish sample 2009: no trout (6 other species)", False)["tells"] == ALL
assert r("USFS eDNA", "eDNA sample 2018-05-07: brook trout found (USFS eDNAtlas)")["tells"] == set()
x = r("TWRA genetics survey", "TWRA brook trout genetics collection 2016: 22 brook trout")
assert set(x["found"]) == {"brook"} and not x["tells"], "a collection of brook trout says nothing of the others"
assert r("Chesapeake survey", "MD DNR fish sample 2001: trout (6); which kind it does not say")["tells"] == set()
x = r("Chesapeake survey", "MD DNR fish sample 2001: brook trout (1), other trout (10)")
assert set(x["found"]) == {"brook"} and not x["tells"], "other trout: a brown or a rainbow, not said which"
x = r("PA DEP survey", "PA DEP electrofishing 1994: brown trout (43 a mile), brook trout (11 a mile); one pass; 980 ft; July 13")
assert x["found"] == {"brown": 43, "brook": 11}

# ---- lists ----
SNAKE = "Wyoming trout stream, blue ribbon: brook trout, brown trout, lake trout, mountain whitefish, snake river cutthroat (WGFD)"
assert K.listed(SNAKE) == {"brook": "there", "brown": "there", "cutthroat": "there"}, "a list of several game fish is no list of wild brook trout"
assert K.listed("Native Snake River Cutthroat water (WGFD)") == {"cutthroat": "native"}
assert K.listed("Yellowstone cutthroat trout population (range-wide assessment 2025)") == {"cutthroat": "native"}
assert K.listed("Wild trout stream, class II (brook, rainbow trout) (VA DWR)") == {"brook": "wild", "rainbow": "wild"}
assert K.listed("Class A wild trout stream (mixed brook/brown trout) (PFBC)") == {"brook": "wild", "brown": "wild"}
assert K.listed("Wild brook trout patch (EBTJV / Trout Unlimited)") == {"brook": "weak"}
for none in ("Natural trout water, class VI (VA DEQ)", "Hatchery Supported trout water (NCWRC)", "Trout waters, class Tr (NC DEQ)", "Cherokee Enterprise Waters: stocked; tribal fishing permit (EBCI)",
             "Brown trout — Catch-and-Release all tackle; other trout species - All tackle trout slot limit (PFBC)"):
    assert K.listed(none) == {}, none
assert K.listed("Coastal cutthroat trout habitat (biologists' opinion; ODFW Fish Habitat Distribution)") == {"cutthroat": "weak"}
assert K.listed("Coastal cutthroat trout habitat (fish observed; ODFW Fish Habitat Distribution)") == {"cutthroat": "there"}
assert K.ribbon("Blue Ribbon trout stream: 600 lb or more of trout a mile (WGFD)") == ("blue", 600, None)
assert K.ribbon("Yellow Ribbon trout stream: 50-299 lb of trout a mile (WGFD)") == ("yellow", 50, 299)
assert K.ribbon(SNAKE) is None

# ---- the lists on a reach: a side creek that meets the river reads nothing of the river's ----
s = gpd.GeoDataFrame({"sid": ["river", "side", "unnamed"], "name": ["Snake River", "Mill Creek", None]},
                     geometry=[LineString([(0, 0), (3000, 0)]), LineString([(1000, 0), (1000, 900)]), LineString([(2000, 0), (2000, 700)])], crs=5070)
w = gpd.GeoDataFrame({"Name": ["Snake River"] * 2, "Designation": [SNAKE, "Native Snake River Cutthroat water (WGFD)"]}, geometry=[LineString([(0, 5), (3000, 5)])] * 2, crs=5070)
L = K.lists(s, w)
assert set(L) == {"river"} and L["river"]["kinds"] == {"brook": "there", "brown": "there", "cutthroat": "native"}, L
# a name that only a state's lines give (name_by) keeps no list off a reach that it had without one, and names it only to the letter
half = lambda name, by, water: K.lists(gpd.GeoDataFrame({"sid": ["a"], "name": [name], "name_by": [by]}, geometry=[LineString([(0, 0), (1000, 0)])], crs=5070),
                                       gpd.GeoDataFrame({"Name": [water], "Designation": ["Native Snake River Cutthroat water (WGFD)"]}, geometry=[LineString([(-900, 5), (700, 5)])], crs=5070))
assert half(None, None, "Mill Creek") and half("Dry Hollow Run", "state", "Mill Creek") and not half("Dry Hollow Run", None, "Mill Creek")
import statestreams
assert statestreams.calls("Dry Hollow Run", True, "Dry Hollow") and not statestreams.calls("Dry Hollow Run", True, "Dark Hollow Run")

# ---- evidence: surveys count less with age, stocking apart from finds, no record is no word ----
ev = pd.DataFrame({"kind": ["PFBC survey", "PFBC survey", "VA DWR stocking"], "year": [2006, 2026, 2026], "trout": [True, True, True],
                   "label": ["PFBC fish sample 2006: brook trout (4), brown trout (2)", "PFBC fish sample 2026: brown trout (9)", "stocked in 2026 (Rainbow Trout)"]})
e = K.evidence(pd.DataFrame({"key": ["a"] * 3, "e": [0, 1, 2]}), K.told(ev), 2026).set_index("k")
assert np.isclose(e.yes["brook"], 0.5) and np.isclose(e.no["brook"], 1) and e.yes_y["brook"] == 2006 and e.no_y["brook"] == 2026
assert np.isclose(e.yes["brown"], 1.5) and e.no["brown"] == 0 and e.n["brown"] == 9
assert e.fed_y["rainbow"] == 2026 and e.yes["rainbow"] == 0 and np.isclose(e.no["rainbow"], 1.5)
assert not len(K.evidence(pd.DataFrame({"key": [], "e": []}), K.told(ev), 2026)), "no record: no row, so nothing is lowered"
v = K.surveys(ev.assign(x=[0, 5000, 0], y=0, lake=False, water="Mill Creek"), pd.DataFrame({"kind": ["PFBC survey"], "species": ["brown trout, creek chub"], "full": [True], "year": [2026],
              "x": [5050], "y": [0], "lake": [False], "water": ["Mill Creek"]}), pd.DataFrame({"sid": ["a", "a"], "e": [0, 1]}), pd.DataFrame({"sid": ["a"], "e": [0]}))
assert len(v[0]) == 2, "one visit written down by two sources is one"

# ---- size: none where the test failed, no further than the creeks it was fitted on ----
q = pd.DataFrame({"area_full_km2": [10.0, 1e6], "water_aug": [18.0, 18.0], "gradient_pct": [2.0, 2.0], "carb_ws": [0.0, 0.0]})
assert np.isnan(K.size(q, None)).all()
m = {"w": [5, 1, 0, 0, 0, 0, 0], "from": [1, 0, 0, -2, 0, -2, 0], "to": [1, 2, 4, 2, 4, 4, 1], "range": [0.9, 1.1], "good": None}
z = K.size(q, m)
assert np.isclose(z[1, 0], 7) and np.isclose(z[0, 1], z[0, 0] * 0.9) and np.isnan(z[0, 3])

# ---- the card's rows. The Snake River (the user, 2026-12-29: "this river is not known as a brook trout stream"): native cutthroat first, brown trout
# below, brook trout only as the state's list names it; and no reach says more than its test could hold ----
def model(p, cuts=(0.9, 0.7, 0.1), own=None):
    b = np.log(p / (1 - p))
    return {"rate": p, "water": [b] + [0.0] * (len(K.WATER) - 1), "own": own or [0.0, 1.0] + [0.0] * len(K.OWN_), "cuts": list(cuts), "cuts_own": list(cuts)}
r = pd.DataFrame({"sid": ["snake"], "name": ["Snake River"], "drainage": ["Snake River"], "area_full_km2": [2707 * 2.59], "water_aug": [16.0], "gradient_pct": [0.3], "canopy_pct": [10.0],
                  "mx": [0.0], "my": [0.0], "creek": ["Snake River|Snake River"]})
ev = pd.DataFrame({"kind": ["WGFD survey"], "year": [2012], "trout": [True], "label": ["WGFD sample 2012: snake river cutthroat trout (14), brown trout (3)"], "x": [0.0], "y": [0.0], "lake": [False], "water": ["Snake River"]})
fish = pd.DataFrame({"kind": [], "species": [], "full": [], "year": [], "x": [], "y": [], "lake": [], "water": []})
V, T, H = K.surveys(ev, fish, pd.DataFrame({"sid": ["snake"], "e": [0]}), pd.DataFrame({"sid": [], "e": []}))
V["sid"], V["creek"] = "snake", "Snake River|Snake River"
w = gpd.GeoDataFrame({"Name": ["Snake River"] * 3, "Designation": [SNAKE, "Native Snake River Cutthroat water (WGFD)", "Blue Ribbon trout stream: 600 lb or more of trout a mile (WGFD)"]},
                     geometry=[LineString([(0, 5), (3000, 5)])] * 3, crs=5070)
said = K.lists(gpd.GeoDataFrame({"sid": ["snake"], "name": ["Snake River"]}, geometry=[LineString([(0, 0), (3000, 0)])], crs=5070), w)
none_ = (K.told(ev)[:0], pd.DataFrame({"sid": [], "e": []}))
m = {"Rockies": {"cutthroat": model(0.95), "brown": model(0.75), "brook": model(0.05), "rainbow": model(0.05)}, "size": {}}
got = K.for_map(r, V, T, H, none_, said, ["WY"], m).iloc[0]
rows = [x.split(";") for x in got.tk.split("|")]
assert [x[0] for x in rows] == ["c", "n", "b", "r"], got.tk
assert rows[0][1:3] == ["v", "n"] and rows[0][9] == "Snake River cutthroat trout" and "ln:WGFD" in rows[0][8] and "r:600 or more" in rows[0][8], got.tk
assert rows[2][1] == "p" and rows[2][8].endswith("lt:WGFD") and "lw" not in rows[2][8], "the state's list names brook trout among others: possible, no wild brook trout water"
assert rows[3][1] == "u" and got.ns > 80 and got.bs > 0
m["Rockies"]["cutthroat"]["cuts"] = m["Rockies"]["cutthroat"]["cuts_own"] = [None, None, None]
x = K.for_map(r, V, T, H, none_, said, ["WY"], m).iloc[0].tk
assert "c;l;" in x, "a survey that counted 14: likely, though the model has no word that held"
x = K.for_map(r, V, T.assign(n=T.n.clip(upper=4)), H, none_, said, ["WY"], m).iloc[0].tk
assert "c;p;" in x and "c;x;" not in x, "a word the tests could not hold is not used; what the state lists reads possible at least"
m["Rockies"]["cutthroat"]["counted"] = ["l", 0.85, 0.68, 76]
bare_ = K.for_map(r, V[:0], T[:0], H[:0], none_, said, ["WY"], m).iloc[0].tk
assert bare_.startswith("c;l;"), "native water that Wyoming classed by its trout, no survey: what surveys find on such water"
assert "c;x;" in K.for_map(r, V[:0], T[:0], H[:0], none_, {}, ["WY"], m).iloc[0].tk, "nothing on record and no word that held: not known"
# a score that did not beat the fish score on a map is not shown there; and a kind nobody told of says how far the nearest survey is
z = K.for_map(r, V, T, H, none_, said, ["WY"], {**m, "native_off": ["jackson"]}, area="jackson").iloc[0]
assert z.ns is None and z.bs is not None and next(x for x in z.tk.split("|") if x[0] == "c").split(";")[7] == str(z.bs), z.tk + ": the cutthroats of the Rockies count for bigger trout"
far = K.for_map(r.assign(mx=8 * 1609.344, creek="Other|Other"), V.assign(sid="elsewhere"), T, H[:0], none_, {}, ["WY"], m).iloc[0].tk
assert "a:8" in far, far
import fit
f = lambda c, ok: fit.swaps(np.array(["likely"] * c, object), np.array([1.0] * ok + [0.0] * (c - ok)), np.array([f"c{i}" for i in range(c)], object), np.array(["m"] * c, object))
assert f(5, 2) == {} and f(10, 2) == {"m": {"likely": "not known"}} and f(25, 8) == {"m": {"likely": "possible"}}, "a map needs ten creeks to overrule a word"
assert K._miles(r, V[:0], T)[0] == 10
assert K.word(0.5, (0.9, 0.7, 0.1)) == "p" and K.word(0.05, (0.9, 0.7, None)) == "x" and K.word(0.95, (None, None, 0.1)) == "x"
# ---- a creek's own evidence outranks the model's word and a map's rule (Smith River: 3,895 browns counted in 2003, on Virginia's list of wild
# brown trout streams; it read "possible" because five creeks of the map had overruled the word) ----
r2 = r.assign(sid="smith", name="Smith River", drainage="Smith River", creek="Smith River|Smith River")
def smith(labels, p=0.6, lists_=None, fed=None, swap=None):
    e2 = pd.DataFrame({"kind": ["VA DWR survey"] * len(labels), "year": [y for y, _ in labels], "trout": True, "label": [f"VA DWR fish sample {y}: {x}" for y, x in labels],
                       "x": 0.0, "y": 0.0, "lake": False, "water": "Smith River"})
    v, t, h = K.surveys(e2, fish, pd.DataFrame({"sid": ["smith"] * len(e2), "e": range(len(e2))}), pd.DataFrame({"sid": [], "e": []}))
    v["sid"], v["creek"] = "smith", "Smith River|Smith River"
    kinds = {"brown": {**model(p), "swap_own": {"lexington_va": {"likely": "not known"}} if swap else {}}, "rainbow": model(0.05), "brook": model(0.05)}
    x = K.for_map(r2, v, t, h, none_, {"smith": {"kinds": lists_, "wild": True, "said": []}} if lists_ else {}, ["VA"], {"East": kinds, "size": {}}, fed=fed, area="lexington_va").iloc[0].tk
    return {q.split(";")[0]: q.split(";")[1] for q in x.split("|")}, [q.split(";")[0] for q in x.split("|")]
assert smith([(2003, "brown trout (3895)")], swap=True)[0]["n"] == "l", "a big count reads likely, whatever the map's rule"
assert smith([(2003, "brown trout (4)")])[0]["n"] == "p", "a few fish do not"
assert smith([(2003, "brown trout (3895)"), (2019, "brook trout (3)")])[0]["n"] == "p", "a later survey of every fish found none"
assert smith([], lists_={"brown": "wild"})[0]["n"] == "l" and smith([], lists_={"brown": "there"})[0]["n"] == "p", "the state's list of wild trout streams, not a list of its fish"
assert smith([(2003, "brown trout (3895)")], p=0.05)[0]["n"] == "p", "one chance in four at least"
assert K.firm(0.6, np.nan, "native", np.nan, np.nan) is None and K.firm(0.6, 10, None, 2003.0, 2003.0) == "l" and K.firm(0.6, 9, None, 2003.0, np.nan) is None
# wild browns that are likely stand before the stocked trout, a kind that is only possible after them (the Jackson River below Gathright Dam)
fed = {"smith": ("stocked Oct to May", 2026)}
assert smith([], lists_={"brown": "wild"}, fed=fed)[1][:2] == ["n", "s"] and smith([], fed=fed)[1][0] == "s"

# ---- sizes measured on a creek: the site's own creek within a mile, a section between its ends, never a neighbour's ----
q = pd.DataFrame({"sid": list("abcde"), "name": ["Smith River"] * 3 + ["Town Creek", "Smith River"], "creek": ["Smith River|Smith River"] * 3 + ["Smith River|Town Creek", "Other|Smith River"],
                  "lat": [36.78, 36.76, 36.70, 36.78, 36.90], "lon": [-80.02] * 5, "area_full_km2": [550.0, 560.0, 700.0, 20.0, 5.0]})
row = dict(water="Smith River", kind="brown", year=2024, fish=2078, inches=9.0, low=7, high=12, lat=36.78, lon=-80.02)
one, span = pd.DataFrame([{**row, "to_lat": np.nan, "to_lon": np.nan}]), pd.DataFrame([{**row, "to_lat": 36.70, "to_lon": -80.02}])
assert set(K.measured(q, one)) == {("a", "brown")} and set(K.measured(q, span)) == {(x, "brown") for x in "abc"}
assert K.measured(q, one.assign(water="Back Creek")) == {} and K.measured(q, one)[("a", "brown")] == (9.0, 7, 12, 2078, 2024)
x = K.for_map(r2.assign(tailwater="Philpott Lake"), V[:0], T[:0], H[:0], none_, {}, ["VA"], {"East": {"brown": model(0.6), "rainbow": model(0.3), "brook": model(0.05)}, "size": {}}, area="lexington_va",
              sizes_={("smith", "brown"): (9.0, 7.0, 12.0, 2078, 2024), ("smith", "rainbow"): (14.5, np.nan, np.nan, np.nan, 2021)}).iloc[0].tk.split("|")
assert x[0].startswith("n;v;w;9.0;7.0;12.0;;") and x[0].endswith(";s2024:2078,m2024:2078") and any(z.startswith("r;p;") and ";14.5;;;;" in z and "m2021" in z for z in x), x
D = pd.read_csv(K.SIZES, dtype={"water": str})
assert D.inches.between(4, 26).all() and D.kind.isin(K.KINDS).all() and D.lat.notna().all() and D.source.notna().all()

# ---- the scores: no ceiling, one scale for all maps, a cold tailwater isn't marked down for its warm air ----
b_ = pd.concat([r2] * 3, ignore_index=True).assign(q_ann_cfs=[1.0, 5.0, 5.0], gradient_pct=3.0, water_aug=[18.0, 18.0, 24.0], tailwater=[None, None, "Philpott Lake"])
m_ = __import__("json").load(open(K.MODEL))
n1, n2 = K.native_score(b_, np.array([0.97] * 3), "East", None, m_)[:2], K.native_score(b_, np.array([0.99] * 3), "East", None, m_)[:2]
assert n1[1] > n1[0] and (n2 > n1).all() and (n2 < 100).all(), "above nine chances in ten the score still tells creeks apart"
w_, v_ = m_["scale"]["native"]["worth"], m_["scale"]["native"]["score"]
assert (np.diff(w_) > 0).all() and (np.diff(v_) > 0).all() and v_[0] == 0 and v_[-1] == 100, "a scale only ever rises"

# ---- bigger trout (the overview, 2026-12-30: "Possibly rainbow trout" stood at 94, above creeks where they are likely; Mossy Creek's 15 in browns below 9 in ones) ----
# the evidence sets the most a score can be: 80 and over only where browns or rainbows are likely, "possible" 25 at most, "unlikely" 5
big = lambda p, **k: K.bigger_score(k.pop("r", b_).assign(water_aug=k.pop("C", 16.0), area_full_km2=k.pop("km2", 900.0), gradient_pct=0.5, creek=k.pop("creek", "X|X")), {"brown": np.full(3, p), "rainbow": np.full(3, 0.0)}, "East", m_, **k)
words = lambda w, u="u": {"brown": [w] * 3, "rainbow": [u] * 3}
for p_ in (0.1, 0.5, 0.8, 0.95):
    assert big(p_, words=words("u")).max() <= 5 and big(min(p_, 0.6), words=words("p"), own=np.zeros(3, bool)).max() <= 25
assert big(0.6, words=words("l")).min() > big(0.6, words=words("p")).max() and big(0.97, words=words("v")).min() >= 80 > big(0.6, words=words("l")).max()
curve = m_["bigger"]["East"]
assert all((np.diff(curve[c][1]) >= 0).all() for c in ("own", "hidden")) and np.interp(0.5, *curve["own"]) < 2 / 3 < np.interp(0.9, *curve["own"]), "what surveys found, rising with the chance"
assert K.bigger_chance(b_, {"brown": [0.99] * 3, "rainbow": [0.99] * 3}, "Nowhere", m_, [True] * 3).max() < 2 / 3, "a region without a test tells of nothing likely"
assert K.bigger_chance(b_, {"brown": [0.99] * 3, "rainbow": [0.5] * 3}, "East", m_, [True] * 3, "ne_ct").max() < 2 / 3 and "ne_ct" in curve["broke"], "nor a map whose own creeks broke it"
# a measured size leads, by how many were measured: 15 in above 9 in; six fish count less than sixty; none measured: the size of the creek
s3 = lambda inch, fish: {("smith", "brown"): (inch, 7, 12, fish, 2024)}
at = dict(words=words("v"), km2=100.0)
z15, z9, z15few, z0 = (big(0.95, **at, sizes_=q)[0] for q in (s3(15.0, 60), s3(9.0, 2078), s3(15.0, 6), None))
assert z15 > z9 + 5 and z15 > z15few > z0, (z15, z9, z15few, z0)
assert K.bigger_inches(b_, "East", m_, s3(15.0, np.nan))[0][0] == K.bigger_inches(b_, "East", m_, s3(15.0, 20))[0][0]
assert big(0.95, words=words("v"), km2=1000.0)[0] > big(0.95, words=words("v"), km2=10.0)[0]
# a summer too warm: less from 66 °F on, half at 74; a cold river below a dam isn't marked down; where thermometers stood, what they read
w = {c: big(0.95, words=words("v"), C=(c - 32) / 1.8, r=b_.assign(tailwater=None))[0] for c in (64, 70, 74, 78)}
assert w[64] > w[70] > w[74] > w[78] and w[74] <= 0.5 * w[64] and w[78] <= 0.12 * w[64], w
assert big(0.95, words=words("v"), C=24.0)[2] > big(0.95, words=words("v"), C=24.0)[0]
j_ = pd.DataFrame({"creek": ["James River|Jackson River"] * 2 + ["No|Creek", "Pigeon River|Pigeon River"], "area_full_km2": np.array([400.0, 612, 100, 540]) * 2.59, "water_aug": 22.0, "tailwater": ["Lake Moomaw", "Lake Moomaw", None, "Waterville Lake"]})
F = K.summer(j_[:3], "lexington_va")
assert F[0] < 63 and F[1] > 70 and np.isclose(F[2], 22 * 1.8 + 32) and K.summer(j_[3:], "smokies")[0] > 71 and K.summer(j_[:1], "w_nc")[0] == 66
# a list of a side creek on 130 ft of the river at its mouth isn't the river's (Pheasanty Run's rainbow trout on the Cowpasture)
said_ = {"a": ["Wild trout stream, class II (rainbow trout) (VA DWR)"], "b": ["Wild trout stream, class II (rainbow trout) (VA DWR)", "Wild brook trout patch (EBTJV / Trout Unlimited)"]}
o_ = K._no_scraps(said_, ["a", "b", "c"], ["Run", "River", "River"], [3000.0, 40.0, 90000.0])
assert o_ == {"a": said_["a"], "b": said_["b"][1:]} and K.heard(o_)["a"]["kinds"] == {"rainbow": "wild"} and "rainbow" not in K.heard(o_)["b"]["kinds"]
assert K._no_scraps(said_, ["a", "b"], ["Run", "Short"], [3000.0, 40.0]) == said_, "a creek as short as that keeps its list"
# an old find alone promises nothing (rainbow trout in the stocked Greenbrier in 1997, none in 2024), two finds and none in vain do
assert smith([(1997, "brown trout (3)")], p=0.8)[0]["n"] == "p" and smith([(2015, "brown trout (3)")], p=0.8)[0]["n"] == "l"
assert smith([(2016, "brown trout (3)"), (2022, "brown trout (2)")])[0]["n"] == "l" and smith([(2024, "brown trout (2078)")])[0]["n"] == "v"
# browns or rainbows likely, but which isn't known: the row of the likelier says so, and the list does
x = K.for_map(r2.assign(area_full_km2=250.0, water_aug=17.0), V[:0], T[:0], H[:0], none_, {}, ["VA"], {**m_, "East": {"brown": model(0.65), "rainbow": model(0.62), "brook": model(0.05)}, "size": {}}, area="lexington_va").iloc[0]
assert "e" in next(q for q in x.tk.split("|") if q[0] == "n").split(";")[8].split(",") and "n;l" not in x.tk and x.bs < 90 and "nE" in K.short(x.tk), x.tk
assert big(0.65, words=words("p", "u"), own=np.ones(3, bool)).max() <= 25, "one possible and the other unlikely: possible"
x = K.for_map(r2.assign(area_full_km2=250.0, water_aug=17.0), V[:0], T[:0], H[:0], none_, {}, ["VA"], {**m_, "East": {"brown": model(0.68), "rainbow": model(0.05), "brook": model(0.05)}, "size": {}}, area="lexington_va").iloc[0]
assert "e" not in x.tk.split("|")[0].split(";")[8].split(",") and x.bs <= 25, x.tk
# fish measured are a find of theirs, once
v2, t2, h2 = K.add_measured(V[:0], T[:0], H[:0], r2, s3(9.0, 2078))
assert len(v2) == 1 and t2.iloc[0].k == "brown" and t2.iloc[0].n == 2078 and set(h2.sid) == {"smith"} and len(K.add_measured(v2, t2, h2, r2, s3(9.0, 2078))[0]) == 1
# (a reach that meets a lake is drawn in two pieces, two rows of the same sid: still one find, and each piece gets the reach's kinds)
two = pd.concat([r2, r2], ignore_index=True)
v3, t3, h3 = K.add_measured(V[:0], T[:0], H[:0], two, s3(9.0, 2078))
assert len(v3) == 1 and len(t3) == 1 and len(h3) == 1, (v3, h3)
x = K.for_map(two, V[:0], T[:0], H[:0], none_, {}, ["VA"], m_, sizes_=s3(9.0, 2078))
assert len(x) == 2 and x.tk.iloc[0] == x.tk.iloc[1] and x.bs.iloc[0] == x.bs.iloc[1], x
assert K.bigger_kinds("Rockies") == ["brown", "rainbow", "cutthroat"] and K.bigger_kinds("East") == ["brown", "rainbow"]
rb = [K.bigger_score(b_, {"cutthroat": np.full(3, 0.97)}, "Rockies", m_, words={"cutthroat": ["v"] * 3}, ribbons=[x] * 3)[0] for x in ("blue", "red", "yellow", "green")]
assert rb == sorted(rb, reverse=True) and rb[0] > rb[3], "Wyoming's pounds of trout a mile"

# ---- a row for the page's list ----
assert K.short("b;v;n;5.9;5.6;6.3;6.9;99;s2016:93|n;p;w;;;;;80;s2001|r;p;;;;;;80;a:3|c;u|s;;s;10.2;8.7;12.0;;93;f2026;Oct 1") == "bVn12 nPw rp- s-s20", K.short("b;v;n;5.9")
assert K.short("n;p;w;15.0;10;20;;87;s1994,m2021:6|b;p;;7.0;;;;1;lk:EBTJV") == "nMw30 bp-14"
assert K.short("n;p;;;;;;61;a:2,e|r;p;;14.5;;;;61;m2021,e") == "nE- rF-29"
assert K.short("") == "" and K.short(None) == ""

# ---- the states' samples of 2001 to 2012: the catchment's largest creek alone, no kind another survey of those years tells of, never "none" ----
from shapely.geometry import box as _b
import geopandas as gpd
q = pd.DataFrame({"sid": list("abc"), "creek": ["X|Main", "X|Main", "X|Side"], "mx": [600000.0, 600500, 600200], "my": [4200000.0, 4200000, 4200300], "area_full_km2": [20.0, 18.0, 3.0]})
w = gpd.GeoSeries([_b(599000, 4199000, 601000, 4201000)], crs=26917).to_crs(3857).to_wkt()
s_ = pd.DataFrame({"state": ["VA"], "brook": [1], "brown": [0], "rainbow": [np.nan], "area": w.values})
v0 = pd.DataFrame({"x": [600000.0], "y": [4200000.0], "year": [2008], "water": [""], "who": ["VA DWR survey"], "sid": ["a"], "creek": ["X|Main"]}, index=[7])
t0 = pd.DataFrame([{"e": 7, "k": "brown", "v": 1, "n": 3, "wild": True, "as": "survey", "year": 2008}])
v1, t1, h1 = K.add_samples(v0, t0, pd.DataFrame({"sid": ["a"], "c": [7]}), q, s_, 26917)
assert len(v1) == 2 and v1.iloc[1].creek == "X|Main" and v1.iloc[1].year == K.SAMPLED
assert t1[t1.e.eq(8)][["k", "v"]].values.tolist() == [["brook", 1]], "brown is the survey's word of 2008, rainbow isn't told"
assert set(h1[h1.c.eq(8)].sid) == {"a", "b"}, "the side creek isn't spoken for"
assert len(K.add_samples(v0, t0, pd.DataFrame({"sid": ["a"], "c": [7]}), q.assign(area_full_km2=[500.0, 480.0, 3.0]), s_, 26917)[0]) == 1, "a river: the sample was of a brook at its side (brook trout in the Craig, 327 sq mi)"

print("ok")
