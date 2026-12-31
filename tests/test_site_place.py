"""Where a station stands and what it may speak for (siteplace.py, watertemp.py with SUMMERS on): the findings of the review of
2026-12-29, each on a made-up spot like the real one."""
import os, sys, tempfile
SCR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCR)
os.environ.update(BUILD_STAMP="off", WATER_SUMMERS="normal", NET_FAIL="1")
os.environ.setdefault("AREA", "ne_ct")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import siteplace as sp

nan = float("nan")
pick = lambda name, *c, printed=nan: (lambda i, why: (c[i][2] if i >= 0 else None, why))(*sp.choose(name, *map(list, zip(*c)), printed))
RIVER, RILL = (2, 4450.0, "Schuylkill River"), (127, 3.9, None)
# a creek's thermometer beside the river it runs into never takes the river (Port Kennedy Run, Thornton Brook, Grants Brook)
assert pick("PORT KENNEDY RUN", RIVER, RILL) == (None, "its name is another creek's")
assert pick("PORT KENNEDY RUN", RIVER, (30, 3.9, None)) == (None, "an unnamed reach")
assert sp.choose("PORT KENNEDY RUN", [2, 30], [4450.0, 3.9], ["Schuylkill River", None])[0] == 1
assert pick("CTDEEP-17479", (2, 2.1, "Thornton Brook"), (122, 196.0, "Hop River")) == ("Thornton Brook", "its place")
assert sp.choose("CTVOLMON-Grants Brook 20191", [62, 2], [78.0, 1.1], ["Mount Hope River", None])[0] == 1
# as near to one creek as to another: nothing; a named creek a little farther than an unnamed rill isn't sure either, nearer it is
assert pick("Rt. 646 Bridge", (8, 10.0, "Walker Creek"), (17, 444.0, "Pigg River"))[0] is None
assert pick("CTDEEP-14278", (21, 108.0, "Little River"), (30, 2.0, None)) == ("Little River", "its place")
# the four causes of the live score's list of 82
assert pick("UNT/Otter Creek RM 2.81", (0, 15.0, "Otter Creek"), (25, 4.0, None)) == (None, "a tributary, by its name")
assert pick("WAR BRANCH TRIBUTARY NEAR TENTH LEGION, VA", (5, 37.0, "War Branch")) == (None, "a tributary that isn't drawn")
assert pick("LACEY SPRING ABOVE SMITH CREEK AT LACEY SPRING, VA", (3, 132.0, "Smith Creek"))[0] is None
assert sp.choose("Jack-O-Lantern Branch above Gills Creek", [3, 11], [76.0, 2.4], ["Gills Creek", None])[0] == 1
assert sp.code_of(["21VASWCB-1BHDY001.00"]) == "1BHDY" and sp.code_of(["USGS-01"]) is None
assert sp.codes(["1BHDY"] * 4, ["Honey Run", "Honey Run", "Honey Run", "Line Run"]) == {"1BHDY": "Honey Run"}
st = pd.DataFrame([("21PA_WQX-WQN0282", 40.6, -77.6), ("CBP_WQX-WQN0282", 41.1, -77.0), ("21PA_WQX-WQN0300", 40.0, -76.0), ("CBP_WQX-WQN0300", 40.001, -76.0)],
                  columns=["id", "lat", "lon"])
assert sp.copies(st) == {"CBP_WQX-WQN0282"}
# names: the same creek written another way stands; a landmark, a road and another fork don't
own = lambda name, water: sp.role(water, sp.says(name))
assert own("W BR CHESTER C AT IVY MILLS, PA", "West Branch Chester Creek") == "own" and own("North Fork of Stony Creek (lower)", "North Fork Stony Creek") == "own"
assert own("Naaman Creek South Branch @ Marsh Rd.", "South Branch Naaman Creek") == "own" and own("SF AMERICAN R NR LOTUS CA", "South Fork American River") == "own"
assert own("RIDEM-Kelly Brook - Falls River Rd", "Kelley Brook") == "like" and own("Thorney Creek south of Dunmore, W.Va.", "Thorny Creek") == "like"
assert own("Little Stony Creek near Cascades", "Stony Creek") == "" and own("NORTH RIVER ROAD BRIDGE", "North River") == ""
assert own("Back Creek above confluence with Middle River", "Middle River") == "not" and own("At mouth of Smith Creek", "Smith Creek") == "own"
assert own("SE brook trout logger 8214", "Lower Cove Run") == "" and not sp.says("SE brook trout logger 8214")[3] and not sp.says("Rt. 737 bridge, Campbell C")[3]
# the drainage the agency prints
assert pick("USGS-01473500", (32, 56.0, "Schuylkill River"), printed=4558.0)[0] is None
assert sp.choose("RT. 5 GAGE", [20, 28], [5.0, 300.0], ["Mill Run", "Back Creek"], 310.0)[0] == 1
assert sp.choose("Zacharias Creek", [30, 127], [753.0, 2.0], ["Perkiomen Creek", None], 753.0, snapped=True)[0] == -1     # (put on the river's line by its table)
assert sp.choose("OregonCoast_7642", [4, 9], [50.0, 3.0], ["Fall Creek", "Bear Creek"], 3.0, snapped=True)[0] == 1
# the test the on-site part is held to: name against reach, drainage against the printed one
assert sp.disagree("PORT KENNEDY RUN", "Schuylkill River", 4450.0, nan) and sp.disagree("LACEY SPRING ABOVE SMITH CREEK", "Smith Creek", 132.0, nan)
assert sp.disagree("Leidy Creek", "Leidy Creek", 98.0, 13.0) and not sp.disagree("Leidy Creek", "Leidy Creek", 13.0, 13.0)
assert not sp.disagree("CTDEEP-17479", "Thornton Brook", 2.1, nan) and not sp.disagree("Goose Creek", None, 17.0, nan)
# whole tables: the drawn reach first, NHDPlus's line where only that has the creek; a code's creek
line = lambda y, n, a, c: dict(geometry=LineString([(0, y), (1000, y)]), name_=n, area_=a, comid=c)
D = gpd.GeoDataFrame([line(0, "Hop River", 196.0, 1), line(100, "Thornton Brook", 2.1, 1), line(-60, "Line Run", 9.0, 3), line(-160, "Honey Run", 16.0, 4)], crs=26918)
V = gpd.GeoDataFrame([line(5, "Hop River", 200.0, 1), line(130, "Delaware River", 17000.0, 9)], crs=26918)
row = lambda name, y, ids=(), printed=nan: dict(name=name, geometry=Point(500, y), ids=set(ids), printed=printed)
S = gpd.GeoDataFrame([row("CTDEEP-17479", 98), row("DELAWARE RIVER AT CHESTER", 110), row("Rt. 9", -70, ["21VASWCB-1BHDY000.10"]),
                      row("Honey Run at mouth", -158, ["21VASWCB-1BHDY001.00"]), row("Honey Run at Rt. 2", -161, ["21VASWCB-1BHDY002.00"])], crs=26918)
P = sp.place(S, D, V)
assert P.water.tolist() == ["Thornton Brook", "Delaware River", "Honey Run", "Honey Run", "Honey Run"] and P.drawn.tolist() == [True, False, True, True, True], P
# a gauge whose map point lies off its creek (Flat Creek below Cache Creek: 528 ft): its name and its printed drainage together put it there, up to
# FAR_M; never the name alone, never the drainage alone, and not farther
F = gpd.GeoDataFrame([line(0, "Flat Creek", 338.0, 1), line(-900, "Cache Creek", 338.0, 2)], crs=26918)
Q = sp.place(gpd.GeoDataFrame([row("FLAT CREEK BELOW CACHE CREEK, NEAR JACKSON, WY", 500, (), 330.0), row("FLAT CREEK NEAR JACKSON, WY", 500), row("FLAT CREEK NEAR JACKSON, WY", 500, (), 100.0),
                               row("TWIN CREEK NEAR JACKSON, WY", 500, (), 338.0), row("FLAT CREEK NEAR JACKSON, WY", 700, (), 338.0)], crs=26918), F, V.iloc[:0])
assert Q.water.iloc[0] == "Flat Creek" and Q.water.iloc[1:].isna().all() and Q.drawn.tolist() == [True, False, False, False, False] and "farther off" in Q.why.iloc[0], Q
# two creeks' stations at one spot are two sites, whatever the order they come in; one creek's under two spellings are one
spot = [("k1", "21VASWCB-1BSTH044.90", "Rt. 658 Bridge"), ("k1", "21VASWCB-1BPNE000.04", "Rt. 658 Bridge"), ("k2", "A-1", "Schuylkill River"), ("k2", "A-2", "Valley Creek (Bottom Site)"),
        ("k2", "A-3", "Bottom Site"), ("k3", "G-1", "Soquee River at State Road 197"), ("k3", "U-1", "SOQUE RIVER AT GA 197, NEAR CLARKSVILLE, GA"), ("k4", "W-1", "Fall Creek   Above Snake Confluence"),
        ("k4", "W-2", "MRW0143 - Fall Creek   Above Snake Confluence"), ("k5", "N-1", "Lower Middle Prong Little River"), ("k5", "N-2", "Lower West Prong Little River"), ("k2", "A-2", "Valley Creek (Bottom Site)"),
        ("k6", "USGS-04290160", "ALDER BROOK ABOVE VT 289, NEAR ESSEX JUNCTION, VT"), ("k6", "USGS-042901608", "ALDER BROOK TRIB AT MOUTH, NEAR ESSEX JUNCTION, VT")]
want = ["k1|2", "k1", "k2", "k2|2", "k2", "k3", "k3", "k4", "k4", "k5", "k5|2", "k2|2", "k6", "k6|2"]
for o_ in (range(len(spot)), range(len(spot))[::-1]):
    assert sp.split(*zip(*[spot[i] for i in o_])) == [want[i] for i in o_], sp.split(*zip(*[spot[i] for i in o_]))
# a wide river's stations stand far from its line, their names said less fully or cut short
wbs = "West Branch Susquehanna River"
for name_, water_, want_ in (("WB_SUSQ_61", wbs, "own"), ("WB Sus River Williamsport Dam Transect 3", wbs, "own"), ("Mill Creek at Rt 3", "North Fork Mill Creek", "like"), ("Cat Creek", "Catawba Creek", ""),
                             ("NF Mill Cr nr X", "North Fork Miller Creek", ""), ("Kish Creek", "Kishacoquillas Creek", ""), ("East Branch Sus River", wbs, "")):
    assert sp.role(water_, sp.says(name_)) == want_, (name_, water_, sp.role(water_, sp.says(name_)))
assert sp.choose("WB_SUSQ_61", [98, 122], [13934.0, 1.3], [wbs, None])[0] == 0
# ... nor on a side channel that bears the river's name and drains next to nothing; a creek's own upper piece is no side channel
assert sp.choose("WB_SUSQ_07", [20, 110], [0.3, 17715.0], [wbs, wbs])[0] == 1
assert sp.choose("Mill Creek at Rt 3", [10, 110], [9.0, 14.0], ["Mill Creek", "Mill Creek"])[0] == 0
# ... nor where the river's line lies past the reach of a station's search; a small creek's upper piece stays
# (nor a run whose name NHDPlus gives to the river it joins: Logue Run, 57 F, on 207 sq mi)
V5 = gpd.GeoDataFrame([line(280, wbs, 13500.0, 9), line(3000 + 280, "Mill Creek", 90.0, 8), line(6000 + 280, "Logue Run", 536.0, 7)], crs=26918)
D5 = gpd.GeoDataFrame([line(0, wbs, 6.6, 1), line(3000, "Mill Creek", 0.5, 2), line(6000, "Logue Run", 7.6, 3)], crs=26918)
got = sp.place(gpd.GeoDataFrame([row("WQN0448", 10), row("Mill Creek at Rt 3", 3010), row("Logue Run", 6010)], crs=26918), D5, V5)
assert got.area.tolist() == [13500.0, 0.5, 7.6] and got.comid.iloc[0] == 9 and got.ok.all() and got.why.iloc[0] == "its river's main line", got
# a river's station that got the rill beside it, and stations of a lake, speak for nothing
V3 = gpd.GeoDataFrame([line(400, "Delaware River", 17000.0, 9)], crs=26918)
D3 = gpd.GeoDataFrame([line(0, None, 5.0, 1), line(3000, None, 4.0, 2)], crs=26918)
S3 = gpd.GeoDataFrame([row("Delaware River Morrisville Transect 6", 10), row("Struble Lake - Western Shoreline", 3010), row("Moon Lake Outlet", 3010), row("Rock Run", 10)], crs=26918)
assert sp.place(S3, D3, V3).ok.tolist() == [False, False, True, True]
assert sp.is_lake("Lake Luxembourg-Small Boat Launch") and not sp.is_lake("Lake Creek at Rt. 2") and not sp.is_lake("East Branch Marsh Creek below Marsh Creek Lake")

import watertemp as wt, summerair
summerair._kept = {"year": np.arange(1950, 2027), "dep": np.zeros((77, 1, 1))}      # the air of ordinary summers (no download)
# loggers' daily means filed in the Portal are loggers (Knowlton Brook's 124 days)
q = pd.DataFrame(dict(source=["wqp", "wqp", "usgs"], daily=["2022:62:18.1 2008:62:18.2", None, None], yrs=["2022:66:19.0", "2019:3:20.0 2021:2:21.0", "2020:62:15.0"]))
assert wt._by_hand(q).tolist() == [False, True, False] and wt._may_mark(q).tolist() == [True, False, True]
assert wt._summers_of(q.iloc[0], True) == [(2022, 62, 18.1), (2008, 62, 18.2)]
# the newest usable record speaks: a thermometer of 1970-84, or one that ended before, pushes out no later readings at its spot
at = gpd.GeoSeries([Point(0, 0), Point(5000, 0), Point(9000, 0)], crs=26918)
site = pd.DataFrame(dict(ids=[{"A"}, {"B"}, {"C"}], yrs=["2015:4:20.0 2024:2:21.0", "1996:2:20.0", "2020:3:19.0"]))
lg = pd.DataFrame(dict(id=["USGS-1", "USGS-2", "USGS-3"], old=[True, True, False], yrs=["1975:62:22.0 1996:5:22.0", "2001:62:21.0", "2000:62:21.0"]))
assert wt._newest_speaks(site, at, lg, gpd.GeoSeries([Point(20, 0), Point(5020, 0), Point(9000, 5)], crs=26918)).tolist() == [False, True, True]
# what the fit threw out as an outlier speaks for nothing, unless its own water explains it
d = pd.DataFrame(dict(comid=nan, da_km2=5.0, carb=[0.0, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], lake=[0.0, 0.0, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                      judged=[True, True, True, True, False, True, True, True, True, True], dam=False, source=["usgs"] * 7 + ["wqp"] * 3, daily=None, wn=10.0,
                      yrs=["2010:62:10.0"] * 5 + ["2010:62:10.0 2012:62:10.5", "2010:62:10.0", "2010:1:10.0", "2010:1:10.0", "2010:1:10.0 2011:1:10.0"]), index=list("abcdefghij"))
sl, ar, wt.SLOPE, wt._along_river = wt.SLOPE, wt._along_river, (0.0, 0, 0, 0.0), lambda q: (np.array([1, 2, 3, 4, 5, 6, 7, 7, 8, 8]), np.arange(10.0))
bad, far, why = wt._bad_record(d, [-9.0, -9.0, 8.0, 1.0, 9.5, -9.0, -9.0, -8.0, -8.0, -8.5], ["a", "b", "c", "f", "g", "h", "i", "j"])
# a: one summer, alone; b: limestone; c: below a lake; e: never in the fit; f: a second summer agrees (a cold creek: it speaks);
# g, h: a logger and a reading 1 km apart; h is confirmed by the logger, g not by the one reading of its own summer; i by j's other summer, j by itself
assert far.tolist() == [True, True, True, False, True, True, True, True, True, True], far
assert why.tolist()[:6] == ["", "limestone", "a lake above", "", "", "2 summers"] and [bool(x) for x in why[6:]] == [False, True, True, True], why
assert (bad == (far & (why == ""))).all()
wt.SLOPE, wt._along_river = sl, ar
# a creek's thermometer 20 m from the river sets the creek, never the river, though it stands nearer the river's line
with tempfile.TemporaryDirectory() as tmp:
    wt.MEASURED, wt._fit = f"{tmp}/m.csv", {"summers": {"on_site": True, "recent_air": 0.0, "slope": 0.8}, "ok": True}
    pt = gpd.GeoSeries([Point(500000, 4600020)], crs=wt.CRS).to_crs(4326).iloc[0]
    pd.DataFrame([dict(name="Thornton Brook", lat=pt.y, lon=pt.x, da_km2=2.1, water="Thornton Brook", c=16.0, rel=1.0, n=62, summers=1, y0=2020, y1=2020, by="x", logger=True,
                       use=True, mark=True, logger_km=nan, logger_by=None, logger_miss=nan, logger_rel=nan)]).to_csv(wt.MEASURED, index=False)
    s = gpd.GeoDataFrame(dict(name=["Hop River", "Thornton Brook", None]), geometry=[LineString([(499000, 4600000), (501000, 4600000)]), LineString([(499000, 4600060), (501000, 4600060)]),
                                                                                    LineString([(499000, 4600030), (501000, 4600030)])], crs=wt.CRS)
    got = wt.measured_on(s, [2.4, 2.1, 5.0])                # (the river's side channel here has nearly the creek's drainage: the name decides)
    assert got.c.notna().tolist() == [False, True, False], got.c
    # a record of before 1995 on the same stretch, longer and better known, doesn't push the newer one out; alone it speaks
    two = pd.read_csv(wt.MEASURED).assign(older=False)
    pd.concat([two.assign(c=19.0, n=600, rel=1.0, y0=1970, y1=1980, mark=False, older=True), two.assign(rel=0.4, use=False)]).to_csv(wt.MEASURED, index=False)
    got = wt.measured_on(s, [2.4, 2.1, 5.0])
    assert got.c[1] == 16.0 and got.y1[1] == 2020 and not got.use[1]
    two.assign(c=19.0, y0=1970, y1=1980, mark=False, older=True).to_csv(wt.MEASURED, index=False)
    assert wt.measured_on(s, [2.4, 2.1, 5.0]).c[1] == 19.0
# an older record speaks where places measured in both times say it is nearer than the estimate, and not where it isn't
n_ = 14
nw = gpd.GeoDataFrame(dict(wn=np.linspace(14, 22, n_), n=62, in_lake=False, dam=False, older=False, da_km2=10.0, sigma_n2=0.5, source="usgs", daily=None), geometry=[Point(5000 * i, 0) for i in range(n_)], crs=26918)
hid, grp, wt.hidden, wt.hidden_groups = wt.hidden, wt.hidden_groups, lambda d, g, w: np.full(len(d), 18.0), lambda d: (np.arange(len(d)),) * 2
for shift, helps in ((0.5, True), (12.0, False)):
    od = nw.assign(older=True, wn=nw.wn + shift, geometry=nw.geometry.translate(0, 100)).rename(index=lambda k: f"{k}:older")
    a_, b_, k_ = wt._older_test(nw, nw, nw, od, None, 1.0)
    assert k_ == n_ and (b_ < a_ * 0.99) == helps, (shift, a_, b_)
wt.hidden, wt.hidden_groups = hid, grp
# a site whose reach has no line of NHDPlus's that fits takes the river's own beside it: same drainage, no other name
V4 = gpd.GeoDataFrame(dict(comid=[1, 2, 3, 4], name_=["Yuba River", None, "Rill", "Yuba River"], area_=[3131.0, 4.0, 2900.0, 3100.0]),
                      geometry=[LineString([(0, y), (1000, y)]) for y in (77, 5, 20, 90)], crs=26918)
got = wt._same_line(gpd.GeoSeries([Point(500, 0), Point(500, 0), Point(500, 5000)], index=list("abc"), crs=26918), pd.Series(["Yuba River", "Dry Creek", "Yuba River"]), [3130.0, 4.1, 3130.0], V4)
assert got.index.tolist() == list("abc") and got.iloc[0] == 1 and got.iloc[1] == 2 and np.isnan(got.iloc[2]), got
# the readings of before 1995 are asked for a few years at a time: the spans meet, one header, a last line without its end kept whole
import netfetch
asked, fetch_, cache_ = [], netfetch.fetch, wt.CACHE
def answer(method, url, params=None, **k):
    asked.append((params["startDateLo"], params.get("startDateHi")))
    return type("R", (), {"content": b"MonitoringLocationIdentifier,v\nS1,%d" % len(asked)})()
with tempfile.TemporaryDirectory() as tmp:
    netfetch.fetch, wt.CACHE = answer, tmp
    got = wt._wqp("Station", (-80, 37, -79, 38), True)
    one = wt._wqp("Result", (-80, 37, -79, 38))
    netfetch.fetch, wt.CACHE = fetch_, cache_
a_, b_ = zip(*asked[:-1])
assert a_[0] == "01-01-1950" and b_[-1] == "12-31-1994" and [int(x[-4:]) for x in a_[1:]] == [int(x[-4:]) + 1 for x in b_[:-1]], asked
assert got.v.tolist() == list(range(1, len(a_) + 1)) and asked[-1] == ("01-01-1995", None) and len(one) == 1
# a card has words for every term a fit may read
assert set(wt.TERM_WORDS) == set(wt.TERMS) >= set(wt.GROUND) and "watertemp.TERM_WORDS[t]" in open(f"{SCR}/06_map.py").read()
# nobody's name on a card: an organization's, or "a volunteer"
assert wt._who("Vermont Fish and Wildlife Department") == "Vermont Fish and Wildlife Department" and wt._who("OARS") == "OARS" and wt._who(None) is None
assert wt._who("Jane Q. Doe") == "a volunteer"

# the calendar and the fit stand on one setting, and the map step refuses another
import troutcal as tc
for cal, setting, stops in (({"S": 1}, "off", False), ({"S": 1}, "recent", True), ({"water_summers": "recent"}, "recent", False),
                            ({"water_summers": "recent"}, "off", True), ({"water_summers": "normal"}, "recent_mark_normal", True), (None, "recent", False)):
    try:
        tc.same_summers(cal, setting)
        assert not stops, (cal, setting)
    except SystemExit as e:
        assert stops and "11b_calendar.py again" in str(e)
assert "watertemp.fit_record()" in open(f"{SCR}/11b_calendar.py").read() and "same_summers(_cal, WATER_SUMMERS)" in open(f"{SCR}/06_map.py").read()


def _no():
    raise RuntimeError("no usable answer from prism.oregonstate.edu")


assert tc.water_year(_no, lambda: {"S": 2}) == {"S": 2} and tc.water_year(lambda: {"S": 1}, _no) == {"S": 1}
# ACIS doesn't answer in the September a new summer is due: the last ten summers the copy has
import summerair as sa
keep, sa._kept, last, sa.last_summer = sa._kept, {"year": np.arange(1981, 2027), "dep": np.arange(1981, 2027)[:, None, None] * 1.0}, sa.last_summer, lambda today=None: 2027
assert list(sa.recent_years()) == list(range(2017, 2027)) and sa.recent() == np.mean(range(2017, 2027))
sa._kept, sa.last_summer = keep, last
# what the fit reads is on the list of files both machines share
t = open(os.path.join(os.path.dirname(SCR), "tools/worker/inputs.txt")).read()
assert "only=summer_years.csv,summer_sites.csv,providers.csv" in t
assert "wetness.csv,baseflow.csv" in t and "wqp_result_temp_older.csv" in t and "nid-years-*" in t
print("test_site_place: ok")
