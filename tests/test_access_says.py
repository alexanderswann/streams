"""The places people are sent to (accesswords.py, accesssites.py, lakeaccess.py, map_places.js): what an agency says of its own site is on its
card (closed and why, the season, a fee), whose site it is and that it is open though the land around is private, one mark a place, a lake's
closed ramps on its card, orders that close an area; and the opposite: no official public site called private, no closed place with a plain
Directions and nothing said, nothing written where no one said anything."""
import io, contextlib, datetime, json, os, shutil, subprocess, sys, tempfile
import geopandas as gpd, pandas as pd, shapely
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import accesssites as S, accesswords as W, lakeaccess as L, placerules

CRS = 32617
LON, LAT = -81.0, 36.0
O = gpd.GeoSeries([shapely.Point(LON, LAT)], crs=4326).to_crs(CRS).iloc[0]
at = lambda dx, dy=0: gpd.GeoSeries([shapely.Point(O.x + dx, O.y + dy)], crs=CRS).to_crs(4326).iloc[0]


def pts(*rows):
    c = ("name", "kind", "url", "note", "fee", "capacity", "parking", "source", "status", "atype", "water")
    return gpd.GeoDataFrame([{**dict.fromkeys(c), "parking": False, **{k: v for k, v in r.items() if k != "x"}} for r in rows], geometry=[at(*(r["x"] if isinstance(r["x"], tuple) else (r["x"],))) for r in rows], crs=4326)


def land(d, cls, names=(), **k):
    """A land_data.js whose one piece of class `cls` (0 public .. 3 private) lies around the points; n: the holding's name."""
    def enc(ring):
        out, a0, o0 = [], 0, 0
        for lo, la in ring:
            a1, o1 = round(la * 1e5), round(lo * 1e5)
            for v in (a1 - a0, o1 - o0):
                v = ~(v << 1) if v < 0 else v << 1
                while v >= 0x20:
                    out.append(chr((0x20 | (v & 0x1F)) + 63)); v >>= 5
                out.append(chr(v + 63))
            a0, o0 = a1, o1
        return "".join(out)
    r = list(shapely.box(LON - .1, LAT - .1, LON + .1, LAT + .1).exterior.coords)[:-1]
    with open(f"{d}/land_data.js", "w") as f:
        f.write("window.LAND=" + json.dumps({"f": [{"c": cls, "r": [[enc(r)]], **k}], "s": list(names), "o": [], "y": [], "g": []}) + ";\n")
    return d


site = lambda src, name, x, **w: dict(src=src, lon=at(x).x, lat=at(x).y, name=name, w=w)
said = lambda *s, closed=(): dict(read="2026-12-30", sites=list(s), closed=list(closed))

# ---- 1. an agency's own public site on ground whose parcel is private: whose it is, open at the site, the land around as it is ----
with tempfile.TemporaryDirectory() as d:
    priv = land(d, 3, n=0)
    c = S.clean(pts(dict(name="Black Bear", kind="access", source="NCWRC", atype="boat ramp", x=0), dict(name="A lot", kind="parking", source="OSM", x=900),
                    dict(name="Wilson", kind="access", source="WGFD", atype="boat ramp", x=2000)), said(), CRS, priv)
    own = dict(zip(c.name, c.own_line))
    assert own["Black Bear"].startswith("Public access listed by the NC Wildlife Resources Commission: open to the public at the site.") and "The land around it is private: ask the owner" in own["Black Bear"], own
    assert own["Wilson"].startswith("Public access of Wyoming Game and Fish") and not own["A lot"], own          # (OpenStreetMap is no agency)
    # land that is only on no public list is not called private: it may be the agency's own strip
    c = S.clean(pts(dict(name="Colter Bay", kind="parking", source="NPS", x=0)), said(), CRS, land(d, 3))
    assert "on no public list" in c.own_line[0] and "is private" not in c.own_line[0], c.own_line[0]
    # the opposite: on public land nothing is said of private land
    c = S.clean(pts(dict(name="Black Bear", kind="access", source="NCWRC", atype="boat ramp", x=0)), said(), CRS, land(d, 0))
    assert "private" not in c.own_line[0] and "open to the public" in c.own_line[0]
    # and no source whatever whose own line calls its official place private at the site
    for s in S.WHO:
        for k in ("access", "trailhead", "parking"):
            t = S.whose(s, k, {}, "private")
            assert t and not t.lower().startswith(("private", "ask")) and ("private" not in t.split(". ")[0]), (s, k, t)

# ---- 2. closed, seasonal, permit, booking: the agency's own words ----
pk = pts(dict(name="Penland", kind="access", source="NCWRC", atype="fishing pier", x=0), dict(name="Gone Creek Campground", kind="access", source="Oregon State Marine Board", atype="boat ramp", x=1000),
         dict(name="Open Ramp", kind="access", source="Oregon State Marine Board", atype="boat ramp", status="no closure", x=2000), dict(name="High Prairie", kind="trailhead", source="USFS", status="closed", x=3000))
c = S.clean(pk, said(site("Oregon State Marine Board", "Gone Creek Campground", 1005, k="in", t="Gone Creek is closed for the season.", s="the Oregon Marine Board", fee="yes", season="May - August"),
                     site("Oregon State Marine Board", "Open Ramp", 2003, fee="$5 per vehicle", season="June - October", permit="A permit is needed"),
                     closed=[dict(src="NCWRC", name="Penland", county="Mitchell", w=dict(k="in", t="Closed until further notice: hurricane damage.", s="NC Wildlife Resources Commission, its page of closed areas", u="https://x", d="2026-12-30"))]), CRS)
w = dict(zip(c.name, c.w))
assert w["Penland"]["k"] == "in" and "hurricane" in w["Penland"]["t"] and w["Gone Creek Campground"]["k"] == "in" and w["High Prairie"]["k"] == "in", w
assert "season" not in w["Gone Creek Campground"] and w["Open Ramp"]["season"] == "June - October" and "k" not in w["Open Ramp"], w
lbl = {}
F = {f["properties"]["n"]: f["properties"] for f in S.features(c, lbl)["features"]}
rule = lambda n: lbl["place_rules"][F[n]["ru"]]
assert "hurricane" in rule("Penland")["t"] and "closed" in F["Penland"]["st"] and rule("High Prairie")["t"].startswith("The Forest Service lists it as closed")
# nobody said anything: nothing is written, no "no closure"
assert F["Open Ramp"].get("ru") is None and not F["Open Ramp"].get("st") and F["Open Ramp"]["fee"] == "$5 per vehicle" and F["Open Ramp"]["pm"] == "A permit is needed"
assert "no closure" not in json.dumps([lbl, F])
F2 = S.features(c.assign(atype=pd.Series([float("nan"), "boat ramp", None, None], dtype=object), capacity=[5.0, None, float("nan"), "12"]), {})["features"]
assert all(v == v for f in F2 for v in f["properties"].values()) and [f["properties"].get("cap") for f in F2] == ["5", None, None, "12"], F2
# the words themselves: a year gone by is no season, "open all year" none, a date reads as English
assert W.season("Year-round") is None and W.season("2019 Season: May 1 - Sep 1") is None and W.season("May") == "Opens in May" and W.season("July 1") == "Opens July 1"
assert W.hours("Open 24 hours") is None and W.hours("day use only, 6:00 a.m. to 10:00 p.m").endswith("p.m.")
# a page of closures outranks the layer that still says open, by the site's name in its own agency alone
# a mark beside a closed site of another name says so and keeps its directions; one farther off, or with a word of its own, stays as it is
p_ = gpd.GeoSeries([at(0)], crs=4326)[0]
c = S.clean(pts(dict(name="Olallie Lake Day Use", kind="parking", source="RIDB (USDA Forest Service)", x=30), dict(name="Olallie Butte", kind="trailhead", source="USFS", x=900)),
            said(dict(src="USFS", lon=p_.x, lat=p_.y, name="OLALLIE LAKE RESORT", w=dict(k="in", t="The Forest Service lists it as closed."))), CRS)
assert c.w[0]["k"] == "care" and c.w[0]["t"] == "Olallie Lake Resort, 100 ft from here, is closed." and c.w[0]["s"].startswith("Forest Service") and c.w[0]["d"] and "k" not in c.w[1], c.w.tolist()
# the page's "Charles D. Owen Park" is the layer's "Charles Owen Park" (Buncombe County: closed on the page, open in the layer); a name only like it is not joined, and told
assert S.core("Charles D. Owen Park") == S.core("Charles Owen Park") == "charles owen park" and S.core("J. Verne Smith Park") != S.core("Smith Park")
out_ = io.StringIO()
with contextlib.redirect_stdout(out_):
    c = S.clean(pts(dict(name="Charles Owen Park", kind="access", source="NCWRC", atype="fishing pier", x=0), dict(name="Wolf Song Ridges", kind="access", source="NCWRC", atype="boat ramp", x=9000)),
                said(closed=[dict(src="NCWRC", name=n_, county="Buncombe", w=dict(k="in", t="Closed until further notice: hurricane damage.", s="x")) for n_ in ("Charles D. Owen Park", "Wolf Song Ridge")]), CRS)
assert c.w[0]["k"] == "in" and "open to the public" not in (c.own_line[0] or "") and "k" not in c.w[1] and "Wolf Song Ridge (Buncombe) and Wolf Song Ridges" in out_.getvalue() and "Owen" not in out_.getvalue().split("NOTE")[1], out_.getvalue()
c = S.clean(pts(dict(name="Penland", kind="access", source="TWRA", atype="boat ramp", x=0)), said(closed=[dict(src="NCWRC", name="Penland", county="Mitchell", w=dict(k="in", t="Closed", s="x"))]), CRS)
assert "k" not in c.w[0], c.w[0]

# ---- 3. the way in: the start of a creek says it where it is at a closed place; the road without a name gets the nearest named one ----
c = S.clean(pk, said(), CRS)                 # High Prairie, closed, at 3000 m
rows = pd.DataFrame({"th_lat": [at(3010).y, at(500).y, None], "th_lon": [at(3010).x, at(500).x, None], "th_road": [None, "Ridge Road", None], "th_closed": [None, "closed until May", None]})
roads = gpd.GeoDataFrame({"name": ["Laurel Road", None]}, geometry=[shapely.LineString([at(2990, 300), at(3100, 300)]), shapely.LineString([at(3000, 10), at(3100, 10)])], crs=4326)
gates = gpd.GeoDataFrame({"road": ["Ridge Road"], "source": ["NCWRC"]}, geometry=[shapely.LineString([at(400), at(600)])], crs=4326)
n = S.starts(rows, c, CRS, roads, gates)
assert n == (1, 1, 1, 0) and "High Prairie" in rows.th_closed[0] and "closed" in rows.th_closed[0].lower() and rows.th_near[0] == "Laurel Road" and rows.th_near[1] is None, (n, rows)
assert rows.th_closed[1].startswith("closed until May · Ridge Road has a gate that is open only part of the year") and rows.th_closed[2] is None, rows.th_closed[1]
assert [x[2] for x in S.shut_list(c, lbl)] == ["High Prairie"]
rows["th_closed"] = None
S.starts(rows, None, CRS, None, gates.assign(reason="Seasonal closure January 2nd- April 1st (as of Dec 18)", source="National Forests in North Carolina"))
assert rows.th_closed[1] == "Ridge Road is closed January 2nd to April 1st (National Forests in North Carolina)" and rows.th_near.isna().all(), rows.th_closed[1]

# ---- 4. a lake: its closed ramp, its agency's other name; a lake next door keeps its own name ----
lake = lambda x, r=150: at(0) and shapely.Point(O.x + x, O.y).buffer(r)
lk = gpd.GeoDataFrame({"name": ["Hall Pond", "Mill Pond", "Beaver Pond"], "agency_name": [None, None, None], "agency": [None] * 3}, geometry=[lake(0), lake(3000), lake(3500)], crs=CRS)
acc = S.clean(pts(dict(name="Rose Valley Lake", kind="access", source="PFBC", atype="boat ramp", water="Rose Valley Lake", x=(170, 0)), dict(name="Beaver Pond", kind="access", source="PFBC", atype="boat ramp", x=(3170, 0))),
              said(closed=[]), CRS, None, [dict(lon=at(170).x, lat=at(170).y, near=100.0, creek=None, name="Rose Valley Lake", w=dict(k="in", t="Closed: the lake is drawn down.", s="PFBC", d="2026-12-30"))])
L.other_names(lk, acc)
assert lk.agency_name.tolist()[0] == "Rose Valley Lake" and lk.name_who[0] == "PFBC" and lk.agency_name.isna().tolist()[1:] == [True, True], lk
shut = L.shut_sites(lk, acc)
assert shut[0] and shut[0][0][:2] == ("Rose Valley Lake", "Closed: the lake is drawn down.") and shut[1] is None and shut[2] is None, shut

# ... and the search finds the lake by both names, and says that a ramp is closed
import mapsearch
from shapely.geometry import mapping
f_ = lambda g, **p: dict(type="Feature", properties=p, geometry=mapping(g))
rows_ = mapsearch.lakes(dict(lakes=dict(features=[f_(shapely.box(-81, 36, -80.99, 36.01), tip="Hall Pond · 362 acres · trout", aka="Rose Valley Lake"), f_(shapely.box(-82, 36, -81.99, 36.01), tip="Mill Pond · 5 acres")])))
assert [r[0] for r in rows_] == ["Hall Pond", "Rose Valley Lake", "Mill Pond"] and "Hall Pond on this map" in rows_[1][1] and rows_[1][2:] == rows_[0][2:], rows_
rows_ = mapsearch.access(dict(parking=dict(features=[f_(at(0), k="access", n="Penland", t="fishing pier", st="closed", src="NCWRC"), f_(at(9), k="trailhead", n="High Prairie", st="closed", src="USFS"), f_(at(9), k="access", n="Open", t="boat ramp", src="NCWRC")])))
assert [r[2] for r in rows_] == ["Fishing pier · closed · NCWRC", "Trailhead · closed · USFS", "Boat ramp · NCWRC"], rows_

# ---- 5. one mark a place; a pier no ramp ----
c = S.clean(pts(dict(name="Bigelow Pond Boat Launch", kind="access", source="CT DEEP", atype="boat ramp", x=0), dict(name="Bigelow Pond", kind="parking", source="CT DEEP", x=80),
                dict(name="Bigelow Pond", kind="parking", source="CT DEEP", x=2500), dict(name="Ridge Lake Fishing Pier", kind="access", source="NCWRC", atype="boat ramp", x=6000)), said(), CRS)
assert len(c) == 3 and c.kind.tolist().count("access") == 2 and c.park.notna().sum() == 1, c[["name", "kind", "park"]]          # (the far lot stays its own; the merged one keeps the lot's point for the directions)
assert dict(zip(c.name, c.atype))["Ridge Lake Fishing Pier"] == "fishing pier"
# two agencies' marks of one river access half a mile apart are one, by the list that knows its kind; a lake's ramp and its bank are two, and so are two accesses of one agency
# a Forest Service boating site no other list names a kind for: a hand launch only where its name says so
c = S.clean(pts(*[dict(name=n_, kind="access", source="USFS", atype="hand launch", x=5000 * i_) for i_, n_ in enumerate(("Dark Day Boating Site", "Mooreville (Boatramp)", "Smith Bridge Hand Launch", "Toccoa River Canoe Launc"))]), said(), CRS)
assert c.atype.tolist() == ["boat launch", "boat ramp", "hand launch", "hand launch"], c.atype.tolist()
c = S.clean(pts(dict(name="Sheep Gulch Boating Site", kind="access", source="USFS", atype="hand launch", x=0), dict(name="Sheep Gulch", kind="access", source="WGFD", atype="boat ramp", x=470),
                dict(name="Fishermen's Bend Recreation Area", kind="access", source="BLM fishing sites", atype="walk-in access", x=5000), dict(name="Fishermens Bend Recreation Site", kind="access", source="Oregon State Marine Board", atype="boat ramp", x=5530),
                dict(name="Lake Mary", kind="access", source="CDFW", atype="boat ramp", x=9000), dict(name="Lake Mary Fishing Site", kind="access", source="USFS", atype="walk-in access", x=9550),
                dict(name="Rose Valley", kind="access", source="PFBC", atype="boat ramp", x=15000), dict(name="Rose Valley", kind="access", source="PFBC", atype="boat ramp", x=15600)), said(), CRS)
assert c.source.tolist() == ["WGFD, USFS", "Oregon State Marine Board, BLM fishing sites", "CDFW", "USFS", "PFBC", "PFBC"] and c.atype.tolist()[:2] == ["boat ramp"] * 2, c[["name", "source", "atype"]]

# ---- 6. the orders that close an area; the rest of a forest's orders stay out ----
box = shapely.box(LON - .02, LAT - .02, LON + .02, LAT + .02)
fr = gpd.GeoDataFrame({"name": ["Teton Division Winter Travel", "Food Storage", "Alpine Feedground", "Old Winter Closure"], "kind": ["", "", "", ""],
                       "reason": ["Bridger-Teton National Forest · Going into or being upon the area is prohibited except on Designated Routes · 04-03-25-001", "food storage required", "No motorized access to the feedground", "Going into the winter range is prohibited"],
                       "start": ["2025-12-01 12:00", "2025-01-01", "2024-11-16", "2020-12-01"], "end": ["2028-05-01 12:00", "2029-01-01", "2028-04-30", "2022-04-01"], "source": ["Bridger-Teton NF"] * 4, "link": [None] * 4}, geometry=[box] * 4, crs=4326)
got = S.orders(CRS, None, fr, "2026-12-30", today=datetime.date(2026, 12, 30))
assert [r["k"] for r, _ in got] == ["in", "care"] and got[0][0]["y"] == ["12-01", "05-01"] and "closed to everyone from Dec 1 to May 1" in got[0][0]["t"] and got[0][0]["z"] == "2028-05-01", [r for r, _ in got]
line = shapely.LineString([(O.x, O.y), (O.x + 500, O.y)])
far = shapely.LineString([(O.x + 9e4, O.y), (O.x + 9e4 + 500, O.y)])
assert S.within([line, far, O], got) == ["0,1", None, "0,1"]
# a rule on a creek is on the reaches of its name around its point only
rows_ = [dict(lon=LON, lat=LAT, near=4000.0, creek="Mossy Creek", land=None, kind="care", name="Mossy Creek", w=dict(k="care", t="A free permit is needed.", s="Virginia DWR", d="2026-12-30"))]
(r_, i_), = S.on_creeks(["Mossy Creek", "Mossy Creek", "Other"], [line, far, line], rows_, CRS)
assert list(i_) == [0] and r_["k"] == "care"
tab = W.table()
assert not [r for r in tab if r["kind"] not in ("in", "care", "ask", "permit", "land") or (r["w"].get("k") or ("land" if r["kind"] == "land" else "permit")) != r["kind"]]
assert all(r["read"] and r["src"] and r["url"].startswith("https://") and int(r["ask_days"]) and (r["land"] or r["lat"]) and (not r["land"] or r["lat"] is None) for r in tab), tab
# a rule of a piece of land, by its holding's name: on the creek in it (ten anglers at a time), a licence for everyone on the places' cards alone
with tempfile.TemporaryDirectory() as d:
    rows_ = [dict(x, land=p) for x, p in ((next(r for r in tab if r["name"] == "McCloud River Preserve"), "^mccloud river preserve"), (next(r for r in tab if r["kind"] == "permit"), "preserve @ the nature conservancy"), (tab[0], None))]
    L_ = S.on_land(land(d, 1, names=["McCloud River Preserve", "The Nature Conservancy"], n=0, o=1), rows_, CRS)
    assert [x["kind"] for x, _ in L_] == ["care", "permit"] and S.within([line, far], [(x["w"], g) for x, g in L_ if x["kind"] == "care"]) == ["0", None]
    c = S.clean(pts(dict(name="Lot", kind="parking", source="OSM", x=0), dict(name="Far", kind="parking", source="OSM", x=90000)), said(), CRS)
    assert S.land_permits(c, L_, CRS) == 1 and "license" in c.w[0]["permit"] and "permit" not in c.w[1] and "k" not in c.w[0]
    assert S.on_land(land(d, 1, names=["Other Preserve", "X"], n=0, o=1), rows_, CRS) == [] and S.on_land("/nowhere", rows_, CRS) == []

# ---- 6a. closed water supplies (Portland's Bull Run, data/closed_waters.geojson) and land listed as closed: nobody is sent in, by any card ----
import closedwaters
OR = 26910
areas = [a for a in closedwaters.areas(OR, "/nowhere") if a[0].get("place") == "Bull Run Watershed"]
xy = lambda *c: gpd.GeoSeries(gpd.points_from_xy([x for x, _ in c], [y for _, y in c]), crs=4326).to_crs(OR).values
inside, outside = (-121.829, 45.454), (-121.740, 45.268)
road = shapely.LineString([xy(inside)[0], shapely.Point(xy(inside)[0].x + 5000, xy(inside)[0].y)])
assert [bool(x) for x in S.shut_land(xy(inside, outside), areas, None)] == [True, False]
assert S.shut_land(xy(inside), areas, [road]) == [None]          # (a public through road stays open)
land_ = lambda p: S.shut_land(p, areas, None)
f0 = gpd.GeoDataFrame({"name": ["Lake lot", "Trillium lot"], "kind": "parking", "source": "OSM", "url": None, "note": None, "fee": None, "capacity": None, "parking": True, "status": None, "atype": None, "water": None}, geometry=gpd.points_from_xy(*zip(inside, outside)), crs=4326)
c = S.clean(f0, said(), OR)
assert S.in_shut_land(c, OR, land_) == 1 and c.w[0]["k"] == "in" and "drinking water" in c.w[0]["t"] and not c.w[1].get("k"), c.w.tolist()
# an agency's own site on land that only PAD-US lists as closed: both are said, and it keeps its directions
mil = [(dict(t="Listed as closed to the public: Fort X, military land. Don't go in without permission.", s="PAD-US", u="https://p"), areas[0][1], 0)]
c = S.clean(f0.assign(source=["Oregon State Marine Board", "OSM"], kind="access"), said(), OR)
assert S.in_shut_land(c, OR, lambda p: S.shut_land(p, mil, None)) == 1 and c.w[0]["k"] == "care" and "military land" in c.w[0]["t"] and c.own_line[0]
rows = pd.DataFrame({"th_lat": [inside[1], outside[1]], "th_lon": [inside[0], outside[0]], "th_road": ["Road 10", None]})
n = S.starts(rows, None, OR, None, None, land_)
assert n == (0, 0, 0, 1) and rows.th_closed[0].startswith("its start is closed to the public: Portland's drinking water") and rows.th_closed[1] is None, rows
lbl_w = {}
got = S.shut_starts(lbl_w, [(inside[1], inside[0]), (outside[1], outside[0])], OR, land_)
assert got == [[45.454, -121.829, "This road", 0, "t"]] and lbl_w["place_rules"][0]["k"] == "in"

# ---- 6b. one notice for several roads: a road's reason is about it; a road that isn't on the notice isn't closed by it ----
import roadclosures
why = "Seasonal road closures \u00b7 Heintooga Ridge Road, Parson Branch Road, and Rich Mountain Road are closed for the season."
cl = gpd.GeoDataFrame({"source": ["Park"] * 4 + ["Virginia 511"], "road": ["Greenbrier Road", "Little Greenbrier Road", "Rich Mountain Road", "Balsam Road", "US-220S"], "start": "2026-10-31", "end": "2027-05-01",
                       "reason": [why] * 3 + ["Balsam Road closed \u00b7 Balsam Road is closed.", "On US-220, in the vicinity of Indian Grave Rd; Rt. 675, delays. The left lane is closed."]}, geometry=[shapely.Point(0, 0)] * 5, crs=4326)
t = roadclosures.tell(cl)
assert t.road.tolist() == ["Little Greenbrier Road", "Rich Mountain Road", "Balsam Road", "US-220S"] and t.reason.tolist() == ["Seasonal road closures", why, cl.reason[3], cl.reason[4]], t[["road", "reason"]]
assert roadclosures.tell(cl.iloc[[0]]).road.tolist() == ["Greenbrier Road"] and roadclosures.tell(None) is None          # (alone on its notice it stays)

# the same at the source (07_road_closures.py): the names found longest first, each with the sentence that names it
import re
key = lambda n: r"\b" + r"\s+".join(re.escape(w) for w in re.sub(r"(?i)\b(?:road|motor nature trail)\b", " ", n).split()) + r"\b"
got = dict(roadclosures.notice(["Seasonal road closures", "<p>Roaring Fork Motor Nature Trail is closed. Little Greenbrier Road is closed for the season.</p>", "", "Rich Mountain Road and Parson Branch Road are closed for the season."],
                               {"Greenbrier Road", "Little Greenbrier Road", "Rich Mountain Road", "Parson Branch Road", "Roaring Fork Motor Nature Trail", "Kuwohi Road"}, key))
assert sorted(got) == ["Little Greenbrier Road", "Parson Branch Road", "Rich Mountain Road", "Roaring Fork Motor Nature Trail"] and got["Little Greenbrier Road"] == "Seasonal road closures \u00b7 Little Greenbrier Road is closed for the season.", got
assert dict(roadclosures.notice(["Greenbrier Road closed", "", "", ""], {"Greenbrier Road", "Little Greenbrier Road"}, key)) == {"Greenbrier Road": "Greenbrier Road closed"}

# ---- reading them: the agencies' layers and pages as they answer; a source that fails keeps its last copy and its day ----
import netfetch
class R:
    def __init__(self, j=None, text="", code=200): self.j, self.text, self.code = j, text, code
    def json(self): return self.j
    def raise_for_status(self):
        if self.code != 200: raise RuntimeError(self.code)
asked = []
def answer(method, url, **kw):
    asked.append((url, kw["headers"]["User-Agent"]))
    if "Boating_Access_Sites_OA" in url:
        return R(dict(features=[dict(type="Feature", properties=dict(site_name="X", launch_type="Trailered Boat Launch", owner="County"), geometry=dict(type="Point", coordinates=[-121.0, 44.0]))]))
    if url.startswith("https://www.ncwildlife.gov"):
        return R(text="<table><tr><th>Area Name</th><th>County</th><th>Reason</th></tr><tr><td>Penland</td><td>Mitchell</td><td>Hurricane damage</td></tr></table>") if down is None else R(code=503)
    if down:
        raise RuntimeError("down")
    return R(dict(features=[]))
with tempfile.TemporaryDirectory() as d:
    keep, netfetch.request, W.time.sleep, sd = (netfetch.request, W.time.sleep, netfetch._dir), answer, lambda s: None, None
    netfetch._dir = lambda: d
    try:
        down = None
        W.save(f"{d}/w.json", ("NC", "OR"), (-122, 35, -80, 45))
        w1 = json.load(open(f"{d}/w.json"))
        assert w1["closed"] and w1["closed"][0]["name"] == "Penland" and w1["closed"][0]["w"]["d"] == datetime.date.today().isoformat(), w1
        assert all(u == "stream-map-research/0.1 (automated reader; academic)" for _, u in asked) and not any("pfbc" in u.lower() or "georgia" in u.lower() for u, _ in asked), asked
        # the page is down the next time: its last copy, with the day that one was read
        import gzip
        for f in os.listdir(d):
            if f.startswith("accesspage_"):
                j = json.load(gzip.open(f"{d}/{f}", "rt")); j["fetched"] = "2026-11-02T03:04:05"
                with gzip.open(f"{d}/{f}", "wt") as g: json.dump(j, g)
        down = True
        W.save(f"{d}/w.json", ("NC",), (-122, 35, -80, 45))
        w2 = json.load(open(f"{d}/w.json"))
        assert w2["closed"][0]["w"]["d"] == "2026-11-02", w2
        try:
            W._page("https://x", lambda *a, **k: R(text="<p>We have moved</p>")); assert False
        except RuntimeError as e:
            assert "no table" in str(e)
    finally:
        netfetch.request, W.time.sleep, netfetch._dir = keep

# ---- the page's own code (map_places.js), on a day of its own ----
if shutil.which("osascript"):          # (a Mac's; the Linux builder has none)
    js = open(os.path.join(HERE, "..", "scripts", "map_places.js"), encoding="utf-8").read()
    D = dict(lbl=dict(orders=[dict(t="Winter range: closed to everyone.", s="Caribou-Targhee NF, order 1", k="in", y=["12-15", "03-30"], z="2030-03-30"), dict(t="Fire closure.", s="Plumas NF", k="in", z="2026-12-31")],
                      place_rules=[dict(t="Closed until further notice.", s="NCWRC, its page", u="https://x", d="Dec 30, 2026", k="in"), dict(t="Limited parking.", s="DWR", k="care")],
                      closed_places=[[36.0, -81.0, "High Prairie Trailhead", 0, "t"], [36.1, -81.0, "Penland", 0, "a"]]))
    run = """var window = globalThis; window.PLACES_DAY = "%s"; """ + js + """
    const D = """ + json.dumps(D) + """, P = placeSay, dir = (a, b) => `maps:${a},${b}`, ic = () => "", info = {lngLat: {lat: 36, lng: -81}};
    JSON.stringify({now: P.noWay({oc: "0"}, D), fire: P.noWay({oc: "1"}, D), lines: P.orderLines({oc: "0,1"}, D), none: P.orderLines({}, D),
      th: P.closedAt(36.0004, -81, D), site: P.closedAt(36.1004, -81, D), far: P.closedAt(36.01, -81, D),
      shut: P.card({n: "Penland", k: "access", t: "fishing pier", ru: 0, st: "closed", src: "NCWRC", u: "https://ncwildlife.org/a"}, info, D, dir, ic),
      care: P.card({n: "Joshua Falls", k: "access", ru: 1, src: "Virginia DWR", ow: "Public access of Virginia DWR: open to the public at the site."}, info, D, dir, ic),
      open: P.card({n: "Open Ramp", k: "access", t: "boat ramp", src: "USFS", fee: "yes", se: "June - October", pl: "[36.5,-81.5]", u: "https://www.fs.usda.gov/x"}, info, D, dir, ic),
      road: [["", ""], ["2026-12-01 08:00", "2026-12-20 17:00"], ["2027-01-10 08:00", "2027-01-12 08:00"], ["2026-12-01 08:00", "2027-02-01 08:00"]].map(([a, b]) => P.closureWhen({start: a, end: b, when: "upcoming (7 days)"}))})"""
    ask = lambda day: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", run % day], capture_output=True, text=True, timeout=60).stdout)
    a, b = ask("2026-12-30"), ask("2027-07-04")
    assert a["now"] and a["fire"] and not b["now"] and not b["fire"], (a["now"], a["fire"], b["now"], b["fire"])
    assert a["lines"].count('class="shut"') == 2 and 'class="shut off"' in b["lines"] and "Fire closure" not in b["lines"] and a["none"] == ""
    # a closed place: said, with whose word and when, and no Directions; a warning keeps them, under it
    assert "sh-go" not in a["shut"] and "Closed until further notice." in a["shut"] and "read Dec 30, 2026" in a["shut"] and ">NCWRC</a>" in a["shut"]
    assert "Limited parking." in a["care"] and "sh-go" in a["care"] and "open to the public at the site" in a["care"]
    assert "maps:36.5,-81.5" in a["open"] and "Directions to its parking" in a["open"] and "A fee or a pass is needed" in a["open"] and "Season: June - October" in a["open"] and ">Forest Service</a>" in a["open"] and 'class="shut' not in a["open"]
    assert a["th"]["hard"] and not a["site"]["hard"] and a["far"] is None
    # ... a creek's or a fall's Directions (map_shell.js goHtml): none to a closed lot or from a closed area, a line over them by a closed ramp
    sh = open(os.path.join(HERE, "..", "scripts", "map_shell.js"), encoding="utf-8").read()
    go = run % "2026-12-30" + "; const O = {D}, dirUrl = dir; " + sh[sh.index("  function goHtml("):sh.index("  // an access site, a trailhead")] + """
    JSON.stringify([goHtml([36.0004, -81], "Directions to the trailhead", {}), goHtml([36.1004, -81], "Directions to the creek", {}), goHtml([36.01, -81], "Directions", {}), goHtml([36.01, -81], "Directions", {oc: "0"}), goHtml(null, "x", {}), placeSay.startLine({name: "Lot", r: {k: "in", t: "McKenzie Bridge Campground is closed."}})])"""
    lot, ramp, plain, area, none, own = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", go], capture_output=True, text=True, timeout=60).stdout)
    assert "High Prairie Trailhead, where the way in starts, is closed until further notice." in lot and "sh-go" not in lot
    assert "Penland, where the way in starts" in ramp and "sh-go" in ramp and "Directions to the creek" in ramp and "shut" not in plain and "sh-go" in plain and area == none == ""
    assert "Lot, where the way in starts: McKenzie Bridge Campground is closed." in own, own          # (an agency's own sentence keeps its capitals)
    # a road closure's state comes from its dates on the day it is looked at
    assert a["road"][1] == "Over since Dec 20, by its dates" and a["road"][2].startswith("Planned from Jan 10") and a["road"][3] == "Closed since Dec 1, until Feb 1" and "upcoming" not in " ".join(a["road"]), a["road"]
# ---- 9. the audit's check on a built map: directions into a closed water supply break it; a start that says so, or on a public road, doesn't ----
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
import access_says as Q
f_ = lambda ll, **p: dict(type="Feature", geometry=dict(type="Point", coordinates=list(ll)), properties=p)
lay = dict(parking=dict(features=[f_(inside, n="Lake lot"), f_(inside, n="Shut lot", ru=0), f_(outside, n="Trillium lot")]), trailheads=dict(features=[f_(inside, tip="Road 10"), f_(outside, tip="Road 2656")]))
txt = f'{{"th":[{inside[1]},{inside[0]}]}},{{"th":[{outside[1]},{outside[0]}]}}'
q = lambda told, ways=None: [(k, n) for k, n, _ in Q.sent_in(lay, txt, [dict(k="in", t="Closed.")], told, areas, ways, OR)]
assert q([]) == [("parking", "Lake lot"), ("start points", "Road 10"), ("a card's directions", "45.45400, -121.82900")], q([])
assert q([[45.454, -121.829, "This road", 0, "t"]]) == [("parking", "Lake lot")] and q([], [road]) == []

print("test_access_says: ok")
