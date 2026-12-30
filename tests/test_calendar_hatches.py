"""The hatches on the calendar's card (map_calendar.js fly(), benthic.py's sample table): each insect's tick counts the samples
that hold that insect, of those that could tell, and the distance is the nearest's that holds it; a sample on the creek itself
goes before the size and slope rule; four names at most, the midges only where fewer than three others are on; one line says
what the times come from. Its seasons come from the hatch charts on file (hatchcharts.py), a river's own chart before the
region's. The reach is made up: its water is 57 F all through May."""
import json, os, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "scripts"), os.path.join(HERE, "..", "tools")]
import troutcal as tc
import hatch_card, hatchcharts

G = [g["k"] for g in tc.FLY_GROUPS]
bit = lambda *ks: sum(1 << G.index(k) for k in ks)
# water by half-month, C: 1 in January, 14 all through May, 20 in July
T = [1, 1, 1, 2, 4, 6, 8, 11, 14, 14, 17, 19, 20, 20, 20, 19, 17, 15, 12, 10, 7, 5, 3, 2]
water = dict(S=20.0, d=[t - 20.0 for t in T], k=[0.0] * 24, n=[9] * 24)
flat = dict(rel=[1.0] * 24, n=[5] * 24)
AREA = dict(water=water, gauges=[[2.0, 41.8, -72.0, [1.0] * 24, "1"]], ice={}, clarity=dict(ntu=[None] * 24), oxygen=dict(sat=[None] * 24),
            hatch=flat, tz=-5, dst=True)


def cal(sites=None, names=(), groups=len(G), records=(), area=None):
    """The tables of a map with these samples, and region's records (all year alike) of these groups."""
    fly = dict(west=False, area=area, g={k: dict(n=100, rel=[1.0] * 24) for k in records})
    if sites is not None:
        fly["samples"] = dict(sites=sites, names=list(names), groups=groups, pupae={})
    return json.loads(json.dumps(tc.table(**AREA, fly=fly)))


REACH = dict(n="Test River", a=100.0, gr=0.1, el=100, x=-72.0, y=41.8, fx="1 0 20 50 5 1 11 0", cz="0" * len(tc.AZ), sp="N", fs=60)
def card(c, h=9, **kw):
    return hatch_card.run([dict(REACH, **kw)], c, half=[h])[0]
def shown(c, h=9, **kw):
    return {x["name"]: x.get("smp") for x in card(c, h, **kw)["h"][str(h)]["show"]}


if not os.path.exists(hatch_card.JSC):
    print("test_calendar_hatches: skipped (no JavaScriptCore here)")
    sys.exit()
KM = 1 / 111.2                              # deg of latitude a km
full = lambda km, m, n=1, x=0, held=0, w=None, a=100.0: [-72.0, 41.8 + km * KM, a, m, n, n, x, held] + ([] if w is None else [w])

# --- the tick: samples that hold the insect of those that could tell, and the nearest of those that hold it
sul, tan = bit("ephemerella"), bit("caddis")
c = cal([full(3.8, tan, 4, 0, [4]), full(16.1, sul | tan, 3, 0, [2, 3]), full(9, 0, 2, [[sul, 1]])])
w = shown(c, gr=1.0)
assert w["sulphurs"] == "in 2 of 8 samples, nearest 10 mi", w           # 9 samples, one of which names only the family
assert w["tan caddis"] == "in 7 of 9 samples, nearest 2 mi", w
one = shown(cal([full(0.3, sul)]), gr=1.0)
assert one["sulphurs"] == "in the only sample, this creek <1 mi", one           # (like water within 2 km)
# a table made before 2026-12-29 doesn't say how many of a place's samples hold the insect: places are counted
old = shown(cal([[-72.0, 41.8 + 5 * KM, 100.0, tan, 4], [-72.0, 41.8 + 8 * KM, 100.0, 0, 7]]), gr=1.0)
assert old["tan caddis"] == "in 1 of 2 sampled places, nearest 3 mi", old
# museum and drift samples that lack an insect don't count against it
part = [-72.0, 41.8 + 5 * KM, 100.0, sul, 1, 0]
assert shown(cal([part, [-72.0, 41.8 + 5 * KM, 100.0, 0, 30, 0]]), gr=1.0)["sulphurs"] == "in the only sample, 3 mi"
# no tick without a sample that holds it: the region's records alone
assert shown(cal([], records=["caddis"]), gr=1.0)["tan caddis"] == ""

# --- the creek's own samples go before the size and slope rule (sulphurs: 0.3 % or more; this reach has 0.1 %)
far = full(9, sul, w=0)
assert "sulphurs" not in shown(cal([far], ["Other Creek"])) and "sulphurs" in shown(cal([far], ["Test River"]))
assert "this creek" in shown(cal([far], ["Test River"]))["sulphurs"]
assert card(cal([far], ["Other Creek"]))["off"]["ephemerella"] == "not its water by size and slope"
assert "sulphurs" in shown(cal([full(1.5, sul)])) and "sulphurs" not in shown(cal([full(1.5, sul, a=60.0)]))   # like water near by; not a smaller creek's
# --- a summary saved before a group was added says nothing of it
o = card(cal([full(3, tan, 5, 0, [5])], groups=G.index("caddis") + 1, records=["goldens"]), gr=1.0)
assert "goldens" not in o["off"], o["off"]
assert card(cal([full(3, tan, 5, 0, [5])], records=["goldens"]), gr=1.0)["off"]["goldens"] == "not in 5 samples near"

# --- four at most, and midges only while fewer than three others are on
c = cal([full(3, bit("heptageniidae", "ephemerella", "caddis", "grannom", "sallies", "greensedge"))], records=["midges"])
s = shown(c, gr=1.5)
assert len(s) == 4 and "midges" not in s, s
assert len(card(c, gr=1.5)["h"]["9"]["on"]) > 4
few = cal([], records=["midges", "caddis"])
assert list(shown(few, gr=1.5)) == ["tan caddis", "midges"] and list(shown(few, 1, gr=1.5)) == ["midges"]

# --- what the samples of the creek itself, and those near it, say of an insect none of them, or few, hold
own_miss = lambda n, near: cal([full(1, tan, n, 0, [n], 0), full(9, sul | tan, 20, 0, [near, 20], 1)], ["Test River", "Other Creek"])
sulphurs = lambda c: (card(c, gr=1.0)["off"].get("ephemerella"), "sulphurs" in shown(c, gr=1.0))
assert sulphurs(own_miss(5, 3)) == ("not in 5 samples on this creek", False)        # few near hold it either
assert sulphurs(own_miss(5, 10)) == (None, True)                                    # half of those near do: 5 can miss it
assert sulphurs(own_miss(12, 10)) == ("not in 12 samples on this creek", False)     # 12 don't
assert sulphurs(cal([full(9, tan, 60, 0, [60]), full(12, sul | tan, 1, 0, [1, 1])])) == ("in only 1 of 61 samples near", False)
# the East's Tricos: charts list them on rivers whose samples miss them, so a miss says nothing (FLY_MISS None)
assert "Tricos" in shown(cal([full(3, tan, 60, 0, [60])], records=["trico"]), 14)
# an insect samples seldom find needs one near that holds it, whatever the region's records (0)
assert card(cal([full(3, tan)], records=["callibaetis"]), 12)["off"]["callibaetis"] == "seldom found by samples, and by none near"
x = lambda near: card(cal([full(9, tan | bit("goldendrake"), 60, 0, [60, near])]), 12, gr=0.5)["off"].get("goldendrake")
assert x(1) == "in only 1 of 60 samples near" and x(6) is None
# limestone water and tailwaters: the insects scarce there need a sample on the creek itself
sal = bit("sallies")
near_, own_ = [full(9, sal | tan, 5, 0, [5, 5], 0)], [full(9, sal | tan, 5, 0, [5, 5], 0)]
for kw in (dict(dr="60% of its watershed on limestone or dolomite"), dict(fx=REACH["fx"] + " w")):
    assert "yellow sallies" in shown(cal(near_, ["Other Creek"]), 10, gr=1.0)
    x = card(cal(near_, ["Other Creek"]), 10, gr=1.0, **kw)
    assert x["off"]["sallies"].startswith("scarce") and "in no sample on this creek" in x["off"]["sallies"], x["off"]
    assert "yellow sallies" in shown(cal(own_, ["Test River"]), 10, gr=1.0, **kw)
# how much a miss says is the map's own samples' to tell: here every other sample on a creek holds what another there does
q = tc.sample_miss(dict(sites=[full(k, sul, 2, 0, [1], 0) for k in range(0, 15)], names=["Test River"], groups=len(G)), tc.FLY_MISS["E"])
assert tc.FLY_MISS["E"]["ephemerella"][0] > q["ephemerella"][0] > 0.5 and q["trico"] is None and q["hex"] == 0, q

# --- the charts on file: insects the card knows, dates in order, seasons that make sense
cs = hatchcharts.charts()
E = {v[4] for g in tc.FLY_GROUPS for v in g["v"] if v[0] in "E*"}
W = {v[4] for g in tc.FLY_GROUPS for v in g["v"] if v[0] in "W*"}
for c in cs:
    assert c["on"] and set(c["on"]) <= (W if c["side"] == "west" else E) | {"caddis"}, (c["chart"], set(c["on"]) - E - W)
    assert c["kind"] in ("table", "text", "region") and c["url"].startswith("https://") and c["source"]
assert len({c["chart"] for c in cs}) == len(cs) and set(r["chart"] for r in hatchcharts._rows("hatch_charts.csv")) == {c["chart"] for c in cs}
w = hatchcharts.windows(False, cs)
order = [w[k][0][0] for k in ("Quill Gordons", "Hendricksons", "March Browns", "green drakes", "Isonychia", "Tricos", "white flies", "fall caddis")]
assert order == sorted(order), order
assert all(x[0] <= x[2] for v in w.values() for x in v) and w["Quill Gordons"][0][1] < 0      # earlier on warmer water
# a chart family is one voice, and too few leave a hatch to the water
f = lambda fam, b, e, s="50": dict(side="east", family=fam, spring_water_f=s, river="", tailwater="", map="m", kind="region", on={"sulphurs": [(b, e)]})
assert hatchcharts.windows(False, [f("a", 8, 11), f("b", 8, 11)]) == {}
v = hatchcharts.windows(False, [f("a", 8, 11), f("b", 8, 11), f("c", 9, 12)] + [f("d", 2, 3)] * 20)["sulphurs"][0]
assert v[4] == 4 and v[0] == 8 and v[2] == 11, v

# --- the river's own chart: its months, its insects, and its name on the card
rc = lambda **k: dict(dict(chart="t", map="m", side="east", river="Test River", source="A Shop", url="https://x", kind="table", family="t",
                           west="-72.1", south="41.7", east="-71.9", north="41.9", min_sq_mi="10", tailwater="", spring_water_f="51"), **k)
insects = {"sulphurs": [(12, 13)], "Hendricksons": [(6, 7)], "BWOs": [(4, 6)], "Tricos": [(14, 15)], "black caddis": [(6, 7)],
           "tan caddis": [(8, 14)], "March Browns": [(8, 9)], "brown drakes": [(9, 9)]}
one = hatchcharts.river_charts("m", [rc(on=insects)])
two = hatchcharts.river_charts("m", [rc(on=insects), rc(chart="u", source="B Shop", on={"sulphurs": [(10, 11)]})])
assert one[0]["full"] == 1 and one[0]["g"]["sulphurs"] == [[12, 13]] and two[0]["g"]["sulphurs"] == [[11, 12]] and len(two) == 1
assert hatchcharts.river_charts("other", [rc(on=insects)]) == []
c = cal([full(9, sul | tan | bit("goldens"), 5, 0, [5, 5, 5], 0)], ["Other Creek"])
c["fly"]["charts"] = one
o = card(c, 12, gr=1.0)
at12 = {x["name"]: x["tb"] for x in o["h"]["12"]["on"]}
assert at12["sulphurs"] == "c" and at12["tan caddis"] == "c" and "golden stones" not in at12, at12
assert o["off"]["goldens"] == "not on this river's hatch chart"
assert "sulphurs" not in shown(c, 9, gr=1.0) and "brown drakes" in shown(c, 9, gr=1.0)     # the chart's months; an insect only charts can tell
assert o["h"]["12"]["words"] == "Hatch times from Test River's own chart (A Shop).", o["h"]["12"]["words"]
assert "sulphurs" in shown(c, 9, gr=1.0, n="Another River") and "sulphurs" in shown(c, 9, gr=1.0, a=20.0)     # not another river, nor its small head

# --- the words of the times
import subprocess
src = open(os.path.join(HERE, "..", "scripts", "map_calendar.js")).read()
i = src.index("  const listed = "); j = src.index("  const flyLines", i)
js = src[i:j] + """
const t = (ch, west, ...v) => timeWords(v.map(([name, tb]) => ({name, tb})), ch, west), R = {n: "Penns Creek", src: ["A", "B"]};
print(t(null, false, ["midges", "w"])); print(t(null, false, ["sulphurs", "a"], ["BWOs", "a"])); print(t(null, true, ["PMDs", "a"], ["Hex", "i"]));
print(t(R, false, ["sulphurs", "c"])); print(t(R, false, ["sulphurs", "c"], ["Tricos", "c"], ["midges", "w"], ["tan caddis", "a"]));"""
o = subprocess.run([hatch_card.JSC, "-e", js], capture_output=True, text=True)
assert o.stdout.strip().split("\n") == [
    "Hatch times worked out from our estimated water temperature.",
    "Hatch times worked out from charts of eastern trout rivers and our estimated water temperature.",
    "Hatch times worked out from charts of western trout rivers, dated sightings in the region and our estimated water temperature.",
    "Hatch times from Penns Creek's own charts (A; B).",
    "Times of sulphurs and Tricos from Penns Creek's own charts (A; B); the rest worked out from charts of eastern "
    "trout rivers and our estimated water temperature."], o.stdout + o.stderr

# --- benthic.py's table: whole-community samples and others apart, how many hold each group, the creek's name
import datetime as dt
import geopandas as gpd
from shapely.geometry import LineString
import benthic
X, Y = 700000.0, 4600000.0
ln = lambda x, y, n=1000: LineString([(X + x, Y + y), (X + x, Y + y + n)])
R = gpd.GeoDataFrame(dict(name=["Mill Creek", "Mill Creek", "Test River", "Test River", None],
                          area_km2=[9.0, 8.0, 100.0, 120.0, 3.0]),
                     geometry=[ln(0, 0), ln(9000, 0), ln(20000, 0), ln(20000, 6000), ln(30000, 0)], crs=32618)
c = benthic._creeks(R, {0: 9.0, 1: 8.0, 2: 100.0, 3: 120.0, 4: 3.0}, 20.0)
assert c == {0: None, 1: None, 2: "Test River", 3: "Test River", 4: None}, c       # two Mill Creeks; a river a reservoir parts
assert benthic._creeks(R, {0: 9.0}, 5.0) == {0: "Mill Creek"}                       # (the other one is out of reach)
ll = lambda x, y: tuple(gpd.GeoSeries(gpd.points_from_xy([X + x], [Y + y]), crs=32618).to_crs(4326).iloc[0].coords[0])
day = lambda n: dt.datetime(2015, 7, n)
rows = [(*ll(20050, 500), day(1), 0b101, 0, 0, True, "W"), (*ll(20050, 500), day(2), 0b001, 0, 0b010, True, "W"),
        (*ll(20050, 500), day(3), 0b010, 0, 0, False, "W"), (*ll(50, 500), day(1), 0b001, 0, 0, True, "W")]
read, benthic.read_samples = benthic.read_samples, lambda *a, **k: rows
with tempfile.TemporaryDirectory() as d:
    benthic.STORE = d
    s = benthic.sites("x", (0, 0, 1, 1), R, [["A"], ["B"], ["C"]], 20.0, f"{d}/s.json")
benthic.read_samples = read
t = sorted(([x[2:] for x in s["sites"]]), key=lambda v: (v[0], v[3]))
assert s["names"] == ["Test River"] and s["groups"] == 3 and s["n"] == 4
assert t == [[9.0, 1, 1, 1], [100.0, 2, 1, 0, 0, 0, 0], [100.0, 5, 2, 2, [[2, 1]], [2, 1], 0]], t
print("test_calendar_hatches: ok")
