"""The lake cards' fish headline and depth (2026-12-29, after an outside audit). The newest evidence writes the headline, and the
colour, the tooltip and the species filter agree with it; a survey is the water's it was taken in, not the nearest lake's;
a depth says what it is: a station, a contour or the greatest depth."""
import csv, json, os, sys, tempfile
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import Point, box
import lakedepth, lakesurveys as L, maplakes

Y = L.THIS_YEAR
net = lambda y, w="gill nets": (y, f"CDFW lake survey {y}: no fish caught ({w})", False, False, False)
eye = lambda y: (y, f"CDFW lake survey {y}: no fish seen (by eye, no net set)", False, False, False)
got = lambda y, x="rainbow trout (24)": (y, f"CDFW lake survey {y}: {x}", True, False, False)
stk = lambda y: (y, "stocked with trout, last on Jun 15", True, True, False)
near = lambda y: (y, f"brown trout: USGS NAS {y}, within 0.75 mi", True, False, True)


def head(*ev):
    v = L.verdict(list(ev))
    return v["cls"], v["head"], v["short"]


# ---- the newest evidence writes the headline ----
assert head(got(2013), net(2018)) == ("none", "Trout found until 2013, none caught in 2018", "no trout caught in 2018")
assert head(got(2013), eye(2018)) == ("fish", "Trout recorded here, last in 2013", "trout recorded")            # nobody fished in 2018
assert head(got(2018), net(2018))[0] == "fish" and head(net(2013), got(2018))[0] == "fish"                        # the same year's trout win
assert head(got(2013), net(2018), stk(Y)) == ("fish", "Trout stocked here", "trout stocked")                       # a stocking after it wins
assert head((2016, "rainbow trout: iNaturalist 2016", True, False, False), net(2012)) == ("fish", "Trout recorded here, last in 2016", "trout recorded")
assert head(got(1954)) == ("fish", "Trout recorded here, last in 1954", "trout recorded, last in 1954")            # an old record says its year
assert head(net(2019)) == ("none", "No trout caught in the survey of 2019", "no trout caught in 2019")
assert head(eye(2001)) == ("unknown", "No fish seen in 2001, but nobody fished for them", "no trout record")
part = lambda y, how: (y, L.words(f"CDFW lake survey {y}: no fish caught", how, "0", True)[0], False, False, False)
assert head(part(2003, "g")) == head(part(2003, "v")) == ("unknown", "No fish found in 2003, but only part of the lake was looked at", "no trout record")
assert head(got(2001), part(2003, "g"))[0] == "fish"                                                            # a part decides nothing
assert head() == ("unknown", "No fisheries agency record", "no trout record")                                    # no record is never "no trout"
assert head(near(1999)) == ("unknown", "No record for this lake itself, only one near it", "no trout record")     # may be another water's
assert head(near(2020), got(2013), net(2018))[0] == "none"
assert head((2000, "kokanee salmon: USGS NAS 2000", True, False, False))[1] == "Kokanee recorded here, last in 2000"
assert head((0, "report table (placed by water name): brook trout", True, False, False))[1] == "Trout recorded here, year not known"
for label, yes in (("CT DEEP electrofishing sample 2025: no trout (18 other species)", True), ("CDFW lake survey 2013: no fish caught", False),
                   ("CDFW lake survey 2020: no trout, char or salmon caught (1 other species; gill nets)", True), (eye(2001)[1], False),
                   ("CDFW lake survey 2003: no fish caught (gill nets, in part of the lake)", False), (net(2014, "hook and line")[1], True)):
    assert L.could_catch(label) is yes, label
# the five lines of the card hold the ones the headline rests on
ev = [eye(y) for y in range(2019, 2026)] + [net(2018), got(2013)]
assert L.lines(ev, L.verdict(ev)["show"])[:5][-2:] == [got(2013)[1], net(2018)[1]] and len(L.lines(ev, [])) == 9

# ---- a survey's words: how it looked, and trout of no named species are trout ----
w = lambda label, how, found, part=False: L.words(f"CDFW lake survey 2008: {label}", how, found, part)
assert w("no fish caught", "v", "0") == ("CDFW lake survey 2008: no fish seen (by eye, no net set)", False)
assert w("no trout, char or salmon caught (1 other species)", "g", "o") == ("CDFW lake survey 2008: no trout, char or salmon caught (1 other species; gill nets)", False)
assert w("no trout, char or salmon caught (1 other species)", "v", "o")[0].endswith("no trout, char or salmon seen (1 other species; by eye, no net set)")
assert w("no fish caught", "gh", "0")[0].endswith("(gill nets and hook and line)")
assert w("no fish caught", "g", "0", True)[0].endswith("(gill nets, in part of the lake)")
assert w("no trout, char or salmon caught (1 other species)", "g", "x") == ("CDFW lake survey 2008: trout hybrids", True)
assert w("golden trout (6)", "v", "t", True) == ("CDFW lake survey 2008: golden trout (6), in part of the lake", True)
assert w("golden trout (41)", "g", "t") == ("CDFW lake survey 2008: golden trout (41)", True)

# ---- whose survey it was ----
assert L.is_lake(0, 140, 142, False) and not L.is_lake(0, 0.05, 16, False)          # in the lake; a pool at its edge
assert L.is_lake(30, 13.7, 14.2, False) and not L.is_lake(98, 0.23, 142, False)      # its point off the outline; a pond beside it
assert not L.is_lake(71, 0.39, 0.51, False) and L.is_lake(64, 3.3, 4.3, True) and L.is_lake(314, 33.8, 27.7, True) and not L.is_lake(848, 0.24, 1.8, True)

CRS, X, Y0 = 26910, 700000, 4400000
# a pool in an outline is a part of that lake, unless another drawn lake is of its size
lk = gpd.GeoDataFrame(dict(ha=[4.0, 0.06]), geometry=[box(X, Y0, X + 200, Y0 + 200), box(X + 205, Y0, X + 230, Y0 + 24)], crs=CRS)
pools = gpd.GeoDataFrame(dict(name=["", "", ""], ha=[0.05, 0.05, 0.05]), geometry=[Point(X + 100, Y0 + 100), Point(X + 195, Y0 + 12), Point(X + 300, Y0 + 12)], crs=CRS)
assert list(L.drawn(pools, lk, lambda n, i: False)) == [0, 1, -1]
with tempfile.TemporaryDirectory() as d:
    out, sh = f"{d}/out", f"{d}/shared"
    os.makedirs(f"{out}/context"); os.makedirs(sh)
    shapes = {"French Lake": box(X, Y0, X + 1200, Y0 + 1200), "Net Lake": box(X + 5000, Y0, X + 5200, Y0 + 200), "Frog Lake": box(X + 9000, Y0, X + 9200, Y0 + 200)}
    gpd.GeoDataFrame(dict(lid=["f", "n", "g"], name=list(shapes), gnis_name=None, agency_name=None, records="[]", ha=[s.area / 1e4 for s in shapes.values()]),
                     geometry=list(shapes.values()), crs=CRS).to_file(f"{sh}/lakes.gpkg")
    waters = [(1, "French Lake", 140, X + 600, Y0 + 600, "2013gt", ""), (2, "", 0.3, X + 1260, Y0 + 600, "2002v0 2018g0", ""),      # a pond 60 m from its shore
              (3, "Net Lake", 4, X + 5100, Y0 + 100, "2001gt 2008g0 2015v0", ""), (4, "", 4.1, X + 9100, Y0 + 100, "2003gx 2010v0", "1")]
    ll = gpd.GeoSeries([Point(q[3], q[4]) for q in waters], crs=CRS).to_crs(4326)
    with open(f"{d}/t.csv", "w", newline="") as f:
        c = csv.writer(f); c.writerow(["id", "name", "ha", "lat", "lon", "surveys", "frogs"])
        for q, p in zip(waters, ll):
            c.writerow([q[0], q[1], q[2], f"{p.y:.6f}", f"{p.x:.6f}", q[5], q[6]])
    lab = {"t": ("golden trout (6)", True), "0": ("no fish caught", False), "x": ("no trout, char or salmon caught (1 other species)", False)}
    ev = [(q[1] or None, int(s[:4]), f"CDFW lake survey {s[:4]}: {lab[s[-1]][0]}", lab[s[-1]][1], Point(q[3], q[4])) for q in waters for s in q[5].split()]
    gpd.GeoDataFrame(dict(kind=L.CDFW, water=[e[0] for e in ev], year=[e[1] for e in ev], trout=[e[3] for e in ev], lake=True, label=[e[2] for e in ev]),
                     geometry=[e[4] for e in ev], crs=CRS).to_file(f"{out}/context/trout_evidence.gpkg")
    maplakes.MAP_OUT, maplakes.SHARED_DERIVED, L.TABLE = out, sh, f"{d}/t.csv"
    lk = maplakes.load([]).assign(game_fish=None, agency=None, survey=None)
    r = {x.name: x for x in lk.itertuples()}
    f = {n: maplakes._fish(x) for n, x in r.items()}
    assert f["French Lake"][:2] == ("fish", "Trout recorded here, last in 2013") and len(f["French Lake"][2]) == 1, f["French Lake"]      # not the pond's 2018
    assert f["Net Lake"][:2] == ("none", "Trout found until 2001, none caught in 2008") and f["Net Lake"][3] == "no trout caught in 2008"
    assert f["Frog Lake"][:2] == ("fish", "Trout recorded here, last in 2003") and "trout hybrids" in f["Frog Lake"][2][1]
    assert [bool(r[n].frogs) for n in shapes] == [False, False, True]
    # the filter finds the lakes whose headline has trout
    assert maplakes.species_code(r["French Lake"]) == "F" and maplakes.species_code(r["Net Lake"]) is None

# a rounded record and a list of no fish name no species for the filter
rec = json.dumps([dict(species="Salmo trutta", year=1999, source="USGS NAS", gbif=1, near=True), dict(species="Oncorhynchus mykiss", year=2015, source="iNaturalist", gbif=2)])
row = lambda **k: pd.Series(dict(records=rec, agency_ev=None, game_fish=None, agency=None, nerka="kokanee") | k)
assert maplakes.species_code(row()) == "R" and maplakes._fish(row())[1] == "Trout recorded here, last in 2015"
assert maplakes.species_code(row(game_fish="None", agency="Wyoming Game & Fish")) is None and maplakes._fish(row(game_fish="None", agency="Wyoming Game & Fish"))[0] == "none"
wy = row(game_fish="Brook Trout", agency="Wyoming Game & Fish")
assert maplakes._fish(wy)[1] == "Brook Trout (Wyoming Game & Fish)" and maplakes.species_code(wy) in ("bR", "Rb")

# ---- the survey table itself ----
L.TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "ca_high_lakes.csv")
t = list(csv.DictReader(open(L.TABLE, newline="", encoding="utf-8")))
codes = [x for r_ in t for x in r_["surveys"].split()]
assert len(t) == len({r_["id"] for r_ in t}) > 9000 and all(x[:4].isdigit() and set(x[4:-1]) <= set("vghe") and x[4:-1] and x[-1] in "txuo0" for x in codes)
assert sum(r_["frogs"] == "1" for r_ in t) == 109
fr = next(r_ for r_ in t if r_["id"] == "12587")
assert (fr["name"], fr["surveys"]) == ("French Lake", "2013gt")

# ---- the depth line ----
D = lambda m, src=None, note=None, mean=np.nan, **k: lakedepth.say(pd.Series(dict(depth_max_m=m, depth_mean_m=mean, depth_src=src, depth_note=note, regulated=False) | k))
epa = lambda y: f"EPA National Lakes Assessment {y} (sonar), {y}-08-20"
assert D(45.0, epa(2012), regulated=True) == "148 ft where EPA's crew measured in 2012 (its deepest point isn't known)"
assert D(34.4, epa(2012)) == "113 ft at the deepest spot EPA's crew found in 2012"
assert D(50.6, epa(2017)).startswith("at least 166 ft (EPA's crew, 2017, samples no deeper than")
assert D(31.0, epa(2017), f"also 92 ft by {epa(2007)}; conflicts: 58 ft by {epa(2012)}", regulated=True).endswith("isn't known); 58 ft in 2012, 92 ft in 2007")
assert D(4.6, "CT DEEP bathymetric survey of Pachaug Pond (Depth finder, 1991)", f"deepest contour 15 ft: the bottom is a little deeper; also 10 ft by {epa(2007)}") == \
    "over 15 ft, its deepest contour · CT DEEP bathymetric survey of Pachaug Pond (Depth finder, 1991) · 10 ft where EPA's crew measured in 2007"
band = "depth bands every 10 ft below normal pool (the deepest band from {} ft)".format
assert D(9.1, "DCNR / PA Geological Survey depth bands", band(30)) == "30 ft or deeper, its deepest band · DCNR / PA Geological Survey depth bands"
assert D(23.9, "DCNR / PA Geological Survey depth map OFMI 15-18.0, 2005-01", band(75)) == "max 78 ft · DCNR / PA Geological Survey depth map OFMI 15-18.0, 2005-01"
assert D(9.1, epa(2012), f"deepest contour 28 ft: the bottom is a little deeper; 30 ft by {epa(2012)} is deeper", bathymetry="CT DEEP bathymetric survey of Quinebaug Lake") == \
    "30 ft at the deepest spot EPA's crew found in 2012 · the deepest contour of the CT DEEP bathymetric survey of Quinebaug Lake: 28 ft"
assert D(12.2, "Wyoming Game & Fish fishing guide (method and year not given)", None, 6.1).startswith("max 40 ft, mean 20 ft · Wyoming")
assert D(np.nan) == "no measured depth found" and "max" not in D(np.nan, None, "at least 90 ft at EPA's index site (2012-08-20)")

# ---- depths read from reports, map sheets and pages (data/lake_depths.csv) ----
import geopandas as gpd
from shapely.geometry import Point
rep = lambda ft, kind="max", mean=None, year="1985": dict(ft=ft, mean=mean, kind=kind, src="An atlas", year=year, url="https://x")
assert D(np.nan, depth_report=rep(80.0, mean=45.0)) == "max 80 ft, mean 45 ft · An atlas, 1985"
assert D(np.nan, depth_report=rep(None, "over", 16.0)) == "mean 16 ft · An atlas, 1985"
assert D(np.nan, depth_report=rep(21.7, "about", year="")) == "max about 21.7 ft · An atlas"
assert D(43.9, epa(2007), regulated=True, depth_report=rep(249.0)) == "max 249 ft · An atlas, 1985 · 144 ft where EPA's crew measured in 2007"
assert D(2.7, epa(2017), depth_report=rep(6.0, "over")) == "9 ft at the deepest spot EPA's crew found in 2017"            # a contour above a known deeper spot
assert D(9.1, "DCNR / PA Geological Survey depth bands", band(30), depth_report=rep(34.0)).startswith("max 34 ft")
assert D(23.9, "DCNR / PA Geological Survey depth map OFMI 15-18.0, 2005-01", band(75), depth_report=rep(99.0)).startswith("max 78 ft")   # a survey stays
box = lambda x, y, ac: Point(x, y).buffer((ac / 2.47105 * 1e4 / np.pi) ** 0.5)
o = gpd.GeoSeries([Point(-122.0, 45.0)], crs=4326).to_crs(5070).iloc[0]
near = gpd.GeoDataFrame({"name": ["Timber Lake", None, "Blue Lake"]}, geometry=[box(o.x, o.y, 20), box(o.x + 400, o.y, 10), box(o.x + 9e3, o.y, 20)], crs=5070)
near["ha"] = near.area / 1e4
tr = lambda name, ac, lon=-122.0: dict(state="OR", map="x", lake=name, lat="45.0", lon=str(lon), acres=str(ac), max_ft="20", mean_ft="", kind="over", src="s", year="1976", url="u")
hit = lambda *t: [i for i, x in enumerate(lakedepth.reports(near, list(t))) if x]
assert hit(tr("Timber Lake", 11)) == [0] and hit(tr("Timber Lake", 45)) == [0] and hit(tr("Timber Lake", 60)) == []           # the name lets a reservoir swing
assert hit(tr("Kinzel Lake", 45)) == [] and hit(tr("Kinzel Lake", 11)) in ([0], [1]) and hit(tr("Timber Lake", 11, -121.9)) == []
t = list(csv.DictReader(open(lakedepth.TABLE, newline="", encoding="utf-8")))
assert list(t[0]) == "state map lake lat lon acres max_ft mean_ft kind src year url".split() and len(t) == len({(x["map"], x["lat"], x["lon"]) for x in t}) >= 144
for x in t:
    assert x["kind"] in ("max", "about", "over") and x["url"].startswith("https://") and x["src"] and (x["max_ft"] or x["mean_ft"]), x
    assert 0 < float(x["mean_ft"] or 1) <= float(x["max_ft"] or 699) < 700 and float(x["acres"]) > 0, x

# where the maps' lakes are at hand (the build machine, the main checkout): every row finds its own lake, and no second one of the map
from config import HOME
for m in sorted({x["map"] for x in t}):
    p = next((p for p in (f"{h}/data/derived/{m}/_shared/lakes.gpkg" for h in (HOME, "/Users/mac/Fishing")) if os.path.exists(p)), None)
    if p:
        g, mine = gpd.read_file(p), [x for x in t if x["map"] == m]
        got = lakedepth.reports(g, mine)
        assert sum(x is not None for x in got) == len(mine), (m, len(mine), sum(x is not None for x in got))
        for x, r_ in zip(got, g.itertuples()):       # never shallower than what our own soundings found, but where the deepest contour says "over"
            f_ = lakedepth.facts(r_)
            if x and x["ft"] and x["kind"] != "over":
                assert x["ft"] >= 0.8 * max([v for v, _ in f_["epa"]] + [f_["top"][0] if f_["top"] else 0]), (m, r_.name, x)
print("test_lake_cards: ok")
