"""firelist.py: one list of a map's fires, their names and acres, what each burned of the land above a reach, and the card's one line
(Dec 30, 2026, after an outside audit). No network. Run: .venv/bin/python tests/test_firelist.py"""
import os, re, sys, tempfile, time
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
import numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio, rasterio.io
from affine import Affine
import firelist as F

bad = 0
def chk(name, ok):
    global bad; bad += not ok; print("ok   " if ok else "FAIL ", name)
CRS = F.ALBERS
sq = lambda x, y, d: shapely.box(x, y, x + d, y + d)
side = lambda ac: (ac * F.ACRE) ** 0.5
def lay(rows, src, cols=("n", "n2"), size=()):
    g = gpd.GeoDataFrame([dict(n=None, n2=None, y=2017, i=None, u=None, a=None) | r for r in rows], geometry="g", crs=CRS)
    return F.layer(g, list(cols), "y", src, ["i", "u"], size)
ID = "{D21165E3-66C2-4A86-8566-FFD387DABC8F}"

# ---- names (6) ----
for raw, want in {"Rocky Mount Fire 2016": "Rocky Mount", "Unger Rd Fire": "Unger Rd", "HYATT COVE %231": "Hyatt Cove #1", "Apache ": "Apache",
                  "2026017": "", "501": "", "Unknown": "", None: "", "224 Fire": "224", "Fire Trail": "Fire Trail", "Old Fire Trail": "Old Fire Trail",
                  "DICK'S CREEK": "Dick's Creek", "McCollister": "McCollister", "MCGEE": "McGee", "Smokehole road fire": "Smokehole Road", "SWIFT RUN WF": "Swift Run",
                  "TOP OF THE WORLD": "Top of the World", "CA-SQF 002565 Fish Creek": "Fish Creek", "0703 OD JUNIPER CREEK": "Juniper Creek",
                  "GREEN RIDGE 0684 CS": "Green Ridge", "Miller Cove\r\n": "Miller Cove", "BUTTE_2": "Butte 2", "TN-CNF- Plummer Road": "Plummer Road",
                  "ALARKA #5": "Alarka #5", "KNP COMPLEX": "KNP Complex",
                  "CANYON II": "Canyon II", "OHV": "OHV", "BEALE AFB GRASS VALLEY GATE": "Beale AFB Grass Valley Gate"}.items():
    chk(f"name {raw!r} -> {want!r}", F.clean(raw) == want)
chk("the name most sources use wins (WFIGS's outline of the Bedrock Fire is called South Fork)", F.name_of(["South Fork", "Bedrock", "BEDROCK"]) == "Bedrock")
chk("between equals the one without a digit", F.name_of(["Smoke check 95", "Dragon Brook"]) == "Dragon Brook")
chk("a number the source calls the fire by stays, one alone is no name", F.name_of(["311 Fire"]) == "311" and F.name_of(["2026017", None]) == F.UNNAMED)
chk("placeholder numbers tie nothing together", F.ids("2019-IDIFD-000000", "{00000000-0000-0000-0000-000000000000}", " ", None) == frozenset()
    and F.ids(ID, "2022-VAVAF -220110") == {"D21165E3-66C2-4A86-8566-FFD387DABC8F", "2022-VAVAF-220110"})

# ---- one fire, two fires (3) ----
d = side(1000)
a = F.finish(F.whole(lay([dict(n="Berry", g=sq(0, 0, d), u="2016-WYGTP-001622"), dict(n="Berry", g=sq(0, 0, d), u="2016-WYGTP-001621")], "NIFC")))
chk("a fire listed twice is one, its acres counted once", len(a) == 1 and abs(a.acres[0] - 1000) < 1)
a = F.finish(F.whole(lay([dict(n="CREEK", g=sq(0, 0, d)), dict(n="Creek", g=sq(87000, 0, side(50)))], "CAL FIRE")))
chk("two fires of one name and year far apart are two, each with its own acres", sorted(a.acres.round()) == [50, 1000] and set(a.fire) == {"Creek"})
a = F.finish(F.whole(lay([dict(n="Taylor", g=sq(0, 0, d)), dict(n="TAYLOR FIRE", g=sq(d + 150, 0, d))], "CAL FIRE")))
chk("its pieces a few hundred feet apart are one", len(a) == 1 and abs(a.acres[0] - 2000) < 2)
a = F.whole(lay([dict(n="1-12", i=ID, g=sq(0, 0, d)), dict(n="1-8", i=ID, g=sq(9000, 0, d))], "WFIGS"))
chk("one incident number: one fire however far its pieces lie apart", len(a) == 1)
a = F.whole(lay([dict(n="Rebel", g=sq(0, 0, 9000)), dict(n="Pete", g=sq(100, 100, 400))], "NIFC"))
chk("a small fire inside another of its year stays its own", len(a) == 2)
a = F.whole(lay([dict(n="Spring", y=2016, g=sq(0, 0, d)), dict(n="Spring", y=2017, g=sq(0, 0, d))], "NIFC"))
chk("the same ground a year later is another fire", len(a) == 2)

# ---- what a list lacks (1, 2) ----
base = F.whole(lay([dict(n="Table Rock", y=2025, g=sq(0, 0, 7000)), dict(n="Persimmon", y=2025, g=sq(7000, 0, 2500)),
                    dict(n="Indigo Lane", y=2022, i=ID, g=sq(50000, 0, side(119)))], "WFIGS"))
got, n, grew = F.join(base, lay([dict(n="ROUGH RIDGE", y=2016, g=sq(-90000, 0, 9000)),            # in no list yet
                                 dict(n="TABLE ROCK COMPLEX", y=2025, g=shapely.box(0, 0, 9500, 7000)),       # one of its fires, all but whole
                                 dict(n="PERSIMMON", y=2025, g=sq(7100, 0, 2500)),                             # by name, year and place
                                 dict(n="Other Name", y=2025, g=sq(300, 300, 1000)),                           # ground of a fire that is known
                                 dict(n="TABLE ROCK", y=2025, g=sq(400000, 0, 5000)),                          # the name alone doesn't make it known
                                 dict(n="INDIGO LANE", y=2022, i=ID, g=sq(49000, -1000, side(2150)))], "MTBS"))
chk("a fire the list lacks is added, a known one isn't, by number, name and place, or ground", n == 2 and len(got) == 5)
f = F.finish(got)
chk("an outline from the first days gives way to the larger one", grew == 1 and f[f.fire == "Indigo Lane"].acres.iloc[0] > 2100 and f[f.fire == "Indigo Lane"].src.iloc[0] == "MTBS")
chk("the outline read first stays where the later one is about as large", f[(f.fire == "Table Rock") & (f.acres > 9000)].src.tolist() == ["WFIGS"])
got, n, _ = F.join(base, lay([dict(n="Heavener", g=sq(-9e4, 0, side(1078)), a=None), dict(n="Tuggles", g=sq(-7e4, 0, side(1058)), a=1.0),
                              dict(n="Little Granite", g=sq(-6e4, 0, side(5)), a=22.5), dict(n="Pole", g=sq(-5e4, 0, side(5)), a=5.0),
                              dict(n="Unicoi Gap", g=sq(-3e4, 0, side(104)), a=20112)], "WFIGS", size=["a"]))
f = F.finish(got)
chk("an empty or wrong acre field drops no fire; one under 10 acres by both counts is left out", n == 4 and "Pole" not in set(f.fire))
chk("the acres are the outline's", {x: round(y) for x, y in zip(f.fire, f.acres) if x in ("Heavener", "Tuggles", "Unicoi Gap", "Little Granite")}
    == {"Heavener": 1078, "Tuggles": 1058, "Unicoi Gap": 104, "Little Granite": 5})
thomas = F.whole(lay([dict(n="Thomas", y=2017, g=sq(0, 0, 9000))], "CAL FIRE"))
chk("an outline with no name or number inside a fire of the year before is that fire; a named one is a new fire", F.join(thomas, lay([
    dict(n="Unknown", u="00000000", y=2018, g=sq(500, 500, 1200)), dict(n="Unknown", y=2019, g=sq(500, 500, 1200)),
    dict(n="Holser", y=2018, g=sq(3000, 500, 1200))], "USFS"))[1] == 2)
e = lay([dict(n="x", g=sq(0, 0, 9))], "NIFC").iloc[:0]
chk("no fires at all: an empty list with its columns", list(F.finish(e).columns) == ["fid", "fire", "year", "acres", "src", "geometry"] and F.join(e, base)[1] == 3)

# ---- the land above a reach (4, 5): two boxes side by side, every cell drains east; 10 m cells, 100 x 40 each ----
H, W = 40, 100
fd = np.full((H, W), 1, np.uint8)                                  # east
fd[:H // 2, W - 1], fd[H // 2 + 1:, W - 1] = 4, 64                 # at the box's edge along it to the middle row, and out there
grids = {"a": (fd, Affine(10, 0, 0, 0, -10, 400)), "b": (np.full((H, W), 1, np.uint8), Affine(10, 0, 1000, 0, -10, 400))}
mid = 400 - 10 * (H // 2) - 5
fires = gpd.GeoDataFrame(dict(fid=[1, 2], fire=["Riverside", "Small"], year=[2020, 2024]), geometry=[shapely.box(0, 200, 1000, 400), shapely.box(1900, 100, 2000, 300)], crs=CRS)
sev = [("BAER", gpd.GeoDataFrame(dict(year=[2020], sev=[1.0]), geometry=[shapely.box(0, 200, 250, 400)], crs=CRS)),
       ("LANDFIRE", gpd.GeoDataFrame(dict(year=[2020, 2023], sev=[0.4, 1.0]), geometry=[shapely.box(0, 200, 1000, 400), shapely.box(1900, 100, 2000, 300)], crs=CRS))]
pts = {"a": np.array([[995, mid], [495, 305]]), "b": np.array([[1055, mid], [1995, 5], [1995, 205]])}
ab, seen = F.above(pts, fires, sev, ["a", "b"], lambda r: grids[r])
row = lambda r, i, f: ab[(ab.region == r) & (ab.i == i) & (ab.fid == f)]
chk("the ground gathered above a point, across the boxes' edge", abs(seen["a"][0] - 0.4) < 1e-9 and abs(seen["b"][0] - (0.4 + 0.0006)) < 1e-9)
chk("half of the land above burned, seen where the creek leaves the box", abs(row("a", 0, 1).share.iloc[0] - 0.5) < 1e-9)
chk("and in the next box, where the fire doesn't reach the creek", abs(row("b", 0, 1).share.iloc[0] - 0.2 / 0.4006) < 1e-6 and row("b", 1, 1).empty)
chk("a point inside the fire: all of the land above", row("a", 1, 1).share.iloc[0] == 1.0)
q = row("a", 0, 1).iloc[0]
chk("the severity mapped above, BAER's before LANDFIRE's, by area", abs(q.sev - (0.25 * 1.0 + 0.75 * 0.4)) < 1e-6 and q.sev_n == 1.0 and q.sev_src == "LANDFIRE")
q = row("b", 2, 2).iloc[0]
chk("another year's severity says nothing of this fire", q.sev_n == 0 and np.isnan(q.sev))
ab2, _ = F.above(pts, fires, sev, ["a", "b"], lambda r: grids[r], {"a": [2.0, np.nan], "b": [2.0, 2.0, 2.0]})
chk("water from outside the map counts in the whole", abs(ab2[(ab2.region == "a") & (ab2.i == 0)].share.iloc[0] - 0.1) < 1e-9)
chk("no fire: an empty table", F.above(pts, fires.iloc[:0], sev, ["a", "b"], lambda r: grids[r])[0].empty)

# ---- which fire the card names (4) ----
fl = pd.DataFrame(dict(fid=[1, 2, 3, 4, 5], fire=["Bridge", "Summit", "Far", "Bank", "Later"], year=[2024, 2026, 2020, 2022, 2025]))
ab = pd.DataFrame([dict(sid="L1", fid=1, share=.989, sev_n=1, sev=.8, sev_src="BAER"), dict(sid="L1", fid=2, share=.07, sev_n=1, sev=.4, sev_src="BAER"),
                   dict(sid="canyon", fid=3, share=.47, sev_n=.1, sev=.9, sev_src="MTBS"), dict(sid="river", fid=4, share=.01, sev_n=0, sev=np.nan, sev_src=None),
                   dict(sid="river", fid=3, share=.04, sev_n=0, sev=np.nan, sev_src=None), dict(sid="low", fid=3, share=.04, sev_n=0, sev=np.nan, sev_src=None),
                   dict(sid="twice", fid=1, share=1.0, sev_n=1, sev=.8, sev_src="BAER"), dict(sid="twice", fid=5, share=.998, sev_n=1, sev=.8, sev_src="BAER")])
here = pd.DataFrame([dict(sid="L1", fid=1, here=1.0), dict(sid="L1", fid=2, here=1.0), dict(sid="river", fid=4, here=.6), dict(sid="beside", fid=2, here=0.0)])
p = F.pick(ab, here, fl).set_index("sid")
chk("the fire that burned 99% of the land above, not the latest", p.fire_name["L1"] == "Bridge")
chk("one that doesn't touch the reach", p.fire_name["canyon"] == "Far" and np.isnan(p.fire_here["canyon"]) and np.isnan(p.fire_sev["canyon"]))
chk("on a big river the fire along the stretch; a few percent far above is not told", p.fire_name["river"] == "Bank" and "low" not in p.index)
chk("land burned twice: the later fire", p.fire_name["twice"] == "Later")
chk("no fires: nothing named", F.pick(ab.iloc[:0], here.iloc[:0], fl).empty)
W_ = lambda sid, **k: F.line(type("R", (), {**p.loc[sid].to_dict(), **k})(), k.get("factor"))
chk("the line", W_("L1") == "Bridge fire 2024 burned 99% of the land above, at moderate to high severity")
chk("a severity nobody mapped is said", W_("canyon") == "Far fire 2020 burned 47% of the land above, severity not known")
chk("the stretch, and beside it", W_("river") == "Bank fire 2022 burned 60% of this stretch, severity not known" and "burned beside this stretch" in W_("beside"))
chk("all of it", "burned all the land above" in W_("twice"))
b = dict(burn_fid=2.0, burn_fire="Summit", burn_year=2026.0, burn_sev=0.4)
chk("where another fire lowers the score the line names it", W_("L1", factor=.76, **b).endswith(" · the score counts the Summit fire 2026 at this stretch"))
chk("... only then", "score" not in W_("L1", factor=1.0, **b) and "score" not in W_("L1", factor=.6, **{**b, "burn_fid": 1.0}))
chk("no fire: no line; a table from before: the latest fire", F.line(type("R", (), dict(fire_year=np.nan, burn_year=np.nan))()) == ""
    and F.line(type("R", (), dict(burn_year=2019.0, burn_fire="Woolsey"))()) == "Woolsey fire 2019")
chk("... with its severity where they have one", F.line(type("R", (), dict(burn_year=2024.0, burn_fire="Capon", burn_sev=.4))()) == "Capon fire 2024, at low to moderate severity")
chk("the lines are short", max(len(W_(s)) for s in p.index) <= 90)

# ---- 11_context.py: MTBS's severity, one fire at a time; the score reads none of the card's columns ----
src = open(f"{R}/11_context.py").read()
block = src[src.index("MTBS_SEV = "):src.index("mtsev = mtbs_severity(")]
class Net:
    class NetworkDown(RuntimeError): pass
    class Refused(RuntimeError): pass
    def __init__(self, answers): self.answers, self.asked, self.notes = list(answers), [], []
    def note(self, t): self.notes.append(t)
    def fetch(self, *a, params=None, **k):
        return type("R", (), {"json": lambda s: {"features": [{"attributes": {"objectid": 33}}]}})()
    def get(self, url, params=None, **k):
        self.asked.append(params); v = self.answers.pop(0)
        if v is None: return type("R", (), {"content": b"<html>error</html>"})()
        w, h = map(int, params["size"].split(",")); x0, y0, x1, y1 = map(float, params["bbox"].split(","))
        with rasterio.io.MemoryFile() as m:
            with m.open(driver="GTiff", height=h, width=w, count=1, dtype="uint8", crs=CRS, transform=rasterio.transform.from_origin(x0, y1, 30, 30)) as o:
                o.write(np.full((h, w), v, "uint8"), 1)
            return type("R", (), {"content": m.read()})()
def sevs(net, folder):
    g = dict(netfetch=net, NATIONAL=folder, UA={}, CRS=CRS, area_u=sq(-1e5, -1e5, 3e5), os=os, re=re, time=type("T", (), {"sleep": staticmethod(lambda s: None)}),
             np=np, pd=pd, gpd=gpd, shapely=shapely, rasterio=rasterio, from_origin=rasterio.transform.from_origin, baer_missing=[],
             SEV={"Very Low or Unburned": .15, "Low": .4, "Moderate": .75, "High": 1.0})
    exec(block, g)
    o = gpd.GeoDataFrame(dict(fire_id=["GA1", "NC2"], year=[2016, 2017]), geometry=[sq(0, 0, 900), sq(30000, 0, 900)], crs=CRS)
    return g["mtbs_severity"](o), g["baer_missing"]
with tempfile.TemporaryDirectory() as t:
    n = Net([4, None, None, None]); q, miss = sevs(n, t)
    chk("a fire's severity inside its outline, asked for its own box and year", set(zip(q.year, q.sev)) == {(2016, 1.0)} and abs(q.area.sum() - 810000) < 6e4
        and n.asked[0]["size"] == "32,32" and "[33]" in n.asked[0]["mosaicRule"])
    chk("one that can't be read is said, and the gate is told", len(n.notes) == 1 and len(miss) == 1 and miss[0]["source"] == "MTBS burn severity")
    n = Net([5]); q, miss = sevs(n, t)
    chk("a kept one is not asked for again; ground greener than before has no severity", len(n.asked) == 1 and set(q.year) == {2016} and not miss)
# ---- 06_map.py's own line, run on a table as it reads it; map_score.js's reason for the fire term ----
m6 = open(f"{R}/06_map.py").read()
expr = m6[m6.index('"burn": [" · ".join(x for x in (') + 8:]
expr = expr[:expr.index("# the brook trout designation the size term reads")].strip().rstrip(",")
from scoring import burn_factor, THIS_YEAR
cols = {c: [p.loc["L1", c], np.nan if c not in ("fire_name", "fire_sev_src") else None] for c in F.CARD}
t6 = pd.DataFrame(cols | dict(burn_fire=["Summit", None], burn_year=[THIS_YEAR, np.nan], burn_sev=[.4, np.nan], burn_fid=[2.0, np.nan],
                              debris_flow=["high (2024 fire)", None]))
got = eval(expr, dict(s_show=t6, firelist=F, burn_factor=burn_factor, pd=pd, zip=zip, isinstance=isinstance, str=str))
chk("the card's Fire row", got == [f"Bridge fire 2024 burned 99% of the land above, at moderate to high severity · the score counts the Summit fire {THIS_YEAR} "
                                   "at this stretch · ⚠ debris-flow hazard high (2024 fire)", ""])
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
if os.path.exists(JSC):
    import subprocess
    why = re.search(r"const fireWhy = .*;", open(f"{R}/map_score.js", encoding="utf8").read()).group(0)
    o = subprocess.run([JSC, "-e", why + 'print(fireWhy({burn: "Bridge fire 2024 · ⚠ debris-flow hazard high"})); print(fireWhy({burn: "Bridge fire 2024"})); print(fireWhy({}))'],
                       capture_output=True, text=True).stdout.splitlines()
    chk("the score's breakdown names the debris-flow hazard where the card has one", len(o) == 3 and "debris-flow" in o[0] and "debris-flow" not in o[1] + o[2])
code = open(f"{R}/scoring.py").read()
chk("the fish score reads none of the card's columns", not any(re.search(rf'["\'.]{c}\b', code) for c in F.CARD))
chk("no perimeter is left out for an empty acre field", "poly_GISAcres.astype" not in src and not re.search(r"acres >= 10\b", src))
print("test_firelist:", "FAIL" if bad else "ok"); sys.exit(bool(bad))
