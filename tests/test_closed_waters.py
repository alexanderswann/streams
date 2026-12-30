"""Land closed to entry (closedwaters.py): which PAD-US land says so and in what words, a reach only where all of it lies inside, the parking
outside kept where a public road runs by, and what the cards, the creek list and the exports make of it.
Run: .venv/bin/python tests/test_closed_waters.py"""
import ast, gzip, json, os, shutil, subprocess, sys, tempfile
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, Point, box, mapping
os.environ.setdefault("AREA", "w_nc")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import closedwaters as C, exportdata, profilefiles, tiles

CRS = 26917
page = lambda f: open(os.path.join(SCRIPTS, f), encoding="utf-8").read()

# ---- PAD-US's codes, in words ----
p = lambda **k: dict(FeatClass="Fee", Own_Type="LOC", Own_Name="CITY", Loc_Own="City Land", Mang_Type="UNK", Mang_Name="UNK", Des_Tp="WPA",
                     Unit_Nm="Mill Watershed", Pub_Access="XA") | k
mil = dict(FeatClass="Proclamation", Own_Type="DESG", Loc_Own="UNK", Mang_Type="FED", Mang_Name="DOD", Des_Tp="MIL")
L = "Listed as closed to the public: "
assert C.listed_as(p(**mil, Unit_Nm="National Guard Training Site Ethan Allen Range")) == L + "Ethan Allen Range, military land. Don't go in without permission."
assert C.listed_as(p(**mil, Unit_Nm=None)) == L + "military land. Don't go in without permission."
assert C.listed_as(p(Unit_Nm="North Saluda Watershed", Loc_Own="TOWN OF TRYON")) == L + "North Saluda, Tryon's watershed land. Check before you go."
assert C.listed_as(p(Unit_Nm="Town of Bryson City Watershed")) == L + "Bryson City's watershed land. Check before you go."
assert C.listed_as(p()) == L + "Mill, a town's watershed land. Check before you go."
for no in (dict(Pub_Access="UK"), dict(Pub_Access="OA"), dict(FeatClass="Easement"), dict(Own_Type="STAT"), dict(Des_Tp="LP"), dict(Des_Tp="PCON", Own_Type="NGO"),
           mil | dict(Pub_Access="RA")):                     # a park, a preserve, an easement, open or unknown land: no line of this kind
    assert C.listed_as(p(**no)) is None, no

# ---- the areas: the owner's rows first, PAD-US's newest kept copy, pieces and slivers made one ----
f = lambda g, **k: dict(type="Feature", properties=p(**k), geometry=mapping(g))
own = dict(type="Feature", geometry=mapping(gpd.GeoSeries([box(300000, 3900000, 310000, 3910000).segmentize(200)], crs=CRS).to_crs(4326).iloc[0]),
           properties=dict(place="Big Run", words="a city's drinking water", src="City Code 1", url="https://x", edge_ft=1000))
with tempfile.TemporaryDirectory() as d:
    def keep(name, what, when, feats):
        with gzip.open(f"{d}/land-{name}.json.gz", "wt") as o:
            json.dump({"fetched": when, "what": what, "data": feats}, o)
    keep("a", "PAD-US land", "2026-01-01T00:00:00", [f(box(0, 0, 1, 1))])
    keep("b", "PAD-US land", "2026-02-01T00:00:00", [
        f(box(320000, 3900000, 325000, 3905000)), f(box(325001, 3900000, 330000, 3905000)),          # a 3 ft sliver between its two pieces
        f(box(305000, 3905000, 330000, 3915000), **mil), f(box(0, 0, 1, 1), Pub_Access="OA"), dict(f(box(0, 0, 1, 1)), geometry=None)])
    keep("c", "Some other layer", "2026-03-01T00:00:00", [f(box(0, 0, 1, 1))])
    P = C.areas(CRS, d, [own])
    assert [r["t"].split(":")[0] for r, _, _ in P] == ["Closed to the public"] + [L[:-2]] * 2 and P[0][0]["u"] == "https://x" and "PAD-US" in P[1][0]["s"]
    assert C.holdings(CRS, d + "/none") is None and len(C.areas(CRS, d + "/none", [own])) == 1

line = lambda *c: LineString([(300000 + x, 3900000 + y) for x, y in c])
G = [line((1000, 1000), (4000, 4000)),             # well inside the traced outline
     line((200, 1000), (4000, 4000)),              # starts 656 ft from its edge: left without a word
     line((1000, 1000), (15000, 1000)),            # leaves it
     line((24000, 1000), (26000, 1000)),           # over the sliver between two pieces of the town's land
     line((20005, 1000), (24000, 1000)),           # 16 ft from a surveyed edge: may be the boundary creek
     line((7000, 7000), (8000, 8000)),             # in the owner's area and the base: what the owner says
     None, LineString()]
rows = C.inside(G, P)
assert [r and r["t"].split(",")[0].split(": ")[1] for r in rows] == ["a city's drinking water", None, None, "Mill", None, "a city's drinking water", None, None]
assert C.inside([], P) == [] and C.inside(G, []) == [None] * len(G)

# ---- a public road or trail that runs by, and parking outside ----
roads = gpd.GeoDataFrame({"highway": ["secondary", "tertiary", "service", "motorway_link"], "access": [None, "private", None, None]},
                         geometry=[line((0, 2500), (12000, 2500)), line((21000, 900), (29000, 900)), line((21000, 900), (29000, 900)), line((50000, 0), (60000, 0))], crs=CRS)
trails = gpd.GeoDataFrame({"official": ["A trail club", None, "Forest Service"], "closed": [False, False, True]},
                          geometry=[line((7000, 6900), (9000, 6900)), line((21000, 990), (29000, 990)), line((21000, 990), (29000, 990))], crs=CRS)
w = C.ways(roads, trails, P)
assert len(w) == 2 and len(C.ways(None, None, P)) == 0 and len(C.ways(roads, trails, [])) == 0
at = lambda x, y: Point(300000 + x, 3900000 + y)
g = [G[0], G[0], G[3], G[5], G[0]]
assert C.parking_outside(g, [at(-500, 2500), at(500, 2500), at(40000, 0), at(-500, 0), Point()], w, P).tolist() == [True, False, False, True, False]
assert C.parking_outside(g, [at(-500, 2500)] * 5, C.ways(None, None, P), P).tolist() == [False] * 5

# ---- the table: each row says what, whose words and where, and holds its own lakes ----
T = json.load(open(C.TABLE, encoding="utf-8"))["features"]
for x in T:
    q = x["properties"]
    assert q["place"] and q["words"] and q["src"] and q["url"].startswith("https://") and q["read"] and q["how"] and isinstance(q["states"], str) and x["geometry"], q
lakes = {"Bull Run Lake": (-121.829, 45.454), "North Fork Reservoir": (-82.337, 35.665), "North Saluda Reservoir": (-82.397, 35.148), "Table Rock Reservoir": (-82.70, 35.06),
         "Lost Lake": (-121.824, 45.489), "Lake Lure": (-82.19, 35.43)}
pts = gpd.GeoSeries([Point(v) for v in lakes.values()], crs=4326)
got = [r and r["place"] for r in C.inside(pts.to_crs(5070).values, C.areas(5070))]
assert got == ["Bull Run Watershed", "Asheville Watershed", "Greenville's North Saluda watershed", "Greenville's Table Rock watershed", None, None], got

# ---- the way in, as every card, list and export says it (06_map.py's approach) ----
src = page("06_map.py")
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "approach")
space = dict(pd=pd, np=np, mi=lambda km: f"{km / 1.609344:.0f} mi", HOME={"label": "home"})
exec(ast.get_source_segment(src, fn), space)
r = lambda **k: pd.Series(dict(shut="Closed to the public: X", shut_park=False, approach_min=40.0, drive_min=59.0, drive_km=77.2, th_road="Mill Road", walk_min=40.0, bike_min=0.0) | k)
assert space["approach"](r()) == "Closed to the public: X"
assert space["approach"](r(shut_park=True)) == "Closed to the public: X · Parking outside it: Drive 59 min (48 mi) from home → park at Mill Road"
assert space["approach"](r(shut_park=True, drive_min=np.nan, th_road=None)) == "Closed to the public: X"
assert space["approach"](r(shut=None, approach_min=np.nan)) == space["approach"](r(shut=np.nan, approach_min=np.nan)) == "No route from an open road"

# ---- the creek list: how much of a creek is closed ----
n = 5
prof = lambda shut: dict(id="r:x:1_1", name="X Creek", area_km2=9.0, length_km=0.4, top_m=9, bottom_m=1, best_score=80.0, km=[0, .1, .2, .3, .4], z=[9, 7, 5, 3, 1], grad=[1] * n,
                         area=[9.0] * n, lat=[35 + i / 1000 for i in range(n)], lon=[-82.0] * n, score=[80] * n, trout=[1] * n, shut=shut, falls=[], drops=[], gauges=[], rk="r")
assert profilefiles.closed(prof([None] * n)) is None and profilefiles.closed(dict(km=[0, 1])) is None
assert profilefiles.closed(prof([None, None, "A", "A", "B"])) == [0.3, "A"]
with tempfile.TemporaryDirectory() as d:
    profilefiles.write([prof([None, None, "A", "A", "B"]), dict(prof([None] * n), id="r:x:2_2")], ["r"], {"r": "R"}, d, "now")
    idx, full = profilefiles._read_js(d + "/profiles_index.js")["profiles"], profilefiles.read_all(d)
    assert idx[0]["sh"] == [0.3, "A"] and "sh" not in idx[1] and full[0]["shut"] == [0, 0, 1, 1, 1] and "shut" not in full[1]

# ---- what the pages need of a reach: in its tile (the dashes, the label under the mouse) and in the exports ----
assert "shut" in tiles.TILE_KEYS and "shut" in exportdata.REACH

# ---- the page's own code: the card, the route, the Export note ----
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    h = page("map3d.html")
    cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
    js = """var window = globalThis, document = {addEventListener() {}, getElementById: () => ({})}, LBL = {routes: 1};
    const D = {lbl: {acc_asof: "Times for summer", shut: [{t: "Closed to the public: a city's drinking water", s: "City Code 1; its map", u: "https://x"}]}};
    const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
    const streamSpecs = {row: () => ""}, fsRow = () => "", where = () => "R";
    """ + page("map_routes.js") + cut(h, "  const SHUT = p =>", "  // A waterfall's or unmapped find's way") + """
    const q = {n: "X", fl: "NHD perennial", fs: 80};
    JSON.stringify([streamPop({...q, shut: 0, acc: "Closed to the public: a city's drinking water"}),
      streamPop({...q, shut: 0, th: [1, 2], acc: "Closed to the public: a city's drinking water · Parking outside it: Drive 5 min"}), streamPop({...q, acc: "Drive 5 min → hike 9 min"}), shutLine({}), shutLine({shut: 7})])"""
    shut, park, open_, none, gone = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60).stdout)
    assert shut.index("Closed to the public: a city&#39;s drinking water") < shut.index("<table>") and 'href="https://x"' in shut and "Source: City Code 1 " in shut
    assert "<td>Access</td>" not in shut and "<td>Route</td>" not in shut and "Times for summer" not in shut
    assert "<td>Access</td><td>Parking outside it: Drive 5 min</td>" in park and "<td>Route</td>" not in park
    assert "hike 9 min" in open_ and "<td>Route</td>" in open_ and "shut" not in open_ and none == gone == ""
print("test_closed_waters: ok")
