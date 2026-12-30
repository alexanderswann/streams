"""Where bikes may go on the trails (bikerules.py, trailrules.py, trailtable.py, map_trails.js, 08_hike.py's warnings): each rule on made-up ways, no network.
Run: .venv/bin/python tests/test_bike_rules.py"""
import ast, json, os, shutil, subprocess, sys
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, box
os.environ.setdefault("AREA", "ne_ct")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import bikerules as B, trailrules as T, trailtable

rows = B.table()
page = lambda f: open(os.path.join(SCRIPTS, f), encoding="utf-8").read()


def one(**k):
    """The labels of one made-up way."""
    d = pd.DataFrame([dict(dict(name="Oak Trail", kind="trail", highway="path"), **k)])
    if "own_name" not in d:
        d["own_name"] = d["name"]
    if "park" in d:
        d["park_list"] = B.lists(rows, d.park, [(d["name"].iat[0], f"({d['kind'].iat[0]})")])
    r = B.decide(d, rows).iloc[0]
    return r


# ---- the months of a Forest Service record ----
assert B.days("N/A") is None and B.days("") is None and B.days(None) is None and B.all_year(B.days("01/01-12/31 ")) and B.all_year(B.days("01/01-12/30")) and B.all_year(B.days("01/31-12/31")) and B.days("01/01-01/02") is None
assert B.span(B.days("05/01-10/31")) == "May 1 to October 31" and B.span(B.days("12/01-04/14 ")) == "December 1 to April 14"
assert B.span(B.days("01/01-09/14,11/16-12/31")) == "November 16 to September 14" and B.span(B.days("01/01-12/31")) == ""
assert B.span(B.days("03/01-04/15,06/01-06/30")) == "March 1 to April 15 and June 1 to June 30"
f = lambda **k: B.forest(dict(trail_type="TERRA") | k)
cache = f(allowed_terra_use="321", bicycle_managed="05/01-10/31", e_bike_class1_restricted="01/01-12/31", e_bike_class2_restricted="01/01-12/31", e_bike_class3_restricted="01/01-12/31")
assert (cache["bike"], cache["when"], cache["ebike"]) == ("Y", "Bikes May 1 to October 31", "No e-bikes"), cache
assert f(allowed_terra_use="321", bicycle_managed="05/01-10/31", bicycle_accpt="01/01-12/31")["when"] == ""           # kept up for bikes in summer, allowed all year
assert f(allowed_terra_use="21", bicycle_restricted="01/01-12/31 ")["bike"] == "N"
w = f(allowed_terra_use="321", bicycle_restricted="12/01-04/14 ")                                                       # closed in winter only: "closed by order" until 2026-12-30
assert (w["bike"], w["when"]) == ("Y", "No bikes December 1 to April 14"), w
assert f(allowed_terra_use="321", bicycle_restricted="06/01-08/31")["bike"] == "N" and f(allowed_terra_use="N/A", bicycle_restricted="N/A")["bike"] == ""
assert f(allowed_terra_use="21")["bike"] == "L" and "walkers and horses" in f(allowed_terra_use="21")["why"]
assert f(allowed_terra_use="321", bicycle_restricted="order 04-17-1")["bike"] == "N"                                  # an order without dates holds all year
e = lambda **k: B.electric({f"e_bike_class{c}_{v}": s for c, (v, s) in ((int(k_[1]), x) for k_, x in k.items())})
assert e(c1=("accpt", "01/01-12/31"), c2=("restricted", "01/01-12/31"), c3=("restricted", "01/01-12/31")) == "Class 1 e-bikes allowed, no class 2 or 3"
assert e(c1=("accpt", "07/01-09/09"), c2=("accpt", "07/01-09/09"), c3=("accpt", "07/01-09/09")) == "E-bikes allowed July 1 to September 9" and e() == ""
assert B.forest(dict(trail_type="SNOW", snowmobile_managed="12/01-04/30"))["winter"] == "snowmobile trail" and B.forest(dict(trail_type="SNOW", xcountry_ski_managed="12/01-04/15"))["winter"] == "ski trail"

# ---- 1. land closed to everybody beats every other label; an agency's own trail through it is never called open ----
shut = "Closed to the public: a city's drinking water"
r = one(shut=shut, kept=False, bicycle="designated", fs_bike="Y", official="U.S. Forest Service", uses="hikers, bikes")
assert (r.bike, r.closed, r.closed_why, r.uses) == ("no", True, shut, None)
r = one(shut=shut, kept=False, kind="fire road", highway="track")
assert r.bike == "no" and r.closed
r = one(shut=shut, kept=True, official="U.S. Forest Service", fs_bike="Y", fs_why="x")
assert r.bike == "unlikely" and not r.closed and "closed to the public" in r.bike_why
assert one(shut=shut, kept=True, name="Pacific Crest Trail").bike == "no"

# ---- 2. a national park's rule goes before OpenStreetMap; its own list or record opens a trail ----
nps = dict(official="National Park Service", park_rec=True)
r = one(**nps, name="Horse-Shoe Trail", park="VAFO", bicycle="yes", park_use="N", uses_park="walkers and horses", uses="hikers")
assert (r.bike, r.bike_why, r.bike_odds) == ("no", "the park lists it for walkers and horses only", "OpenStreetMap says bikes may use it"), r.to_dict()
assert one(**nps, name="Chapel Trail", park="VAFO").bike == "yes" and one(**nps, name="Fatlands Trail", park="VAFO", park_use="Y").bike == "yes"
assert one(**nps, name="Knox Trail", park="VAFO", bicycle="yes").bike_why == "not on the park's list of bike routes"
r = one(**nps, name="GTNP Pathways", highway="cycleway", park="GRTE", park_use="N", uses="hikers")          # "Open to: hikers" beside "Open to bikes"
assert (r.bike, r.uses, r.ebike) == ("yes", "hikers, bikes", "E-bikes allowed where bikes are") and rows[int(r.rule)]["where"] == "GRTE"
assert one(**nps, name="Schuylkill River Trail", highway="cycleway", park="VAFO", bicycle="designated").bike == "yes"
assert one(**nps, name="C&O Canal Towpath", highway="cycleway", park="CHOH").bike == "yes"                   # a bike path stays one where the park says nothing
assert one(**nps, name="Gatlinburg Trail", park="GRSM").bike == "yes" and one(**nps, name="Alum Cave Trail", park="GRSM", bicycle="yes").bike == "no"
assert one(**nps, name="Deep Creek Trail", park="GRSM", kind="fire road", highway="track").bike == "yes" and one(**nps, name="Deep Creek Trail", park="GRSM").bike == "no"      # as far as its gravel
assert one(**nps, park="BLRI", bicycle="designated").bike == "no" and one(**nps, park="BLRI", kind="fire road", highway="track").bike == "unlikely"
assert one(name="Lost Trail", park="SHEN", bicycle="yes").bike == "no"                                      # inside a park's land, not in its records

# ---- 3. the long trails, by route and by every name the records give them; not what only leads to one ----
for n in ("PCT VASQUEZ TO SIERRA HWY", "PCT LA AQUEDUCT", "PCT: MT HOOD", "PCT SECTION 21", "PACIFIC CREST", "PCT - PACIFIC CREST TRAIL"):
    assert one(name=n, fs_bike="Y").bike_why == "Pacific Crest Trail: no bikes", n
for n in ("ANST - APPALACHIAN RD", "APPALACHIAN TRAIL", "Appalachian National Scenic Trail", "AT", "A.T."):
    assert one(name=n, fs_bike="Y").bike_why == "Appalachian Trail: no bikes", n
for n in ("DONNER PCT ACCESS", "BALD MOUNTAIN PCT TIE", "PCT/THREE LAKES TIE", "Aldrich-PCT Bypass Trail", "Old AT", "At Rabbit Rock Trail", "Bike & Hike Trail at Bryn Coed Park",
          "Appalachian Lumber Trail", "MST - APPALACHIAN RD", "NJ State Long Trail", "Delong Trail", "Long Trail Road", "LT-3", "EMPCT Trail"):
    assert not any(B.is_long(n, rx) for rx in B.LONG.values()), n
assert one(name="Oak Trail", route="Oak Loop, PCT - Oregon Section E").bike == "no" and one(name="Long Trail").bike_why == "Long Trail: foot travel only"
assert one(name="D&R Canal Towpath", route="NJ State Long Trail", highway="cycleway", off_bike="Y").bike == "yes"

# ---- 4. a path's own yes beats the ban lent by a hiking route or by that route's record ----
assert one(name="Lamoille Valley Rail Trail", route="Long Trail", highway="cycleway").bike == "yes"
r = one(name="Pine Creek Rail Trail", route="Mid-State Trail", highway="cycleway", off_bike="N", off_name="Mid State Trail", official="Pennsylvania DCNR", uses="hikers")
assert (r.bike, r.uses, r.bike_odds) == ("yes", "hikers, bikes", None), r.to_dict()
assert one(name="Pine Creek Rail Trail", highway="path", bicycle="yes", off_bike="N", off_name="Mid State Trail").bike == "yes"
assert one(name="Oak Trail", highway="path", bicycle="yes", off_bike="N", off_name="Oak Trail").bike == "no"
assert one(name="Rail Trail", highway="cycleway", bicycle="no").bike == "no" and one(name="Rail Trail", highway="cycleway", bicycle="dismount").bike_why == "walk your bike here"
ct = lambda **k: trailtable._ct(dict(TRAILNAME="Airline Trail - Detour", PUBACCESS="True", HIKE="True", EQUESTRIAN="True") | k)
assert ct(BIKE="False", MTNBIKE="True")["bike"] == "Y" and ct(BIKE="False", MTNBIKE="False")["bike"] == "L" and ct(BIKE=" ", MTNBIKE=" ")["bike"] is None and ct(PUBACCESS="False") is None
assert trailtable.own_word("ct_deep_trails:7", "Connecticut Department of Energy and Environmental Protection") and not trailtable.own_word("massgis_trails:7", "MassGIS")

# ---- 5. a winter trail is no way in July ----
r = one(name="Mud Creek Loop Nordic", winter="ski trail", official="U.S. Forest Service", fs_bike="Y", uses=None)
assert r.bike == "no" and r.bike_why.startswith("a winter trail")

# ---- 6. months and e-bikes on the card, and Pennsylvania's game lands ----
r = one(name="Cache Creek", official="U.S. Forest Service", fs_bike="Y", fs_when="Bikes May 1 to October 31", fs_ebike="No e-bikes")
assert (r.bike, r.bike_when, r.ebike) == ("yes", "Bikes May 1 to October 31", "No e-bikes")
r = one(name="Oak Road", kind="fire road", highway="track", game=True)
assert r.bike == "likely" and "October 1 to January 31" in r.bike_when and "fish" in r.bike_when and "135.41" in rows[int(r.rule)]["source"]
assert one(game=True).bike == "unlikely" and one(game=True, bicycle="no").bike_when is None

# ---- 7. one statement on a card, and who says the opposite ----
r = one(name="Airline Railbed", highway="footway", bicycle="no", off_bike="Y", official="Connecticut Department of Energy and Environmental Protection", uses="hikers, bikes, horses")
assert (r.bike, r.uses, r.bike_odds) == ("no", "hikers, horses", "the state's trail record says bikes may use it"), r.to_dict()
assert B.uses_words("hikers, horses", "yes") == "hikers, bikes, horses" and B.uses_words("bikes", "no") is None and B.uses_words(None, "yes") is None

# ---- 8. Connecticut: the blue-blazed trails for walkers, the forests open unless posted; one trail in pieces ----
assert one(name="Nipmuck Trail", blue=True, highway="footway").bike == "no" and one(name="Nipmuck Trail", blue=True, highway="cycleway").bike == "yes" and one(blue=True, off_bike="Y").bike == "yes"
assert one(blue=True, state_open=True, kind="fire road", highway="track").bike == "likely" and one(blue=True, kind="fire road", highway="track").bike == "no"      # a forest road it shares
assert one(state_open=True).bike == "likely" and one(off_bike="L").bike == "unlikely" and one(off_bike="L", kind="fire road", highway="track").bike == "likely"
line = lambda *c: LineString([(500000 + x, 4600000 + y) for x, y in c])
g = gpd.GeoDataFrame(dict(name=["Ridge Trail", "Ridge Trail", "Ridge", "Ridge Trail", "Split Trail", "Split Trail", "Split Trail"], bike=["no", "unknown", "unknown", "unknown", "yes", "unknown", "no"],
                          bike_why=["agency: no bikes", "no bike information", "no bike information", "no bike information", "Forest Service: bikes allowed", "no bike information", "agency: no bikes"]),
                     geometry=[line((0, 0), (500, 0)), line((500, 0), (900, 0)), line((910, 0), (1500, 0)), line((9000, 0), (9500, 0)), line((0, 90), (500, 90)), line((500, 90), (900, 90)), line((900, 90), (1300, 90))], crs=26918)
assert B.carry(g) == 2 and g.bike.tolist() == ["no", "unlikely", "unlikely", "unknown", "yes", "unknown", "no"] and "agency: no bikes" in g.bike_why[1]

# ---- 9. a fire road nobody has a rule for is a rule of thumb, not a fact; 11. OSM's "closed" gives way to an agency's record ----
r = one(name="Oak Road", kind="fire road", highway="track")
assert (r.bike, r.bike_why) == ("likely", "no bike rule found; usually allowed on fire roads")
r = one(name="Powerline Jumps", closed=True, closed_why="closed or private (OpenStreetMap)", fs_bike="Y", official="U.S. Forest Service")
assert (r.bike, r.closed, r.bike_odds) == ("yes", False, "OpenStreetMap marks it closed or private")
assert one(closed=True, closed_why="closed or private (OpenStreetMap)").closed and one(closed=True, closed_why="inside the Eaton Fire closure area", fs_bike="Y").closed

# ---- the order of the older rules, as before ----
assert one(wild=True, bicycle="yes").bike == "no" and one(bicycle="yes").bike == "yes" and one(official="U.S. Forest Service").bike == "likely" and one(mtb="1").bike == "likely"
assert one(official="Washington State Park Service").bike == "unlikely" and one().bike == "unknown" and one(water_trail=True, off_bike="Y").bike == "no" and one(off_bike="Y").bike == "yes"
assert len(B.decide(pd.DataFrame(dict(name=[], kind=[], highway=[])), rows)) == 0

# ---- the lines: one trail mapped twice, a footway beside the trail, a way cut at closed land ----
z = lambda ys, n=60: LineString([(500000 + i * 20, 4600000 + ys(i)) for i in range(n)])
g = gpd.GeoDataFrame(dict(osm_id=[1, 2, 3, 4], name=["Third Divide Trail", "Third Divide", "Third Divide Trail", None], route=None, highway=["path", "cycleway", "path", "footway"], bicycle=[None, None, None, "no"]),
                     geometry=[z(lambda i: 0), z(lambda i: 5 if i == 9 else 2), z(lambda i: 30), z(lambda i: 9)], crs=26918)
assert T.mapped_twice(g).tolist() == [False, True, False, False]                 # (the third runs 100 ft off: another trail)
assert T.walk_beside(g, [0, 0, 0, 0], ["Y"]).tolist() == [False] * 3 + [True] and not T.walk_beside(g, [0, 0, 0, 0], ["N"]).any() and not T.walk_beside(g[3:], [0], ["Y"]).any()
c = T.cut_at(g[:1], [box(500400, 4599000, 500800, 4601000)])
assert len(c) == 3 and round(c.length.sum()) == round(g.length[0]) and set(c.osm_id) == {1} and len(T.cut_at(g[:1], [])) == 1 and len(T.cut_at(g[:1], [box(499000, 4599000, 500020, 4601000)])) == 1

ref = gpd.GeoDataFrame(dict(TrailName=["Nipmuck Trail - East Branch"], Par_Name=["Nipmuck Trails"]), geometry=[z(lambda i: 60)], crs=26918)
w3 = gpd.GeoDataFrame(dict(name=["Nipmuck Trail", "Nipmuck Trail", "Oak Trail", None]), geometry=[z(lambda i: 0), z(lambda i: 900), z(lambda i: 0), z(lambda i: 0)], crs=26918)
assert T.by_name(w3, [-1] * 4, ref, ("TrailName", "Par_Name"), whole=False).tolist() == [0, -1, -1, -1]
assert T.by_name(w3, [-1] * 3 + [0], ref[:0], ("TrailName",)).tolist() == [-1, -1, -1, 0] and T.by_name(w3, [-1] * 4, ref, ("TrailName",)).tolist() == [-1] * 4
fsr = gpd.GeoDataFrame(dict(trail_name=["OAK", "OAK", "OA K"]), geometry=[z(lambda i: 5000), z(lambda i: 90), z(lambda i: 30)], crs=26918)
assert T.by_name(w3, [-1] * 4, fsr, ("trail_name",)).tolist()[2] in (1, 2) and T.by_name(w3, [-1, -1, 0, -1], fsr, ("trail_name",)).tolist() == [-1, -1, 0, -1]
assert trailtable.copied_by_ndt("Connecticut Department of Energy and Environmental Protection") and not trailtable.copied_by_ndt("U.S. Forest Service")

assert one(name="Pine Creek Rail Trail", highway="cycleway", game=True).bike_when is None and "October 1" in one(name="Horse-Shoe Trail", bicycle="yes", game=True).bike_when
# ---- parks whose list opens a trail only where a sign or a surface says so, or all their old roads ----
in_park = lambda unit, name, **k: one(name=name, park=unit, **k)
assert in_park("SHEN", "Rapidan Road", kind="fire road", bicycle="yes").bike == "yes" and in_park("SHEN", "Rapidan Road", kind="fire road").bike == "unlikely"
assert in_park("SHEN", "Weakley Hollow Fire Road", kind="fire road", motor_vehicle="private").bike == "no" and in_park("SHEN", "Weakley Hollow Fire Road", kind="fire road").bike == "unlikely"
assert in_park("GRTE", "River Road", kind="fire road", motor_vehicle="yes").bike == "yes" and in_park("GRTE", "River Road", kind="fire road").bike == "unlikely"      # its rule opens the roads cars use
assert in_park("GRTE", "Moose Ponds Loop").bike == "no"
assert in_park("CHAT", "Cochran Shoals - Trail System", bicycle="yes").bike == "yes" and in_park("CHAT", "Cochran Shoals - Trail System").bike == "no"
assert in_park("CHAT", "Gold Branch - Trail System", bicycle="yes").bike == "no"
assert in_park("HOFU", "Horse-Shoe Trail", bicycle="yes").bike == "yes" and in_park("HOFU", "Raccoon Trail", bicycle="yes").bike == "no"
assert in_park("FRST", "", kind="fire road", highway="track").bike == "yes" and in_park("FRST", "Buzzards Trail").bike == "no"
assert in_park("NERI", "Glade Creek Trail").bike == "yes" and in_park("NERI", "Glade Creek Falls Trail").bike == "no" and in_park("NERI", "Brooklyn Miner's Connector Trail").bike == "yes"

# ---- the table: every rule has its page and day ----
for x in rows:
    assert x["source"] and x["url"].startswith("https://") and x["read"][:3] == "202" and x["words"], x
assert B.lists(rows, ["VAFO", "VAFO", "SHEN", None], [("Chapel Trail",), ("Knox Trail",), ("x",), ("Chapel Trail",)])[0]["bike"] == "Y"
assert [x and x["bike"] for x in B.lists(rows, ["VAFO", "BLRI"], [("Knox Trail",), ("x",)])] == ["N", None]

# ---- 10. a ride along what our own label forbids carries the warning ----
src = page("08_hike.py")
part = src[src.index('LONG_NO = '):src.index('src = rasterio.open(')]
space = dict(pd=pd)
exec(part, space)
d = pd.DataFrame(dict(bike=["no"] * 7 + ["unlikely", "likely"], bike_why=["Appalachian Trail: no bikes", "Long Trail: foot travel only", "Pacific Crest Trail: no bikes", "posted no bikes", "agency: no bikes", "closed",
                      "the park lists it for walkers only", "National Park Service land: bikes only on roads open to cars and where posted", B.THUMB]))
got = space["forbidden"](d)
assert [np.flatnonzero(v).tolist() for v in got.values()] == [[3, 4], [0, 1, 2], [6, 7]], got
assert "FORBID_MIN" in src and "_tl_all[_tl_all.winter.isna()]" in src and "tl.osm_id.isin(set(cyc.id))" in src

# ---- the card, the same on every page ----
assert "trailCard(p, D.lbl)" in page("map3d.html") and "trailCard(p, window.LBL)" in page("map_drainages.js") and '"map_trails.js"' in page("pages.py") and '_page_file("map_trails.js")' in page("06_map.py")
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    js = "var window = globalThis;\n" + page("map_trails.js") + """
    const lbl = {bike_rules: [{s: "The park's compendium", u: "https://x", d: "2026-12-30"}], trail_read: {"OpenStreetMap": "2026-12-16", "U.S. Forest Service": "2026-12-17"}};
    JSON.stringify([trailCard({n: "Cache Creek", k: "trail", of: "USFS", no: "3", us: "hikers, bikes", b: "yes", bw: "Forest Service: bikes allowed", bt: "Bikes May 1 to October 31", eb: "No e-bikes"}, lbl),
      trailCard({n: "Road", k: "fire road", cl: 1, cw: "Closed to the public: a city's drinking water", b: "no", bw: "closed to everybody"}, lbl), trailCard({k: "trail", b: "no", bw: "x", bo: "OpenStreetMap says bikes may use it", br: 0}, lbl),
      trailCard({n: "Mud Creek Loop Nordic", wi: "ski trail", k: "trail", src: "official only", of: "USFS", b: "no", bw: "a winter trail"}, lbl), trailCard({k: "trail", b: "unknown", bw: "no bike information"})])"""
    a, b, c, s, u = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60).stdout)
    assert "Bikes: Open to bikes" in a and "Bikes May 1 to October 31 · No e-bikes" in a and "Read: OpenStreetMap Dec 16, 2026 · U.S. Forest Service Dec 17, 2026" in a, a
    assert "Closed to the public: a city&#39;s drinking water" in b and "Bikes:" not in b and "Closed: Closed" not in b
    assert "(x; OpenStreetMap says bikes may use it)" in c and 'href="https://x"' in c and "read Dec 30, 2026" in c
    assert "Ski trail" in s and "No summer trail" in s and "Bikes:" not in s and "Bikes: Unknown</span>" in u
print("test_bike_rules: ok")
