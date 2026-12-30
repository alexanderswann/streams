"""Road closures by their own words and dates (roadclosures.judged), what a way in goes along (waysin.py), and what the page makes of both by the
day it is opened (map_places.js): each rule and its opposite."""
import datetime as dt, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import LineString, Point, box
import roadclosures as rc, waysin as W
from units import mi

UTM = 26917
READ = "2026-12-18 12:00"
line = lambda x, y, n=2000: LineString([(x, y), (x + n, y)])


def table(rows):
    base = dict(source="Caltrans", road="SR-1", severity="full closure", reason="", start="", end="", when="active now", in_season=False, placed=True, gate="", note=None, fetched=READ)
    return gpd.GeoDataFrame([{**base, **{k: v for k, v in r.items() if k != "geometry"}} for r in rows], geometry=[r.get("geometry", line(280000, 3930000)) for r in rows], crs=UTM).to_crs(4326)


def kept(**r):
    j, out = rc.judged(table([r]), UTM)
    return (j.iloc[0] if len(j) else None), out


# ---- what passes in hours stands on no map built once a week; what lasts does ----
V = "On I-64 at mile marker 5 in Alleghany County, motorists can expect delays due to a disabled tractor trailer. "
assert kept(source="Virginia 511", reason=V + "All west lanes are closed.")[1] == {"an incident": 1}
assert kept(source="Virginia 511", reason=V + "The west right shoulder is closed.")[0] is None
r, _ = kept(source="Virginia 511", start="2026-12-20 15:11", end="2027-02-28 17:00", reason="On I-64 ... due to maintenance activities. All west lanes are closed. Follow posted detour.")
assert r.severity == "full closure (one direction)", r.severity                       # (one side of it: the other is open)
assert kept(source="Virginia 511", start="2025-03-28 12:00", end="2031-04-01 12:00", reason="due to construction activities. The south right shoulder is closed.")[1] == {"only a shoulder closed": 1}
assert kept(source="Virginia 511", start="2026-11-01 08:00", end="2027-04-01 08:00", reason="due to bridge work. All east lanes are closed. All west lanes are closed.")[0].severity == "full closure"
assert kept(source="Virginia 511", start="2026-11-01 08:00", end="2027-04-01 08:00", reason="All north lanes are alternating closures. All south lanes are alternating closures.")[0].severity == "lane / one-way"
assert kept(start="2026-12-21 09:01", end="2026-12-21 14:59", reason="Tree Trimming · Lane closure, 1/2 lanes")[0] is None
assert kept(start="2026-12-18 21:01", end="2026-12-24 04:59", reason="Paving Operation · Lane closure, 5/5 lanes · 3 scheduled windows")[0] is None        # (three nights, not six days)
assert kept(start="2026-12-01 09:01", end="2026-12-24 04:59", reason="Bridge work · Full closure")[0] is not None
assert kept(start="2025-12-24 08:01", end="indefinite", reason="Weather Related Conditions · Full closure, All/2 lanes")[0] is not None                     # (SR-2, shut for a year)
assert kept(source="TDOT SmartWay", start="2026-12-17 02:38", end="indefinite", reason="Weather · State Route 71 SB in Sevier County ... with SB closed.")[1] == {"the day's weather": 1}
assert kept(source="TDOT SmartWay", start="2026-12-07 00:45", end="indefinite", reason="Storm Damage · Interstate 40 WB ... right lane blocked")[0] is not None
assert kept(source="Blue Ridge Parkway (NPS)", road="Blue Ridge Parkway, milepost 344.2–355.3", reason="NC 80 to Mount Mitchell · Closed · Weather Closure")[0] is not None   # (the park's page, gates shut for weeks)
assert rc.shuts("The road is closed for repairs.") == "full closure" and rc.shuts("Expect delays.") == "" and rc.shuts("Closure of the southbound lane of Arrowhead Lake Rd") == "full closure (one direction)"

# ---- dates as the counties write them ----
assert rc.moment("12 31 26 12:00 AM") == dt.datetime(2026, 12, 31) and rc.moment("01/15 23 06:31 PM") == dt.datetime(2023, 1, 15, 18, 31) and rc.moment("12/01/2026 03:20 PM") == dt.datetime(2026, 12, 1, 15, 20)
assert rc.moment("TBD") is None and rc.moment("indefinite") is None and rc.moment(None) is None
r, _ = kept(source="LA County DPW", road="Chaney Tr", start="01/01 26 12:00 AM", end="12 31 26 12:00 AM", reason="Eaton Fire Damages")
assert (r.start, r.end, r.est) == ("2026-01-01 00:00", "2026-12-31 00:00", 1)
assert kept(start="2026-12-15 05:56", end="2026-12-18 14:00", reason="1 Right lane closed", severity="lane / one-way")[0].est == 0        # (three days' works: over when they are over)
assert rc.read_day("Riverside County TLMA (as of Dec 18)", "2027-01-02 10:00") == "2026-12-18" and rc.read_day("Caltrans", READ) == "2026-12-18"

# ---- a park that closes by name closes its own road ----
park = gpd.GeoSeries([Point(-83.80, 35.62)], crs=4326).to_crs(UTM).iloc[0]                # (in the Smokies)
far = gpd.GeoSeries([Point(-82.30, 35.60)], crs=4326).to_crs(UTM).iloc[0]                 # (Asheville's side, 80 miles east)
two = shapely.union_all([line(park.x, park.y), line(far.x, far.y, 5000)])
r, _ = kept(source="Great Smoky Mountains NP", road="Rich Mountain Road", start="2026-11-09 23:59", end="2027-04-10 00:00", geometry=two)
assert abs(r.mi - 2000 / 1609.344) < 0.02, r.mi
assert kept(source="Great Smoky Mountains NP", road="Rich Mountain Road", geometry=line(far.x, far.y))[1] == {"another road of the same name": 1}
assert abs(kept(source="Buncombe County", road="Rich Mountain Road", geometry=two)[0].mi - 7000 / 1609.344) < 0.05          # (a list that draws its own line keeps it)
assert abs(kept(source="Great Smoky Mountains NP (as of Dec 1)", geometry=two)[0].mi - 2000 / 1609.344) < 0.02

# ---- the yearly bridge list closes no interstate, a bridge over another road closes nothing ----
nbi = "Bridge closed to all traffic over Pigeon River (National Bridge Inventory, yearly)"
assert kept(source="FHWA National Bridge Inventory", road="I40", reason=nbi)[0] is None and kept(source="FHWA National Bridge Inventory", road="US221(CLOSED)", reason=nbi)[0] is None
assert kept(source="FHWA National Bridge Inventory", road="T-328 CREPS ROAD", reason=nbi)[0] is not None
assert kept(source="SCDOT", road="Interstate 85", reason="Bridge closed to travel over I-26 & I-85")[0] is None and kept(source="SCDOT", road="S-42-52", reason="Bridge closed to travel over Motlow Creek")[0] is not None
# the gates pass as they are
g, out = rc.judged(table([dict(source="Georgia DNR", gate="closed", reason="WMA road closed", geometry=line(280000, 3930000))]), UTM)
assert len(g) == 1 and not out and rc.judged(None, UTM) == (None, {})

# ---- what a way in goes along ----
with tempfile.TemporaryDirectory() as d:
    os.makedirs(f"{d}/shared"); os.makedirs(f"{d}/raw/r1"); os.makedirs(f"{d}/out/r1")
    x, y = 280000.0, 3930000.0
    acc = gpd.GeoDataFrame({"name": ["Smith Creek Road", "Open Forest Road", None], "highway": "track", "cls": ["bike", "graded", "bike"], "fs_id": ["38N86", "12", None], "open_dates": [None, "cars 01/01-12/31", None]},
                           geometry=[LineString([(x, y), (x + 1600, y)]), LineString([(x, y + 1000), (x + 1600, y + 1000)]), LineString([(x + 1600, y), (x + 1700, y)])], crs=UTM)
    acc.to_file(f"{d}/shared/access_roads.gpkg")
    acc = pd.concat([acc, gpd.GeoDataFrame({"name": ["Ingleside Road"], "highway": "secondary", "cls": "bike", "fs_id": "112", "open_dates": None}, geometry=[LineString([(x, y + 6000), (x + 900, y + 6000)])], crs=UTM)])
    acc.to_file(f"{d}/shared/access_roads.gpkg")          # (a state highway the Forest Service's record calls closed: it isn't)
    osm = gpd.GeoDataFrame({"highway": "track", "name": ["Open Forest Road", "Oak Lane"], "access": [None, "private"], "motor_vehicle": ["no", None]},
                           geometry=[LineString([(x, y + 1000), (x + 1600, y + 1000)]), LineString([(x, y + 2000), (x + 800, y + 2000)])], crs=UTM)
    osm.to_file(f"{d}/raw/r1/osm_roads.gpkg")
    cl = table([dict(source="Pennsylvania Game Commission", road="State Game Land 75 gate", gate="closed", in_season=True, geometry=Point(x + 1000, y + 5).buffer(60).exterior),
                dict(source="FHWA National Bridge Inventory", road="T-328 CREPS ROAD", in_season=True, reason=nbi, geometry=Point(x + 5, y + 2000).buffer(60).exterior),
                dict(source="Caltrans", road="SR-2 (East / West)", in_season=True, reason="Emergency Work", geometry=LineString([(x, y + 3000), (x + 900, y + 3000)])),
                dict(source="Caltrans", road="SR-3 (East / West)", in_season=False, reason="Winter closure", geometry=LineString([(x, y + 4000), (x + 900, y + 4000)]))])
    L = W.lines(f"{d}/shared", [f"{d}/raw/r1"], cl, UTM)
    assert "Open Forest Road" not in set(L.name), "the Forest Service's map opens it, whatever OSM's tag"
    assert set(L.name.dropna()) == {"Smith Creek Road", "Oak Lane", "SR-2 (East / West)"}, set(L.name.dropna())
    # a map none of whose closures is counted in July (jackson), one with gates alone, and one without any
    for none in (cl[~cl.in_season], cl.iloc[:1], cl.iloc[:0], None):
        assert set(W.lines(f"{d}/shared", [f"{d}/raw/r1"], none, UTM).name.dropna()) == {"Smith Creek Road", "Oak Lane"} and len(W.gates(none, UTM)) == 2
    # a closed bridge in the words of the list that has it (closedbridges.reason): the state's, the nation's, one over a creek with brackets of its own
    b_ = lambda src, road, words: W.gates(table([dict(source=src, road=road, in_season=True, reason=words, geometry=Point(x, y).buffer(60).exterior)]), UTM)[1]
    assert b_("PennDOT bridge list", "Haines Road", "Bridge closed to all traffic over Delaware Canal (PennDOT bridge list, inspected May 2026)") == ["Closed bridge{}: Haines Road over Delaware Canal (PennDOT bridge list)"]
    assert b_("PennDOT bridge list", "FOLCROFT AVENUE", "Bridge closed to all traffic over Amtrak (Main Line) (PennDOT bridge list, inspected Aug 2025)") == ["Closed bridge{}: Folcroft Avenue over Amtrak (Main Line) (PennDOT bridge list)"]
    assert b_("FHWA National Bridge Inventory", "SKELP LEVEL ROAD", "Bridge closed to all traffic over Nsrc (Track Removed) (national bridge list of 2025, inspected May 2024; no word of the state's own)") == [
        "Closed bridge{}: Skelp Level Road over Nsrc (Track Removed) (national bridge list of 2025)"]
    assert b_("NCDOT bridge list", "SR2802", "Bridge closed to all traffic (NCDOT bridge list)") == ["Closed bridge{}: SR2802 (NCDOT bridge list)"]
    # segments run from the creek toward the car: 0 the first 400 m, 1 on from there; the others one each
    segs = [LineString([(x + 400, y), (x, y)]), LineString([(x + 1700, y), (x + 400, y)]), LineString([(x + 1600, y + 1000), (x, y + 1000)]),
            LineString([(x + 800, y + 2000), (x, y + 2000)]), LineString([(x + 900, y + 3000), (x, y + 3000)]), LineString([(x + 900, y + 4000), (x, y + 4000)])]
    gpd.GeoDataFrame({"seg": range(6), "parent": [-1, 0, -1, -1, -1, -1], "kind": 0, "layer": 0}, geometry=segs, crs=UTM).to_file(f"{d}/out/r1/hike_routes.gpkg", layer="routes")
    pd.DataFrame({"what": "stream", "id": [f"r1:s{k}" for k in range(7)], "seg": [1, 0, 2, 3, 4, 5, -1]}).to_csv(f"{d}/out/r1/hike_route_starts.csv", index=False)
    ways = W.read(f"{d}/out", ["r1"], L, W.gates(cl, UTM), [box(x + 1500, y - 100, x + 1800, y + 100)])
    say = lambda k: W.tail(ways.get(("stream", f"r1:s{k}")), mi)
    assert say(0) == ["Closed to cars on the way: Smith Creek Road 1.0 mi", "Gate 0.6 mi from the start: State Game Land 75 gate (Pennsylvania Game Commission)"], say(0)
    assert say(1) == ["Closed to cars on the way: Smith Creek Road 0.2 mi"], say(1)
    assert say(2) == [] and say(5) == [] and say(6) == [], "an open road, one shut for the winter only (said by its dates) and a start by the road say nothing"
    assert say(3) == ["0.5 mi of the way is a road marked private (OpenStreetMap)", "Closed bridge at the start: T-328 Creps Road over Pigeon River (National Bridge Inventory)"], say(3)
    assert say(4) == ["Closed to cars on the way: SR-2 0.6 mi (Caltrans)"], say(4)
    assert abs(ways[("stream", "r1:s0")]["areas"][0] - 200) < 1 and 0 not in ways[("stream", "r1:s1")]["areas"]
    assert W.ride_words(ways[("stream", "r1:s0")], 1700) == " on a road closed to cars" and W.ride_words(None, 1700) == " on fire roads or bike trails"
    assert W.ride_words(ways[("stream", "r1:s1")], 1700) == ", partly on a road closed to cars", W.ride_words(ways[("stream", "r1:s1")], 1700)
    # the season of the road a way in starts from; none where a road open all year is as near
    sea = gpd.GeoDataFrame({"name": ["Forest Road 3N17", "Any Road", "Yearlong Road"], "cls": "graded", "open_dates": ["cars 04/01-12/15", None, "cars 01/01-12/31"]},
                           geometry=[LineString([(x, y), (x + 500, y)]), LineString([(x + 500, y - 300), (x + 500, y + 300)]), LineString([(x, y + 900), (x + 500, y + 900)])], crs=UTM)
    ll = gpd.GeoSeries([Point(x + 100, y + 2), Point(x + 500, y), Point(x + 100, y + 900), Point(x + 100, y + 5000)], crs=UTM).to_crs(4326)
    got = W.start_seasons(ll.y.values, ll.x.values, sea, UTM)
    assert got[1:] == [None] * 3 and got[0]["t"] == "Forest Road 3N17, where the way in starts, is open to cars Apr 1 to Dec 15 only." and got[0]["y"] == ["12-16", "03-31"], got
assert W.road_season("FR 12", "cars 01/01-01/15,04/01-05/16,10/01-12/31")["y"] == ["01-16", "03-31", "05-17", "09-30"]
assert W.road_season("FR 12", "cars 09/01-02/29")["y"] == ["03-01", "08-31"] and W.road_season("FR 12", "cars 01/01-12/31") is None and W.road_season("FR 12", None) is None
assert "ask the forest" in W.road_season("FR 12", "cars 01/01-01/02")["t"]

# one road under two spellings is told once; two roads of like names, and one road by two agencies, are not
two_ = lambda *r: W.tail(dict(roads=list(r)), mi)[0]
assert two_(("Round Mt Road", "Forest Service", None, 2, 2250), ("Round Mountain Road", "OpenStreetMap", None, 3, 1290)) == "Closed to cars on the way: Round Mt Road 2.2 mi", two_(("Round Mt Road", "Forest Service", None, 2, 2250), ("Round Mountain Road", "OpenStreetMap", None, 3, 1290))
assert two_(("FR 712", "Forest Service", None, 2, 1700), ("FR 715", "Forest Service", None, 2, 1700)).count("1.1 mi") == 2
assert two_(("Blue Ridge Parkway, milepost 367.6\u2013375.7", "Blue Ridge Parkway (NPS)", "x", 0, 900)) == "Closed to cars on the way: Blue Ridge Parkway 0.6 mi (Blue Ridge Parkway)"

# a seasonal gate from a page the project holds a copy of (fspages.py): said with that day, and not at all where the vehicle map has the road's season
import datetime as dt_
held_ = table([dict(source="National Forests in North Carolina (as of Dec 17, 2026)", road="Deep Gap (FS 71)", gate="season", in_season=False, reason="Seasonal closure January 2nd - April 1st", geometry=LineString([(x, y), (x + 900, y)]))])
p_ = gpd.GeoSeries([Point(x + 100, y)], crs=UTM).to_crs(4326)
now_ = dt_.datetime(2026, 12, 30, 3)
one = W.start_gates(p_.y.values, p_.x.values, held_, UTM, now_, seasons=[None])[0]
assert one["d"] == "Dec 17, 2026" and one["y"] == ["01-02", "04-01"] and one["s"] == "National Forests in North Carolina", one
assert W.start_gates(p_.y.values, p_.x.values, held_, UTM, now_, seasons=[{"t": "open to cars Apr 1 to Dec 31 only"}]) == [None]
assert W.start_gates(p_.y.values, p_.x.values, held_.assign(source="Oregon Department of Forestry"), UTM, now_, seasons=[{"t": "s"}])[0]["d"] == "Dec 30, 2026"      # (a list read today says its own word)

# ---- the drive's closures of today, from 09_drive.py's note, by their dates ----
now = dt.datetime(2026, 12, 19, 1, 41)
cl = pd.DataFrame([dict(source="Grand Teton NP", road="Teton Park Road", note="Teton Park Road closed for winter until Apr 30", reason="closed November 1 to April 30 from Taggart Lake", end=""),
                   dict(source="Blue Ridge Parkway (NPS)", road="Blue Ridge Parkway, milepost 443–455.7", note="Blue Ridge Parkway, milepost 443–455.7 closed (weather)", reason="Closed · Weather closure", end=""),
                   dict(source="LA County DPW", road="Chaney Tr", note="Chaney Tr closed until Dec 31", reason="Fire", end="2026-12-31 00:00"),
                   dict(source="Mono County", road="Upper Rock Creek Road", note="Upper Rock Creek Road closed for the season", reason="", end="")])
a, b = W.drive_notes("Teton Park Road closed for winter until Apr 30; Blue Ridge Parkway, milepost 443–455.7 closed (weather) (as of Dec 19)", cl, now)
assert a["t"] == "On the way by car: Teton Park Road is closed for the winter until Apr 30." and a["z"] == "2027-04-30" and a["e"].startswith("On the way by car: Teton Park Road was to open Apr 30.") and a["u"].endswith("roads.htm"), a
assert "was closed for weather on Dec 19" in b["t"] and "z" not in b, b
assert W.drive_notes("Lincoln Gap Road closed for winter until Apr 30 (as of Dec 19)", cl, now)[0]["t"].startswith("On the way by car: Lincoln Gap Road is closed for the winter")       # (09 names a road as the map does)
assert "gives no day" in W.drive_notes("Upper Rock Creek Road closed for the season (as of Dec 19)", cl, now)[0]["t"]
assert W.drive_notes("US 441 closed until Dec 23 (as of Dec 19)", cl, now) == [] and W.drive_notes(None, cl, now) == []                       # (a closure left out says nothing)
assert W.undated("Teton Park Road closed for winter until Apr 30 (as of Dec 19) · Penland is closed (NCWRC)") == "Penland is closed (NCWRC)"
assert W.undated("Avery Creek Road is closed January 2nd to April 1st (National Forests in North Carolina)") is None and W.undated("X (as of Dec 19)") is None
assert "on the lists we could read on Dec 17" in W.asof(dict(feeds=9, closures=0), now.replace(day=17)) and "as of Dec 17" in W.asof(dict(feeds=9, closures=3), now.replace(day=17)) and "no list" in W.asof(dict(feeds=0), now)

# ---- the page, on two days ----
if shutil.which("osascript"):
    js = open(os.path.join(HERE, "..", "scripts", "map_places.js"), encoding="utf-8").read()
    D = dict(lbl=dict(orders=[a, dict(t="FR 3N17 is open to cars Apr 1 to Dec 15 only.", s="Forest Service", k="care", y=["12-16", "03-31"]), dict(t="Three times a year.", s="X", k="care", y=["01-16", "03-31", "05-17", "09-30"])]))
    C = dict(works=dict(severity="lane / one-way", start="2026-12-15 05:56", end="2027-01-04 14:00", est=0, read="2026-12-18"), chaney=dict(road="Chaney Tr", severity="full closure", start="2026-01-01 00:00", end="2026-12-31 00:00", est=1, read="2026-12-18", source="LA County DPW", u="https://dpw.lacounty.gov/roadclosures/", reason="Fire", mi=1.41),
             inyo=dict(severity="full closure", start="", end="", read="2026-12-18"), sr39=dict(severity="full closure", start="2012-11-14 05:01", end="", est=0, read="2026-12-18"), brp=dict(road="Parkway", severity="full closure", start="", end="", wx=1, read="2026-12-17", mi=16.36, cut=1))
    run = 'var window = globalThis; window.PLACES_DAY = "%s"; ' + js + "\nconst D = " + json.dumps(D) + ", C = " + json.dumps(C) + """, P = placeSay;
    JSON.stringify({way: P.wayLines({wn: "0,1"}, D), two: P.wayLines({wn: "2"}, D), none: P.wayLines({}, D), when: Object.fromEntries(Object.entries(C).map(([k, c]) => [k, P.closureWhen(c)])),
      card: P.closureCard(C.chaney), brp: P.closureCard(C.brp), roads: P.wayRoads("Drive 5 min → bike 9 min on a road closed to cars → hike 2 min · Closed to cars on the way: Smith Creek Road 1.6 mi · Gate at the start: X · ⚠ Y closed (as of Dec 1)"),
      eaton: P.areaCard({Agency: "U.S. Forest Service", Closure_Date: "January 2026"}), left: P.closuresLeft({flat: 3, unread: ["Clark County, WA"], unplaced: ["Rend Trail: closed <b>until</b> 2027 (NPS)"]}, "Dec 30"),
      nothing: [P.closuresLeft(null), P.closuresLeft(undefined, "Dec 30")]})"""
    ask = lambda day: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", run % day], capture_output=True, text=True, timeout=60).stdout)
    p, q = ask("2026-12-30"), ask("2027-05-20")
    assert p["way"].count('class="way shut care"') == 2 and "is closed for the winter until Apr 30" in p["way"] and "read Dec 19, 2026" in p["way"], p["way"]
    assert "was to open Apr 30" in q["way"] and q["way"].count('class="way shut off"') == 2 and "is closed for the winter" not in q["way"], q["way"]
    assert 'shut off"' in p["two"] and 'shut care"' in q["two"] and p["none"] == ""
    assert p["when"]["works"] == "Since Dec 15, until Jan 4" and q["when"]["works"].startswith("Over since"), (p["when"], q["when"])
    assert p["when"]["chaney"].startswith("Closed since Jan 1") and "until Dec 31 as planned" in p["when"]["chaney"] and q["when"]["chaney"].startswith("Was to end Dec 31") and "Look it up" in q["when"]["chaney"], (p["when"], q["when"])
    assert p["when"]["sr39"] == "Closed since Nov 14, 2012; still so on Dec 18, no end given" and p["when"]["brp"].startswith("Closed for weather when read, Dec 17"), p["when"]
    assert p["when"]["inyo"] == "Closed when its list was read, Dec 18, no end given", p["when"]["inyo"]
    assert "dpw.lacounty.gov" in p["card"] and "read Dec 18" in p["card"] and "1.4 mi" in p["card"] and "the map shows the part inside its edge" in p["brp"] and "16 mi in all" in p["brp"], p["card"]
    assert "3 closures in flat country" in p["left"] and "Not read on Dec 30: Clark County, WA; anything drawn from it is older" in p["left"] and "1 more on the lists, no place found for it on this map" in p["left"] and "&lt;b&gt;" in p["left"], p["left"]
    assert p["nothing"] == ["", ""]
    assert p["roads"].count("way-note") == 2 and "⚠" not in p["roads"] and "January 2026" in p["eaton"]
print("ok")
