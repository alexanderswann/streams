"""The roads a car uses in mid-July (drivenet.py), for the ways in and the drives: not a road our own layer has as closed to cars, not one on land closed to
the public, with the forest roads kept up for cars, joined to the rest; no way in starts on a private service road. And 09_drive.py on a small made-up map:
which way it drives, and what it says of it. No network. Run: .venv/bin/python tests/test_drive_net.py"""
import gzip, json, os, subprocess, sys, tempfile
import geopandas as gpd, numpy as np, pandas as pd, shapely
from shapely.geometry import LineString, Point, box, mapping
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import closedwaters, drivenet as D

CRS = 26910
X, Y = 560000, 5000000
line = lambda *c: LineString([(X + x, Y + y) for x, y in c])
road = lambda g, highway="unclassified", name=None, access=None, motor_vehicle=None: dict(highway=highway, name=name, access=access, motor_vehicle=motor_vehicle, geometry=g)
fact = lambda g, **k: {**dict.fromkeys(D.FACTS), "source": "OSM", "drawn": True, "highway": "track", "car": "yes", "cls": "graded", "geometry": g} | k

MAIN, SPUR = line(*[(x, 0) for x in range(0, 10001, 500)]), line((5000, 0), (5000, 3000))
roads = gpd.GeoDataFrame([
    road(MAIN, "secondary", "Main Road"),
    road(SPUR, "track", "Good Forest Road"),                                # level 3: driven
    road(line((10000, 0), (10000, 2000)), "track", "Rough Road"),           # level 2: not
    road(line((0, 0), (0, 2000)), "unclassified", "Gated Road"),            # closed by the Forest Service
    road(line((3000, 9000), (4000, 9000)), "track", "Far Road"),            # level 3, but it meets no road
    road(line((8000, 0), (8000, 900)), "service"),                          # a driveway
    road(line((7000, 0), (7000, 400)), "service"), road(line((7000, 400), (7300, 400)), "service"), road(line((7000, 400), (6700, 400)), "service"),   # ... to a lot, and beside it
    road(line((2000, 0), (2000, 900)), "service", access="permissive"), road(line((2500, 0), (2500, 900)), "service", "Church Lane"),
    road(line((9000, 0), (9000, 900)), "service"),                          # on public land
    road(line((-9000, 0), (-8000, 0)), "unclassified", "City Water Road"), road(line((0, 0), (-9500, 0)), "secondary", "Highway 9"),        # through closed land
    road(line((1000, 0), (1000, 900)), "residential", "Private Way", "private")], crs=CRS)
facts = gpd.GeoDataFrame([
    fact(SPUR, name="Good Forest Road", fs_id="33", fs_level=3.0, say="Good Forest Road is open to cars May 1 to November 30"),
    fact(line((10000, 0), (10000, 2000)), name="Rough Road", fs_id="22", fs_level=2.0, cls="high_clearance"),
    fact(line((0, 0), (0, 2000)), name="Gated Road", highway="unclassified", fs_id="11", car="no", cls="bike", why="closed to the public by the Forest Service"),
    fact(line((3000, 9000), (4000, 9000)), name="Far Road", fs_id="34", fs_level=3.0),
    fact(line((4030, 35), (4000, 1500)), name="USFS road 35", highway=None, fs_id="35", fs_level=4.0, source="USFS records only"),        # drawn from 115 ft beside the road
    fact(line((6000, 45), (6000, 1500)), name="USFS road 36", highway=None, fs_id="36", fs_level=2.0, cls="high_clearance", source="USFS records only")], crs=CRS)
with tempfile.TemporaryDirectory() as d:
    shared = f"{d}/shared"; os.makedirs(f"{shared}/netcache")
    facts.to_file(f"{shared}/road_facts.gpkg")
    pub = dict(type="Feature", properties=dict(Own_Type="FED", FeatClass="Fee"), geometry=mapping(box(X + 8800, Y - 500, X + 9800, Y + 2000)))
    base = dict(type="Feature", properties=dict(FeatClass="Fee", Own_Type="FED", Mang_Name="DOD", Des_Tp="MIL", Pub_Access="XA", Unit_Nm="Camp Nine"),
                geometry=mapping(box(X - 9400, Y - 3000, X - 7000, Y + 3000)))
    with gzip.open(f"{shared}/netcache/land-x.json.gz", "wt") as f:
        line_ = dict(type="Feature", properties=dict(Own_Type="FED", FeatClass="Proclamation", Pub_Access="XA"), geometry=mapping(box(X - 50, Y - 500, X + 9800, Y + 2000)))
        json.dump({"fetched": "2026-12-01T00:00:00", "what": "PAD-US land", "data": [pub, base, line_]}, f)
    lots = [Point(X + 7290, Y + 430)]
    r, out = D.build(roads, shared, CRS, lots=lots, quiet=True)
    by = lambda n: r[r["name"].eq(n)]
    assert set(r["name"].dropna()) == {"Main Road", "Good Forest Road", "Church Lane", "Highway 9", "USFS road 35"}, sorted(r["name"].dropna())
    assert by("Good Forest Road").iloc[0][["added", "kmh"]].tolist() == [True, 32.0] and "May 1" in by("Good Forest Road").say.iloc[0] and pd.isna(by("Main Road").kmh.iloc[0])
    assert dict(zip(out["name"], out.why)) == {"Gated Road": "closed to the public by the Forest Service", "Private Way": None, "Far Road": "a forest road that meets no road a car can use",
                                                "City Water Road": D.SHUT_LAND}, dict(zip(out["name"], out.why))
    assert dict(zip(out["name"], out.ride)) == {"Gated Road": True, "Private Way": False, "Far Road": True, "City Water Road": False}
    # the forest road only its own record has is led to the main road, which gets a vertex there: one connected piece
    assert len(np.unique(D.pieces(r.geometry.values))) == 1
    g35 = by("USFS road 35").geometry.iloc[0]
    assert g35.coords[0] == (X + 4030, Y) and (X + 4030, Y) in by("Main Road").geometry.iloc[0].coords, list(g35.coords)
    # a driveway, and the branch beside the way to the lot, start nothing; the way to the lot, a named or opened one, one on public land do
    svc = r[r.highway.eq("service")]
    assert [(round(g.coords[-1][0] - X), bool(q)) for g, q in zip(svc.geometry, svc.doubt)] == [(8000, True), (7000, False), (7300, False), (6700, True), (2000, False), (2500, False), (9000, False)]
    # a road a state's list calls private: no way in starts there, though a drive to a public place beyond may take it at its pace; nor a town road's own list-less neighbour
    facts3 = pd.concat([facts, gpd.GeoDataFrame([fact(roads.geometry[10], name="Church Lane", highway="service", whose="private"), fact(roads.geometry[13], name="Highway 9", highway="secondary", whose="private")], crs=CRS)])
    facts3.to_file(f"{shared}/road_facts.gpkg")
    r3 = D.build(roads, shared, CRS, lots=lots, quiet=True)[0].set_index("name")
    assert r3.loc["Church Lane", ["doubt", "slow"]].tolist() == [True, False] and not r3.doubt["Highway 9"]
    # an ordinary road that is rough dirt: driven, and said; with the switch off it is ridden
    facts2 = pd.concat([facts, gpd.GeoDataFrame([fact(roads.geometry[13], highway="secondary", name="Highway 9", fs_level=2.0, cls="high_clearance")], crs=CRS)])
    facts2.to_file(f"{shared}/road_facts.gpkg")
    assert D.build(roads, shared, CRS, quiet=True)[0].set_index("name").rough["Highway 9"]
    D.ROUGH_DRIVEN = False
    r2, out2 = D.build(roads, shared, CRS, quiet=True)
    assert "Highway 9" not in set(r2["name"]) and out2.set_index("name").ride["Highway 9"] and "Main Road" in set(r2["name"])
    D.ROUGH_DRIVEN = True
    # a private road isn't ridden because the Forest Service's record closes it too (a ski resort's service road at Teton Village); one gated by a tag for all is
    resort = pd.concat([roads, gpd.GeoDataFrame([road(line((0, -3000), (900, -3000)), "service", "Resort Way", motor_vehicle="private"), road(line((0, -4000), (900, -4000)), "service", "Lift Road", "private"),
                                                 road(line((0, -5000), (900, -5000)), "service", "Dam Road", motor_vehicle="no")], crs=CRS)], ignore_index=True)
    pd.concat([facts, gpd.GeoDataFrame([fact(g, name=n, highway="service", car="no", cls="bike", why="closed to the public by the Forest Service")
                                        for n, g in zip(("Resort Way", "Lift Road", "Dam Road"), resort.geometry[-3:])], crs=CRS)]).to_file(f"{shared}/road_facts.gpkg")
    rides = D.build(resort, shared, CRS, quiet=True)[1].set_index("name").ride
    assert not rides["Resort Way"] and not rides["Lift Road"] and rides["Dam Road"]
    # a listed site on a closed road, far from an open one: no way in starts there; beside an open one, or off any road, it does
    shut_ = gpd.GeoDataFrame(dict(why=["closed to the public by the Forest Service", None]), geometry=[line((0, 0), (900, 0)), line((0, 5000), (900, 5000))], crs=CRS)
    open1 = gpd.GeoDataFrame(geometry=[line((900, 0), (900, 900))], crs=CRS)
    at_ = [shapely.Point(X + x[0], Y + x[1]) for x in ((100, 1), (850, 1), (100, 60), (100, 5001))]
    assert D.site_shut(at_, shut_, open1).tolist() == [True, False, False, False]
    assert D.site_shut(at_, shut_, open1.iloc[:0]).tolist() == [True, True, False, False] and not D.site_shut(at_, shut_.iloc[:0], open1).any()
    # a road its town gave up, or a list has as private: a street of it isn't ridden, a fire road is (08_hike.py flags it); nothing is ridden on closed land
    towns = pd.concat([roads, gpd.GeoDataFrame([road(line((0, -6000), (900, -6000)), "residential", "Old Town Road"), road(line((0, -7000), (900, -7000)), "track", "Mill Road"),
                                                road(line((0, -8000), (900, -8000)), "unclassified", "Range Road"), road(line((0, -9000), (900, -9000)), "residential", "Legal Trail 3")], crs=CRS)], ignore_index=True)
    pd.concat([facts, gpd.GeoDataFrame([fact(g, name=n, highway=h, car="no", cls=c, why="x", whose=w) for (n, h, c, w), g in zip(
        (("Old Town Road", "residential", "bike", "private"), ("Mill Road", "track", "bike", "private"), ("Range Road", "unclassified", "closed", None), ("Legal Trail 3", "residential", "bike", None)),
        towns.geometry[-4:])], crs=CRS)]).to_file(f"{shared}/road_facts.gpkg")
    assert D.build(towns, shared, CRS, quiet=True)[1].set_index("name").ride[["Old Town Road", "Mill Road", "Range Road", "Legal Trail 3"]].tolist() == [False, True, False, True]
    # without 02e's facts (a road layer from before): OpenStreetMap's tags alone, as it was, and a note
    os.rename(f"{shared}/road_facts.gpkg", f"{d}/kept.gpkg")
    r0, out0 = D.build(roads, shared, CRS, lots=lots, quiet=True)
    assert {"Gated Road", "Main Road"} <= set(r0["name"].dropna()) and "Good Forest Road" not in set(r0["name"].dropna()) and "Private Way" not in set(r0["name"].dropna())
    # ... nor PAD-US: no service road is called private
    os.remove(f"{shared}/netcache/land-x.json.gz")
    assert not D.build(roads, shared, CRS, quiet=True)[0].doubt.any()

# the same road in two files, though one cut it in two; not one that only meets it
A = [line((0, 0), (100, 0), (200, 50)), line((200, 50), (300, 50)), line((0, 0), (0, 100))]
assert D.attach([line((0, 0), (100, 0), (200, 50), (300, 50)), line((0, 0), (-100, 0)), line((0, 100), (0, 0))], A).tolist() == [0, -1, 2]
assert D.attach([], A).tolist() == [] and D.attach(A, []).tolist() == [-1] * 3
row = [x and x["t"][:16] for x in D.land_rows(gpd.GeoDataFrame({"highway": ["track", "tertiary", "track"]}, geometry=[line((100, 100), (200, 100)), line((100, 100), (200, 100)), line((900, 0), (950, 0))], crs=CRS),
                                              [(dict(t="Closed to the public: x"), box(X, Y, X + 500, Y + 500), 12)])]
assert row == ["Closed to the pu", None, None], row

# what a drive asks: home 0 - 1 - 2 - 3 - 4, and 5 off 1; the legs to 1 and 3 on roads with a season (3's the same as 4's), 2 mi of rough dirt to 3
pred, say = np.array([-1, 0, 1, 2, 3, 1]), np.array([0, 1, 0, 2, 2, 0])
km, rough, at = D.down(np.array([0.0, 5, 9, 12, 20, 6]), pred, np.array([0, 4.0, 3, 2, 1, 1]), np.array([0, 0, 0, 2.0, 0, 0]), say)
says = ["A Road is closed November to May", "B Road is open to cars May 1 to November 30"]
assert km.tolist() == [0, 4, 7, 9, 10, 5] and rough.tolist() == [0, 0, 0, 2, 2, 0]
tell = lambda j: D.on_the_way(j, pred, say, at, says, rough[j])
assert tell(4) == f"{says[1]} \u00b7 {says[0]} \u00b7 2.0 mi of the drive is rough dirt, high clearance advised" and tell(5) == tell(2) == says[0] and tell(0) == "", [tell(j) for j in range(6)]
assert D._one_each(["G Road is open to cars May 1 to November 30", "X is closed November to May", "G Road is open to cars June 1 to November 30"]) == ["G Road is open to cars June 1 to November 30", "X is closed November to May"]
assert [D._days(x) for x in ("A is open to cars May 1 to November 30", "A is closed November to March", "A is open in summer only", "A is open to cars September 1 to the end of February")] == [214, 214, 200, 182]
# a road redrawn between the two downloads is the same road; a bike path beside it, or a street of another name, isn't it
old = gpd.GeoDataFrame([road(line((0, 0), (500, 0), (1000, 0)), "residential", "Shelburne Drive"), road(line((0, 100), (900, 100)), "tertiary", "Kessler Mill Road"),
                        road(line((0, 200), (900, 200)), "residential", "Oak Lane"), road(line((0, 300), (900, 300)), "service"), road(line((0, 400), (900, 400)), "track")], crs=CRS)
new = gpd.GeoDataFrame([fact(line((3, 6), (250, 8), (700, -5), (1004, 2)), name="Shelburne Drive", highway="residential"), fact(line((0, 104), (900, 104)), name="Greenway", highway="cycleway"),
                        fact(line((0, 204), (900, 204)), name="Elm Lane", highway="residential"), fact(line((0, 305), (200, 305)), highway="service"),
                        fact(line((0, 404), (900, 404)), name="USFS road 77", highway="track")], crs=CRS)
none = D.attach(old.geometry.values, new.geometry.values)
assert none.tolist() == [-1] * 5 and D.redrawn(old, new, none).tolist() == [0, -1, -1, -1, 4]
assert D.redrawn(old, new, np.array([-1, 0, -1, -1, -1])).tolist() == [-1, 0, -1, -1, 4]          # one another road took already is that road's
# an agency's site 300 m past the end of the lane drawn to it: its lane, public; not one another road is nearer to, and not for just any lot
lane = gpd.GeoDataFrame([road(line((0, 0), (1000, 0), (3000, 0), (5000, 0)), "tertiary", "Main Road"), road(line((1000, 0), (1000, 400)), "service"), road(line((3000, 0), (3000, 400)), "service")], crs=CRS)
site = [shapely.Point(X + 1000, Y + 700), shapely.Point(X + 3300, Y + 100)]
assert D.doubtful(lane, [], []).tolist() == [False, True, True] and D.doubtful(lane, [], [], site).tolist() == [False, False, True] and D.doubtful(lane, [], site).tolist() == [False, True, True]
# ---- the road a start stands on ----
S = lambda *c: np.array([[X + a, Y + b, X + e, Y + f] for a, b, e, f in c], float)
seg = S((0, 0, 2000, 0), (900, -25, 1000, -25), (0, 300, 2000, 300), (0, 40, 2000, 40), (1500, 0, 1500, 8))       # a long highway, a lane over the creek, a far road, a freeway, a drive
no, last = np.array([0, 0, 0, 1, 0], bool), np.array([0, 0, 0, 0, 1], bool)
creek = [line((-100, -12), (3000, -12))]
P = lambda *c: np.array([(X + a, Y + b) for a, b in c], float)
row, share, off = D.own_road(P((950, 1), (950, -22), (500, 45), (1500, 9), (500, 700), (500, 900)), seg, no, last)
assert row.tolist() == [0, 1, 0, 0, 2, -1] and abs(share[0] - 0.475) < 1e-9 and off[:2].round().tolist() == [1, 3], (row, share, off)      # by the line, not its vertex; never the freeway
row, _, _ = D.own_road(P((950, 1), (950, 60), (1500, 25)), S((900, -25, 1000, -25), (1400, 60, 1600, 60)), np.zeros(2, bool), np.zeros(2, bool), creek)
assert row.tolist() == [0, 0, 1], row                                                   # nothing but over the creek: the nearest all the same
seg2 = S((900, -25, 1000, -25), (900, 200, 1000, 200))
two = lambda ways=(): D.own_road(P((950, 20)), seg2, np.zeros(2, bool), np.zeros(2, bool), creek, ways)[0].tolist()
assert two() == [1] and two([line((980, -40), (980, 40))]) == [0] and two([line((1100, -40), (1100, 40))]) == [1] and two([line((0, 5), (2000, 5))]) == [1]      # over the creek only by a bridge near by
lake = D.barriers(lakes=[shapely.box(X, Y, X + 400, Y + 400)])
assert D.crossed(np.array([line((-50, 200), (450, 200)), line((10, 200), (-60, 200)), line((-50, -50), (450, -50))]), lake, ()).tolist() == [True, False, False]
fw = gpd.GeoDataFrame([road(line((0, 0), (9, 0)), "motorway"), road(line((0, 0), (9, 0)), "trunk")], crs=CRS)
assert len(D.barriers(roads=fw)) == 1
assert D.unwaded(pd.DataFrame(dict(area_km2=[2.0, 70.0, 3.0], river_km2=[None, None, 900.0]))).tolist() == [False, True, True]
# ... and the two banks of a river are two places to park, one bank's starts one; a bridge makes them one
xy = P((0, 0), (0, 5), (100, -60), (100, -60), (0, 0), (5000, 0))
sq = np.array(["a", "a", "a", "a", "a", "b"])
assert D.start_places(xy, sq, creek, ()).tolist() == [0, 0, 2, 2, 0, 5] and D.start_places(xy, sq, creek, [line((50, -90), (50, 90))]).tolist() == [0, 0, 0, 0, 0, 5]
# what a drive asks: a private service road's miles, said
assert D.on_the_way(0, [-1], [0], [-1], [], 0, 6.78) == "6.8 mi of the drive is on unnamed service roads that may be private or gated, timed at walking pace"
# a road a state's list calls private is open to a way in where the public gets to a trailhead over it: the whole way there, not a side road, not a long road
# whose lower end the trail starts by, and not where a public road goes there too
_r = gpd.GeoDataFrame(dict(highway=["secondary", "unclassified", "unclassified", "residential", "unclassified", "unclassified", "unclassified"],
                           geometry=[line((0, 0), (100, 0), (500, 0), (800, 0), (900, 0), (1000, 0)), line((100, 0), (100, 900)), line((100, 900), (100, 2000)), line((100, 900), (900, 900)),
                                     line((500, 0), (500, -200), (500, -5000)), line((800, 0), (800, -300)), line((900, 0), (900, -350), (800, -300))]), crs=32610)
_w = np.array([False, True, False, True, True, True, False])
_h = [Point(X + 105, Y + 1990), Point(X + 495, Y - 200), Point(X + 800, Y - 302)]
assert D.led(_r, _w, _h).tolist() == [False, True, False, False, False, False, False], D.led(_r, _w, _h)
assert not D.led(_r, _w, []).any() and not D.led(_r, _w & False, _h).any()
# two public records contradict each other (Upper Michigan Road, 2026-12-30): a state's list closes the one way to a road another agency opens to cars. That way is
# driven, the shortest one; not where the road is reached anyway, or goes on beyond the map; not for a dead end nobody lists as open; not an agency's own closing
_n = [("Main", "secondary", ((0, 0), (1000, 0), (3000, 0), (5000, 0), (7000, 0), (9000, 0))), ("Trail East", "residential", ((1000, 0), (1000, 900))), ("Trail Mid", "track", ((1000, 900), (1000, 1000))),
      ("Forest Road 35", "residential", ((1000, 1000), (1000, 1500), (1000, 2500))), ("Trail West", "residential", ((0, 0), (-900, 1500), (1000, 2500))),       # its longer way in
      ("Trail Three", "residential", ((3000, 0), (3000, 900))), ("Forest Road 36", "residential", ((3000, 900), (3000, 2000))), ("Town Road", "residential", ((3000, 2000), (5000, 0))),
      ("Trail Five", "residential", ((5000, 0), (5000, -900))), ("Nobody's Road", "residential", ((5000, -900), (5000, -2000))),
      ("Gate Seven", "residential", ((7000, 0), (7000, 900))), ("Game Road", "residential", ((7000, 900), (7000, 2000))),
      ("Trail Nine", "residential", ((9000, 0), (9000, 900))), ("Forest Road 39", "residential", ((9000, 900), (9000, 19990)))]
_s = gpd.GeoDataFrame([road(line(*g), h, n) for n, h, g in _n], crs=CRS)
_f = gpd.GeoDataFrame([fact(line(*g), name=n, highway=h, car="no" if n.startswith(("Trail", "Gate")) else "yes") for n, h, g in _n if n != "Main"], crs=CRS)
_on, _ow = _f["name"].str.startswith(("Trail", "Gate")), np.where(_f["name"].str.startswith("Forest"), "the Forest Service", "the Game Commission")
_by = np.where(_f["name"].str.startswith("Trail"), "the state", "the Game Commission")
with tempfile.TemporaryDirectory() as d:
    ask = lambda only=_on, op=_f["name"].str.startswith(("Forest", "Game")): sorted((_f["name"].iloc[i], _f["name"].iloc[j]) for i, j in D.hung(_s, _f, only, _by, op, _ow, d, CRS, box(X - 5000, Y - 5000, X + 20000, Y + 20000)))
    assert ask() == [("Trail East", "Forest Road 35"), ("Trail Mid", "Forest Road 35")], ask()
    assert ask(_on & ~_f["name"].eq("Trail East")) == [("Trail West", "Forest Road 35")]                       # that way closed by something else too: the other one
    assert ask(_on & False) == [] and ask(op=_on & False) == []
    _by[_f["name"].eq("Gate Seven")] = "the state"
    assert ("Gate Seven", "Game Road") in ask()                                                              # another agency's gate before the Game Commission's open road
    _f.loc[_f["name"].isin(["Trail East", "Trail Mid"]), ["car", "contested"]] = "yes", "the Forest Service"
    r_ = D.build(_s, d, CRS, quiet=True, f=_f)[0].set_index("name")
    assert r_.contested["Trail East"] == "the Forest Service" and pd.isna(r_.contested["Forest Road 35"]) and "Trail West" not in r_.index and not r_.doubt["Trail East"]
assert D.on_the_way(0, [-1], [0], [-1], [], 0, 0, 0, 1.97, "the Forest Service") == ("2.0 mi of the drive is on a road that the state's list has as not for cars. It is driven here "
                                                                                    "because the Forest Service opens the road beyond it to cars: check before you drive it")
print("test_drive_net: OK")
