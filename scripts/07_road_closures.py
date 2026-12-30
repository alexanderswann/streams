"""Fetch current road closures for the mountain roads in every study area and write them as lines.

Sources (all live, re-run this script to refresh):
  - Caltrans Lane Closure System (D6 Fresno/Kern, D7 Los Angeles/Ventura, D8 San Bernardino/Riverside,
    D12 Orange): mountain highways, begin/end points.
    Each closure is routed along the OSM highway network between its two points.
  - LA County Public Works road closures (polylines).
  - San Bernardino County Public Works road closures (polylines).
  - Riverside County TLMA road closures (polylines) and Ventura County PWA closures (points with from / to cross
    streets, drawn along the named road between them). Orange County's feed is empty and Kern has none.
  - OSM ways tagged access/motor_vehicle = no/private: gated roads closed to public vehicles (static).
USFS closure orders are published only as PDFs and are not included.

Outside California (config.py `sources`; each feed was fetched and checked on 2026-11-18, none needs a key):
  grte_roads      Grand Teton National Park's road status (lines): closed, travel impacted, over-snow only
  teton_county    Teton County, Wyoming, emergency road closures (lines; active ones only)
  gdot_511        Georgia 511 events (points with the event's line, Google-encoded); refreshed every 15 minutes
  ne_compass      New England Compass work-zone feed (WZDx GeoJSON): Vermont's closures, seasonal ones included
                  (Lincoln Gap, Smugglers Notch), and lane closures
  id_511          Idaho 511's work-zone feed (WZDx 4.1 GeoJSON, checked 2026-11-19; its event API needs a key): road
                  work closures on the Idaho side of the Jackson map (Teton Valley, Palisades)
  vdot_511        Virginia 511's map files (points; the wording says whether the road is closed). Undocumented
                  files behind 511.vdot.virginia.gov: they may move
  blri_roads      Blue Ridge Parkway closures: the park's web table of milepost sections (a section whose Status
                  says Closed; in one that is open, the milepost ranges its notes call closed), drawn between the
                  park's milepost points along OSM roads
WYDOT's highway conditions and Connecticut's closures have no feed that works without an account: not included.

Which closures the approach times count (08_hike.py, 09_drive.py; 2026-11-22, audit finding 1). The times are for the
season the map scores (mid-July, the day of 10_sun.py's sun hours), so a full closure cuts its road only if it will
still be in force then (in_season), by the closure's own dates and words, never by road or park:
  - an end date (the feed's, or one its notes give: "closed November 1 to April 30", "Through May31", "until
    mid-May"): counted if it falls on or after the coming mid-July; one before it (a winter gate, a night's work, a
    county closure whose reopening date has passed) is not
  - no end date: counted if it has been in force since before last mid-July (it stayed shut through a summer: Angeles
    Crest Highway's "weather" closure since December 2025) or its notes don't call it seasonal; not counted if they
    do (winter, season, snow, muddy, icy, weather, annual)
  - no dates and no notes at all (Grand Teton's Jenny Lake Loop): as the closure it can only be reached through, if
    that one isn't counted (a road behind a winter gate); otherwise counted
  - a closure the router could not lay on its road (drawn as a straight line, placed = False) cuts nothing.
The closures not counted that are in force today become a dated note on the access line of the routes that use them
(note, joined by 09_drive.py: "Teton Park Road closed for winter until Apr 30 (as of Nov 22)").

A feed that can't be read (no network, a server that doesn't answer, an ArcGIS error sent as HTTP 200, a page cut
short: netfetch.py) is its last good copy, with a dated NOTE in the log: its closures' source says "(as of <date>)", and
the fetch time written for the map and the access-line notes is the oldest copy's. Closures that have ended since are
dropped as usual (NOW is today). A feed with no copy at all stops the step, the park and state feeds too, which used to
be left out with only a print (run_late.sh then keeps the last whole closure list, dated, and says so).
"""
import base64, gzip, json, os, re, textwrap, time, datetime as dt, requests, shapely, numpy as np, pandas as pd, geopandas as gpd, networkx as nx
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import substring
from config import AREA, REGIONS, CRS, EPSG, ROOT, MAP_OUT, SHARED, AREA_COUNTIES, raw_dir, has
from areaterrain import min_relief_m
MIN_RELIEF_M = min_relief_m()
from geomatch import relief_at
import netfetch
CA = has("ca_closures")


def merged(g):
    """A road's lines joined where they touch. A single LineString comes back as is: shapely.ops.linemerge raises
    "Cannot linemerge" on one (Ventura County's closures stopped LA's step on 2026-12-01 when a named road's union was
    one line). A MultiLineString or a collection is merged from its line parts; anything else is returned as given."""
    if g is None or g.is_empty or g.geom_type == "LineString":
        return g
    parts = [p for p in shapely.get_parts(shapely.get_parts(g)) if p.geom_type == "LineString"]
    return shapely.line_merge(shapely.multilinestrings(parts)) if parts else g

UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}
# Every time here is on the area's own clock, whichever machine builds the map: a feed's moment (epoch or ISO), "now" and
# the fetch stamp all go through the process's time zone. Until 2026-12-24 that was the build machine's, so North
# Carolina's and Virginia's road work, built on Pacific clocks, read 5:00 to 14:00 for 8:00 to 17:00.
import accesspoints, troutcal, closuretable, caltransheld, roadclosures, caltransroads, closedbridges, closuresources
from closuretable import iso
_w, _s, _e, _n = accesspoints.area_bounds()
os.environ["TZ"] = troutcal.zone_of(accesspoints.area_states(), (_w + _e) / 2, (_s + _n) / 2)
time.tzset()
NOW = dt.datetime.now()
LOOKAHEAD = dt.timedelta(days=7)  # also show closures starting within a week
# the day the approach times are for (see the docstring): the coming mid-July, and the one before it
SEASON_MONTH, SEASON_DAY = 7, 15
SEASON = dt.datetime(NOW.year + (NOW > dt.datetime(NOW.year, SEASON_MONTH, SEASON_DAY)), SEASON_MONTH, SEASON_DAY)
LAST_SEASON = SEASON.replace(year=SEASON.year - 1)
# a closure's notes that make it seasonal or a passing condition rather than damage or works (whole words, so a road
# named Snowbird, Wintergreen or Mud Creek in the notes doesn't count)
SEASONAL = re.compile(r"(?i)\bwinter\b|\bseasons?\b|\bseasonal(?:ly)?\b|\bsnow(?:fall|pack|mobiles?|y)?\b|\bover-?snow\b"
                      r"|\bannual(?:ly)?\b|\bmuddy\b|\bmud season\b|\bicy\b|\bweather\b|\b(?:upcoming|approaching|expected) (?:rain|storms?)\b"
                      r"|\bstorm (?:event|watch|warning)\b")
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?" \
       r"|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?"
END_WORDS = re.compile(rf"(?i)\b(?:to|until|till|through|thru)\s+(?:(mid|early|late)[\s-]*)?{_MON}\s*(\d{{1,2}})?(?!\d)"
                       r"(?:st|nd|rd|th)?(?:,?\s*(20\d\d))?")


def line_of(g):
    g = merged(g)
    return g if g.geom_type in ("LineString", "MultiLineString") else Point(g.representative_point().coords[0]).buffer(60).exterior


def text_end(text):
    """The reopening a closure's own notes give ("closed November 1 to April 30", "Seasonal Closure ... Through May31",
    "until mid-May") as (the day, the words to show); (None, None) if they give none. Without a year it is the next
    such day, or the last one if that was under two months ago (notes not yet updated after the reopening date)."""
    m = END_WORDS.search(str(text or ""))
    if not m:
        return None, None
    part, mon = (m.group(1) or "").lower(), "jan feb mar apr may jun jul aug sep oct nov dec".split().index(m.group(2)[:3].lower()) + 1
    last = (dt.date(2001, mon % 12 + 1, 1) - dt.timedelta(days=1)).day
    day = int(m.group(3)) if m.group(3) and 1 <= int(m.group(3)) <= last else {"early": 5, "mid": 15, "late": 25}.get(part, last)
    if m.group(4):
        end = dt.datetime(int(m.group(4)), mon, day, 23, 59)
    else:
        end = min(d for d in (dt.datetime(y, mon, day, 23, 59) for y in (NOW.year - 1, NOW.year, NOW.year + 1))
                  if d >= NOW - dt.timedelta(days=60))
    name = dt.date(2001, mon, 1).strftime("%b")
    return end, (f"{part}-{name}" if part and not m.group(3) else f"{name} {day}" if m.group(3) else name)
# Every Caltrans district, every state route and interstate inside the map (until 2026-12-02: LA's districts 6, 7, 8 and
# 12 and a list of LA's mountain highways, so the Sierra, Shasta and Feather maps got no Caltrans closures at all). On a
# conventional highway a full closure counts, and a lane closure where the road has two lanes or fewer (one-way traffic
# control on a mountain road). On a freeway, a connector or a city street only a full closure counts, and only in the
# map's mountain terrain (MIN_RELIEF_M of relief within 1 km, as the road layer's test): a city's night freeway work
# would bury the map. A closed ramp or rest area alone isn't drawn (it closes no road)
CALTRANS_DISTRICTS = range(1, 13)
LANE_MAX = 2
# Caltrans "facility" values that aren't the highway's own lanes (the others seen: Mainline, Conventional Hwy)
SIDE = re.compile(r"ramp|connector|rest area|vista|weigh|inspection|park\s*(?:and|&)\s*ride", re.I)

area = gpd.GeoSeries([box(*v["bbox"]).buffer(2000) for v in REGIONS.values()], crs=CRS).union_all()
W_, S_, E_, N_ = gpd.GeoSeries([area], crs=CRS).to_crs(4326).total_bounds

READ, MISSED, UNPLACED, LOST = set(), set(), [], set()      # the lists read here (or their kept copy), those not, and closures that no line could be found for


def listed(what, fn):
    """fn()'s answer, with the list's name kept: read, or not."""
    try:
        got = fn()
    except Exception:
        MISSED.add(str(what))
        raise
    READ.add(str(what))
    return got


def get_json(url, params=None, what=None, need="features"):
    """A feed's JSON (4 tries); when it can't be read, its last good copy (netfetch.py). `what` is the source the
    closures carry, for their "(as of <date>)". `need` is what a whole answer holds (a key, or list for a JSON list):
    an ArcGIS error sent as HTTP 200 ({"error": ...}) is no answer, not a feed with no closures."""
    def whole(r):
        js = r.json()
        return isinstance(js, list) if need is list else isinstance(js, dict) and need in js
    return listed(what or url, lambda: netfetch.last_good(f"feed-{netfetch.key(url, params)}", lambda: netfetch.fetch(
        "GET", url, tries=4, pause=(5, 10, 15), ok=lambda r: r.ok and whole(r), params=params, headers=UA,
        timeout=120).json(), what or url))


def get_text(url, what):
    """A web page (3 tries), whole (it ends in </html>); when it can't be read, its last good copy."""
    return listed(what, lambda: netfetch.last_good(f"page-{netfetch.key(url)}", lambda: netfetch.fetch(
        "GET", url, headers=UA, timeout=120, ok=lambda r: r.ok and "</html>" in r.text[-2000:].lower()).text, what))


# a feed that can't be read and has no copy yet stops the step rather than leave its closures out: run_late.sh then keeps
# the last whole closure list, which the map dates by itself (road_closures.json)
NO_FEED = (netfetch.FetchError, netfetch.NetworkDown)

# ---- OSM highway graph for routing Caltrans begin/end points ----
roads = pd.concat([gpd.read_file(f"{raw_dir(r)}/osm_roads.gpkg") for r in REGIONS], ignore_index=True)
roads = gpd.GeoDataFrame(roads, crs=CRS)
# 02e's roads: the numbers of the roads, and the Forest Service's own
_ar = gpd.read_file(f"{SHARED}/access_roads.gpkg").to_crs(CRS) if os.path.exists(f"{SHARED}/access_roads.gpkg") else roads.iloc[:0].assign(ref=None, fs_id=None)
# Every road type is routable (closed highways such as upper SR-39 are tagged as gated service roads in OSM),
# but minor roads cost 3x so routes stick to highways where they exist.
HW = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link",
      "secondary_link"}
G = nx.Graph()
for geom, cls in zip(roads.geometry, roads.highway):
    k = 1.0 if cls in HW else 3.0
    cs = [(round(x, 1), round(y, 1)) for x, y in geom.coords]
    for a, b in zip(cs[:-1], cs[1:]):
        G.add_edge(a, b, w=k * float(np.hypot(a[0] - b[0], a[1] - b[1])))
nodes = np.array(list(G.nodes))
from scipy.spatial import cKDTree
tree = cKDTree(nodes)

def route(p, q):
    """Road-following line between two points (UTM) and True; a straight line and False (not placed on its road: it
    cuts nothing in 08 / 09) if an end is over 150 m from a road, there is no path or the path is over 3x crow-flies."""
    (dp, dq), (ip, iq) = tree.query([p, q])  # (distances, indices)
    if dp > 150 or dq > 150:
        return LineString([p, q]), False
    a, b = tuple(nodes[ip]), tuple(nodes[iq])
    if a == b:
        return Point(p).buffer(60).exterior, True  # spot closure: small ring so it is visible
    try:
        path = nx.shortest_path(G, a, b, weight="w")
    except nx.NetworkXNoPath:
        return LineString([p, q]), False
    line = LineString(path)
    return (line, True) if line.length < 3 * Point(p).distance(Point(q)) + 500 else (LineString([p, q]), False)

to_utm = lambda lon, lat: gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(CRS).iloc[0].coords[0]
rows = []

# ---- Caltrans LCS ----
def caltrans(l, still_closed=None):
    """A Lane Closure System record's row; nothing when it is over, outside the map or closes no road here.
    still_closed: what to say of a closure the feed no longer lists (caltransheld.py)."""
    c = l["closure"]; b = l["location"]["begin"]; e = l["location"]["end"]
    t = c["closureTimestamp"]
    start = dt.datetime.fromtimestamp(int(t["closureStartEpoch"]))
    indefinite = t["isClosureEndIndefinite"] == "true"
    end = None if indefinite or not t["closureEndEpoch"] else dt.datetime.fromtimestamp(int(t["closureEndEpoch"]))
    if (end is not None and end < NOW) or start > NOW + LOOKAHEAD:
        return
    p = to_utm(float(b["beginLongitude"]), float(b["beginLatitude"]))
    q = to_utm(float(e["endLongitude"] or b["beginLongitude"]), float(e["endLatitude"] or b["beginLatitude"]))
    if not (area.contains(Point(p)) or area.contains(Point(q))):
        return
    # A "Full" closure of a ramp, connector or rest area closes that, not the highway: the Tejon Pass rest areas
    # and a truck escape ramp used to count as full closures of I-5, and the routing cut the freeway there
    side = bool(SIDE.search(c.get("facility") or ""))
    full = not side and (c["typeOfClosure"] == "Full" or c["lanesClosed"] == c["totalExistingLanes"])
    lanes = pd.to_numeric(str(c.get("totalExistingLanes") or "").strip(), errors="coerce")
    conv = "conventional" in (c.get("facility") or "").lower()
    if side or not (full or (conv and pd.notna(lanes) and lanes <= LANE_MAX)):
        return
    line, placed = route(p, q)
    long_ = c["typeOfClosure"] == "Full" and not side and (indefinite or end - start > dt.timedelta(days=14))
    rows.append(dict(
        source="Caltrans", road=f"{b['beginRoute']} ({l['location']['travelFlowDirection']})",
        from_=b["beginLocationName"], to=e["endLocationName"],
        severity="full closure (one direction)" if full and c["typeOfClosure"] != "Full" else
                 "full closure" if full else "ramp / rest area closed" if side else "lane / one-way",
        work=c["typeOfWork"],
        reason=f"{c['typeOfWork']} · {c['typeOfClosure']} closure, {c['lanesClosed']}/{c['totalExistingLanes']} lanes"
               + ("" if c["facility"] == "Mainline" else f" ({c['facility']})") + (f" · {still_closed}" if still_closed else ""),
        start=start.strftime("%Y-%m-%d %H:%M"),
        end="indefinite" if end is None else end.strftime("%Y-%m-%d %H:%M"),
        when="active now" if start <= NOW else "upcoming (7 days)",
        long_term=indefinite or (end is not None and end - start > dt.timedelta(days=7)),
        # (the highway itself shut for weeks stands wherever it is: SR-1 by Point Mugu lies on the flat shore; the rest only by the mountains)
        always=bool(long_), t0=start, t1=end, placed=placed, geometry=line, _ends=None if conv or long_ else (p, q)))


def in_area(l):
    """A record of the highway's own lanes with an end on the map."""
    if SIDE.search(l["closure"].get("facility") or ""):
        return False
    b, e = l["location"]["begin"], l["location"]["end"]
    try:
        return any(area.contains(Point(to_utm(float(x), float(y)))) for x, y in (
            (b["beginLongitude"], b["beginLatitude"]), (e["endLongitude"] or b["beginLongitude"], e["endLatitude"] or b["beginLatitude"])))
    except (TypeError, ValueError):
        return False


def road_page(num):
    """Caltrans' road conditions page of a highway (asked once a build), or its last good copy."""
    if num not in _pages:
        time.sleep(0 if os.environ.get("NET_FAIL") == "1" else 1)
        _pages[num] = netfetch.last_good(f"caltrans-road-{num}", lambda: netfetch.fetch("GET", caltransheld.PAGE.format(num), headers=UA, timeout=60, tries=3,
                                                                                    ok=lambda r: r.ok and caltransheld.segments(r.text) is not None).text, "Caltrans road conditions")
    return _pages[num]


_pages = {}


def gnis():
    """The named places of the area's states (USGS GNIS, as 02f_known_falls.py keeps them), as points: name, geometry."""
    import glob, zipfile, io
    out = []
    for st_ in accesspoints.area_states():
        for f_ in glob.glob(f"{ROOT}/data/raw/_national/gnis/DomesticNames_{st_}_Text.zip"):
            z = zipfile.ZipFile(f_)
            d = pd.read_csv(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith(".txt")))), sep="|", dtype=str, encoding="utf-8-sig")
            x, y = pd.to_numeric(d.prim_long_dec, errors="coerce"), pd.to_numeric(d.prim_lat_dec, errors="coerce")
            k = x.between(W_ - 0.1, E_ + 0.1) & y.between(S_ - 0.1, N_ + 0.1)
            out.append(gpd.GeoDataFrame({"name": d.feature_name[k].values}, geometry=gpd.points_from_xy(x[k], y[k]), crs=4326).to_crs(CRS))
    return pd.concat(out, ignore_index=True) if out else gpd.GeoDataFrame({"name": []}, geometry=[], crs=CRS)


def road_conditions(num):
    """The stretches Caltrans' road conditions call closed on a highway; None when they can't be read."""
    try:
        return caltransheld.segments(road_page(num))
    except Exception as e:                                    # noqa: BLE001  no news: the closure stays
        print(f"NOTE {AREA}: Caltrans' road conditions for highway {num} not read ({type(e).__name__})", flush=True)
        return None


HELD = f"{netfetch._dir()}/caltrans_long.json"                # the long closures seen so far (caltransheld.py)
was, now_ = {}, []
if CA:                                                        # before the feeds are asked: their kept copies are replaced then
    for d in CALTRANS_DISTRICTS:
        k_ = netfetch.key(f"https://cwwp2.dot.ca.gov/data/d{d}/lcs/lcsStatusD{d:02d}.json", None)
        for f_ in (f"feed-{k_}.fuller.json.gz", f"feed-{k_}.json.gz"):
            try:
                with gzip.open(f"{netfetch._dir()}/{f_}", "rt") as fh:
                    was.update(caltransheld.held([json.load(fh)["data"]["data"]]))
            except (OSError, ValueError, KeyError, TypeError):
                pass
    if os.path.exists(HELD):
        try:
            was.update(json.load(open(HELD)))
        except ValueError:
            pass
    was = {k: l for k, l in was.items() if in_area(l)}
for d in (CALTRANS_DISTRICTS if CA else ()):
    data = get_json(f"https://cwwp2.dot.ca.gov/data/d{d}/lcs/lcsStatusD{d:02d}.json", what="Caltrans", need="data")["data"]
    seen = set()
    for rec in data:
        l = rec["lcs"]; key = (l["closure"]["closureID"], l["closure"]["logNumber"])
        if key in seen:
            continue
        seen.add(key)
        now_.append(l)
        caltrans(l)
if CA:
    keep, said = {caltransheld.key(l): l for l in now_ if caltransheld.is_long(l) and in_area(l)}, {}
    for k, l in caltransheld.gone(was, now_).items():
        num, where = caltransheld.number(l["location"]["begin"]["beginRoute"]), " to ".join(map(str, caltransheld.ends(l)))
        if num not in said:
            said[num] = road_conditions(num)
        if said[num] is not None and not caltransheld.still(l, said[num]):
            print(f"Caltrans: highway {num}, {where}: reopened (in neither its feed nor its road conditions)", flush=True)
            continue
        keep[k] = l
        why = ("still closed in Caltrans' road conditions" if said[num] is not None else
               "no longer in Caltrans' feed; not confirmed as reopened") + f", {NOW:%b} {NOW.day}"
        caltrans(l, why)
        print(f"NOTE {AREA}: highway {num}, {where}: {why}, though its lane closure feed dropped it", flush=True)
    with open(f"{HELD}.{os.getpid()}.tmp", "w") as f_:
        json.dump(keep, f_)
    os.replace(f"{HELD}.{os.getpid()}.tmp", HELD)
if CA:      # what only its road conditions say, highway by highway (caltransroads.py): a slide, a fire, the winter
    n0 = len(rows)
    _ref = _ar[_ar.ref.fillna("").str.contains(r"(?:^|;\s*)(?:CA|US) \d+")] if len(_ar) else _ar
    _mi = {}
    for r_, g_ in zip(_ref.ref, _ref.length):
        for n_ in re.findall(r"(?:^|;\s*)(?:CA|US) (\d+)", r_):
            _mi[n_] = _mi.get(n_, 0.0) + g_ / 1609.344
    _names = pd.concat([_ar[["name", "ref", "geometry"]], roads[["name", "geometry"]].assign(ref=None)], ignore_index=True) if len(_ar) else None
    _co = gpd.read_file(f"{ROOT}/data/raw/_national/tl_2024_us_county.zip")
    _here = set(_co[_co.GEOID.isin(AREA_COUNTIES)].NAME)
    _co = _co[_co.STATEFP.eq("06")].to_crs(CRS)
    _pl = gnis()
    for num_ in sorted((k for k, v in _mi.items() if v > 1), key=int):
        page_ = listed("Caltrans road conditions", lambda: road_page(num_))
        for sg_ in caltransroads.closed(page_) or [] if page_ else []:
            told = [(sg_["a"], sg_["b"] or sg_["a"])]
            if (sg_["counties"] and not set(sg_["counties"]) & _here) or any(caltransheld.number(l["location"]["begin"]["beginRoute"]) == num_ and l["closure"]["typeOfClosure"] == "Full"
                                                                             and caltransheld.still(l, told) for l in [*now_, *keep.values()]):
                continue                                    # (another county's, or in the feed)
            if re.search(r"(?i)\b(?:snow|ice|wind|fog|accident|collision)\b", sg_["why"]) or sg_["b"] is None and not sg_["why"]:
                continue                                    # (the day's weather)
            _is = _ref.ref.str.contains(rf"(?:^|;\s*)(?:CA|US) {num_}(?:;|$)", regex=True)
            g_ = caltransroads.stretch(sg_, shapely.union_all(_ref.geometry[_is].values), _names[~_names.ref.fillna("").str.contains(rf"(?:^|\D){num_}(?:\D|$)", regex=True)], _co, _pl)
            words_ = f"Closed from {sg_['a']} to {sg_['b']}" if sg_["b"] else f"Closed at {re.sub(r'^at ', '', sg_['a'])}"
            if g_ is None:
                UNPLACED.append(f"Highway {num_}: {words_} (Caltrans)")
                print(f"NOTE {AREA}: Caltrans' road conditions, highway {num_}: {words_}: not placed on the map", flush=True)
                continue
            rows.append(dict(source="Caltrans", road=f"SR-{num_}", from_=sg_["a"], to=sg_["b"], severity="full closure", work="road conditions", start="", end="indefinite", when="active now",
                             reason=f"{sg_['why'] or 'No reason given'} · by Caltrans' road conditions", long_term=True, always=True, t0=None, t1=None, placed=True, geometry=line_of(g_)))
    print("Caltrans road conditions alone", len(rows) - n0)
_ends = [i for i, r in enumerate(rows) if r.get("_ends")]
if _ends:      # freeways, connectors and city streets: only in the map's mountain terrain, tested at either end
    _pts = gpd.GeoSeries([Point(e) for i in _ends for e in rows[i]["_ends"]], crs=CRS)
    _mtn = (relief_at(_pts, REGIONS, ROOT) >= MIN_RELIEF_M).reshape(-1, 2).any(axis=1)
    rows = [r for k, r in enumerate(rows) if k not in {i for i, m in zip(_ends, _mtn) if not m}]
for r in rows:
    r.pop("_ends", None)
if CA:
    print("Caltrans", len(rows))

# ---- County Public Works ----
def county(url, fields, mk, where="1=1", what=None, geoid=None):
    """A county's own closures, read where the map reaches into that county (geoid: its 5-digit code, checked against
    the map's worked-out counties, config.AREA_COUNTIES; until 2026-12-03 every California map read LA's four)."""
    if geoid not in AREA_COUNTIES:
        return 0
    js = get_json(url, dict(where=where, outFields=",".join(fields), outSR=EPSG, f="geojson"), what)
    n = 0
    for f in js.get("features", []):
        if not f.get("geometry"):
            continue
        geom = gpd.GeoDataFrame.from_features([f], crs=CRS).geometry.iloc[0]
        rec = mk(f["properties"])
        if rec is None or geom.is_empty or not geom.intersects(area):
            continue
        rows.append(dict(rec, geometry=merged(geom)))
        n += 1
    return n

def reopening(reopen):
    """LA County's estimated reopening ("12 31 26 12:00 AM") or closure date ("01/15 23 06:31 PM") as a datetime;
    None for "TBD" or anything else."""
    for f_ in ("%m %d %y %I:%M %p", "%m/%d %y %I:%M %p"):
        try:
            return dt.datetime.strptime(" ".join(str(reopen or "").split()), f_)
        except ValueError:
            pass
    return None

def la(p):
    reopen = (p.get("ESTIMATEDREOPENING") or "").strip()
    due = reopening(reopen)
    # county lists sometimes keep closures whose estimated reopening has already passed
    note = " · still listed, but est. reopening has passed" if due is not None and due < NOW else ""
    return dict(source="LA County DPW", road=(p.get("MAIN_") or "").strip(), from_=p.get("FROM_"), to=p.get("TO_"),
                severity="full closure", reason=(p.get("REASON") or "") + note, start=p.get("ACTUALCLOSUREDATEFORMATTED"),
                end=reopen or "TBD", when="active now",
                long_term=due is None or due - NOW > dt.timedelta(days=7),   # as for Caltrans: no date, or over a week off
                t0=reopening(p.get("ACTUALCLOSUREDATEFORMATTED")), t1=due)
print("LA County", county("https://dpw.gis.lacounty.gov/dpw/rest/services/Road_Closures/MapServer/0/query",
                          ["MAIN_", "FROM_", "TO_", "REASON", "ACTUALCLOSUREDATEFORMATTED", "ESTIMATEDREOPENING"], la,
                          what="LA County DPW", geoid="06037"))

def ms(v):
    return dt.datetime.fromtimestamp(v / 1000).strftime("%Y-%m-%d") if v else ""
def ms_dt(v):
    """An ArcGIS date (milliseconds since 1970, or a date written out) as a datetime; None if blank."""
    if v is None or v == "" or (isinstance(v, float) and np.isnan(v)):
        return None
    try:
        return dt.datetime.fromtimestamp(float(v) / 1000)
    except (TypeError, ValueError):
        try:
            return pd.Timestamp(v).tz_localize(None).to_pydatetime()
        except (TypeError, ValueError):
            return None
def sb(p):
    return dict(source="San Bernardino County DPW", road=p.get("street") or "unnamed road", from_=None, to=None,
                severity="full closure", reason=" · ".join(x for x in (p.get("subtype"), p.get("description")) if x),
                start=ms(p.get("starttime")), end=ms(p.get("endtime")) or "TBD", when="active now",
                long_term=not p.get("endtime"), t0=ms_dt(p.get("starttime")), t1=ms_dt(p.get("endtime")))
print("SB County", county("https://services.arcgis.com/ZZ0KZXZVmgB1v555/arcgis/rest/services/"
                          "RoadClosures_89e62fc252ba4ce3b88ac0b524ebd6f0_public/FeatureServer/1/query",
                          ["street", "subtype", "description", "starttime", "endtime"], sb, what="San Bernardino County DPW", geoid="06071"))

def riverside(p):
    if str(p.get("IsClosed", "Y")).strip().upper() in ("N", "NO", "0", "FALSE"):
        return None
    return dict(source="Riverside County TLMA", road=p.get("RoadName") or "unnamed road", from_=p.get("RoadFrom"),
                to=p.get("RoadTo"), severity="full closure", reason=p.get("ClosureReason") or "", start=ms(p.get("ClosedOn")),
                end=ms(p.get("OpenedOn")) or "TBD", when="active now", long_term=not p.get("OpenedOn"),
                t0=ms_dt(p.get("ClosedOn")), t1=ms_dt(p.get("OpenedOn")))
print("Riverside County", county("https://gis.countyofriverside.us/arcgis/rest/services/road_closures/"
                                 "roadClosures_wMap_prod/MapServer/11/query",
                                 ["RoadName", "RoadFrom", "RoadTo", "ClosureReason", "ClosedOn", "OpenedOn", "IsClosed"],
                                 riverside, what="Riverside County TLMA", geoid="06065"))

# Ventura County publishes points (with the road name and its from / to cross streets), not lines. The closure
# line is the named road between where it meets the from and to roads (a state route such as "SR33" matches any
# highway); if those can't be found, the named road within 2 km of the point.
def ventura():
    if "06111" not in AREA_COUNTIES:     # Ventura County
        return 0
    js = get_json("https://services5.arcgis.com/LU8yNTyyh8FrdvWy/arcgis/rest/services/ActiveRoadClosures/FeatureServer/0/query",
                  dict(where="RoadStatus='Closed'", outFields="RoadName,From_,To_,StartDate,EndDate,ClosureType,Description",
                       outSR=EPSG, f="geojson"), "Ventura County PWA")
    norm = lambda t: " ".join(w for w in str(t or "").lower().replace(".", " ").split()
                              if w not in {"road", "rd", "street", "st", "avenue", "ave", "highway", "hwy"})
    n = 0
    for f in js.get("features", []):
        pr, g = f["properties"], f.get("geometry")
        if not g:
            continue
        pt = Point(g["coordinates"])
        if not area.contains(pt):
            continue
        named = roads[roads["name"].fillna("").map(norm).eq(norm(pr.get("RoadName"))) & (roads.distance(pt) < 30000)]
        if not len(named):
            continue
        line = merged(named.geometry.union_all())
        def anchor(cross):
            if re.match(r"^(s[rh]|ca|us)[\s-]*\d+", str(cross or "").strip().lower()):
                other = roads[roads.highway.isin(["motorway", "trunk", "primary", "secondary"])]
            else:
                other = roads[roads["name"].fillna("").map(norm).eq(norm(cross))]
            hits = [h for h in [line.intersection(o) for o in other.geometry] if not h.is_empty]
            pts = [q for h in hits for q in getattr(h, "geoms", [h]) if q.geom_type == "Point"]
            return min(pts, key=lambda q: q.distance(pt)) if pts else None
        a_, b_ = anchor(pr.get("From_")), anchor(pr.get("To_"))
        geom = None
        if a_ is not None and b_ is not None and line.geom_type == "LineString":
            d1, d2 = sorted((line.project(a_), line.project(b_)))
            geom = substring(line, d1, d2) if d2 - d1 > 50 else None
        if geom is None:                      # the named road near the point: within 2 km of it, or of its nearest piece
            dist = named.distance(pt)         # (Matilija Road's point, 2026-12-01, is over 2 km from all of the road)
            geom = merged(named[dist < max(2000, dist.min() + 2000)].geometry.union_all())
        rows.append(dict(source="Ventura County PWA", road=pr.get("RoadName"), from_=pr.get("From_"), to=pr.get("To_"),
                         severity="full closure", reason=" · ".join(x for x in (pr.get("ClosureType"), pr.get("Description")) if x),
                         start=pr.get("StartDate") or "", end=pr.get("EndDate") or "TBD", when="active now",
                         long_term=True, t0=ms_dt(pr.get("StartDate")), t1=ms_dt(pr.get("EndDate")), geometry=geom))
        n += 1
    return n
print("Ventura County", ventura())

# ---- outside California ----
def arc(url, where="1=1", fields="*", what=None):
    """Features of an ArcGIS layer in the area, as (properties, geometry in the area's CRS)."""
    js = get_json(f"{url}/query", dict(where=where, geometry=f"{W_},{S_},{E_},{N_}", geometryType="esriGeometryEnvelope",
                                       inSR=4326, spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=EPSG,
                                       f="geojson"), what)
    g = gpd.GeoDataFrame.from_features(js.get("features", []), crs=CRS) if js.get("features") else None
    return [] if g is None else [(row._asdict(), row.geometry) for row in g[g.geometry.notna() & g.intersects(area)].itertuples()]
def when_of(start, end):
    """(start text, end text, 'active now' / 'upcoming (7 days)' / None if it is over or further off, long-term?)."""
    if end is not None and end < NOW:
        return None
    if start is not None and start > NOW + LOOKAHEAD:
        return None
    return (start.strftime("%Y-%m-%d %H:%M") if start else "", "indefinite" if end is None else end.strftime("%Y-%m-%d %H:%M"),
            "active now" if start is None or start <= NOW else "upcoming (7 days)",
            end is None or (start is not None and end - start > dt.timedelta(days=7)))
def from_ms(v):
    return dt.datetime.fromtimestamp(float(v) / 1000) if v not in (None, "") and pd.notna(v) else None
def txt(*parts):
    """The parts that hold text, joined (the services leave empty fields as None or NaN)."""
    return " · ".join(str(x).strip() for x in parts if isinstance(x, str) and x.strip())
def add(source, road, severity, reason, start, end, geom, always=False, frm=None, to=None, placed=True, gate=None, url=None, counts=None):
    """One closure. counts: False for one the times leave out whatever its dates (a bridge only the yearly list has, a road closed on weekdays);
    url: the page a person can read it on, where the source isn't in roadclosures.PAGES."""
    w = when_of(start, end)
    if w is not None and geom is not None and not geom.is_empty:
        rows.append(dict(source=source, road=road if isinstance(road, str) and road.strip() else "unnamed road", from_=frm, to=to, severity=severity,
                         reason=" ".join(str(reason or "").split())[:300], start=w[0], end=w[1], when=w[2], long_term=w[3],
                         always=always, t0=start, t1=end, placed=placed, gate=gate, url=url, counts=counts, geometry=geom))

if has("grte_roads"):     # Grand Teton National Park: 1 open, 2 travel impacted, 3 closed, 4-6 over-snow travel only
    n0 = len(rows)
    for p, g in arc("https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/GRTE_MajorRoadStatus_(PublicView)/FeatureServer/0",
                    what="Grand Teton NP"):
        st = pd.to_numeric(p.get("CurrentStatus"), errors="coerce")
        if pd.notna(st) and st >= 2:
            add("Grand Teton NP", p.get("RDNAME"), "full closure" if st >= 3 else "lane / one-way",
                txt("closed to cars: over-snow travel only" if st >= 4 else "", p.get("NOTES"), p.get("SEASDESC")),
                None, None, line_of(g), always=True)
    print("Grand Teton NP", len(rows) - n0)
if has("teton_county"):
    n0 = len(rows)
    for p, g in arc("https://services9.arcgis.com/6ukHJ1QHS9lvQoRO/arcgis/rest/services/RoadClosures_public_e8ea8c3a825645f3b74f657c09433efd/FeatureServer/1",
                    where="activeincid='Yes'", what="Teton County"):
        full = "all" in str(p.get("laneimpact") or "").lower()
        add("Teton County", p.get("street"), "full closure" if full else "lane / one-way",
            txt(p.get("reason"), p.get("description")), from_ms(p.get("starttime")),
            from_ms(p.get("endtime")), line_of(g), always=True)
    print("Teton County", len(rows) - n0)
if has("gdot_511"):
    def polyline(sx):
        """Google's encoded polyline -> [(lon, lat)]."""
        out, i, lat, lon = [], 0, 0, 0
        while i < len(sx):
            for k in (0, 1):
                shift = res = 0
                while True:
                    b = ord(sx[i]) - 63; i += 1
                    res |= (b & 0x1F) << shift; shift += 5
                    if b < 0x20:
                        break
                d = ~(res >> 1) if res & 1 else res >> 1
                lat, lon = (lat + d, lon) if k == 0 else (lat, lon + d)
            out.append((lon / 1e5, lat / 1e5))
        return out
    n0 = len(rows)
    for p, g in arc("https://services1.arcgis.com/2iUE8l8JKrP2tygQ/arcgis/rest/services/GDOT_511_Events_Public_View/FeatureServer/0",
                    what="Georgia 511"):
        geom = g
        try:
            pts = polyline(p.get("EncodedPolyline") or "")
            if len(pts) >= 2:
                geom = gpd.GeoSeries([LineString(pts)], crs=4326).to_crs(CRS).iloc[0]
        except (IndexError, TypeError):
            pass
        full = str(p.get("IsFullClosure")).lower() == "true"
        add("Georgia 511", p.get("RoadwayName"), "full closure" if full else "lane / one-way",
            txt(p.get("EventType"), p.get("LanesAffected"), p.get("Description")),
            from_ms(p.get("StartDate")), from_ms(p.get("PlannedEndDate")), line_of(geom))
    print("Georgia 511", len(rows) - n0)
if has("ne_compass"):
    n0 = len(rows)
    for f in get_json("https://api.dx.ne-compass.com/wzdx-latest/", what="New England Compass (VTrans)").get("features", []):
        pr, cd = f.get("properties", {}), f.get("properties", {}).get("core_details", {})
        try:
            g = gpd.GeoSeries([shape(f["geometry"])], crs=4326).to_crs(CRS).iloc[0]
        except Exception:
            continue
        if not g.intersects(area):
            continue
        imp = str(pr.get("vehicle_impact") or "")
        if imp in ("all-lanes-open", "unknown", ""):
            continue
        add("New England Compass (VTrans)", ", ".join(cd.get("road_names") or []), "full closure" if imp == "all-lanes-closed" else "lane / one-way",
            cd.get("description"), iso(pr.get("start_date")), iso(pr.get("end_date")), line_of(g))
    print("New England Compass", len(rows) - n0)
if has("id_511"):     # the same WZDx format as New England Compass's
    n0 = len(rows)
    for f in get_json("https://511.idaho.gov/api/wzdx", what="Idaho 511 (ITD)").get("features", []):
        pr, cd = f.get("properties", {}), f.get("properties", {}).get("core_details", {})
        try:
            g = gpd.GeoSeries([shape(f["geometry"])], crs=4326).to_crs(CRS).iloc[0]
        except Exception:
            continue
        if not g.intersects(area):
            continue
        imp = str(pr.get("vehicle_impact") or "")
        if imp in ("all-lanes-open", "unknown", ""):
            continue
        add("Idaho 511 (ITD)", ", ".join(cd.get("road_names") or []), "full closure" if imp == "all-lanes-closed" else "lane / one-way",
            cd.get("description"), iso(pr.get("start_date")), iso(pr.get("end_date")), line_of(g))
    print("Idaho 511", len(rows) - n0)
if has("vdot_511"):
    n0 = len(rows)
    base = "https://data.511-atis-ttrip-prod.iteriscloud.com/datasets"
    for path in ("eventUnfiltered/active_construction.geojson", "incidentUnfiltered/major_incidents.geojson",
                 "incidentUnfiltered/minor_incidents.geojson", "incidentUnfiltered/weather_closures.geojson"):
        try:
            feats = get_json(f"{base}/{path}", what="Virginia 511").get("features", [])
        except RuntimeError as e:
            if isinstance(e, NO_FEED):
                raise
            print("  Virginia 511: no answer for", path)
            continue
        for f in feats:
            pr = f.get("properties", {})
            try:
                g = gpd.GeoSeries([shape(f["geometry"])], crs=4326).to_crs(CRS).iloc[0]
            except Exception:
                continue
            if not g.intersects(area):
                continue
            msg = str(pr.get("message_511") or pr.get("location_description") or "")
            said = roadclosures.shuts(msg)       # ("The south right shoulder is closed" closes no road)
            if said is None:
                continue
            sec = lambda v: dt.datetime.fromtimestamp(float(v)) if v not in (None, "") and pd.notna(v) and float(v) > 1e8 else None
            add("Virginia 511", pr.get("route"), said or ("full closure" if "weather_closures" in path else "lane / one-way"), msg,
                sec(pr.get("start")), sec(pr.get("end")), line_of(g), frm=pr.get("location_description"))
    print("Virginia 511", len(rows) - n0)
if has("blri_roads"):     # the Parkway's closures page: a table of milepost sections with Open / Closed / Ungated
    # A section closes as a whole only when its Status says Closed. In one that is open (or partly closed), what closes
    # is the milepost ranges its notes call closed ("CLOSED: MP 63.5 - 63.9 around the James River Bridge"; a range
    # that follows "detour" or "open" is the way round, not the closure); a closure the notes give no milepost range
    # (a campground, a picnic area, a trail) closes no road. Until 2026-11-23 any "closed" in a row closed its whole
    # section: mileposts 61.4-66.3 for the James River Bridge's 63.5-63.9.
    n0 = len(rows)
    try:
        html = get_text("https://www.nps.gov/blri/planyourvisit/roadclosures.htm", "Blue Ridge Parkway (NPS)")
        mp = {round(float(p.get("milepost")), 1): g for p, g in arc(
            "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/SEAC_BLRI_Mileposts/FeatureServer/2",
            what="Blue Ridge Parkway mileposts (geometry)") if p.get("milepost") is not None}
        cell = lambda t: " ".join(re.sub(r"<[^>]+>", " ", t).replace("&nbsp;", " ").replace("&amp;", "&").split())
        NUM, MPW = r"(\d+(?:\.\d+)?)", r"\b(?:mp|mile\s*posts?|mileposts?)\b\.?\s*"
        MP_RANGE = re.compile(r"(?i)" + MPW + NUM + r"\s*(?:-|–|—|to|and|through|thru)\s*(?:" + MPW + r")?" + NUM)
        SAYS = re.compile(r"(?i)\b(closed|open(?:s|ed)?|detour(?:s|ed)?)\b")

        # The Parkway is placed mile by mile, between the park's milepost points (whole miles): along the OSM lines
        # named as the road most of the points lie on, else along any road, and only where the way between two points
        # is about as long as the mileposts say. Where OSM has no Parkway between them (the James River bridge is left
        # out of OSM while it is repaired) that mile is left out: the way round is other roads. Routed in one go, the
        # 61.4-66.3 closure went round the bridge and closed 4.2 km of US 501 and 3.4 km of Elon Road.
        MILE = 1609.344
        on = gpd.sjoin_nearest(gpd.GeoDataFrame(geometry=list(mp.values()), crs=CRS), roads[["name", "geometry"]],
                               max_distance=150)["name"].dropna() if mp else pd.Series(dtype=object)
        PG = nx.Graph()
        for geom in (roads.geometry[roads["name"].eq(on.mode().iloc[0])] if len(on) else []):
            cs = [(round(x, 1), round(y, 1)) for x, y in geom.coords]
            for u, v in zip(cs[:-1], cs[1:]):
                PG.add_edge(u, v, w=float(np.hypot(u[0] - v[0], u[1] - v[1])))
        pnodes = np.array(list(PG.nodes))
        ptree = cKDTree(pnodes) if len(pnodes) else None

        def mile(u, v):
            """The Parkway from milepost point u to the next one, v; None if no road between them is that long."""
            p, q = mp[u].coords[0], mp[v].coords[0]
            most = 1.5 * (v - u) * MILE + 300
            if ptree is not None:
                (dp, dq), (ip, iq) = ptree.query([p, q])
                if dp <= 150 and dq <= 150:
                    try:
                        line = LineString(nx.shortest_path(PG, tuple(pnodes[ip]), tuple(pnodes[iq]), weight="w"))
                        if line.length <= most:
                            return line
                    except (nx.NetworkXNoPath, ValueError, shapely.errors.GEOSException):
                        pass
            g, ok = route(p, q)
            return g if ok and g.geom_type == "LineString" and g.length <= most else None

        def stretch(a, b):
            """The Parkway from milepost a to b, cut at a's and b's fractions of their miles: (line, True), or a
            straight line and False if no mile of it could be placed; None if the area has no milepost point within
            1.5 miles of an end (the section lies outside the area)."""
            k0 = max((k for k in mp if k <= a + 1e-6), default=None)
            k1 = min((k for k in mp if k >= b - 1e-6), default=None)
            if k0 is None or k1 is None or a - k0 > 1.5 or k1 - b > 1.5 or k1 <= k0:
                return None
            ks, pieces = sorted(k for k in mp if k0 <= k <= k1), []
            for u, v in zip(ks[:-1], ks[1:]):
                lo, hi = max(a, u), min(b, v)
                g = mile(u, v) if hi > lo else None
                if g is not None:             # each mile's line runs from u to v
                    pieces.append(substring(g, (lo - u) / (v - u) * g.length, (hi - u) / (v - u) * g.length))
            if pieces:
                return (merged(shapely.multilinestrings(pieces)) if len(pieces) > 1 else pieces[0]), True
            s = LineString([mp[k0].coords[0], mp[k1].coords[0]])
            return substring(s, (a - k0) / (k1 - k0) * s.length, (b - k0) / (k1 - k0) * s.length), False
        si, side_, cross_ = None, [], {}      # the Status column, from the header row of each table; the rows of one milepost: roads off the Parkway
        for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", html):
            tds = [cell(t) for t in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
            head = [i for i, t in enumerate(tds) if re.fullmatch(r"(?i)(?:road\s+)?status", t)]
            if head:
                si = head[0]
                continue
            m = re.search(NUM + r"\s*(?:-|–|to)\s*" + NUM, tds[0]) if tds else None
            if m and len(tds) > 1:
                cross_[round(float(m.group(1)), 1)] = re.split(r"(?i)\s+(?:to|thru|through)\s+", tds[1])[0]       # the road a section starts at
            if not m and tds and si is not None and len(tds) > si and re.fullmatch(NUM, tds[0]):
                side_.append((float(tds[0]), tds[1], tds[si], " · ".join(t for t in tds[si + 1:] if t)))
            if not m or si is None or len(tds) <= si:
                continue
            a_, b_ = sorted((float(m.group(1)), float(m.group(2))))
            status, notes = tds[si], " · ".join(t for t in tds[si + 1:] if t)
            if re.search(r"(?i)\bclosed\b", status) and not re.search(r"(?i)\bpart(?:ial(?:ly)?|ly)\b|\blanes?\b", status):
                parts, reason = [(a_, b_)], " · ".join(tds[1:])
            else:
                parts, reason = [], notes
                for clause in re.split(r";\s*|[.!?]\s+(?=[A-Z])", f"{status}. {notes}"):
                    if not re.search(r"(?i)\bclosed\b", clause):
                        continue
                    for x in MP_RANGE.finditer(clause):
                        said = [w.group(1).lower() for w in SAYS.finditer(clause[:x.start()])]
                        lo, hi = sorted((float(x.group(1)), float(x.group(2))))
                        lo, hi = max(lo, a_), min(hi, b_)          # the part of it in this row's section
                        if (not said or said[-1] == "closed") and hi - lo > 0.05:
                            parts.append((lo, hi))
                if not parts and re.search(r"(?i)\bclosed\b", notes) and any(a_ - 1.5 <= k <= b_ + 1.5 for k in mp):
                    print(f"  Blue Ridge Parkway {a_:g}–{b_:g} ({status}): no road closed by \"{notes[:100]}\"")
            for lo, hi in parts:
                s_ = stretch(lo, hi)
                if s_ is not None:
                    add("Blue Ridge Parkway (NPS)", f"Blue Ridge Parkway, milepost {lo:g}–{hi:g}", "full closure", reason,
                        None, None, s_[0], always=True, placed=s_[1])
        # a road off it: the Parkway's own (a loop, a spur, a park's road) is closed whole; another agency's ("NC Highway 151 Access Road") at the
        # Parkway only, where the gate is. One the page sends to another park's list (US 441) is that park's to say
        for at_, name_, status, notes in side_:
            k0 = max((k for k in mp if k <= at_ + 1e-6), default=None)
            if not re.search(r"(?i)\bclosed\b", status) or re.search(r"(?i)\bcheck with\b", notes) or k0 is None or at_ - k0 > 1.5:
                continue
            p_ = mp[k0] if at_ - k0 < 0.05 or (s_ := stretch(k0, at_)) is None else Point(s_[0].coords[-1]) if s_[0].geom_type == "LineString" else mp[k0]
            own = bool(re.search(r"(?i)\bloop\b|\bspur\b|\bstate park$", name_))
            road_ = cross_.get(round(at_, 1), name_) if re.search(r"(?i)\bstate park$", name_) else name_
            lon_, lat_ = gpd.GeoSeries([p_], crs=CRS).to_crs(4326).iloc[0].coords[0]
            g_ = closuresources.place(dict(name=road_, also=[x_ for t_ in [re.sub(r"\(.*?\)", "", road_), *re.findall(r"\((.*?)\)", road_)] for x_ in re.split(r"/", re.sub(
                r"(?i)\b(?:access|spur) (?=r(?:oa)?d\b)", "", t_))], near=(lon_, lat_, 5.0), severity="full closure"), roads, more=_ar) if own else p_
            if g_ is None:
                UNPLACED.append(f"{name_}, off the Blue Ridge Parkway at milepost {at_:g}")
                print(f"  Blue Ridge Parkway: {name_} at milepost {at_:g} closed: not placed")
                continue
            add("Blue Ridge Parkway (NPS)", name_, "full closure", txt(f"Off the Blue Ridge Parkway at milepost {at_:g}", status, notes), None, None, line_of(g_), always=True)
    except (requests.RequestException, RuntimeError) as e:
        if isinstance(e, NO_FEED):
            raise
        print("  Blue Ridge Parkway: page not reachable")
    print("Blue Ridge Parkway", len(rows) - n0)
if has("ncdot_tims"):     # NCDOT's incidents and work zones (TIMS, the feed behind DriveNC): lines, and points for the rest
    n0, seen = len(rows), set()
    TIMS = "https://services.arcgis.com/NuWFvHYDMVmmxMeM/arcgis/rest/services/NCDOT_TIMS_Incidents/FeatureServer"
    for lyr in (1, 0):                   # the same event is in both layers: its line first
        for p, g in arc(f"{TIMS}/{lyr}", what="NCDOT (DriveNC)"):
            cond = str(p.get("Condition") or "").strip().lower()
            if p.get("Id") in seen or cond == "open":       # "Open": shoulder work and the like, every lane open
                continue
            seen.add(p.get("Id"))
            what = txt(p.get("LanesAffected"), p.get("Reason"), p.get("Location"))
            full = str(p.get("IsFullClosure")).lower() == "true" or cond == "closed"
            add("NCDOT (DriveNC)", p.get("Road"), ("ramp / rest area closed" if SIDE.search(what) else "full closure") if full
                else "lane / one-way", what, from_ms(p.get("StartDateTime")), from_ms(p.get("EndDateTime")), line_of(g))
    print("NCDOT", len(rows) - n0)
if has("tdot_smartway"):  # TDOT SmartWay events: points, and the road is named only in the description
    n0 = len(rows)
    # one direction's impact shuts it: "Northbound closed", "all lanes (of 2 lanes) blocked", "road closed"
    shut = lambda v: bool(re.search(r"(?i)\ball lanes\b[^,;]*\b(?:blocked|closed)\b|^\s*\w+bound closed\b|\broad (?:is )?closed\b", str(v or "")))
    for p, g in arc("https://spatial.tdot.tn.gov/ArcGIS/rest/services/Smartway/Smartway_Events/FeatureServer/0",
                    what="TDOT SmartWay"):
        imp, opp = p.get("VEHICLE_IMPACT"), p.get("OPPOSITE_VEHICLE_IMPACT")
        if not re.search(r"(?i)blocked|closed", txt(imp, opp)):
            continue
        desc = str(p.get("DESCRIPTION") or "")
        both = shut(imp) and (shut(opp) or (not opp and re.search(r"(?i)both", str(p.get("CD_DIRECTION") or ""))))
        sev = "ramp / rest area closed" if (shut(imp) or shut(opp)) and SIDE.search(desc) else "full closure" if both \
            else "full closure (one direction)" if shut(imp) or shut(opp) else "lane / one-way"
        road = re.match(r"\s*(.+?)\s+(?:[NSEW]B\b|(?:North|South|East|West)bound|in\s+\w+\s+County)", desc)
        add("TDOT SmartWay", road.group(1) if road else desc[:60], sev, txt(p.get("EVENT_SUBTYPE"), desc),
            from_ms(p.get("START_DATE")), from_ms(p.get("END_DATE")), line_of(g))
    print("TDOT SmartWay", len(rows) - n0)
if has("grsm_roads"):     # Great Smoky Mountains NP: its alerts (closures by road name, no geometry; drawn on the park's
    n0 = len(rows)        # roads layer, else on OSM roads of that name) and its table of secondary roads' open seasons
    def _roadkey(n):
        """'Parson Branch Road' -> a pattern for the name as the alerts write it (Parsons Branch, Balsam Mtn, ...).
        North / South halves of a road share it; East / West are different roads (Foothills Parkway, Lakeview Drive)."""
        n = re.sub(r"\(.*?\)", " ", n).replace("Clingmans Dome", "Kuwohi")
        n = re.sub(r"(?i)\b(?:road|rd|drive|dr|motor nature trail|north|south)\b\.?", " ", n).split()
        alt = {"mountain": "(?:mountain|mtn)\\.?", "kuwohi": "(?:kuwohi|clingmans\\s+dome)"}
        return r"\b" + r"\s+".join(alt.get(w.lower(), re.escape(w) + "'?s?") for w in n) + r"\b" if n else None
    try:
        park = {}
        for p, g in arc("https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/GRSM_ROADS/FeatureServer/0", fields="RDNAME",
                        what="Great Smoky Mountains NP roads (geometry)"):
            nm = " ".join(str(p.get("RDNAME") or "").split())
            if nm and not re.search(r"(?i)parking|pullout|overlook|\bsign\b|campground", nm):
                park.setdefault(nm, []).append(g)
        osm_named = roads[roads["name"].notna()] if "name" in roads else roads.iloc[0:0]
        def geom_of(name):
            """The park road (or, failing that, the OSM roads) whose name the pattern for `name` matches."""
            k = _roadkey(name)
            if not k:
                return None
            hit = [g for nm, gs in park.items() if re.search(k, nm, re.I) for g in gs]
            if not hit:
                hit = list(osm_named.geometry[osm_named["name"].str.contains(k, case=False, regex=True)].values)
            return line_of(shapely.union_all(hit)) if hit else None
        done = set()
        alerts = get_json("https://www.nps.gov/grsm/park-alerts-grsm.json", what="Great Smoky Mountains NP", need=list)
        when = lambda s: dt.datetime.strptime(" ".join(s.split()), "%B, %d %Y %H:%M:%S") if s and s.strip() else None
        html = get_text("https://www.nps.gov/grsm/planyourvisit/seasonalroads.htm", "Great Smoky Mountains NP")
        cell = lambda t: " ".join(re.sub(r"<[^>]+>", " ", t).replace("&nbsp;", " ").replace("&amp;", "&").split())
        table = []                             # (name, first and last open day, notes) of the seasonal roads' table: "4/1-11/29"; "TBD", "Year-round" give none
        for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", html):
            tds = [cell(t) for t in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
            m = re.fullmatch(r"(?:20\d\d:\s*)?(\d{1,2})/(\d{1,2})\s*[-–]\s*(\d{1,2})/(\d{1,2})(?:\s.*)?", tds[1]) if len(tds) >= 2 else None
            if m:
                table.append((tds[0], m, tds[2] if len(tds) > 2 else ""))
        for a in alerts if isinstance(alerts, list) else []:
            if not (a.get("road_closure_name") or a.get("road_closure_road_names")) or str(a.get("is_active")) != "1":
                continue
            words = [a.get(k) for k in ("title", "description", "road_closure_road_names", "road_closure_description")]
            for nm, why in roadclosures.notice(words, {re.sub(r"\s+(?:North|South)$", "", n) for n in park}, _roadkey):
                # closed for the season: the table below gives the road's own days, the notice one date for six roads
                if re.search(r"(?i)\bseason", why or "") and any(re.search(_roadkey(nm), t_[0], re.I) for t_ in table if _roadkey(nm)):
                    continue
                if nm not in done and (g := geom_of(nm)) is not None:
                    done.add(nm)
                    add("Great Smoky Mountains NP", nm, "full closure", why,
                        when(a.get("road_closure_start_date")), when(a.get("road_closure_end_date")), g, always=True)
        # the seasonal roads table: closed outside those dates (this year's)
        for name_, m, note_ in table:
            if (g := geom_of(name_)) is None or any(re.search(_roadkey(d), name_, re.I) for d in done if _roadkey(d)):
                continue
            y = NOW.year
            opens, shuts = dt.datetime(y, int(m[1]), int(m[2])), dt.datetime(y, int(m[3]), int(m[4]), 23, 59)
            start, end = (shuts, dt.datetime(y + 1, int(m[1]), int(m[2]))) if NOW > opens else (dt.datetime(y - 1, int(m[3]), int(m[4]), 23, 59), opens)
            add("Great Smoky Mountains NP", re.sub(r"\s*\(.*?\)", "", name_), "full closure",
                f"closed for the season (open {m[1]}/{m[2]}–{m[3]}/{m[4]} this year)" + (f" · {note_}" if note_ else ""),
                start, end, g, always=True)
    except (requests.RequestException, RuntimeError, ValueError) as e:
        if isinstance(e, NO_FEED):
            raise
        print("  Great Smoky Mountains NP: not reachable", e)
    print("Great Smoky Mountains NP", len(rows) - n0)
if has("cherokee_nf"):    # Cherokee NF (Tennessee): its road construction table, with begin / end points and dates in words
    n0 = len(rows)
    SEASONS = {"spring": (3, 5), "summer": (6, 8), "fall": (9, 11), "autumn": (9, 11), "winter": (1, 3)}
    MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    def words_date(s, last=False):
        """'September 23, 2026', 'July 2026', 'Fall 2026', 'Aug 26th', 'Aug-26' (August 2026) -> the first day of that
        (the last with last=True); None for TBD or blank."""
        s = " ".join(str(s or "").replace(",", " ").split()).lower()
        if not s or "tbd" in s:
            return None
        yr = re.search(r"\b(20\d\d)\b|^[a-z]+-(\d\d)$", s)
        y = int(yr.group(1)) if yr and yr.group(1) else 2000 + int(yr.group(2)) if yr else NOW.year
        span = next((v for k, v in SEASONS.items() if k in s), None)
        mo = next((i + 1 for i, m_ in enumerate(MONTHS) if re.search(rf"\b{m_}", s)), None)
        day = re.search(r"(?:^|[a-z.]\s)(\d{1,2})(?:st|nd|rd|th)?\b(?!\d)", s) if mo and not re.search(r"^[a-z]+-\d\d$", s) else None
        if span is None and mo is None:
            return None
        a, b = span or (mo, mo)
        if day and mo:
            d0 = dt.datetime(y, mo, int(day.group(1)))
            return d0.replace(hour=23, minute=59) if last else d0
        return (dt.datetime(y + (b == 12), b % 12 + 1, 1) - dt.timedelta(minutes=1)) if last else dt.datetime(y, a, 1)
    try:
        html = get_text("https://www.fs.usda.gov/r08/cherokee/conditions/road-construction", "Cherokee NF (USFS)")
        cell = lambda t: " ".join(re.sub(r"<[^>]+>", " ", t).replace("&nbsp;", " ").replace("&amp;", "&").split())
        trs = [[cell(t) for t in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)] for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", html)]
        head = [h.replace("_", " ") for h in next((r for r in trs if any("Lat" in c for c in r)), [])]
        col = lambda r, k: next((r[i] for i, h in enumerate(head) if k.lower() in h.lower() and i < len(r)), "")
        ll = lambda v: [float(x) for x in re.findall(r"-?\s*\d+\.\d+", v.replace("- ", "-"))][:2]
        for r in trs:
            if not head or len(r) < len(head) or any("Lat" in c for c in r):
                continue
            b_, e_ = ll(col(r, "Begin")), ll(col(r, "End Lat")) or ll(col(r, "Begin"))
            start = words_date(col(r, "Start"))
            if len(b_) < 2 or len(e_) < 2 or start is None:      # no place, or not begun ("TBD")
                continue
            p_, q_ = to_utm(b_[1], b_[0]), to_utm(e_[1], e_[0])
            g, ok = route(p_, q_) if Point(p_).distance(Point(q_)) > 30 else (Point(p_).buffer(60).exterior, True)
            if not g.intersects(area):
                continue
            why = col(r, "Reason")
            full = re.search(r"(?i)fully closed|full closure|closed to (?:the )?public|bridge out|^closed\b|closed from", why)
            add("Cherokee NF (USFS)", f"FS {col(r, 'Road Number')} {col(r, 'Road Name')}", "full closure" if full else "phased closure",
                txt(why, f"milepost {col(r, 'Milepost')}" if col(r, "Milepost") else ""), start, words_date(col(r, "End Date"), last=True),
                g, always=True, placed=ok)
    except (requests.RequestException, RuntimeError) as e:
        if isinstance(e, NO_FEED):
            raise
        print("  Cherokee NF: page not reachable")
    print("Cherokee NF", len(rows) - n0)

# ---- the agencies' closures from closuretable.py (2026-12-10): gated roads and gates, live layers, WZDx feeds, and
# closure orders drawn as areas. Unlike the feeds above, one that can't be read and has no copy yet is left out with a
# NOTE: forty more layers would otherwise stop the step far more often than they add to it
STATES_ = set(accesspoints.area_states())


def arc_all(url, where, fields, what):
    """Every feature of an ArcGIS layer in the area (pages of 1,000; each page its own last good copy)."""
    out, off, short = [], 0, False
    while True:
        js = get_json(f"{url}/query", dict(where=where, geometry=f"{W_},{S_},{E_},{N_}", geometryType="esriGeometryEnvelope",
                                           inSR=4326, spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=EPSG,
                                           f="geojson", resultOffset=off, resultRecordCount=1000), what)
        fs = js.get("features", [])
        out += fs
        if not netfetch.more(js, len(fs), 1000):
            break
        short = short or len(fs) < 1000
        off += len(fs)
    out = netfetch.once(out) if short else out
    g = gpd.GeoDataFrame.from_features(out, crs=CRS) if out else None
    return [] if g is None else [(row._asdict(), row.geometry) for row in g[g.geometry.notna() & g.intersects(area)].itertuples()]


def table_rows(spec):
    try:
        return arc_all(spec["url"], spec["where"], spec["fields"], spec["source"])
    except NO_FEED as e:
        netfetch.note(f"{spec['key']}: not read and no saved copy ({str(e)[:80]}): what the last build read of it stands")
        LOST.add((spec["source"], spec in closuretable.GATES))          # (an agency can have a list of gates and one of closures: only the one not read)
        return []


for s_ in closuretable.take(closuretable.GATES, STATES_):
    n0 = len(rows)
    for p, g in table_rows(s_):
        x = s_["fn"](p)
        if x:
            add(s_["source"], x[1], "full closure", x[2], None, None, line_of(g), always=True, gate=x[0])
    print(s_["key"], len(rows) - n0)
if "NC" in STATES_:      # the NC national forests' seasonal road closures (closuretable.nfsnc_rows)
    n0 = len(rows)
    nf_ = closuretable.nfsnc_rows((W_, S_, E_, N_))
    if not nf_:
        MISSED.add("National Forests in North Carolina")
    if nf_:
        gs_ = gpd.GeoSeries([x[3] for x in nf_], crs=4326).to_crs(CRS)
        for (road_, why_, gate_, _), g in zip(nf_, gs_):
            if g is not None and not g.is_empty and g.intersects(area):
                add("National Forests in North Carolina", road_, "full closure", why_, None, None, line_of(g),
                    always=True, gate=gate_)
    print("nfsnc_seasonal", len(rows) - n0)
for s_ in closuretable.take(closuretable.LIVE, STATES_):
    n0 = len(rows)
    for p, g in table_rows(s_):
        x = s_["fn"](p)
        if x:
            add(s_["source"], x["road"], x["severity"], x["reason"], x["start"], x["end"], line_of(g), always=True)
    print(s_["key"], len(rows) - n0)
n0 = len(rows)
def near_points(url, fields, what, pts, m=closedbridges.NEAR_M):
    """The records of a point layer within m metres of the points (one request a hundred points)."""
    ll = gpd.GeoSeries(pts, crs=CRS).to_crs(4326)
    out = []
    for i in range(0, len(ll), 100):
        geo = json.dumps(dict(points=[[round(p.x, 6), round(p.y, 6)] for p in ll.iloc[i:i + 100]], spatialReference=dict(wkid=4326)))
        js = listed(what, lambda: netfetch.last_good(f"feed-{netfetch.key(url, dict(g=geo, m=m, f=fields))}", lambda: netfetch.fetch("POST", f"{url}/query", tries=3, headers=UA, timeout=120,
            ok=lambda r: r.ok and "features" in r.json(), data=dict(where="1=1", geometry=geo, geometryType="esriGeometryMultipoint", inSR=4326, distance=m, units="esriSRUnit_Meter",
                                                               spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=EPSG, f="geojson")).json(), what))
        g = gpd.GeoDataFrame.from_features(js["features"], crs=CRS) if js["features"] else None
        out += [] if g is None else [(row._asdict(), row.geometry) for row in g[g.geometry.notna()].itertuples()]
    return out
try:
    br_, why_ = closedbridges.rows(STATES_, arc_all, near_points, lambda u, w: base64.b64decode(listed(w, lambda: netfetch.last_good(
        f"pdf-{netfetch.key(u)}", lambda: base64.b64encode(netfetch.fetch("GET", u, headers=UA, timeout=120).content).decode(), w))))
except NO_FEED as e:
    netfetch.note(f"FHWA National Bridge Inventory: not read and no saved copy ({str(e)[:80]}): left out")
    br_, why_ = [], {}
for x in br_:
    add(x["source"], x["road"], "full closure", closedbridges.reason(x), None, None, line_of(x["geometry"]), always=True, counts=None if x["counts"] else False)
print("closed bridges", len(rows) - n0, "of them counted", sum(x["counts"] for x in br_), "| left out:", why_ or "none")
# the agencies' own pages, notices and files (closuresources.py): a road is laid only where the agency has it, else named in the log
n0, _paths = len(rows), gpd.read_file(f"{SHARED}/trails.gpkg").to_crs(CRS) if os.path.exists(f"{SHARED}/trails.gpkg") else None
_more = pd.concat([x[[c for c in ("name", "highway", "ref", "fs_id", "bridge", "geometry") if c in x]] for x in (_ar, _paths) if x is not None and len(x)], ignore_index=True) if len(_ar) else None
_gn = gnis()
_had = [(r["geometry"], roadclosures.words_of(r["road"])) for r in rows if r["severity"].startswith("full")]
for x in closuresources.rows(STATES_, (W_, S_, E_, N_), NOW):
    READ.add(x["source"])
    try:
        g = closuresources.place(x, roads, places=_gn, more=_more)
    except Exception as e:                                    # noqa: BLE001  one notice must not cost the step
        print(f"  {x['source']}: {x['road']}: not laid ({type(e).__name__}: {str(e)[:80]})")
        g = None
    if g is None:
        home_ = x.get("within")
        if home_ is None or gpd.GeoSeries([home_], crs=4326).to_crs(CRS).iloc[0].intersects(area):
            UNPLACED.append(f"{x['road']}: {textwrap.shorten(str(x['reason']), 160, placeholder=' …')} ({x['source']})")
            print(f"  not placed on the map: {x['source']}: {x['road']} | {x['reason'][:100]}")
        continue
    if not g.intersects(area):
        continue
    if g.length and any(h is not None and h.length and g.buffer(40).intersection(h).length > 0.6 * min(g.length, h.length) for h, _ in _had) and x["severity"].startswith("full"):
        print(f"  said by another list already: {x['source']}: {x['road']}")
        continue
    part = bool(x.get("days") or x.get("part"))
    add(x["source"], x["road"], x["severity"], x["reason"], x["start"], x["end"], line_of(g), always=True, frm=x.get("frm"), to=x.get("to"), url=x["url"], counts=False if part else None)
print("agencies' pages", len(rows) - n0)
for name_, st_, url_ in closuretable.WZDX:
    if st_ not in STATES_:
        continue
    n0 = len(rows)
    try:
        feats = get_json(url_, what=name_).get("features", [])
    except NO_FEED as e:
        netfetch.note(f"{name_} WZDx: not read and no saved copy ({str(e)[:80]}): left out")
        feats = []
    for f in feats:
        pr = f.get("properties", {})
        cd = pr.get("core_details", {})
        try:
            g = gpd.GeoSeries([shape(f["geometry"])], crs=4326).to_crs(CRS).iloc[0]
        except Exception:
            continue
        if not g.intersects(area):
            continue
        imp = str(pr.get("vehicle_impact") or "")
        if imp in ("all-lanes-open", "unknown", ""):
            continue
        add(name_, ", ".join(cd.get("road_names") or []), "full closure" if imp == "all-lanes-closed" else "lane / one-way",
            cd.get("description"), iso(pr.get("start_date")), iso(pr.get("end_date")), line_of(g))
    print(name_, "WZDx", len(rows) - n0)
orders = []
MISSED |= closuresources.FAILED
for x in closuresources.areas(STATES_, (W_, S_, E_, N_), NOW):       # what an agency draws on its own page (Grand Teton's wildlife closures)
    if (w_ := when_of(x["start"], x["end"])) is not None and x["source"] not in closuresources.UNOFFICIAL:
        orders.append(dict(source=x["source"], name=x["name"] or "Closure", kind=x["kind"] or "Closure", reason=(x["reason"] or "")[:300], start=w_[0], end=w_[1], link=x["url"],
                           geometry=gpd.GeoSeries([x["geometry"]], crs=4326).to_crs(CRS).iloc[0]))
for s_ in closuretable.take(closuretable.AREAS, STATES_):
    for p, g in table_rows(s_):
        x = s_["fn"](p)
        if x and when_of(x["start"], x["end"]) is not None and g.geom_type in ("Polygon", "MultiPolygon"):
            w_ = when_of(x["start"], x["end"])
            orders.append(dict(source=s_["source"], name=x["name"] or "Closure order", kind=x["kind"] or "Closure",
                               reason=(x["reason"] or "")[:300], start=w_[0], end=w_[1], link=x["link"], geometry=g))
    print(s_["key"], "areas", sum(o["source"] == s_["source"] for o in orders))
if orders:
    gpd.GeoDataFrame(orders, crs=CRS).to_crs(4326).to_file(f"{MAP_OUT}/closure_orders.gpkg")
elif os.path.exists(f"{MAP_OUT}/closure_orders.gpkg"):
    os.remove(f"{MAP_OUT}/closure_orders.gpkg")

# a list that couldn't be read and has no kept copy keeps what the last build read of it, dated: 90 gates of Oregon's forestry department were gone the
# day its server was down, and their roads open to cars (2026-12-30). Only what has no end yet to come: a gate, a closed road
_last = f"{MAP_OUT}/road_closures.gpkg"
_miss = MISSED - READ
if (_miss or LOST) and os.path.exists(_last):
    _b4 = gpd.read_file(_last).to_crs(CRS)
    _src = _b4.source.map(roadclosures.source)
    _keep = _src.isin(_miss) | np.array([(a_, bool(b_)) in LOST for a_, b_ in zip(_src, _b4.gate.fillna("") if "gate" in _b4 else [""] * len(_b4))], bool)
    for r in _b4[_keep].to_dict("records"):
        t1_ = roadclosures.moment(r["end"])
        if t1_ is not None and t1_ < NOW:
            continue
        read_ = pd.Timestamp(r["fetched"])
        rows.append(dict(source=r["source"] + ("" if "(as of " in r["source"] else f" (as of {read_:%b} {read_.day})"), road=r["road"], from_=r["from"], to=r["to"], severity=r["severity"], reason=r["reason"],
                         start=r["start"], end=r["end"], when=r["when"], long_term=True, always=True, t0=roadclosures.moment(r["start"]), t1=t1_, placed=bool(r["placed"]), gate=r.get("gate") or None,
                         url=r.get("url"), counts=False if str(r.get("times")).startswith("not counted (a bridge") else None, geometry=r["geometry"]))
    if not _src.eq("National Forests in North Carolina").any():
        MISSED.discard("National Forests in North Carolina")          # (none of its roads on this map)
    print("kept from the last build, their lists not read: " + (", ".join(f"{n_} of {s_}" for s_, n_ in _src[_keep].value_counts().items()) or "none"))

COLS = ["source", "road", "from_", "to", "severity", "work", "reason", "start", "end", "when", "long_term", "always", "t0", "t1",
        "placed", "gate", "url", "counts", "geometry"]
cl = gpd.GeoDataFrame(rows, crs=CRS) if rows else gpd.GeoDataFrame({c: [] for c in COLS[:-1]}, geometry=[], crs=CRS)
for c_ in COLS:
    if c_ not in cl:
        cl[c_] = None
cl = cl.rename(columns={"from_": "from"})
cl["always"] = cl.always.fillna(False).astype(bool)
cl["placed"] = cl.placed.fillna(True).astype(bool)          # a source's own line, or one routed along the roads
for c_ in ("t0", "t1"):
    cl[c_] = pd.to_datetime(cl[c_], errors="coerce")

# Keep closures in mountain terrain: >= MIN_RELIEF m of elevation range within 1 km of the closure midpoint.
# This drops urban stretches (PCH in Marina del Rey, foothill freeways) that fall inside the study boxes.
MIN_RELIEF = 150
import rasterio
dems = [rasterio.open(f"{raw_dir(r)}/dem_10m.tif") for r in REGIONS]
def relief(pt):
    for d in dems:
        if d.bounds.left <= pt.x <= d.bounds.right and d.bounds.bottom <= pt.y <= d.bounds.top:
            r, c = d.index(pt.x, pt.y)
            w = d.read(1, window=((max(r - 100, 0), r + 100), (max(c - 100, 0), c + 100)))
            w = w[w > -1000]
            return float(w.max() - w.min()) if w.size else 0.0
    return 0.0
none = cl.geometry.isna() | cl.geometry.is_empty      # a closure no line could be found for is left out, not the step
for src_, road_, a_, b_ in cl.loc[none, ["source", "road", "from", "to"]].itertuples(index=False):
    print(f"  no line for a closure, left out: {src_}: {road_} ({a_} to {b_})")
cl = cl[~none].copy()
cl["relief_m"] = [relief(g.interpolate(0.5, normalized=True)) for g in cl.geometry]
FLAT = len(cl[(cl.relief_m < MIN_RELIEF) & ~cl.always & cl.severity.eq("full closure")].drop_duplicates(["source", "road", "from", "to"]))     # (said in the layer's text: map_places.js closuresLeft)
cl = cl[(cl.relief_m >= MIN_RELIEF) | cl.always].copy()     # (park roads count wherever they are)

# Collapse repeat nights of the same Caltrans job into one line
cal = cl.source == "Caltrans"
if cal.any():
    key = ["source", "road", "from", "to", "work", "severity"]
    agg = cl[cal].sort_values("start").groupby(key, dropna=False).agg(
        reason=("reason", "first"), start=("start", "first"), end=("end", "last"), when=("when", "first"),
        long_term=("long_term", "max"), relief_m=("relief_m", "first"), geometry=("geometry", "first"),
        t0=("t0", "min"), t1=("t1", lambda s: pd.NaT if s.isna().any() else s.max()), placed=("placed", "first"),
        nights=("start", "size")).reset_index()
    agg["reason"] = agg.reason + np.where(agg.nights > 1, " · " + agg.nights.astype(str) + " scheduled windows", "")
    cl = pd.concat([gpd.GeoDataFrame(agg.drop(columns="nights"), crs=CRS), cl[~cal]], ignore_index=True)
cl = gpd.GeoDataFrame(cl.drop(columns=["work", "always"], errors="ignore"), crs=CRS)
# a feed read from its last good copy: its closures say so, and the fetch time is the oldest copy's (the date under the
# access lines and on the notes, 06_map.py and 09_drive.py); the layers the feeds' lines are drawn on don't count
OLD = [w for w in netfetch.stale_names() if not w.endswith("(geometry)")]
if OLD:
    cl["source"] = [s + netfetch.asof(s) for s in cl.source]
FETCHED = netfetch.stale(*OLD) if OLD else NOW
cl["fetched"] = FETCHED.strftime("%Y-%m-%d %H:%M")
# what a map built once a week can tell: no crash and no job of hours, nor a park's road of the same name outside it (roadclosures.judged; 06_map.py
# asks it too). The rows keep their own dates' words (start, end), as the later steps read them
_was = cl[["start", "end"]].copy()
cl["_k"] = range(len(cl))
_kept, _out = roadclosures.judged(cl, CRS) if len(cl) else (cl, {})
if len(cl):
    _kept[["start", "end"]] = _was.iloc[_kept["_k"].to_numpy()].to_numpy()
    cl = gpd.GeoDataFrame(_kept.drop(columns=["_k", "est", "mi"]), crs=CRS)
else:
    cl = cl.drop(columns="_k")
print("left out by their words: " + (", ".join(f"{n_} {w_}" for w_, n_ in _out.items()) or "none"))


def season_rule(r):
    """For one full closure (the docstring's rule): (counted in the approach times?, why, in words, for the closures
    layer, the words for the access-line note of the routes it lies on, or None)."""
    text = str(r.reason or "")
    t1, words = (r.t1.to_pydatetime(), None) if pd.notna(r.t1) else text_end(text)
    if t1 is not None and words is None:
        words = f"{t1:%b} {t1.day}" + (f", {t1.year}" if t1 < NOW and t1.year != NOW.year else "")
    kind = " for winter" if re.search(r"(?i)\bwinter\b|\bsnow(?:fall|pack|mobiles?|y)?\b|\bover-?snow\b", text) \
        else " for the season" if re.search(r"(?i)\bseasons?\b|\bseasonal", text) \
        else " (mud)" if re.search(r"(?i)\bmuddy\b|\bmud season\b", text) else " (weather)" if re.search(r"(?i)\bweather\b", text) else ""
    if not r.placed:
        return False, "not counted (could not be laid on its road: drawn as a straight line)", None
    if r.gate == "closed":         # closuretable.py's gated roads and gates: shut in mid-July, no dates
        return True, "counted (an agency's gate or road closed to public vehicles)", None
    if r.counts is False:
        if "likely closed" in text:
            return False, "not counted (a bridge its state's list allows no weight on, without saying that it is closed)", None
        over_ = re.search(r"(Bridge closed to all traffic.*?) \(", text)
        return False, "not counted (" + ("a bridge the national list of last year alone has closed" if over_ else "closed on some days or in part") + ")", \
            f"{r.road}: {over_[1][0].lower() + over_[1][1:]} on the national list of {closedbridges.YEAR}" if over_ else f"{r.road} closed on some days or in part"
    if r.gate == "season":
        return False, "not counted (opened in seasons the agency doesn't date)", None
    if t1 is not None:
        if t1 < NOW:
            return False, f"not counted (its reopening date, {words}, has passed)", f"{r.road} listed closed, reopening was due {words}"
        if t1 < SEASON:      # (one lifting within a day, a night's road work, gets no note on the access lines)
            return False, f"not counted (ends {words}, before mid-July)", \
                f"{r.road} closed{kind} until {words}" if t1 - NOW >= dt.timedelta(days=1) else None
        return True, f"counted (in force until {t1:%b} {t1.day}, {t1.year})", None
    if pd.notna(r.t0) and r.t0 <= LAST_SEASON:
        return True, f"counted (in force since {r.t0:%b %Y}, last mid-July included)", None
    if SEASONAL.search(text) and not text.startswith("Bridge closed"):          # (one over "Wet Weather Stream" is closed for good)
        return False, "not counted (seasonal or weather closure, by its notes)", f"{r.road} closed{kind}"
    return True, "counted (no end date)", None


rule = [season_rule(r) if r.severity == "full closure" else (False, "", None) for r in cl.itertuples()]


def behind_gates(cands, gates):
    """{candidate: the gate it lies behind} for the candidate closures none of whose road is left in the main road
    network once the gate closures' roads are taken out (every way to them runs through a gate)."""
    def near(g):     # the road graph's nodes within 25 m of a closure line
        pts = [shapely.line_interpolate_point(g, d).coords[0] for d in np.arange(0, g.length + 10, 10)]
        return {k for lst in tree.query_ball_point(pts, 25) for k in lst}
    shut = set().union(*(near(cl.geometry.iloc[j]) for j in gates))
    H = G.copy()
    H.remove_nodes_from(tuple(nodes[k]) for k in shut)
    main = max(nx.connected_components(H), key=len)
    out = {}
    for i in cands:
        if not any(tuple(nodes[k]) in main for k in near(cl.geometry.iloc[i]) - shut):
            out[i] = min(gates, key=lambda j: cl.geometry.iloc[j].distance(cl.geometry.iloc[i]))
    return out


# A closure with no dates and no words of its own can't be judged by the rule (Grand Teton's Jenny Lake Loop, shut
# November 1 with the park's other roads, comes with nothing). Where every way to it runs through a closure the rule
# doesn't count and that hasn't lapsed (a winter gate, works ending before mid-July), it is taken to share that closure's
# season, as a road behind a winter gate does
cands = [i for i, (x, r) in enumerate(zip(rule, cl.itertuples())) if x[1] == "counted (no end date)" and not str(r.reason or "").strip()]
gates = [i for i, x in enumerate(rule) if x[1].startswith(("not counted (ends", "not counted (seasonal"))]
if cands and gates:
    for i, j in behind_gates(cands, gates).items():
        r = cl.iloc[i]
        rule[i] = (False, f"not counted (no dates or notes of its own; reached only past {cl.road.iloc[j]}, not counted)",
                   f"{r.road} closed")
cl["in_season"] = [x[0] for x in rule]       # cuts the road in 08_hike.py and 09_drive.py
cl["times"] = [x[1] for x in rule]
cl["note"] = [x[2] if w == "active now" else None for x, w in zip(rule, cl["when"])]
cl = cl.drop(columns=["t0", "t1", "counts"])
# a long closure the last build counted that no feed lists now, said by name: a feed can drop a road that is still shut
# (Caltrans' are held above until its road conditions agree; the other sources have no second list to ask)
if os.path.exists(f"{MAP_OUT}/road_closures.csv"):
    try:
        b4 = pd.read_csv(f"{MAP_OUT}/road_closures.csv")
        b4 = b4[b4.severity.eq("full closure") & b4.in_season.astype(str).eq("True") & b4.long_term.astype(str).eq("True")]
        b4 = b4[~b4.source.str.contains("Bridge Inventory|bridge list|SCDOT", regex=True)]          # (closedbridges.py says of each why it is out)
        k_ = lambda d: d[["road", "from", "to"]].fillna("").astype(str).agg("|".join, axis=1)
        for r in b4[~k_(b4).isin(set(k_(cl)) if len(cl) else set())].itertuples(index=False):
            print(f"NOTE {AREA}: {r.source}: {r.road} was closed in the last build (since {r.start}) and is in no feed now: "
                  f"counted as open", flush=True)
    except (OSError, ValueError, KeyError, AttributeError) as e:
        print(f"NOTE {AREA}: the last build's closures could not be compared ({type(e).__name__})", flush=True)
if len(cl):
    cl["gate"] = cl.gate.fillna("")
    # a spot closure is a small ring (Point.buffer().exterior, a LinearRing): written as the closed line it reads back as.
    # A layer of rings alone has no GeoPackage type and GDAL crashed writing it, with no traceback, leaving a file with no
    # geometry (or_cascades 2026-12-19: all 99 closures spot closures; 08_hike stopped on it). Written under a temporary
    # name and renamed, so a failed write keeps the last good file
    cl = cl.set_geometry([LineString(g.coords) if g is not None and g.geom_type == "LinearRing" else g for g in cl.geometry],
                         crs=cl.crs)
    tmp_ = f"{MAP_OUT}/road_closures.tmp.gpkg"
    if os.path.exists(tmp_):
        os.remove(tmp_)
    cl.to_crs(4326).to_file(tmp_)
    os.replace(tmp_, f"{MAP_OUT}/road_closures.gpkg")
    cl.drop(columns="geometry").to_csv(f"{MAP_OUT}/road_closures.csv", index=False)
else:   # nothing closed (or no feed for this area): no layer, and the later steps run as without closures
    for f_ in ("road_closures.gpkg", "road_closures.csv"):
        if os.path.exists(f"{MAP_OUT}/{f_}"):
            os.remove(f"{MAP_OUT}/{f_}")
# when the feeds were read, and whether there are any for this area, for the date under the access lines (06_map.py)
FEEDS = ("ca_closures", "grte_roads", "teton_county", "gdot_511", "ne_compass", "id_511", "vdot_511", "blri_roads",
         "ncdot_tims", "tdot_smartway", "grsm_roads", "cherokee_nf")
N_TABLE = sum(len(closuretable.take(k_, STATES_)) for k_ in (closuretable.GATES, closuretable.LIVE, closuretable.AREAS)) \
    + sum(s_ in STATES_ for _, s_, _ in closuretable.WZDX) + ("NC" in STATES_)
with open(f"{MAP_OUT}/road_closures.json", "w") as f_:
    json.dump(dict(fetched=FETCHED.strftime("%Y-%m-%d %H:%M"), feeds=sum(map(has, FEEDS)) + N_TABLE, closures=int(len(cl)),
                   counted=int(cl.in_season.sum()) if len(cl) else 0, season=SEASON.strftime("%Y-%m-%d"), lists=sorted(x_ for x_ in READ if "(geometry)" not in x_),
                   unread=sorted((MISSED - READ) | {a_ for a_, _ in LOST}), unplaced=UNPLACED, flat=FLAT), f_)

# ---- static: gated / no public vehicles (OSM) ----
gated = roads[roads.access.isin(["no", "private"]) | roads.motor_vehicle.isin(["no", "private"])]
gated = gated[gated.highway.isin(["track", "unclassified", "tertiary", "secondary", "service"])
              & (gated.length > 300) & gated.intersects(area)]
gated = gated[~gated.highway.eq("service") | gated.name.notna()]  # skip private driveways
gated.assign(name=gated.name.fillna("unnamed road"))[["name", "highway", "access", "motor_vehicle", "geometry"]] \
    .to_crs(4326).to_file(f"{MAP_OUT}/gated_roads.gpkg")

print(len(cl), "closures |", cl.groupby(["source", "severity"]).size().to_dict(), "| gated roads", len(gated))
if len(cl):
    print(cl[["source", "road", "from", "to", "severity", "when", "end", "reason"]].to_string(max_colwidth=40))
    full_ = cl[cl.severity.eq("full closure")]
    print(f"approach times count {int(full_.in_season.sum())} of {len(full_)} full closures (in force on "
          f"{SEASON:%Y-%m-%d}); {int((~full_.placed).sum())} not laid on their road; notes on the access line from "
          f"{int(cl.note.notna().sum())}")
    print(full_[["road", "when", "times", "note"]].to_string(max_colwidth=70))
