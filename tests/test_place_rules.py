"""Rules at waterfalls and swimming holes (placerules.py): what a note's words give and what they don't, the table and the outlines, whose
word and which day, and what the cards, the list, the search and the exports make of it.
Run: .venv/bin/python tests/test_place_rules.py"""
import csv, datetime, json, os, re, shutil, subprocess, sys, tempfile
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import Point, box, mapping
os.environ.setdefault("AREA", "w_nc")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import mapsearch, placerules as R, tiles

CRS = 26917
page = lambda f: open(os.path.join(SCRIPTS, f), encoding="utf-8").read()
kind = lambda t: (R.from_note(t) or (None,))[0]
says = lambda t: (R.from_note(t) or (None, None))[1]

# ---- the words that forbid ----
for t in ("20-ft fall on Rock Creek, Murray County. Private property. 20 ft high, (gawaterfalls.com; on Rock Creek)", "Great Brook off Old Brook Rd, Middlesex; private. (National Aquatic Barrier Inventory)",
          "55 ft of cascades below the dam; on private land, presumed off limits.", "Heavily posted private. (National Aquatic Barrier Inventory)", "posted private. Point: the ravine's largest step", "No trespassing.",
          "12 ft of cascades beside the road; private (posted 2009).", "The gorge is closed to the public.", "Closed since the fire of 2020.", "off limits", "Not open to the public.",
          "a quarter mile up; permission required", "privately owned", "Trespassing is forbidden here."):
    assert kind(t) == "in", (t, R.from_note(t))
assert says("Small fall; posted, the best view is the neighbour's.") == "Private land, no trespassing."
assert says("Private property.") == "Private land: don't go in without the owner's permission."
assert says("private, partly seen from the road.") == "Private land: don't go in without the owner's permission. It can be seen from the road."
assert says("glimpsed from US 302; private.").endswith("It can be seen from the road.")
assert R.from_note("a riverside trail (VRC); the trail is closed for flood repairs as of Oct 2026. Point: VRC site map.") == ("in", "Closed as of Oct 2026: flood repairs. Check before you go.", "Oct 2026")
for t in ("cascades near Tarbox Rd; likely private.", "from map imagery; almost certainly private.", "said to be private.", "ownership unknown, possibly private, severity rating: RED (CDFW fish passage survey, 2006)", "access reported closed (Condor Sanctuary)"):
    assert kind(t) == "ask", (t, R.from_note(t))
assert says("possibly private").startswith("May be private") and says("likely private").startswith("Probably private")
assert kind("deep pool; probably private, the rail-bed path is posted.") == "ask"
for t in ("swimming is not allowed", "No swimming.", "no swimming in the gorge itself.", "Swimming prohibited by the park", "swimming and wading are illegal", "The park bans swimming here", "Do not swim here."):
    assert kind(t) == "swim", (t, R.from_note(t))
for t in ("the lower canyon is private.", "good swimming, at least one side private.", "the lower falls likely private.", "some banks there are private: check access", "the best ones posted private.",
          "the canyon has been closed at times.", "People have drowned in the gorge's upper cascades: stay out of them.", "Three swimmers drowned here in 1998."):
    assert kind(t) == "care", (t, R.from_note(t))
assert kind("the canyon has been closed at times. Private property.") == "in"            # the strictest of several

# ---- false alarms: words that are there and no rule for the place ----
for t in (None, float("nan"), "", "Three-tier cascade in Shelter Falls Park; stay on the trail (posted land around).", "13-ft fan beside the road; roadside view only, private land around.", "A fall; private land around.",
          "good swimming; private, respectful visitors allowed.", "Private land, but the public is welcome.", "The owner lets people swim here.", "on a private preserve open to the public", "Also called Private Falls.",
          "In Private John Allen Park, by the lot.", "On Private Creek.", "off Heintooga Ridge Rd (closed in winter). No trail.", "closed on Mondays", "closed from November to April", "closed seasonally", "the road is closed to vehicles",
          "closed to dogs", "Park at the gate (closed at night)", "the falls the 1983 survey described are now largely drowned.", "part of this falls complex is “drowned out” with water", "no swimming pool, but a fine creek",
          "no swimming hole here", "no swimming when the river is high", "don't swim or jump the pool called Eagle's Eye.", "The campground is closed.", "an old quarry, closed", "the trail reopened after being closed", "between two private homes",
          "next to private property", "cross private land on the town's easement", "the only way to see it without trespassing is from the bridge", "a closed-canopy forest", "ownership unknown", "a roadside view",
          "by a private road", "posted speed 35 mph"):
    assert R.from_note(t) is None, (t, R.from_note(t))

# ---- every curated note that gives a rule, and every one that has the words and gives none, as read by eye on 2026-12-29 ----
have = [(r["name"], R.from_note(r["note"])) for f in ("known_falls_curated.csv", "known_falls_curated_swim.csv") for r in csv.DictReader(open(f"{R.DATA}/{f}", encoding="utf-8"))]
got = {n: f[0] for n, f in have if f}
assert got["Putnamville Falls"] == got["Gihon River Falls"] == got["North Branch Cascades"] == "in" and got["Riverton Falls"] == "ask" and got["Brewster River Gorge"] == "swim" and got["Triple Buckets"] == "care"
assert not {"Jeff Falls", "Bolton Potholes", "Horseshoe Falls", "Upper Crossett Brook Falls", "Shelter Falls", "Bunches Creek Falls", "Woods Falls"} & set(got)
assert all(R.from_note(r["note"])[0] == "in" for r in csv.DictReader(open(f"{R.DATA}/known_falls_curated_gawaterfalls.csv", encoding="utf-8")) if "Private property" in r["note"])

assert R.unsaid("12-ft block fall into a large dark pool beside VT 12, Worcester; a swimming hole. (National") == "12-ft block fall into a large dark pool beside VT 12, Worcester. (National" and R.unsaid("no swimming hole.") == "no swimming hole." and R.unsaid(None) is None

# ---- the table: every row whole, its day real, its place's rule asked again ----
T = R.table()
assert len(T) > 100 and {r["file"] for r in T} == {"falls_rules.csv", "falls_rules_psu.csv", "falls_rules_tnl.csv"}
assert all(r["also"] and not r["words"] for r in T if not r["kind"])          # (a row without a rule is there for what its guide's field adds)
for r in T:
    if not r["kind"]:
        continue
    assert r["kind"] in (*R.RANK, "open") and 20 < -r["lon"] - 40 < 130 and 24 < r["lat"] < 72, r
    assert r["name"] and r["words"][0].isupper() and r["words"][-1] == "." and r["source"] and re.match(r"https?://\S+$", r["url"]) and datetime.date.fromisoformat(r["read"]) and int(r["ask_days"]) > 0, r
    assert not re.search(r"\d ?(?:m|km)\b", r["words"]), r                                   # feet and miles only
    if r["words"].startswith("Closed") and r["kind"] == "in":                                # closed for a time: asked again within half a year
        assert int(r["ask_days"]) <= 180, r
assert len({(r["file"], r["name"], r["lat"], r["lon"]) for r in T}) == len(T)
A = json.load(open(f"{R.DATA}/falls_rules_areas.geojson"))["features"]
assert all({"kind", "words", "source", "url", "read", "ask_days"} <= set(a["properties"]) and a["properties"]["kind"] in R.RANK for a in A)

# ---- which fall a row is for ----
at = lambda x, y: Point(300000 + x, 3900000 + y)
ll = lambda p: tuple(gpd.GeoSeries([p], crs=CRS).to_crs(4326).iloc[0].coords[0])
rw = lambda p, n="High Falls", k="in", w="Private land, no trespassing.", **q: dict(dict(name=n, lon=ll(p)[0], lat=ll(p)[1], kind=k, words=w, source="A guide", url="https://x", read="2026-12-29"), **q)
run = lambda falls, notes=None, **q: R.for_falls([n for n, _ in falls], notes or [None] * len(falls), ["OpenStreetMap"] * len(falls), [None] * len(falls), [p for _, p in falls], CRS, **q)
F = [("The High Falls", at(500, 0)), ("Low Falls", at(500, 40)), ("High Falls", at(5000, 0)), ("Glen Cannon Falls", at(9000, 0)), (None, at(9030, 0)), ("waterfall", at(12000, 0))]
got = run(F, rows=[rw(at(20, 0))])                                                            # its name within half a mile; another's near by isn't
assert [bool(g) for g in got] == [True, False, False, False, False, False] and got[0] == dict(t="Private land, no trespassing.", s="A guide", u="https://x", d="Dec 29, 2026", k="in")
assert [bool(g) for g in run(F, rows=[rw(at(490, 30))])] == [True, True, False, False, False, False]         # at its point, whatever its name
assert [bool(g) for g in run(F, rows=[rw(at(9300, 0), "Glencannon Falls")])] == [False] * 3 + [True, False, False]
assert [bool(g) for g in run(F, rows=[rw(at(12300, 0), "Waterfall")])] == [False] * 6                        # "waterfall" is no name
note = "A fall; private. (swimmingholes.org listings)"
two = [("A Falls", at(0, 0)), ("B Falls", at(3000, 0))]
got = run(two, [note, note], rows=[rw(at(0, 0), "A Falls", "swim", "No swimming here: a park says so.")])
assert got[0]["k"] == "in" and got[0]["s"] == "OpenStreetMap" and got[1]["k"] == "in"                        # the strictest of a row's and a note's
assert run(two, [note, None], rows=[rw(at(0, 0), "A Falls", "open", "Nothing forbids it.")]) == [None, None]     # looked at and open, whatever the note
g = run(two, ["ownership unknown, possibly private (CDFW fish passage survey, 2006; barrier)"] * 2, public=[box(299000, 3899000, 301000, 3901000)])
assert g[0] is None and (g[1]["k"], g[1]["s"], g[1]["d"]) == ("ask", "CDFW fish passage survey", "2006")      # public land open to all: no "may be private" there
assert run(two, ["Private property.", None], public=[box(299000, 3899000, 301000, 3901000)])[0]["k"] == "in"      # (a plain word is kept)
g = run(two, ["x falls; private. (more)", "20-ft fall on Tributary of Middle Fork Broad River, Habersham County. Lake Russell WMA."],
        lists=[("x falls; private.", "New England Waterfalls · survey", "https://ne", "Nov 2026"), ("20-ft fall on Tributary of Middle Fork Broad River, Habersham County. Private property.", "GA", "https://ga", None)])
assert (g[0]["s"], g[0]["u"], g[0]["d"]) == ("New England Waterfalls · survey", "https://ne", "Nov 2026") and g[1] is None      # another fall's note that begins alike is not this one's
assert run([("A Falls", at(0, 0))], ["no swimming in the gorge itself."], lists=[("no swimming in the gorge itself.", "A guide · another", "https://x", None)])[0]["t"] == "No swimming here: A guide says so."
assert run([]) == [] and run(F) == [None] * 6
assert R.when("2026-12-03") == "Dec 3, 2026" and R.when("Oct 2026") == "Oct 2026" and R.when(None) is None and R.row("in", "x", float("nan"), float("nan"))["u"] is None

# ---- the outlines and the saved copies ----
with tempfile.TemporaryDirectory() as d:
    ring = lambda x0, x1: box(300000 + x0, 3899900, 300000 + x1, 3900100)
    json.dump(dict(type="FeatureCollection", features=[dict(type="Feature", geometry=mapping(gpd.GeoSeries([ring(-50, 50)], crs=CRS).to_crs(4326).iloc[0]),
              properties=dict(kind="swim", words="No swimming here: the city forbids it.", source="The city", url="https://c", read="2026-12-29"))]), open(f"{d}/a.geojson", "w"))
    gpd.GeoDataFrame(dict(Agency=["U.S. Forest Service"], Closure_Date=["January 2026"]), geometry=[ring(2950, 3050)], crs=CRS).to_file(f"{d}/closure_areas.gpkg")
    orders = gpd.GeoDataFrame(dict(source=["California State Parks", "Forest", "Forest", "Forest"], name=["Long-term trail closure", "Food Storage - Bear", "Winter range closure", "Elephant Fire Closure"], kind=["Trail closure"] + ["Safety Closure"] * 3,
                                   reason=["Angeles District (fire area)", "", "", "Temporary"], start=["2025-01-10 05:00", "", "", "2026-07-13 05:00"], end=["indefinite", "", "", "2199-12-31 04:00"],
                                   link=["https://p", "", "", None]), geometry=[ring(5950, 6050)] + [ring(8950, 9050)] * 2 + [ring(11950, 12050)], crs=CRS)
    out = R.outlines(CRS, f"{d}/closure_areas.gpkg", orders, "2026-12-01", f"{d}/a.geojson")
    today = R.when(datetime.datetime.now(datetime.timezone.utc).date().isoformat())
    g = run([(None, at(x, 0)) for x in (0, 3000, 6000, 9000, 100, 12000)], areas=out)
    assert [x and x["k"] for x in g] == ["swim", "in", "in", None, None, "in"]                # food storage and a winter range close no waterfall
    assert g[1]["t"] == "Closed: inside the Eaton Fire closure area (U.S. Forest Service, January 2026)." and g[1]["d"] == today
    assert g[2]["t"] == "Closed since Jan 10, 2025 after a fire: inside a long-term trail closure (California State Parks)." and g[2]["d"] == "Dec 1, 2026" and g[2]["u"] == "https://p"
    assert g[5]["t"] == "Closed since Jul 13, 2026 after a fire until Dec 31, 2199: Elephant Fire Closure (Forest)."
    assert len(R.outlines(CRS, None, orders.assign(end="2026-01-01 04:00"), "x", "none")) == 0                                                  # an order that has ended
    assert R.outlines(CRS, f"{d}/none.gpkg", None, None, f"{d}/none.geojson") == []
    node = lambda i, x, **t: dict(type="node", id=i, lon=ll(at(x, 0))[0], lat=ll(at(x, 0))[1], tags=t)
    json.dump(dict(bbox=[], data=[node(1, 0, access="private"), node(2, 100, access="private", foot="yes"), node(3, 200, access="customers"), node(4, 300, swimming="no"), node(5, 400, access="yes"),
                                  dict(type="way", id=6, tags=dict(access="no"))]), open(f"{d}/osm_falls.json", "w"))
    json.dump(dict(bbox=[], data=[["Padgett Falls", "x", "y", "50 feet", "https://ga/p", *ll(at(600, 0)), R.GA_PRIVATE], ["Open Falls", "x", "y", "", "", *ll(at(800, 0)), "abc"]]), open(f"{d}/ga_waterfalls_csv.json", "w"))
    m = R.saved_marks(d)
    g = run([("Any", at(x, 5)) for x in (0, 100, 200, 300, 400, 600, 800)], marks=m)
    assert [x and x["k"] for x in g] == ["in", None, "ask", "swim", None, "in", None] and g[0]["u"].endswith("/node/1") and g[5]["s"].startswith("gawaterfalls.com")
    assert R.saved_marks(d + "/none") == []

# ---- 06_map.py: no swimming place, no way in, the rule's place in the page's table ----
src = page("06_map.py")
part = src[src.index("def rule_no(r_):"):src.index("def fall_label(r):")]
g_ = dict(LBL={}, placerules=R)
exec(part, g_)
info = dict(cr="X Creek", th=[1, 2], ap=5, dr=9)
no, sw, ca = (R.row(k, k, "s") for k in ("in", "swim", "care"))
assert g_["ruled"](info, no) == dict(cr="X Creek", ru=0) and g_["ruled"](info, sw) == dict(info, ru=1) and g_["ruled"](info, dict(no)) == dict(cr="X Creek", ru=0) and g_["ruled"](info, None) is info
assert g_["ruled"](dict(cr="X", shut=0), no) == dict(cr="X", shut=0) and g_["LBL"]["fall_rules"] == [no, sw]
assert [g_["no_swim"](i, r) for i, r in ((info, no), (info, sw), (info, R.row("ask", "x", "s")), (info, ca), (info, None), (dict(shut=0), None))] == [True] * 3 + [False] * 2 + [True]
assert R.spoken("swimming hole") == "pool" and R.spoken("cascade") == "cascade"
assert src.count("no_swim(info") == 2 and src.index("known_falls[\"rule\"]") < src.index("def fall_html(r):") and "ru" not in tiles.TILED["falls"][3]      # (the tile itself keeps it: the list and the card's first line need it)
h = R.html(R.row("in", "Private <land>", "A 'guide'", "https://x", "2026-12-29"))
assert "Private &lt;land&gt;" in h and "Source: A &#39;guide&#39;, read Dec 29, 2026" in h and "href='https://x'" in h and "<a" not in R.html(no)

# ---- the search: a fall by its other names too ----
fall = lambda name, k, note: dict(type="Feature", properties=dict(name=name, kind=k, note=note, ic="fall"), geometry=dict(type="Point", coordinates=[-84.1, 34.7]))
rows = mapsearch.falls(dict(falls=dict(features=[fall("Little Rock Creek Falls", "waterfall", "66 ft. Also called High Falls, The Falls."), fall("Devil's Pool", "pool", "No swimming here.")])))
assert [(r[0], r[1]) for r in rows] == [("f", "Little Rock Creek Falls"), ("f", "High Falls"), ("f", "The Falls"), ("f", "Devil's Pool")], rows
aka = lambda note: [r[1] for r in mapsearch.falls(dict(falls=dict(features=[fall("X", "waterfall", note)])))][1:]
assert aka("a fall; closed at times. Also called Stoddard Canyon Falls. Point: Google Maps listing (hiking area, 4.6). Terrain: near.") == ["Stoddard Canyon Falls"]
assert aka("Also called McCloud Falls (Lower, Middle, Upper), Middle Falls, N. Trout Branch Falls, x.") == ["McCloud Falls (Lower, Middle, Upper)", "Middle Falls", "N. Trout Branch Falls"] and aka("no name") == []
assert rows[1][2] == "Waterfall · Little Rock Creek Falls on this map" and rows[1][3:] == rows[0][3:]

# ---- the pages ----
sh, h = page("map_shell.js"), page("map3d.html")
assert "plunge pool" not in sh.lower() and sh.index("shutLine(p) : \"\"}${p.nb ?") > 0 and sh.index("${found}${swim") > 0
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
    js = """var window = globalThis;
    const D = {lbl: {shut: [{t: "Closed to the public: water", s: "City Code 1; its map", u: "https://x"}], fall_rules: [{t: "Private land, no trespassing.", s: "ncwaterfalls.com", u: "https://nc", d: "Dec 29, 2026", k: "in"}, {t: "Closed.", s: "A park", u: null, d: null, k: "in"}]}};
    const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
    """ + cut(h, "  const SHUT = p =>", "  // A waterfall's or unmapped find's way") + """
    JSON.stringify([shutLine({ru: 0}), shutLine({ru: "1"}), shutLine({ru: 0, shut: 0}), shutLine({}), shutLine({ru: 9}), fallRule({ru: 0}).t])"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
    a, b, c, none, gone, t = json.loads(r.stdout)
    assert "Private land, no trespassing." in a and "Source: ncwaterfalls.com, read Dec 29, 2026" in a and 'href="https://nc"' in a, a
    assert "<span" in b and "Source: A park" in b and "read" not in b and "<a" not in b and "Closed to the public: water" in c and none == gone == "" and t.startswith("Private")
    # the card itself, on a made-up popup: the rule before all else, no word of a pool, no way in
    card = """(() => { var window = globalThis, out = "";
    const el = {}, box = {childNodes: [], insertAdjacentHTML: (w, h) => { out = h; }}, node = {addEventListener() {}};
    const $ = (q, r) => q === ".maplibregl-popup-content" ? box : q === ".sh-a-share" ? node : null, document = {createElement: () => ({querySelectorAll: () => []})};
    const D = {lbl: {fall_rules: [{t: "Private land, no trespassing.", s: "ncwaterfalls.com", u: "https://nc", d: "Dec 29, 2026", k: "in"}, {t: "People have drowned here: take care.", s: "A guide", u: null, d: "2020", k: "care"}]}};
    const esc = s => String(s ?? ""), ic = () => "", mins = m => m + " min", dirUrl = () => "https://maps", O = {}, share = () => {};
    """ + cut(h, "  const SHUT = p =>", "  // A waterfall's or unmapped find's way") + cut(sh, "  function goHtml(", "  // an access site, a trailhead") + cut(sh, "  const FT = 3.28084", "  // A drop found in the terrain") + """
    const one = (p, id) => { fallCard(el, p, {id: id || "falls"}); return out; };
    const q = {name: "Drift Falls", kind: "waterfall", hm: 12, hs: "l", akm: 40, cr: "Horsepasture River", wc: "year-round flow", src: "OpenStreetMap"};
    return JSON.stringify([one({...q, ic: "fall", ru: 0, note: "Private land, no trespassing. A slide. Also called Bust Yer Butt Falls."}), one({...q, ic: "likely", th: [1, 2], ap: 5, dr: 9}), one({...q, ic: "swim", ru: 1, th: [1, 2], nb: "Approximate place: roughly."}),
      one({...q, ic: "possible", hs: "d", name: "Possible pool"}, "unmapped")]); })()"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", card], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    ruled, likely, swims, poss = json.loads(r.stdout)
    assert ruled.count("Private land, no trespassing.") == 1 and "pool" not in ruled and "swim" not in ruled.lower() and "Directions" not in ruled and "Also called Bust Yer Butt Falls</div>" in ruled and '<div class="fall-note">A slide.</div>' in ruled, ruled
    for c in (likely, poss):
        assert "<b>May have a pool</b>: worked out from" in c and "Nobody has checked its depth, its safety or whether you may go there." in c and "class=\"shut\"" not in c, c
    assert "steepest step only (lidar)" in poss and "height as listed" in likely and "fall-nb" not in likely
    assert swims.index("People have drowned here") < swims.index("Approximate place: roughly.") < swims.index("Known swimming hole")
    assert "Directions" in likely and swims.index("People have drowned here") < swims.index("Known swimming hole") and "Directions" in swims

# ---- the audit: what is due to be asked again, and a map that breaks its rules ----
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
os.environ["AUDIT_TABLES"] = os.environ["AUDIT_CACHE"] = tempfile.mkdtemp()
import falls_rules as Q
rs = Q.rows()
assert len(rs) == len(T) + len(A) and Q.due(rs, datetime.date(2026, 12, 30)) == []
late = [r["name"] for _, r in Q.due(rs, datetime.date(2027, 2, 1))]
assert {"Laurel Falls", "Three Pools", "Henline Falls", "Brasstown Falls"} <= set(late) and "Drift Falls" not in late and "Philadelphia" not in late
assert {"Drift Falls", "Philadelphia"} <= {r["name"] for _, r in Q.due(rs, datetime.date(2028, 1, 1))}
asked = []
said = Q.ask(rs, lambda **q: asked.append(q["where"]) or {"features": [{"attributes": {"recareaid": 4232, "recareaname": "Three Pools Day Use Area", "openstatus": "open"}}]})
assert len(asked) == 1 and "4232" in asked[0] and ("4232", "Three Pools Day Use Area", "open", ["Three Pools"]) in said and ("80894", None, "not on the list now", ["Henline Falls"]) in said
f = lambda **p: dict(properties=dict(dict(name="X"), **p))
said = [dict(t="Private.", k="in"), dict(t="No swimming.", k="swim"), dict(t="Take care.", k="care")]
ok = dict(falls=dict(features=[f(ic="fall", ru=0), f(ic="fall", ru=1.0, th=[1, 2]), f(ic="swim", ru=2, th=[1, 2]), f(ic="likely", th=[1, 2]), f(ic="fall", shut=0)]))
assert Q.broken(ok, said) == []
no = dict(falls=dict(features=[f(ic="swim", ru=0), f(ic="fall", ru=0, ap=5), f(ic="likely", ru=1), f(ic="likely", shut=0), f(ic="fall", ru=9)]), unmapped=dict(features=[f(ic="possible", ru=1)]))
assert len(Q.broken(no, said)) == 6
with tempfile.TemporaryDirectory() as d:
    assert Q.lbl_rules(d) is None
    open(f"{d}/map3d_data.js", "w").write('window.MAP3D={"lbl": {"shut": [], "fall_rules": [{"t": "A", "k": "in"}], "x": 1}, "streams": {}};')
    assert Q.lbl_rules(d) == [{"t": "A", "k": "in"}]
    open(f"{d}/map3d_data.js", "w").write('window.MAP3D={"lbl": {"shut": []}};')
    assert Q.lbl_rules(d) is None
# a page that was read again for the rules' own table: its note in the curated lists has that day too, not the lists' older one
import csv, glob
read = {}
for p in glob.glob(f"{R.DATA}/falls_rules*.csv"):
    with open(p, newline="", encoding="utf-8") as h:
        for r in csv.DictReader(x for x in h if not x.startswith("#")):
            read[r["url"]] = max(r["read"] or "", read.get(r["url"], ""))
both = [(u, d) for _, _, u, d in R.curated() if u in read]
assert both and all(d >= read[u] for u, d in both), [x for x in both if x[1] < read[x[0]]]
print("test_place_rules: ok")
