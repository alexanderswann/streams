"""Vermont's access sites from the agencies' own lists: the River Conservancy's page (a site it calls not open is no access point, and takes the old
layer's point off; no owner's name), the state's lots (streambank areas are access, a code never stands as a name)."""
import json, os, sys
import geopandas as gpd, shapely
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import accesstable as T, vrcsites as V


def spot(name, river, kinds, lat, lon, words=""):
    icons = "".join(f'<div class="site-type-icon site-type-icon-{"primary" if i == 0 else "secondary"} site-type-icon-{k}">x</div>' for i, k in enumerate(kinds))
    return dict(position=dict(lat=lat, lng=lon), post_id=1, content=f'<h4 class="a"><a href="https://x.org/sites/{lat}">{name}</a></h4>{icons}<span class="site-river">{river}</span><p>{words}</p>')


page = 'x {"map":{"locations":' + json.dumps([
    spot("Pinch Rock River Access", "White River", ["swimming", "wildlife", "fishing"], 43.826, -72.536),
    spot("Ladd&#8217;s Mill River Access", "North Branch of the Winooski", ["paddling"], 44.372, -72.545),
    spot("Doe River Corridor Easement", "White River", ["wildlife"], 43.9, -72.7, "<strong>Conservation land</strong>, not open to the public."),
    spot("Roe River Corridor Easement", "Lamoille River", ["paddling", "wildlife"], 44.651, -72.943),
    spot("Potholes", "Joiner Brook. Use EXTREME CAUTION swimming here.", ["swimming"], 44.375, -72.877),
    spot("Some Woods", "", ["wildlife"], 44.0, -72.6)]) + ',"settings":{}}} y'
s = V.parse(page)
assert [x["name"] for x in s] == ["Pinch Rock River Access", "Ladd's Mill River Access", "White River access", "Lamoille River access", "Potholes", "Some Woods"], s
assert [x["shut"] for x in s] == [False, False, True, False, False, False] and s[4]["river"] == "Joiner Brook" and s[0]["kinds"] == ["fishing", "swimming", "wildlife"]
for bad in ("<html>new page</html>", '"locations":[]'):
    try:
        V.parse(bad)
        raise SystemExit("a page without its map must be an error, never no sites")
    except RuntimeError:
        pass
assert V.called("Beard Recreation Park Access Easement", "Gihon River") == "Beard Recreation Park"
old = gpd.GeoDataFrame(dict(Project_Na=["Doe", "Pinch Rock", "An Island", "A Wood"], River=["White River", "White River", "Lamoille River", ""], Primary_Us=["Paddlers Access", "Swimming Access", "Paddlers Access", "Wildlife"],
                            Secondary=[None] * 4, Tertiary_U=[" "] * 4), geometry=gpd.points_from_xy([-72.7001, -72.5361, -72.71, -72.2], [43.9, 43.826, 44.63, 44.2]), crs=4326)
p = V.points((-73.4, 43.7, -72.4, 44.7), s, old)
assert sorted(p.name) == ["An Island", "Ladd's Mill River Access", "Lamoille River access", "Pinch Rock River Access", "Potholes"], p.name.tolist()          # (the closed one is off, by both lists)
assert p.set_index("name").atype.to_dict()["Ladd's Mill River Access"] == "hand launch" and p.set_index("name").atype["Potholes"] == "walk-in access"
assert not p.astype(str).apply(lambda c: c.str.contains("Doe|Roe")).any().any()

# ---- the state's lots ----
w = {"404": "Lamoille River Streambank", "519": "Dead Creek WMA", "254": "Refrigerator Flats Access"}
assert T.decoded(404.0, w) == "Lamoille River Streambank" and T.decoded("519", w) == "Dead Creek WMA" and T.decoded(792.0, w) is None and T.decoded("Allis State Park", w) == "Allis State Park" and T.decoded(None, w) is None
lot = next(x for x in T.SOURCES if x["url"].endswith("MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/3"))
f = lambda u, n=None, a=None: (lot["kind"](r := dict(ANRUnit=u, Name=n, Access=a)), lot["name"](r), lot["water"](r), lot["status"](r))
assert f("Lamoille River Streambank") == ("access", "Lamoille River Streambank Management Area", "Lamoille River", None)
assert f("Lewis Creek Streambank", "Lewis Creek Streambank - Silver St") [:2] == ("access", "Lewis Creek Streambank Management Area")
assert f("Dead Creek WMA", "Stone Bridge") == ("parking", "Dead Creek WMA parking (Stone Bridge)", None, None) and f("Pomainville WMA", "Pomainville WMA West", "Seasonal")[1::2] == ("Pomainville WMA parking (West)", "seasonal")
assert f("Sandbar WMA", "Parking Lot")[1] == "Sandbar WMA parking" and f("Refrigerator Flats Access")[1] == "Refrigerator Flats Access" and f(None)[0] is None
assert "Notes" not in lot["fields"] and lot["coded"] == ("ANRUnit",)

# ---- read(): the domain's words go in, and where they can't be read no number stands as a name ----
g = gpd.GeoDataFrame(dict(Name=[None, "Bear Lot"], ANRUnit=[792.0, 519.0], Access=[None, None], Condition=[None, None]), geometry=[shapely.Point(-72.7, 44.2)] * 2, crs=4326)
import accesspoints as P, ridb
P._g, ridb.points = (lambda url, *a, **k: g.copy() if url.endswith("FPR_WM_NOCACHE/MapServer/23") else None), lambda *a: None
T.domain = lambda url, field: {"792": "Camel's Hump State Park"}
assert T.read(("VT",), None).name.tolist() == ["Camel's Hump State Park", "Bear Lot"]


def down(*a):
    raise OSError("down")


T.domain = down
assert T.read(("VT",), None).name.tolist() == ["Bear Lot"]
assert "Vermont F&W" in T.state_sources() and not {"FLTFI (FHWA)", "NPS", "USACE"} & T.state_sources()
# the towns' places (UVM's list): what each is by its name, and only those free to all
t = T._vt_town
assert t("Freemans Launch") == "walk-in access" and t("Eagle Park Boat Launch") == "boat ramp" and t("Mill Pond Winooski Canoe Access") == "hand launch"
assert t("Heinenberg Drive Fishing Pier") == "fishing pier" and t("Perkins Pier Boat access") == "boat ramp"
assert all("Free_Access='Yes'" in s["where"] for s in T.SOURCES if s["source"] == "Vermont towns") and "Vermont towns" in T.state_sources()
assert T.rough() == {"Vermont towns": 200, "USFS": 100}
print("test_vt_access: ok")
