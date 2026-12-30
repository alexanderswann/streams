"""May you go to a lake: lakeaccess.py (access points on the shore, waters closed by an official source, water supply reservoirs) and the
card's words. Run: .venv/bin/python tests/test_lake_access.py"""
import json, os, sys
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import Point, box, mapping
os.environ.setdefault("AREA", "or_cascades")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import lakeaccess as A

CRS = 5070
sq = lambda x, y=0, w=500: box(x, y, x + w, y + w)
lk = gpd.GeoDataFrame({"name": ["Lake James", "Hall Pond", "Round Lake", "Lacamas Lake", None, "Dry Lake"],
                       "land": [None, None, "City Land: Round Lake Park", None, "Asheville Watershed", None]},
                      geometry=[sq(0), sq(5000), sq(10000), sq(10600), sq(20000), sq(30000)], crs=CRS)


# ---- access points on the shore ----
def pts(*rows):
    return gpd.GeoDataFrame([dict(kind=k, name=n, atype=t, water=w, source=s, geometry=Point(x, y)) for k, n, t, w, s, x, y in rows], crs=CRS)


a = pts(("access", "BLACK BEAR", "boat ramp", "Lake James", "NCWRC", -50, 10),
        ("access", "Black Bear", "boat ramp", None, "NCWRC (list)", -20, 10),                       # the same point twice: once
        ("trailhead", "Shore trail", None, None, "OSM", 0, 0),                                       # not an access point
        ("access", "Rose Valley Lake", "boat ramp", "Rose Valley Lake", "PFBC", 4960, 10),           # the lake under another name
        ("access", "Shore by the ramp", "walk-in access", "Lacamas Lake", "WDFW", 10540, 10),        # nearer Round Lake, names Lacamas
        ("access", "Mill Creek Bridge", "hand launch", "Mill Creek", "X", 29920, 10),                # a landing on the creek beside it
        ("access", "Slab Creek", "hand launch", "Slab Creek", "X", 29990, 10),                       # on the shore itself: the lake's
        ("access", "Lacamas Lake Launch", "boat ramp", None, "X", 10510, 10),                       # 33 ft off Round Lake, names the lake next door
        ("access", "Far", "boat ramp", None, "X", -150, 10))
got = A.shore(lk, a)
assert got[0] == [("boat ramp", "Black Bear", "NCWRC")] and got[1] == [("boat ramp", "Rose Valley Lake", "PFBC")]
assert got[2] == [] and got[3] == [("walk-in access", "Shore by the ramp", "WDFW"), ("boat ramp", "Lacamas Lake Launch", "X")] and got[4] == [] and got[5] == [("hand launch", "Slab Creek", "X")]
assert A.shore(lk, None) == [[]] * 6 and A.shore(lk, a[:0]) == [[]] * 6

# ---- closed: by outline (well inside only) and by the land's name ----
ll = lambda g: mapping(gpd.GeoSeries([g], crs=CRS).to_crs(4326).iloc[0])
f = lambda g=None, **k: dict(type="Feature", properties=dict(place="P", words="w", src="s", url="u") | k, geometry=g)
shut = A.closed(lk, [f(ll(box(4000, -1000, 11000, 1500).segmentize(100)), edge_ft=1000), f(unit="Asheville watershed", words="n")])
assert [bool(x) for x in shut] == [False, True, True, False, True, False] and shut[4]["words"] == "n" and shut[1]["url"] == "u"
assert A.closed(lk[:0], [f(unit="x")]) == []

# ---- water supply: never where a dam of the lake is for recreation too ----
d = gpd.GeoDataFrame({"PURPOSES": ["Water Supply", "Recreation, Water Supply", "Hydroelectric, Water Supply", "Recreation", None]},
                     geometry=[Point(-100, 0), Point(5000, 0), Point(30000, 0), Point(30000, 90), Point(20000, 0)], crs=CRS)
assert A.supply(lk, d) == [True, False, False, False, False, False] and A.supply(lk, None) == [False] * 6

# ---- the words ----
r = lambda **k: pd.Series(dict(access=None, land_access=None, shore_access=[], closed=None, supply=False) | k)
ramp = [("walk-in access", "Bank", "DCR"), ("boat ramp", "A", "DWR"), ("boat ramp", "B", "DWR"), ("boat ramp", "C", "DWR"), ("boat ramp", "D", "DWR")]
assert A.on_site(r()) is None and A.on_site(r(access="Boat ramp: X", shore_access=ramp)) == "Boat ramp: X"
assert A.on_site(r(shore_access=ramp)) == "Boat ramp: A, B, C and 1 more (DWR); Walk-in access: Bank (DCR)"
assert A.on_site(r(shore_access=[("boat ramp", "Lake Ann", "OSMB")], wilderness="Mount Jefferson Wilderness")) == "Boating access: Lake Ann (OSMB)"
assert A.land(r(), None) == ("not listed as public land, so probably private: ask first", "")
assert A.land(r(shore_access=ramp), None) == ("the lake isn't listed as public land, but it has official public access (On site)", "")
assert A.land(r(supply=True), None) == ("not listed as public land", A.CHECK) and "closed" not in A.land(r(supply=True, shore_access=ramp), None)[1]
assert A.land(r(supply=True), "Forest Service: Tahoe National Forest")[1] == "" == A.land(r(supply=True), "City Land: Hill Park")[1]
assert A.land(r(supply=True), "PAD-US land, manager unknown")[1] == A.CHECK
assert A.land(r(land_access="restricted"), "X") == ("X", "public access restricted") and A.land(r(land_access="closed"), "X")[1] == "public access closed"
assert "official public access" in A.land(r(land_access="closed", shore_access=ramp), "X")[1]
no = dict(place="P", words="the P is a city's drinking water", src="s", url="https://x")
assert A.land(r(closed=no, shore_access=ramp, supply=True), "Forest Service") == ("Forest Service", "closed to the public")

# ---- the table: each row says what, whose words and where ----
t = json.load(open(A.TABLE, encoding="utf-8"))["features"]
for x in t:
    p = x["properties"]
    assert p["place"] and p["words"] and p["src"] and p["url"].startswith("https://") and p["read"] and p["states"] and (x["geometry"] or p["unit"]), p
bull = gpd.GeoDataFrame({"name": ["Bull Run Lake", "Lost Lake", "Trillium Lake"]}, geometry=gpd.points_from_xy([-121.829, -121.824, -121.740], [45.454, 45.489, 45.268]).buffer(1e-3), crs=4326).to_crs(CRS)
assert [bool(x) for x in A.closed(bull, t)] == [True, False, False]       # Lost Lake, a mile outside, is open

# ---- the whole card ----
import maplakes
row = pd.Series(dict(name="Bull Run Lake", agency_name=None, lake_type=None, ftype="lake", ha=180.0, elev_m=970.0, elev_src="3DEP", lidar_dates=None,
                     outlet_name=None, outlets=1, inlet_names=None, inlets=0, lat=45.45, lon=-121.83, route_km=np.nan, approach_min=95.0, connection="outlet only",
                     conflict=None, water_note=None, private_shore=None, wilderness=None, drainage=None, fork=None, agency=None, src_outline="NHD", nhd_ha=np.nan,
                     name_src=None, outline_note=None, depth_max_m=np.nan, depth_mean_m=np.nan, depth_src=None, depth_note=None, records=None, game_fish=None, common_fish=None, fish=None,
                     land="Forest Service: Mt. Hood National Forest", land_access=None, access=None, shore_access=[], closed=no, supply=False))
cls, html, tip, short = maplakes.popup(row, lambda r_: "1 h 35 min walk")
assert "closed to the public: the P is a city" in html and "1 h 35" not in html and "Why it is closed" in html and tip.endswith("closed to the public")
cls, html, tip, short = maplakes.popup(pd.Series(row.to_dict() | dict(closed=None, land=None)), lambda r_: "1 h 35 min walk")
assert "1 h 35" in html and "probably private: ask first" in html and "PAD-US" not in html and tip.endswith("95 min in")
print("test_lake_access: ok")
