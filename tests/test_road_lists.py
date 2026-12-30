"""What the states' and agencies' road lists say (roadlists.py), and what it does to a road: Vermont's classes, Oregon's owners, Pennsylvania's game land and
state park roads. Made-up records, no network. Run: .venv/bin/python tests/test_road_lists.py"""
import datetime as dt, os, sys
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import roadlists as L, roadrules as R

line = lambda *c: LineString([(500000 + x, 4900000 + y) for x, y in c])
say = lambda f, **r: {k: v for k, v in f(r).items() if k != "why"}
assert say(L.vermont, AOTCLASS=3, SURFACETYPE=2) == dict(car="yes", whose="public") and say(L.vermont, AOTCLASS=3, SURFACETYPE=5) == {}
assert say(L.vermont, AOTCLASS=4, SURFACETYPE=5) == dict(car="yes", cls="high_clearance") and say(L.vermont, AOTCLASS=4, SURFACETYPE=6) == dict(car=None, cls="4wd")
assert say(L.vermont, AOTCLASS=7) == dict(car="no") and say(L.vermont, AOTCLASS=96) == dict(car="no", whose="private") and say(L.vermont, AOTCLASS=8) == say(L.vermont, AOTCLASS=97) == dict(whose="private")
assert say(L.vermont, AOTCLASS=99) == say(L.vermont, AOTCLASS=None) == {} and say(L.vermont, AOTCLASS=30, SURFACETYPE=1, ROADCLOSED="Closed") == dict(car="no")
assert say(L.oregon, Ownership="PI", Status="O") == say(L.oregon, Ownership="Port Blakely", Status=None) == dict(whose="private")
assert "Port Blakely" in L.oregon(dict(Ownership="Port Blakely"))["why"] and L.oregon(dict(Ownership="PI"))["why"].endswith("road map")
assert "(" not in L.oregon(dict(Ownership="County", Status="Private"))["why"] and "Weyerhaeuser" in L.oregon(dict(Ownership="Weyco"))["why"]
assert say(L.oregon, Ownership="USFS", Status="B") == dict(car="no") and say(L.oregon, Ownership="CNTY", Status="O") == say(L.oregon, Ownership=None, Status="Unknown") == {}
ms = lambda *d: dt.datetime(*d, tzinfo=dt.timezone.utc).timestamp() * 1000
assert say(L.game_lands, road_classification="II - Seasonal Road", date_opened_fall=ms(2026, 9, 19, 4), date_closed_fall=ms(2027, 2, 6, 5), recreation_bicycle="Yes") == dict(car=None, dates="cars 09/19-02/06", bike=True)
assert say(L.game_lands, road_classification="II - Seasonal Road") == dict(car="no", dates=None, bike=None) and say(L.game_lands, road_classification="III - Admin Road", recreation_bicycle="No") == dict(car="no", bike=False)
assert say(L.game_lands, road_classification="I - Public Road") == dict(car="yes", whose="public") and say(L.game_lands, road_classification="I - Public Road", road_exists="Proposed") == {}
assert say(L.state_parks, Automobile="Prohibited") == say(L.state_parks, Automobile="Permitted", Status="Closed (Temp)") == dict(car="no") and say(L.state_parks, Automobile="Permitted") == dict(car="yes", whose="public")
assert say(L.state_parks, Automobile="Permitted", Archived="Yes") == {} and say(L.state_parks, Automobile="Unknown") == {}

# read: a list that can't be read is told and left out; the others are read; a state without a list asks nobody
def esri(url, bb, fields, **k):
    assert k["ua"]["User-Agent"] == "stream-map-research/0.1 (automated reader; academic)"
    if "PGC" in url:
        raise RuntimeError("no answer")
    return gpd.GeoDataFrame(dict(OBJECTID=[1, 2], Name=["Lake Rd", None], Automobile=["Permitted", "Prohibited"]), geometry=[LineString([(-77, 41), (-77.01, 41)])] * 2, crs=4326)
told = []
d = L.read(("PA",), [(-78, 40, -76, 42)], 32618, esri, told.append)
assert len(told) == 1 and "Game Commission" in told[0] and d.car.tolist() == ["yes", "no"] and d["list"].unique().tolist() == ["PA state parks"] and L.read(("ID",), [()], 32618, esri, told.append) is None

# Esri's own form, for a server that fails on GeoJSON
os.environ.setdefault("AREA", "central_vt")
import geomatch
got = geomatch._lines({"exceededTransferLimit": True, "features": [{"attributes": {"AOTCLASS": 4}, "geometry": {"paths": [[[-72, 44, 0], [-72.1, 44, 0]], [[1, 1]]]}}, {"attributes": {}, "geometry": None}]})
assert got["features"][0] == {"type": "Feature", "properties": {"AOTCLASS": 4}, "geometry": {"type": "MultiLineString", "coordinates": [[[-72, 44], [-72.1, 44]]]}} and got["features"][1]["geometry"] is None
assert got["exceededTransferLimit"] and geomatch._lines({"error": {"code": 400}}) == {"error": {"code": 400}}

# on the roads: a class 4 road cut at every crossing counts as one, a private road's record closes no street of another name
spec = L.LISTS[0]
rec = lambda g, k, n=None, s=5: dict(OBJECTID=1, AOTCLASS=k, SURFACETYPE=s, ROADCLOSED=None, RDFLNAME=n, PRIMARYNAME=None, RTNAME=None, geometry=g)
lists = L.rows(spec, gpd.GeoDataFrame([*(rec(line((400 * i, 3), (400 * i + 400, 3)), 4) for i in range(4)), rec(line((0, 2000), (900, 2000)), 96), rec(line((0, 4000), (900, 4000)), 8, "Elm Lane"),
                                       rec(line((0, 6000), (900, 6000)), 8, "Camp Road"), rec(line((0, 8000), (900, 8000)), 3, "Town Road", 2)], crs=32618))
road = lambda g, hw, n=None: dict(name=n, ref=None, highway=hw, fs_id=None, source="OSM", geometry=g)
rd = gpd.GeoDataFrame([road(line((0, 0), (1600, 0)), "track"), road(line((0, 2000), (900, 2000)), "track"), road(line((0, 4000), (900, 4000)), "residential", "Oak Street"),
                       road(line((0, 6000), (900, 6000)), "unclassified", "Camp Road"), road(line((0, 8000), (900, 8000)), "track", "Town Road"), road(line((0, 9000), (900, 9000)), "track")], crs=32618)
j = L.join(rd, lists, R.marks)
assert j.cls.tolist() == ["high_clearance", None, None, None, None, None] and j.car.tolist() == ["yes", "no", None, None, "yes", None] and j.whose.tolist() == [None, "private", None, "private", "public", None], j
for c in ("car", "whose", "cls"):
    rd[f"li_{c}"] = j[c]
cls, car = R.classes(rd)
assert cls.tolist()[:2] == ["high_clearance", "bike"] and car.tolist()[:2] == ["yes", "no"] and car[4] == "yes" and car[5] == "" and cls[3] == "paved", (cls.tolist(), car.tolist())
assert R.classes(rd.assign(motor_vehicle="yes"))[1][1] == "yes"            # OpenStreetMap's mappers say cars may
assert L.join(rd, None, R.marks).notna().sum().sum() == 0
# the first 90 ft of an open road, where a closed side road of no name branches off beside it: the open road's own record, nearer and all along it, is its record
# (Scotia Range Road, 2026-12-30). The side road itself stays closed, and so does a road whose closed record is as near
lists_ = L.rows(spec, gpd.GeoDataFrame([rec(line((0, 1), (900, 1)), 3, "Range Road", 2), rec(line((0, 0), (27, 14), (60, 400)), 96, "Range Road"),
                                        rec(line((0, 5001), (27, 5001)), 3, "Gate Road", 2), rec(line((0, 5000), (900, 5000)), 96, "Gate Road")], crs=32618))
rd_ = gpd.GeoDataFrame([road(line((0, 0), (27, 0)), "service", "Range Road"), road(line((0, 0), (27, 14), (60, 400)), "service", "Range Road"), road(line((0, 5000), (27, 5000)), "service", "Gate Road")], crs=32618)
assert L.join(rd_, lists_, R.marks).car.tolist() == ["yes", "no", "no"], L.join(rd_, lists_, R.marks)
# what the map's road cards (06_map.py) and the ways in (08_hike.py) read of the road layer is what 02e_access.py writes there: a column left out fails nothing, it
# only never says anything ("whose" was, 2026-12-30)
import re
src = lambda f: open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", f), encoding="utf-8").read()
wrote = set(re.findall(r'"(\w+)"', re.search(r'\ncols = \[(.*?)\]', src("02e_access.py"), re.S)[1]))
block = src("06_map.py"); block = block[block.index("getc = lambda c: ar[c] if c in ar"):block.index('print("access roads:")')]
read = set(re.findall(r'getc\("(\w+)"\)', block)) | set(re.findall(r'"(\w+)" in ar\b', src("08_hike.py")))
assert {"whose", "list_note", "bike_no"} <= read and read <= wrote, read - wrote
# whose records a road is from that OpenStreetMap lacks: the Game Commission's is no Forest Service road (2026-12-30)
h_ = src("08_hike.py"); ns = {}
exec(re.search(r'^DOUBT = ".*?$', h_, re.M)[0] + "\n" + re.search(r"^def only_theirs.*?(?=\n\n\n)", h_, re.S | re.M)[0], ns)
assert ns["only_theirs"]("USFS records only") == "a Forest Service road missing from OpenStreetMap, maybe overgrown or gated"
assert ns["only_theirs"]("the Pennsylvania Game Commission records only") == "a road of the Pennsylvania Game Commission missing from OpenStreetMap, maybe overgrown or gated"
# private on a list, on a government's land that is open to all: not a private road to a visitor, its closing stands, and a road that only crosses such land stays private
import shapely as _sh
_said = pd.DataFrame(dict(car=[None, "no", None, None, "yes"], whose=["private", "private", "private", "private", "public"],
                           why=["a private road on Vermont's road map", "given up as a road by its town: it may be private now", "a private road on Vermont's road map", "a private road on Vermont's road map", None]), index=[7, 3, 9, 4, 1])
_l = [_sh.LineString(c) for c in ([(0, 0), (100, 0)], [(0, 5), (100, 5)], [(50, 0), (300, 0)], [(500, 0), (600, 0)], [(0, 9), (90, 9)])]
_got = L.on_open_land(_said, _l, np.array([_sh.box(-10, -10, 110, 10)], object))
assert _got.whose.tolist() == ["open land", "open land", "private", "private", "public"], _got.whose.tolist()
assert _got.why.tolist()[:3] == ["on public land, but a private road on Vermont's road map", "given up as a road by its town", "a private road on Vermont's road map"], _got.why.tolist()
assert _got.car.tolist() == _said.car.tolist() and _said.whose.tolist()[0] == "private"
assert L.on_open_land(_said, _l, None).equals(_said) and L.on_open_land(_said, _l, np.zeros(0, object)).equals(_said)      # no copy of the land list: as the road list has it
print("test_road_lists: OK")
