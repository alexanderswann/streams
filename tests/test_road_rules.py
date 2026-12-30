"""What a road is to a visitor's car (roadrules.py): whose Forest Service record it has, what it takes to get up it, whether cars may use it in mid-July,
its season in words. Made-up roads, no network. Run: .venv/bin/python tests/test_road_rules.py"""
import os, sys
import geopandas as gpd, pandas as pd
from shapely.geometry import LineString
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import roadrules as R

CRS, MI = 32610, 1609.344
line = lambda *c: LineString([(500000 + x, 4900000 + y) for x, y in c])

# ---- names and numbers: the same road, another one, nothing to tell by ----
for a in (("Yellow Gap Road", None, "1206", "YELLOW GAP"), ("Forest Road 1010", "NF 1010", "1010000", None), ("Forest Road 12", None, "1200000", "12"),
          ("Forest Road 3520-620", "NF 620", "3520620", None), ("National Forest Development Road 264", None, "20264", "JACKASS LOOP"),
          ("Gas Well Road", "FS 366", "366", "FRAZIER RIDGE"), ("Lime Kiln Road", None, "194", "LIMEKILN"), ("Stribling Springs Trail", None, "535", "STRIBBLING SPRING"),
          ("Horse Creek Mesa Road", None, "30459", "HORSE CREEK PLATEAU"), ("F R 374", "SR 374", "374", "EDINBURG GAP"), (None, "24S50", "24S50", "FREEMAN CREEK"),
          ("7S78", None, "07S078", "WESTFALL CREEK"), (None, "FR 85-02-02", "0085-002-02", "LAKE STERLING SPUR"), ("River Road", None, "210", "TELLICO RIVER"), ("N Fk Cathey's Creek Rd", None, "471", "CATHEYS CR.")):
    assert R.same_road(*a) == 1, a
for a in (("Southeast Bull Run Road", None, "1010056", "CAMP HOWARD"), ("Ingleside Road", "WV 112", "112", "DINGS BRANCH"), ("Forest Road 5830", "NF 5830", "5830150", "5830150"),
          ("Jingling Rocks Road", "SR 658", "175", "PETERS MOUNTAIN"), ("CG-1400 Road", "CG1400", "1400000", "KUEFFLER RD"), ("7S78", None, "07S079", "NEXT CREEK"), ("Fox Creek Road", None, "44", "ELK CREEK")):
    assert R.same_road(*a) == -1, a
assert R.same_road(None, None, "4610120", "MINNOW") == 0 and R.same_road("Old Mill Road", None, "77", None) == 0 and R.same_road(None, None, None, None) == 0

# ---- whose record: along the road, by its name, no longer than the record itself says ----
road = lambda name, hw, g, ref=None: dict(name=name, ref=ref, highway=hw, geometry=g)
roads = gpd.GeoDataFrame([
    road("Bull Run Road", "tertiary", line((0, 0), (4000, 0))),          # a county road the spur's line is drawn along
    road("Warriner Road", "unclassified", line((4000, 0), (5300, 0))),   # ... and another
    road("Elly Road", "unclassified", line((0, 5000), (1400, 5000))),    # called otherwise by the Forest Service, and closed all the same
    road(None, "track", line((0, 5010), (1400, 5010))),                  # no name: by where it lies
    road(None, "track", line((700, 4990), (700, 5030))),                 # crosses it
    road("Mill Street", "residential", line((0, 5000), (1400, 5000))),   # a street: no record of another name closes it
    road("Forest Road 77", "track", line((0, 9000), (3000, 9000))),      # its record is beside another's
    road("Gap Road", "track", line((0, 15000), (3000, 15000)))], crs=CRS)
fs = gpd.GeoDataFrame([
    dict(id="1010056", name="CAMP HOWARD", seg_length=1.3, geometry=line((-10, 5), (5300, 5))),
    dict(id="60019", name="MICROWAVE STATION", seg_length=0.87, geometry=line((0, 5004), (1400, 5004))),
    dict(id="78", name="NEXT ONE", seg_length=1.9, geometry=line((0, 9005), (3000, 9005))),
    dict(id="77", name="LOST", seg_length=1.9, geometry=line((0, 9015), (3000, 9015))),
    dict(id="5", name="GAP", seg_length=0.6, geometry=line((0, 15000), (900, 15000)))], crs=CRS)
got = lambda **k: [None if i < 0 else fs.id[i] for i in R.marks(roads, fs, **k)[0]]
assert got(closing=True) == [None, None, "60019", "60019", None, None, "77", None], got(closing=True)      # (Gap Road's record is of a third of it)
assert got()[:3] == [None, None, "60019"] and got()[5] == "60019", got()
fs2 = fs.drop(columns="seg_length")                    # a copy kept from before the lengths: the highway still isn't closed
assert R.marks(roads, fs2, closing=True)[0][0] == -1
assert R.marks(roads, fs.iloc[:0])[0].tolist() == [-1] * len(roads) and len(R.marks(roads.iloc[:0], fs)[0]) == 0
# a highway's bridge lies all along the record of the forest road under it: none of its closing, its season or its level, named or not; its own number does count
over = gpd.GeoDataFrame([
    road("Blue Ridge Parkway", "secondary", line((0, 0), (35, 0))), road(None, "motorway", line((0, 0), (60, 0))), road(None, "primary_link", line((0, 0), (300, 0))),
    road("Red Hill Road", "unclassified", line((0, 0), (35, 0))), road("Red Hill Road", "unclassified", line((0, 0), (300, 0))), road(None, "track", line((0, 0), (35, 0))),
    road("Forest Road 4008", "secondary", line((0, 0), (300, 0))), road("Bobblets Gap Highway", "primary", line((0, 0), (60, 0)))], crs=CRS)
gap = gpd.GeoDataFrame([dict(id="4008", name="BOBBLETS GAP", seg_length=1.9, geometry=line((-1000, 3), (2000, 3)))], crs=CRS)
assert R.marks(over, gap)[0].tolist() == [-1, -1, -1, -1, 0, 0, 0, -1] and R.marks(over, gap, closing=True)[0].tolist() == [-1, -1, -1, -1, 0, 0, 0, -1]
# a level that changes along the road: each value's share
two = gpd.GeoDataFrame([dict(id="77", name="LOST", lv="3 - CARS", geometry=line((0, 9015), (1000, 9015))), dict(id="77", name="LOST", lv="2 - HIGH", geometry=line((1000, 9015), (3000, 9015)))], crs=CRS)
al = R.along(roads, R.marks(roads, two)[0], two, "lv")
assert al[al.w.eq(6)].set_index("v").share.round(1).to_dict() == {"2 - HIGH": 0.7, "3 - CARS": 0.3}, al

# ---- what it takes, and whether cars may use it ----
D = dict(highway="track", surface=None, tracktype=None, smoothness=None, access=None, motor_vehicle=None, motorcar=None, fs_id="1", fs_level=None, fs_surface=None,
         fs_closed=False, mv_car=False, mv_hc=False, mv_surface=None, open_dates=None, fire_closed=False, fire_cars=False, source="OSM", **{"4wd_only": None, "access:conditional": None})
CASES = [
    # the vehicle map allows passenger cars: that is not what gets through (14,735 miles of level 2 roads read "car OK when dry")
    (dict(fs_level=2, mv_car=True, mv_hc=True), "high_clearance", "yes"),
    (dict(fs_level=2, mv_car=True, surface="gravel"), "high_clearance", "yes"),
    (dict(fs_level=2, mv_car=True, tracktype="grade2"), "high_clearance", "yes"),
    (dict(fs_level=2, mv_car=True, smoothness="intermediate"), "graded", "yes"),
    (dict(fs_level=2, surface="asphalt"), "paved", "yes"),
    (dict(fs_level=2, fs_surface="BST - BITUMINOUS SURFACE TREATMENT", highway="unclassified"), "paved", "yes"),
    (dict(fs_level=2, highway="unclassified"), "high_clearance", "yes"),           # OpenStreetMap's untagged roads are paved, but not this one
    (dict(fs_level=2, fs_surface="AC - ASPHALT", surface="ground"), "high_clearance", "yes"),
    (dict(fs_level=2, smoothness="horrible"), "4wd", "yes"),
    (dict(fs_level=3, mv_car=True), "graded", "yes"),
    (dict(fs_level=3, smoothness="bad"), "graded", "yes"),              # OpenStreetMap's "bad": a normal car gets along
    (dict(fs_level=3, smoothness="very_bad"), "high_clearance", "yes"),
    (dict(fs_level=4, tracktype="grade4"), "high_clearance", "yes"),
    (dict(highway="unclassified", fs_level=3, fs_surface="AGG - CRUSHED AGGREGATE OR GRAVEL"), "graded", "yes"),
    (dict(mv_hc=True), "high_clearance", "yes"),
    (dict(mv_car=True), "dirt", "yes"),                                 # allowed, and nothing says how rough
    # closed to cars
    (dict(fs_level=2, fs_closed=True), "bike", "no"),
    (dict(fs_level=3, motor_vehicle="no"), "bike", "no"),
    (dict(access="permit"), "bike", "no"),
    (dict(access="private", motor_vehicle="yes"), "dirt", "yes"),
    (dict(highway="cycleway"), "bike", "no"),
    (dict(fs_level=3, fs_closed=True, mv_car=True), "graded", "yes"),   # the vehicle map is the official word
    (dict(fs_level=3, fire_closed=True), "closed", "no"), (dict(fs_level=3, fire_cars=True), "bike", "no"),
    (dict(fs_level=3, mv_car=True, open_dates="cars 09/01-12/31"), "graded", "no"),       # open for the hunt, not in mid-July
    (dict(fs_level=3, mv_car=True, open_dates="cars 04/01-01/15"), "graded", "yes"),
    # no record of ours: as before
    (dict(fs_id=None), "dirt", ""), (dict(fs_id=None, tracktype="grade2"), "graded", ""), (dict(fs_id=None, tracktype="grade3"), "high_clearance", ""),
    (dict(fs_id=None, smoothness="bad"), "high_clearance", ""), (dict(fs_id=None, highway="unclassified"), "paved", "yes")]
rd = pd.DataFrame([D | c for c, _, _ in CASES])
cls, car = R.classes(rd)
for i, (c, want, may) in enumerate(CASES):
    assert (cls[i], car[i]) == (want, may), (c, cls[i], car[i])

# ---- seasons ----
W = {"cars 05/01-11/30": "cars May 1 to November 30", "cars 01/01-12/31": "cars all year", "cars 09/01-02/29": "cars September 1 to the end of February",
     "cars 01/01-01/31,04/01-05/31,09/01-12/31": "cars April 1 to May 31 and September 1 to January 31", "high-clearance 05/01-12/15": "high-clearance vehicles May 1 to December 15",
     "cars 01/01-01/03": None, "cars 01/01-01/02": None, "cars 13/01-02/40": None, None: None, float("nan"): None}      # (Henness Pass Road: two days a year)
for k, v in W.items():
    assert R.words_open(k) == v, (k, R.words_open(k))
now = pd.Timestamp("2026-12-30")
A = {"no @ (Nov-May)": "closed November to May", "no @ Dec-Mar": "closed December to March", "no @ (Nov 15-Apr 30)": "closed November 15 to April 30", "no @ Jan 1 - Apr 14": "closed January 1 to April 14",
     "yes @ (Aug 01-Jan 10)": "open August 1 to January 10", "no @ (dusk-07:00)": "closed dusk to 7 am", "yes @ (08:00-17:00)": "open 8 am to 5 pm", "no @ (nov-may)": "closed November to May",
     "no @ (Jan-May;Dec)": "closed January to May and December", "no @ (2026 Apr 01-2026 Apr 30)": None, "no @ (2027 Apr 01-2027 Apr 30)": "closed April 1 to April 30, 2027",
     "destination @ (weight>5)": None, "no @ (Nov-May) AND (snow)": None, "no": None, None: None}
for k, v in A.items():
    assert R.words_shut(k, now) == v, (k, R.words_shut(k, now))
assert R.open_on("cars 05/01-11/30") and R.open_on("cars 09/01-07/31") and R.open_on("cars 09/01-12/31") is False and R.open_on("cars 01/01-01/03") is None and R.open_on() is None
assert R.open_on(None, "no @ (Nov-Aug)") is False and R.open_on(None, "no @ (Nov-May)") is True and R.open_on(None, "no @ (dusk-07:00)") is None
assert R.season("Red Rock Ranch Road", "cars 05/01-11/30") == "Red Rock Ranch Road is open to cars May 1 to November 30"
assert R.season("Mineral King Road", None, "no @ (Nov-May)") == "Mineral King Road is closed November to May"
assert R.season("X Road", "cars 01/01-12/31") is None and R.season("X Road", None, None, "yes") == "X Road is open part of the year only"
assert R.season("X Road", None, None, "spring;summer;autumn") == "X Road is open in spring, summer and fall only" and R.season("X Road") is None
row = {"t": "Red Rock Ranch Road, where the way in starts, is open to cars May 1 to Nov 30 only."}
assert R.less("Red Rock Ranch Road is open to cars May 1 to November 30 \u00b7 2.1 mi of the drive is rough dirt, high clearance advised", row) == "2.1 mi of the drive is rough dirt, high clearance advised"
assert R.less("Red Rock Ranch Road is open to cars May 1 to November 30", row) is None and R.less("Other Road is closed November to May", row) == "Other Road is closed November to May"
assert R.less("x", None) == "x" and R.less(None, row) is None
print("test_road_rules: OK")
