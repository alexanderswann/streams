"""Approach time (bike + hike) to every stream reach and drop from the nearest open drivable road
(cost-distance on the DEM).

Walking speed is Tobler's hiking function on the local slope, averaged uphill/downhill:
  - trails, tracks, gated and closed roads, the trail layer's steps and bike paths, the Forest Service roads OSM
    lacks (02e_access.py), and every bike line below: grade capped at 15% (trails switchback), full Tobler speed
  - faint trails: the agencies' trails OSM lacks (02d_trails.py's "official only", drawn dotted), off any OSM way:
    FAINT_FACTOR of that speed (the user, 2026-11-25: "Walk them slower", since OSM's lack of a trail often means it is
    overgrown), between a trail and open ground below; never slower than the ground under them (a bike line on one too). Not the
    winter trails (groomed for skis or snowmobiles): in July there is no path
  - creek bottoms (1 km^2 of drainage up to CHANNEL_MAX_KM2, 25 sq mi) off trail: 45% of Tobler (boulder-hopping,
    wading); a bigger river is walked along its bank, at the off-trail speed below
  - other off-trail terrain: 30% of Tobler (SoCal chaparral), slopes over 45 degrees nearly impassable
A route has the bike only until it leaves it (the user, 2026-11-25: "make it realistic"): from the trailhead it rides
the bike lines below, walks the bike along roads at walking speed and pushes it anywhere else at PUSH_FACTOR of walking
speed; once it leaves the bike, which it can anywhere, it walks on and never rides again. The minutes with the bike
come from skimage's MCP from the open roads; those on foot from footlayer.on_foot(), every cell seeded with its minutes
with the bike. Before, one cost surface let a route ride any bike line it came to, as if the bike were carried there
(a Gros Ventre reach walked 79 min to ride 3, an LA one 417 min to ride 1). A route arrives on foot (leaving the bike
at the reach where it rides all the way), so a cell's approach is its minutes on foot.
Bikeable (ridden wherever it beats walking with the bike):
  - roads closed to cars and every fire road: closures in force in mid-July, roads cut off by them, OSM roads tagged
    access=no / motor_vehicle=no, OSM tracks, access roads of class "bike" (02e_access.py: closed to cars, open to
    bikes) and all fire roads of the trail layer (02d_trails.py). Fire roads count even where bikes may not be
    allowed (wilderness, posted no bikes, fire closures, closed or private in OSM): the bike time stays in and the
    reach / drop gets a bike_check flag (below). Other private roads (ranch roads neither layer lists) stay out.
  - the Forest Service roads OSM lacks (02e_access.py, source "USFS records only"; the user, 2026-11-25: "Draw and ride
    them"), open or closed to cars, as dirt roads: flagged like a doubtful fire road (they may be overgrown or gated)
  - bike paths: every OSM highway=cycleway in the region, downloaded here (the trail layer, 02d_trails.py, draws them,
    and the road layer those OSM names as roads, like Old Pass Road); walked too; never ridden in wilderness; one the trail layer
    says is closed to bikes is ridden with a warning
  - singletrack only where it is clearly bike-legal (trail layer bike = "yes"); never in wilderness
Cycling speed 18 km/h on the flat, slowed by grade (~10 km/h at 6%); x0.7 on dirt roads, x0.5 on singletrack. The grade
is the line's own (DEM elevation along the road or trail over 200 m, capped at 25%), not the cell's slope: a road
benched into a canyon wall climbs far less than the hillside under it (West Fork Road: 1.4% vs 30%).
bike_check names why bike access is doubtful when the fastest route rides at least CHECK_MIN minutes on a doubtful fire
road, or FORBID_MIN (about 100 ft) on anything our own label forbids to bikes, and bike_check_min is how long it rides on them. Reaches also get approach_med_min, the median time along the
reach, and bike_med_min, the minutes of it ridden (the fish score counts ridden minutes double, scoring.py).
Sources are cells on the roads a car uses in mid-July (drivenet.py, the same for 09_drive.py: OpenStreetMap's open roads and the good forest roads, not the
ones our own road layer has as closed to cars, nor an unnamed service road on private land) that a car can reach, minus the full closures still in force in mid-July,
the season the map scores (07_road_closures.py: a winter gate or a night's road work doesn't cut its road; 09_drive.py
names today's closures on the access line instead), and the official fishing access sites and boat ramps with parking
(02e_access.py; the user, 2026-11-25) within ACCESS_ROAD_M of such a road, where 09_drive.py drives to them: a site at
the end of a lane OSM marks private or doesn't map is a start too. A route that starts at one is named after it ("park
at Johnson Ferry North Boat Launch").
Each reach also gets the trailhead (the road cell its fastest route starts from). Run with REGION=<name>.
Last, the routes themselves, for the map pages to draw on a click: each reach's, drop's and lake's fastest route from
its trailhead to its approach point, one network of segments the routes share (approach_routes.py: hike_routes.gpkg,
hike_route_starts.csv). They are read from the traceback after everything above is written, which they don't change.
"""
import numpy as np, pandas as pd, geopandas as gpd, rasterio, os, re, json, time, shapely
from rasterio import features
from skimage.graph import MCP_Geometric
import bikerules
from scipy.ndimage import map_coordinates
from shapely.geometry import Point, MultiPoint, box
from config import *
from geomatch import overpass, wilderness_path
import drivenet, roadclosures, roadrules

TRAIL_MAX_GRADE = 0.15
FAINT_FACTOR = 0.6          # a faint trail (an agency's trail OSM lacks): this share of a trail's speed (open ground: 0.30)
CHANNEL_FACTOR, OFFTRAIL_FACTOR = 0.45, 0.30
SHORE_MAX_M = 3000.0        # a lake cell looks this far beyond its nearest mainland shore for a quicker one (below)
# A creek bottom is walked up to this drainage; a bigger river along its bank, off trail. Since #7 a lake's outlet river
# carries the water of the lake above it, and its channel counted as a creek bottom however big: the Raquette below
# Long Lake, 171 km2, made 16,000 cells around Round Lake Outlet 3+ minutes nearer on foot (adk_northwest,
# 2026-11-24). The user: "Stop above a size", then "25 sq mi" (2026-11-24, from 10 and 25 sq mi measured on the 12
# maps: 25 slows 427 reaches' approach by 10+ min where 10 slows 998; 10 also took creeks like Raven Fork off the
# creek bottoms).
CHANNEL_MAX_KM2 = 64.7      # km2: 25 sq mi
CLIFF_SLOPE, CLIFF_KMH = 1.0, 0.05
BIKE_FLAT_KMH, BIKE_GRADE_K, DIRT_FACTOR, SINGLETRACK_FACTOR = 18.0, 12.0, 0.7, 0.5
BIKE_MAX_GRADE, GRADE_WINDOW_M = 0.25, 200.0
ACCESS_ROAD_M = 400.0  # an access site starts routes within this of an open road (09_drive.py's SNAP_M)
CHECK_MIN = 1.0       # minutes on a doubtful fire road before a route is flagged (a crossing takes a few seconds)
FORBID_MIN = 0.1      # and on a line our own label forbids to bikes, however short: more than a crossing
PUSH_FACTOR = 0.5     # the bike pushed off a road (a trail, off trail): at this share of walking speed. Along a road it
                      # is walked at walking speed; a gap round a gate costs a minute or two, a long carry more than
                      # leaving the bike
PAVED = {"paved", "asphalt", "concrete", "concrete:plates", "chipseal", "paving_stones", "sett", "metal", "wood"}
LONG_NO = "a hiking trail closed to bikes (the Appalachian, Long or Pacific Crest Trail)"
OWN_NO = "no bikes there by the land's own rule, unless posted"
OSM_NO = "closed or private in OpenStreetMap"
LIST_NO = "private on the state's road map"      # (a timber company's or a farm's track: its ride counts, as every fire road's does, and is flagged)
LIST_BIKE_NO = "no bikes on {}'s road map"       # (the Pennsylvania Game Commission's: 3,826 of its 4,181 records say so; the ride counts and is flagged)
DOUBT = "missing from OpenStreetMap, maybe overgrown or gated"       # a warning that ends so is a doubt, not a rule


def only_theirs(source):
    """The warning on a road OpenStreetMap lacks, by whose records it is from (02e_access.py's column source)."""
    return f"a Forest Service road {DOUBT}" if source.startswith("USFS") else f"a road of {source.replace(' records only', '')} {DOUBT}"


def forbidden(d):
    """Lines of the trail layer (02d_trails.py) by why bikes may not ride them, as their labels say (bikerules.py): {warning: which lines}."""
    why, no = d.bike_why.fillna(""), d.bike.eq("no") & ~d.bike_why.isin(["closed", "closed to everybody", "wilderness: no bikes"])
    long_ = no & why.str.contains(r"(?:Crest|Appalachian|Long) Trail: ")
    own = no & why.str.contains("National Park|the park|blue-blazed") | d.bike.eq("unlikely") & why.str.contains("National Park|state game land|closed to the public")
    return {"posted no bikes": (no & ~long_ & ~own).values, LONG_NO: long_.values, OWN_NO: own.values}


src = rasterio.open(f"{RAW}/dem_10m.tif")
dem = src.read(1).astype("float64")
nodata = dem < -1000
area = rasterio.open(f"{DERIVED}/area_km2.tif").read(1)
H, W = dem.shape
shape, T = dem.shape, src.transform

def tobler(s):
    """km/h, symmetric (mean of walking up and down slope s)."""
    return 0.5 * (6 * np.exp(-3.5 * np.abs(s + 0.05)) + 6 * np.exp(-3.5 * np.abs(-s + 0.05)))


SHORE_KMH = float(tobler(0.0)) * OFFTRAIL_FACTOR   # walking along a lake shore, off trail on the flat: 1.5 km/h

gy, gx = np.gradient(np.where(nodata, np.nanmean(dem[~nodata]), dem), RES)
slope = np.hypot(gx, gy)
del gy, gx

roads = gpd.read_file(f"{RAW}/osm_roads.gpkg")
trails = gpd.read_file(f"{RAW}/osm_trails.gpkg")
# the trail layer's steps and bike paths are walked too (02d_trails.py): this range's own OSM download has neither, and
# a stair down a gorge wall (Tallulah Gorge's 550 m of them) joined no path to the river. Bike paths are ridden below
_tl_all = gpd.read_file(f"{SHARED}/trails.gpkg").to_crs(CRS) if os.path.exists(f"{SHARED}/trails.gpkg") else None
if _tl_all is not None and "winter" in _tl_all:
    _tl_all = _tl_all[_tl_all.winter.isna()]                  # a ski or snowmobile trail is no path in July
if _tl_all is not None and "highway" in _tl_all:
    _tl = _tl_all[_tl_all.highway.isin(["steps", "cycleway"])].cx[XMIN - 2000:XMAX + 2000, YMIN - 2000:YMAX + 2000]
    trails = pd.concat([trails, _tl[["highway", "name", "geometry"]].to_crs(trails.crs)], ignore_index=True)
# The Forest Service roads OSM lacks (02e_access.py: source "USFS records only") are walked like the fire roads, and
# ridden below. The agencies' trails OSM lacks (02d_trails.py: "official only", drawn dotted; not the water trails it
# doesn't draw) are faint trails, walked slower (FAINT_FACTOR)
_ar = gpd.read_file(f"{SHARED}/access_roads.gpkg").to_crs(CRS).cx[XMIN - 2000:XMAX + 2000, YMIN - 2000:YMAX + 2000]
usfs_only = _ar[_ar.source.ne("OSM").values] if "source" in _ar else _ar.iloc[:0]
trails = pd.concat([trails, usfs_only[["name", "geometry"]].to_crs(trails.crs)], ignore_index=True)
faint_lines = _tl_all.iloc[:0] if _tl_all is None or "source" not in _tl_all else \
    _tl_all[_tl_all.source.eq("official only").values & ~_tl_all.get("undrawn", pd.Series(False, index=_tl_all.index))
            .fillna(False).astype(bool).values].cx[XMIN - 2000:XMAX + 2000, YMIN - 2000:YMAX + 2000]
# The roads a car uses in mid-July (drivenet.py): OpenStreetMap's, less the ones our own road layer has as closed to cars and those on land closed to the
# public, with the good forest roads. `shut_roads`: the ones it doesn't use, of which some are ridden (below)
_lots, _sites, _heads = drivenet.places(SHARED, CRS, box(XMIN, YMIN, XMAX, YMAX))
drivable, shut_roads = drivenet.build(roads, SHARED, CRS, box(XMIN, YMIN, XMAX, YMAX), _lots, sites=_sites, heads=_heads)
# The times are for mid-July: a full closure cuts its road only if 07_road_closures.py counts it as still in force then
# (in_season); winter gates, short works and closures past their reopening date don't, nor one 07 could not lay on its
# road (placed: a straight line between its ends would cut whatever roads it crosses). It cuts the road it runs along,
# not the roads it meets (roadclosures.py)
closed = said = None
if os.path.exists(f"{MAP_OUT}/road_closures.gpkg"):
    cl = gpd.read_file(f"{MAP_OUT}/road_closures.gpkg").to_crs(CRS)
    if "in_season" not in cl:     # written before 2026-11-22
        print(f"{LABEL}: road_closures.gpkg predates the season rule (run 07_road_closures.py): today's full closures cut")
        cl["in_season"], cl["placed"] = cl.when.eq("active now"), True
    cl = cl[cl.severity.eq("full closure") & cl.in_season.astype(bool) & cl.placed.astype(bool)]
    cl = cl[cl.intersects(box(XMIN, YMIN, XMAX, YMAX).buffer(2000))]
    closed = cl.geometry.values if len(cl) else None
    said = (list(cl.road), list(cl.gate.fillna("").ne("")) if "gate" in cl else [False] * len(cl))      # a bridge or a gate closes its own road alone
_kind = lambda d: (d["name"].tolist(), d.highway.tolist())
open_roads = drivable if closed is None else drivable.assign(geometry=roadclosures.cut(drivable.geometry.values, closed, _kind(drivable), said, _ar))
# nor does a car use the small roads the Forest Service closes to the public, or opens in other months only (its vehicle map; roadclosures.fs_shut)
_fs = roadclosures.fs_shut(_ar) if not drivenet.known(SHARED) else _ar.iloc[:0]      # (drivenet.py has left them out already, where 02e's facts are there)
_small = open_roads.highway.isin(["service", "unclassified"]).values & ~open_roads.is_empty.values
if len(_fs) and _small.any():
    _len = open_roads.length.sum()
    _g = open_roads.geometry.values.copy()
    _g[_small] = roadclosures.cut(_g[_small], _fs.geometry.values)
    open_roads = open_roads.assign(geometry=_g)
    print(f"{LABEL}: {(_len - open_roads.length.sum()) / 1609.344:.1f} mi of small roads are closed to cars in July by the Forest Service's own map")
open_roads = open_roads[~open_roads.is_empty].explode(index_parts=False)

# Only roads a car can actually reach count as trailheads: drop pieces cut off by closures (e.g. campground
# spurs beyond a closed highway). Keep road components that touch the study-area edge (connected to the
# outside network); anything else is stranded.
import networkx as nx
G = nx.Graph()
for i, geom in enumerate(open_roads.geometry):
    cs = [(round(x), round(y)) for x, y in geom.coords]
    G.add_node(("w", i))
    for c in (cs[0], cs[-1], *cs[1:-1]):
        G.add_edge(("w", i), c)
edge = lambda x, y: min(x - XMIN, XMAX - x, y - YMIN, YMAX - y) < 300
keep = set()
for comp in nx.connected_components(G):
    if any(isinstance(n[0], (int, float)) and edge(*n) for n in comp if n[0] != "w"):
        keep |= {n[1] for n in comp if n[0] == "w"}
stranded = len(open_roads) - len(keep)
stranded_roads = open_roads.iloc[sorted(set(range(len(open_roads))) - keep)]
open_roads = open_roads.iloc[sorted(keep)]
print(f"{LABEL}: {stranded} road pieces stranded by closures or isolated")

def burn(geoms):
    geoms = [p for g in geoms if g is not None and not g.is_empty
             for p in (shapely.get_parts(g) if g.geom_type == "GeometryCollection" else [g])]
    if not geoms:
        return np.zeros(shape, bool)
    return features.rasterize(((g, 1) for g in geoms), out_shape=shape, transform=T, all_touched=True,
                              dtype="uint8").astype(bool)
on_path = burn(pd.concat([trails.geometry, roads.geometry]))   # anything with a tread is walkable at trail speed
faint = burn(faint_lines.geometry) & ~on_path                  # faint trails: where no OSM way runs
print(f"{LABEL}: faint trails (agency records only) {len(faint_lines)} lines, {int(faint.sum()):,} cells off OSM ways | "
      f"Forest Service roads OSM lacks {len(usfs_only)} pieces, {usfs_only.length.sum() / 1609.344:.0f} mi")
# A freeway is no place to leave a car: its lanes and ramps aren't trailheads (476 reaches used to start from I-5, the
# 210 and others). The exits' surface roads and the roads beside it still are; freeways stay in the network test above.
# Nor is an unnamed service road on private land (drivenet.doubtful): a driveway, a timber company's road. The drive ends at the last public road
_start = ~open_roads.highway.isin(["motorway", "motorway_link"]) & ~open_roads.doubt.astype(bool)
source = burn(open_roads[_start].geometry)
# official fishing access sites and boat ramps with parking (02e_access.py) near an open road: starts too (above)
acc_pts = gpd.GeoDataFrame(geometry=[], crs=CRS)
if os.path.exists(f"{SHARED}/parking_trailheads.gpkg"):
    _pk = gpd.read_file(f"{SHARED}/parking_trailheads.gpkg").to_crs(CRS)
    if "atype" in _pk:
        acc_pts = _pk[_pk.kind.eq("access") & _pk.parking.fillna(False).astype(bool)].cx[XMIN:XMAX, YMIN:YMAX]
        # not the closed ones, by the agencies' own words (accesswords.py): nobody can park there, whatever the season
        import accesssites, accesswords
        _said = f"{SHARED}/access_words.json"
        _shut = accesssites.closed(acc_pts, json.load(open(_said, encoding="utf-8")) if os.path.exists(_said) else None, CRS, accesswords.table())
        if _shut.any():
            print(f"{LABEL}: {int(_shut.sum())} official access sites are closed and start no route: " + ", ".join(str(n) for n in acc_pts.name[_shut])[:400])
            acc_pts = acc_pts[~_shut]
        if len(acc_pts):
            _near = shapely.STRtree(open_roads.geometry.values).query(acc_pts.geometry.values, predicate="dwithin",
                                                                       distance=ACCESS_ROAD_M)[0]
            acc_pts = acc_pts.iloc[np.unique(_near)]
            _off = drivenet.site_shut(acc_pts.geometry.values, shut_roads, open_roads)
            if _off.any():
                print(f"{LABEL}: {int(_off.sum())} official access sites stand on a road closed to cars and start no route: " + ", ".join(str(n) for n in acc_pts.name[_off])[:400])
                acc_pts = acc_pts[~_off]
            _new = burn(acc_pts.geometry.buffer(RES * 1.5)) & ~source
            source |= burn(acc_pts.geometry.buffer(RES * 1.5))
            print(f"{LABEL}: {len(acc_pts)} official access sites with parking start routes ({int(_new.sum())} cells off the roads)")


def cycleways():
    """OSM highway=cycleway ways in the whole region (the map's layers keep fewer: 02d_trails.py), cached for a week under
    data/raw/_shared/cache (REFRESH=1 forces a new download); the old copy is used when Overpass can't be reached."""
    path = f"{SHARED}/cache/cycleways_{REGION}.json"
    have = os.path.exists(path)
    if not have or time.time() - os.path.getmtime(path) > 7 * 86400 or os.environ.get("REFRESH") == "1":
        W_, S_, E_, N_ = gpd.GeoSeries([box(XMIN, YMIN, XMAX, YMAX)], crs=CRS).to_crs(4326).total_bounds
        try:
            els = overpass(f'[out:json][timeout:300];way["highway"="cycleway"]({S_},{W_},{N_},{E_});out geom;')
            os.makedirs(os.path.dirname(path), exist_ok=True)
            json.dump(els, open(path, "w"))
        except RuntimeError:
            print(f"{LABEL}: Overpass unreachable, " + ("using the cached cycleways" if have else "no cycleways"))
            if not have:
                return gpd.GeoDataFrame({"id": [], "surface": []}, geometry=[], crs=CRS)
    rows = []
    for e in json.load(open(path)):
        t = e.get("tags", {})
        if e.get("type") != "way" or len(e.get("geometry", [])) < 2 or t.get("bicycle") in ("no", "private", "dismount") \
                or (t.get("access") in ("private", "no") and t.get("bicycle") not in ("yes", "designated", "permissive")):
            continue
        rows.append(dict(id=e["id"], surface=t.get("surface"), geometry=shapely.LineString([(p["lon"], p["lat"]) for p in e["geometry"]])))
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326).to_crs(CRS) if rows else \
        gpd.GeoDataFrame({"id": [], "surface": []}, geometry=[], crs=CRS)


# ---- bikeable lines (see the docstring) ----
wild = gpd.read_file(wilderness_path()).to_crs(CRS).union_all().intersection(box(XMIN, YMIN, XMAX, YMAX).buffer(2000))
shapely.prepare(wild)
clip = lambda d: d.cx[XMIN - 2000:XMAX + 2000, YMIN - 2000:YMAX + 2000]
closed_roads = roads.iloc[:0]
if closed is not None:     # the closed stretches themselves, ridden (5 m past the cut so they join the open road)
    _rows, _parts = roadclosures.closed_parts(roads.geometry.values, closed, roads=_kind(roads), said=said, refs=_ar)
    closed_roads = roads.iloc[_rows].assign(geometry=_parts)
if len(_fs):               # ... and the Forest Service's, which the cars above don't use
    _sm = roads[roadclosures.fs_ridden(roads)]
    _rows, _parts = roadclosures.closed_parts(_sm.geometry.values, _fs.geometry.values)
    closed_roads = pd.concat([closed_roads, _sm.iloc[_rows].assign(geometry=_parts)])
gated = roads[roads.access.isin(roadrules.SHUT_TAGS) | roads.motor_vehicle.isin(roadrules.SHUT_TAGS - {"private"}) | (roads.highway == "track")]
gated = gated[gated.access != "private"]            # private roads count only where the layers below list them
_ride = shut_roads[shut_roads.ride.astype(bool)]    # closed to cars by our own road layer (drivenet.py), and forest roads no car gets to
_soft = (_ride.highway.eq("track") | ~_ride.cls.isin(["paved", "bike"])).values
ar = clip(gpd.read_file(f"{SHARED}/access_roads.gpkg").to_crs(CRS))        # 02e_access.py
usf = ar.source.ne("OSM").values if "source" in ar else np.zeros(len(ar), bool)
ab = ar[(ar.cls == "bike").values & ~usf]                                    # closed to cars, open to bikes
us = ar[usf]                                         # the Forest Service roads OSM lacks, open or closed to cars
tl = clip(gpd.read_file(f"{SHARED}/trails.gpkg").to_crs(CRS))              # 02d_trails.py
fire = tl[tl.kind == "fire road"]
single = tl[(tl.kind == "trail") & (tl.bike == "yes")]
cyc = cycleways()
paved = lambda s: s.fillna("").isin(PAVED).values
track = lambda d: d.highway.eq("track").values


def part(d, surf, kind):
    """Bike lines with a surface class (paved, dirt or single) and a kind: road (roads closed to cars and fire roads,
    ridden in wilderness too but flagged) or path (bike paths and singletrack, never in wilderness)."""
    return gpd.GeoDataFrame({"surf": np.broadcast_to(surf, len(d)), "kind": kind}, geometry=d.geometry.values, crs=CRS)


bl = pd.concat([part(closed_roads, np.where(track(closed_roads), "dirt", "paved"), "road"),
                part(stranded_roads, np.where(track(stranded_roads), "dirt", "paved"), "road"),
                part(gated, np.where(track(gated), "dirt", "paved"), "road"),
                part(_ride, np.where(_soft, "dirt", "paved"), "road"),
                part(ab, np.where(paved(ab.surface) | ~track(ab) & ab.surface.isna().values & ab.tracktype.isna().values,
                                  "paved", "dirt"), "road"),
                part(fire, np.where(paved(fire.surface), "paved", "dirt"), "road"),
                part(us, np.where(us.cls.eq("paved"), "paved", "dirt"), "road"),
                part(cyc, np.where(cyc.surface.isna().values | paved(cyc.surface), "paved", "dirt"), "path"),
                part(single, "single", "path")], ignore_index=True)
# Land closed to the public (closedwaters.py: a city's drinking water, military land) is neither ridden nor walked through, but on the public roads and
# trails that run through it; the creeks wholly inside say so on their cards (06_map.py)
_shut = [(g, e) for _, g, e in drivenet.closed_areas(SHARED, CRS) if g.intersects(box(XMIN, YMIN, XMAX, YMAX))]
shut_land = burn([g.buffer(-e) for g, e in _shut]) if _shut else np.zeros(shape, bool)
if shut_land.any():
    import closedwaters
    _ways = closedwaters.ways(_ar, _tl_all.cx[XMIN - 2000:XMAX + 2000, YMIN - 2000:YMAX + 2000] if _tl_all is not None else None, drivenet.closed_areas(SHARED, CRS))
    shut_land &= ~burn(np.concatenate([_ways, drivable.geometry[drivable.highway.fillna("").str.fullmatch(closedwaters.PUBLIC_ROAD)].values]))
    source &= ~shut_land
    print(f"{LABEL}: {int(shut_land.sum()):,} cells of land closed to the public, not ridden or walked through")
in_wild = bl.intersects(wild).values
cut = in_wild & bl.kind.eq("path").values
bl.loc[cut, "geometry"] = bl.geometry[cut].difference(wild)
cells = {s: burn(bl.geometry[bl.surf.eq(s).values]) for s in ("paved", "dirt", "single")}
bike = (cells["paved"] | cells["dirt"] | cells["single"]) & ~source & ~shut_land
# A bike line has a tread too: where the walked lines above lack one (the trail layer's fire roads and singletrack,
# access roads, closed stretches), it is walked at trail speed once the bike is left, not as open ground; on a faint
# trail at the faint speed, as that trail. Once a route can leave its bike, its walk there counts: a fire road off the
# walked lines was walked at 1.1 km/h, so a route pushed its bike 2 mi up a trail to ride it (Game Creek, Jackson)
print(f"{LABEL}: {int((bike & ~on_path & ~faint).sum()):,} bike-line cells off the walked lines, walked at trail speed")
on_path = on_path | (bike & ~faint)
# where paved and dirt lines share a cell, the surface the better source knows wins (e.g. a track tagged paved)
surf_factor = np.where(cells["paved"], 1.0, np.where(cells["dirt"], DIRT_FACTOR, SINGLETRACK_FACTOR))
del cells

# fire roads and bike paths where bikes may not be allowed: their bike time counts, and routes that ride them get flagged
fire_closure = fire.closed_why.fillna("").str.contains("Eaton").values
osm_closed = (fire.bike_why.isin(["closed", "closed to everybody"]).values & ~fire_closure) | \
    (fire.access.isin(["no", "private"]).values & fire.bike_why.isin([bikerules.THUMB, "fire road outside wilderness"]).values)
_paths = tl[tl.kind.ne("fire road") & tl.osm_id.isin(set(cyc.id))]       # OSM's bike paths as the trail layer labels them
_fire_no, _path_no = forbidden(fire), forbidden(_paths)
CHECK = {"wilderness, no bikes by law": burn(bl.geometry[in_wild & bl.kind.eq("road").values].intersection(wild)),
         **{k: burn(pd.concat([fire.geometry[_fire_no[k]], _paths.geometry[_path_no[k]]])) for k in _fire_no},
         "fire closure": burn(pd.concat([fire.geometry[fire_closure], ar.geometry[ar.cls.eq("closed").values]])),
         **({LIST_NO: burn(ar.geometry[ar.whose.eq("private").values])} if "whose" in ar else {}),
         OSM_NO: burn(pd.concat([fire.geometry[osm_closed], _paths.geometry[_paths.bike_why.eq("closed").values]])),
         **({LIST_BIKE_NO.format(w): burn(ar.geometry[ar.bike_no.eq(w).values]) for w in sorted(ar.bike_no.dropna().unique())} if "bike_no" in ar else {}),
         **{only_theirs(s): burn(us.geometry[us.source.eq(s).values]) for s in sorted(us.source.unique())}}
CHECK = {k: v & bike for k, v in CHECK.items()}
CHECK = {k: v for k, v in CHECK.items() if v.any()} or {"posted no bikes": np.zeros(shape, bool)}       # (a reason with no cell here costs no memory)
print(f"{LABEL}: bikeable cells {int(bike.sum()):,} ({int(bike.sum() - (surf_factor < 0.6)[bike].sum()):,} on roads), "
      f"on doubtful fire roads " + ", ".join(f"{k} {int(v.sum()):,}" for k, v in CHECK.items()) + f" | cycleways {len(cyc)}")


def line_grade(geoms, step=5.0):
    """Grade of the lines themselves on the cells they cross (NaN elsewhere): |rise| / run over GRADE_WINDOW_M of
    line, from the DEM sampled at most `step` m apart along it. Lines under 50 m long get none."""
    ln = shapely.get_parts(np.asarray(geoms, dtype=object))
    ln = ln[shapely.get_type_id(ln) == 1]                                    # LineStrings
    xy, li = shapely.get_coordinates(shapely.segmentize(ln, step), return_index=True)
    d = np.r_[0.0, np.hypot(*np.diff(xy, axis=0).T)]
    d[np.r_[True, li[1:] != li[:-1]]] = 0.0
    d = np.cumsum(d)
    first = np.r_[0, np.flatnonzero(li[1:] != li[:-1]) + 1]
    d -= np.repeat(d[first], np.diff(np.r_[first, len(li)]))                 # distance along its own line
    key = li * 1e7 + d                                                        # increasing; lines 1e7 m apart
    lo = np.searchsorted(key, key - GRADE_WINDOW_M / 2, "left")
    hi = np.searchsorted(key, key + GRADE_WINDOW_M / 2, "right") - 1
    c, r = inv * (xy[:, 0], xy[:, 1])
    z = map_coordinates(dem, [r - 0.5, c - 0.5], order=1, mode="nearest")
    run = d[hi] - d[lo]
    g = np.abs(z[hi] - z[lo]) / np.maximum(run, 1.0)
    ok = (run >= 50) & (r >= 0) & (r < H) & (c >= 0) & (c < W)
    out = np.full(H * W, np.nan, np.float32)
    out[r[ok].astype(int) * W + c[ok].astype(int)] = g[ok]
    return out.reshape(shape)


inv = ~T
lg = line_grade(bl.geometry.values)
speed = np.where(on_path, tobler(np.minimum(slope, TRAIL_MAX_GRADE)),
                 tobler(slope) * np.where((area >= 1.0) & (area < CHANNEL_MAX_KM2), CHANNEL_FACTOR, OFFTRAIL_FACTOR))
speed = np.where(~on_path & (slope > CLIFF_SLOPE), CLIFF_KMH, speed)
# faint trails: FAINT_FACTOR of a trail's speed (switchbacks too), never slower than the ground under them
speed = np.where(faint, np.maximum(speed, tobler(np.minimum(slope, TRAIL_MAX_GRADE)) * FAINT_FACTOR), speed)
grade = np.where(np.isfinite(lg), np.minimum(lg, BIKE_MAX_GRADE), np.minimum(slope, TRAIL_MAX_GRADE))
print(f"{LABEL}: bike-cell grade median {np.median(grade[bike]):.3f} along the lines "
      f"(cell slope capped at 15%: {np.median(np.minimum(slope, TRAIL_MAX_GRADE)[bike]):.3f}), "
      f"{np.isfinite(lg)[bike].mean():.0%} of bike cells have a line grade")
del lg
bike_kmh = BIKE_FLAT_KMH / (1 + BIKE_GRADE_K * grade) * surf_factor
# with the bike: ridden on the bike lines (where that beats walking it), walked along roads, pushed elsewhere
roadc = burn(roads.geometry)
ride = np.where(bike, np.maximum(speed, bike_kmh), np.where(roadc, speed, speed * PUSH_FACTOR))
del bike_kmh, grade, surf_factor, roadc
speed = np.where(nodata, 1e-3, speed)
ride = np.where(nodata, 1e-3, ride)
# Lakes (05d_lakes.py, where built) can't be walked across: open water off any trail or road is as slow as a cliff.
# Before them, flat lake surfaces read as easy off-trail ground and routes crossed lakes on foot.
LAKES = gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(CRS) if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg") else None
if LAKES is not None:
    LAKES = LAKES[LAKES.intersects(box(XMIN, YMIN, XMAX, YMAX))].reset_index(drop=True)
    lake_cells = features.rasterize(((g, 1) for g in LAKES.geometry), out_shape=shape, transform=T, all_touched=False,
                                    dtype="uint8").astype(bool) & ~on_path
    speed = np.where(lake_cells, CLIFF_KMH, speed)
    ride = np.where(lake_cells, CLIFF_KMH, ride)
    print(f"{LABEL}: {len(LAKES)} lakes, {int(lake_cells.sum()):,} water cells off trails made impassable")
else:
    lake_cells = np.zeros(shape, bool)
if shut_land.any():           # as slow as open water: a way in goes round it. The creeks in it are walked to from its edge (footlayer.inside)
    free_cost = 60.0 / (speed * 1000.0) * RES
    speed, ride = np.where(shut_land, CLIFF_KMH, speed), np.where(shut_land, CLIFF_KMH, ride)
barred = lake_cells | shut_land
walk_cost = 60.0 / (speed * 1000.0) * RES      # minutes to cross one cell edge-to-edge, on foot
cost = 60.0 / (ride * 1000.0) * RES            # and with the bike
del ride, speed

mcp = MCP_Geometric(cost, fully_connected=True)
starts = np.argwhere(source)
cum, tb = mcp.find_costs(starts)               # the minutes with the bike
del cost
print(f"{LABEL}: {len(starts)} road cells; median minutes over terrain with the bike {np.nanmedian(cum[np.isfinite(cum)]):.0f}")

# with the bike: the cell before each cell (predecessor = cell - offsets[tb]; itself at a road cell), and by pointer
# doubling along these routes their road cell, the minutes ridden (and on each kind of doubtful fire road, the last row:
# any of them), the metres, and whether they crossed a lake cell
offs = np.asarray(mcp.offsets)
del mcp
rr, cc = np.indices(shape)
tbf = tb.ravel()
del tb
pr = np.where(tbf >= 0, rr.ravel() - offs[np.clip(tbf, 0, None), 0], rr.ravel())
pc = np.where(tbf >= 0, cc.ravel() - offs[np.clip(tbf, 0, None), 1], cc.ravel())
parent = (np.clip(pr, 0, H - 1) * W + np.clip(pc, 0, W - 1)).astype(np.int64)
del rr, cc, pr, pc
cumf = cum.ravel()
step_min = np.where(np.isfinite(cumf), cumf - cumf[parent], 0.0)
bsum = np.where(bike.ravel(), step_min, 0.0)
LABELS = list(CHECK)
dsum = np.zeros((len(LABELS) + 1, H * W), np.float32)
for k, lab in enumerate(LABELS):
    dsum[k] = np.where(CHECK[lab].ravel(), step_min, 0.0)
dsum[-1] = np.where(np.logical_or.reduce(list(CHECK.values())).ravel(), step_min, 0.0)
del CHECK, step_min
# metres along each route (a cell's step to its predecessor is 1 or 1.41 cells), summed the same way. The offsets are
# int8, whose hypot is a float16 (1.4140625 for a diagonal): in float64, as skimage's MCP steps them, or every step on
# foot along a diagonal would cost 0.011% less than with the bike and a route could arrive sooner than it did before
lens = np.hypot(*offs.T.astype(np.float64))
msum = np.where(np.isfinite(cumf) & (tbf >= 0), RES * lens[np.clip(tbf, 0, None)], 0.0).astype(np.float32)
via = barred.ravel().copy()
for _ in range(40):
    nxt = parent[parent]
    bsum = bsum + bsum[parent]
    msum = msum + msum[parent]
    dsum += dsum[:, parent]
    via |= via[parent]
    if np.array_equal(nxt, parent):
        break
    parent = nxt
del nxt
root = parent                 # with the bike: the road cell each route starts from
# on foot: the minutes (the bike left anywhere), the cell where each route left its bike, its metres and lake crossing
import footlayer
order = np.argsort(cumf, kind="stable").astype(np.int32)
t_ = time.time()
fcum, ftb, drop, fmsum, fvia = footlayer.on_foot(cumf, order, walk_cost.ravel(), H, W, offs.astype(np.int64), lens,
                                                 float(RES), msum, via, barred.ravel(), np.zeros(H * W, bool))
del order, walk_cost
if shut_land.any():
    _in = footlayer.inside(shut_land.ravel(), fcum, ftb, drop, fmsum, fvia, free_cost.ravel(), H, W, offs.astype(np.int64), lens, float(RES), lake_cells.ravel())
    print(f"{LABEL}: {int((_in & ~barred.ravel()).sum()):,} cells of open land are only reached across closed land or water")
    del free_cost, _in
print(f"{LABEL}: on foot {time.time() - t_:.0f} s; median minutes over terrain {np.nanmedian(fcum[np.isfinite(fcum)]):.0f}, "
      f"{np.mean(drop != np.arange(H * W)):.0%} of cells walked to past the bike")
streams = gpd.read_file(f"{OUT}/streams_scored.gpkg").to_crs(CRS)
drops = gpd.read_file(f"{OUT}/waterfall_candidates.gpkg").to_crs(CRS)
# a drop is reachable at its top or at its pool/base: use whichever is closer
pool = gpd.GeoSeries(gpd.points_from_xy(drops.pool_lon, drops.pool_lat), crs=4326).to_crs(CRS)
drops["geometry"] = [MultiPoint([a, b]) for a, b in zip(drops.geometry, pool)]
JUMP = None           # lake cells and the shore cells they lead to (below), for the routes (approach_routes.py)
# A point in a lake is reached at the lake's shore: every water cell takes the approach of the nearest shore cell of its
# own lake that can be reached, and leads there, with no time or distance added (its lake's quickest shore where none
# can). Without this, a reach mapped through a lake (an artificial path) cost the crossing of the impassable water: up
# to 37 hours. With the quickest shore for every cell, a creek's mouth at the far end of a long reservoir was "reached"
# at its quickest shore 20 km away (Panther Creek on Fontana Lake: 243 -> 2 min); boats aren't modelled.
# The nearest shore that qualifies can be slow where a shore a little farther is quick: the rule picks by distance, and
# which shores qualify (a shore whose own fastest route crosses water doesn't) changes with the network, so a faster
# network once moved Cheoah Reservoir's target to a nearer, slower shore (39 -> 128 min; Pine Lake 32 -> 64, with the
# faint trails and Forest Service roads, 2026-11-25). So the lake cells the tables read (the reaches' and drops' sample
# points) also take the quickest mainland shore of their lake (land joined to a road without crossing water, not an
# island's), each charged the walk along the shore for its extra distance beyond the nearest one, at the off-trail pace
# (SHORE_KMH: a shore 20 km off is 13 hours, so a far shore never wins), where that beats the rule above and the cell's
# own crossing. The shores are fixed by the land and their times only drop as the network grows, so this part can only
# get quicker; a jump that goes down in time can't close a circle. On foot: a route
# arrives on foot, and the lake rule reads and sets its minutes on foot.
if LAKES is not None and lake_cells.any():
    from scipy import ndimage
    lab, nl = ndimage.label(lake_cells, structure=np.ones((3, 3), bool))
    ring = (ndimage.maximum_filter(lab, size=3) * (lab == 0)).ravel()   # a shore cell takes its neighbouring lake's label
    # A shore reached across the water (an island's) is no target: its own route runs through lake cells, which now
    # lead to shores, and a route could go round in a circle (Fontana Lake's islands, Cades Cove box)
    ok = (ring > 0) & np.isfinite(fcum) & ~fvia
    ri = np.flatnonzero(ok)
    if len(ri):
        sh = pd.DataFrame({"lab": ring[ri], "c": fcum[ri], "i": ri}).sort_values("c").drop_duplicates("lab")
        best_i = np.full(nl + 1, -1, np.int64)
        best_i[sh.lab.values] = sh.i.values
        ir, ic = ndimage.distance_transform_edt(~ok.reshape(shape), return_distances=False, return_indices=True)
        near = (ir.astype(np.int64) * W + ic).ravel()
        del ir, ic
        li = np.flatnonzero(lab.ravel() > 0)
        own = lab.ravel()[li]
        tgt = near[li]
        tgt = np.where(ring[tgt] == own, tgt, best_i[own])            # the nearest shore cell is another lake's: quickest
        val = np.where(tgt >= 0, fcum[np.maximum(tgt, 0)], np.inf)
        land_lab, _ = ndimage.label(~lake_cells, structure=np.ones((3, 3), bool))
        main_ids = np.unique(land_lab[source & ~lake_cells])
        shore = np.flatnonzero((ring > 0) & np.isin(land_lab, main_ids[main_ids > 0]).ravel() & np.isfinite(fcum))
        del land_lab
        # the lake cells the tables read: every reach's and drop's sample points (as best() takes them)
        def _cells(geoms, step=20):
            xs, ys = [], []
            for g in geoms:
                pts = [g] if g.geom_type == "Point" else list(g.geoms) if g.geom_type == "MultiPoint" else \
                    [g.interpolate(d) for d in np.arange(0, g.length + step, step)]
                xs += [p.x for p in pts]; ys += [p.y for p in pts]
            c_, r_ = ~T * (np.array(xs), np.array(ys))
            return np.clip(r_.astype(int), 0, H - 1) * W + np.clip(c_.astype(int), 0, W - 1)
        need = np.unique(np.r_[_cells(streams.geometry), _cells(drops.geometry)])
        need = need[lake_cells.ravel()[need]]
        pos = np.searchsorted(li, need)                                  # li is sorted (flatnonzero)
        lam = 60.0 / (1000.0 * SHORE_KMH)                                # minutes per metre of shore walked
        from scipy.spatial import cKDTree
        for l in np.unique(lab.ravel()[need]):
            s_ = shore[ring[shore] == l]
            if not len(s_):
                continue
            k_ = need[lab.ravel()[need] == l]
            xy_s = np.c_[s_ // W, s_ % W] * RES
            xy_k = np.c_[k_ // W, k_ % W] * RES
            tree, cs = cKDTree(xy_s), fcum[s_]
            dn, i0 = tree.query(xy_k)
            for n_, (kk, d0, j0) in enumerate(zip(k_, dn, i0)):
                hits = np.asarray(tree.query_ball_point(xy_k[n_], min(d0 + (cs[j0] - cs.min()) / lam, d0 + SHORE_MAX_M)), int)
                if not len(hits):
                    hits = np.array([j0])
                v = cs[hits] + lam * np.maximum(np.hypot(*(xy_s[hits] - xy_k[n_]).T) - d0, 0.0)
                b = int(np.argmin(v))
                p_ = pos[np.searchsorted(need, kk)]
                if v[b] < val[p_] and v[b] <= fcum[kk]:                  # quicker, and down in time from the cell itself
                    tgt[p_], val[p_] = s_[hits[b]], v[b]
        ok_ = tgt >= 0
        li, tgt, val = li[ok_], tgt[ok_], val[ok_]
        fcum[li], drop[li], fmsum[li], ftb[li] = val, drop[tgt], fmsum[tgt], -2
        JUMP = (li, tgt)
        del near
    del lab, ring
del via, fvia

def best(geom, step=20):
    """Along a line (or at a point): cheapest minutes, its flat index, the median minutes along it and the bike
    minutes of that median approach."""
    pts = [geom] if geom.geom_type == "Point" else list(geom.geoms) if geom.geom_type == "MultiPoint" else \
        [geom.interpolate(d) for d in np.arange(0, geom.length + step, step)]
    xs, ys = np.array([p.x for p in pts]), np.array([p.y for p in pts])
    c, r = inv * (xs, ys)
    idx = np.clip(r.astype(int), 0, H - 1) * W + np.clip(c.astype(int), 0, W - 1)
    m = fcum[idx]
    k = np.argmin(m)
    o = np.argsort(m, kind="stable")
    mid = idx[o[[(len(o) - 1) // 2, len(o) // 2]]]       # the one or two middle points np.median averages
    return m[k], idx[k], np.median(m), bsum[drop[mid]].mean()

def xy(i):
    r, c = divmod(int(i), W)
    return T * (c + 0.5, r + 0.5)

def table(gdf, key, cells=None):
    """The access columns for each row of gdf; cells (a list), if given, gets each row's approach cell (-1: none)."""
    rows = []
    for k, g in zip(gdf[key], gdf.geometry):
        mins, i, med, bmed = best(g)
        d = drop[i]                       # where the route left the bike: its ride, and its road cell, are that cell's
        o = root[d]
        fin = np.isfinite(mins)
        if cells is not None:
            cells.append(int(i) if fin else -1)
        why = [lab for j, lab in enumerate(LABELS) if fin and dsum[j, d] >= (CHECK_MIN if lab.endswith(DOUBT) else FORBID_MIN)]
        rows.append(dict({key: k}, approach_min=round(float(mins), 0) if fin else None,
                         bike_min=round(float(bsum[d]), 0) if fin else None,
                         # the bike leg can round a hair above the whole approach: never "hike -0 min" (153 lines)
                         walk_min=max(0.0, round(float(mins - bsum[d]), 0)) if fin else None,
                         bike_check="; ".join(why) if why else None,
                         bike_check_min=round(float(dsum[-1, d]), 0) if why else None,
                         approach_med_min=round(float(med), 0) if np.isfinite(med) else None,
                         bike_med_min=round(float(bmed), 0) if np.isfinite(med) else None,
                         route_km=round(float(fmsum[i]) / 1000, 2) if fin else None,
                         th_x=xy(o)[0], th_y=xy(o)[1]))
    return pd.DataFrame(rows, columns=None if rows else [      # (a map with no drops: the same columns, no rows)
        key, "approach_min", "bike_min", "walk_min", "bike_check", "bike_check_min", "approach_med_min", "bike_med_min",
        "route_km", "th_x", "th_y"])

start_cells = {"stream": [], "drop": [], "lake": []}     # approach cells, for the routes (approach_routes.py)
start_ids = {"stream": streams.sid.values, "drop": drops.did.values, "lake": []}
ts, td = table(streams, "sid", start_cells["stream"]), table(drops, "did", start_cells["drop"])
# lakes: reached at the nearest point of the shore in this box, on the land side (a line 7 m out from the water)
tl = None
if LAKES is not None and len(LAKES):
    inner = box(XMIN + 5, YMIN + 5, XMAX - 5, YMAX - 5)
    ring = [g.buffer(7).boundary.intersection(inner) for g in LAKES.geometry]
    ok = [not r_.is_empty and r_.length > 0 for r_ in ring]
    tl = table(gpd.GeoDataFrame({"lid": LAKES.lid[ok].values}, geometry=[r_ for r_, k in zip(ring, ok) if k], crs=CRS), "lid",
               start_cells["lake"])
    start_ids["lake"] = LAKES.lid[ok].values

# trailheads: snap origins to a 250 m grid so neighbouring road cells collapse into one access point
both = pd.concat([ts, td] + ([tl] if tl is not None else []), ignore_index=True)
both["th_id"] = REGION + ":t" + ((both.th_x // 250).astype(int).astype(str) + "_" + (both.th_y // 250).astype(int).astype(str))
# The two banks of a river, or the two sides of a freeway, are two places to park, though in one square (drivenet.start_places): the drive to each is another
_walls = drivenet.barriers(streams.geometry.values[drivenet.unwaded(streams)], LAKES.geometry.values if LAKES is not None else [], roads)
_ways = np.r_[roads.geometry.values[~roads.highway.isin(drivenet.FREEWAY).to_numpy(bool)], trails.geometry.values]
_pl = pd.Series(drivenet.start_places(both[["th_x", "th_y"]].to_numpy(), both.th_id.to_numpy(), _walls, _ways), index=both.index)
_size = both.groupby(["th_id", _pl.rename("place")]).size().rename("n").reset_index().sort_values(["th_id", "n", "place"], ascending=[True, False, True])
_size["k"] = _size.groupby("th_id").cumcount()
_k = both[["th_id"]].assign(place=_pl).merge(_size, on=["th_id", "place"], how="left").k.to_numpy()
both["th_id"] = [t_ if not k_ else f"{t_}{chr(97 + min(int(k_), 25))}" for t_, k_ in zip(both.th_id, _k)]
if (_k > 0).any():
    print(f"{LABEL}: {_size.th_id[_size.k > 0].nunique()} squares with starts on two sides of a river, a lake or a freeway: a trailhead for each side")
# A trailhead stands at the start point nearest the middle of those of what it serves (the middle itself can lie off the road, or in the river). Where it serves any of the 0.25 km2 network's
# reaches, a drop or a lake, those alone place it, as before 03b_stitch.py laid lines lower along NHD's lines
# (low_channel): one of those sharing its 250 m cell moved it, and with it the drive and the road named for the places
# it served before. Its count (n) is of all it serves
_lo = np.zeros(len(both), bool)
if "low_channel" in streams:
    _lo[:len(ts)] = ts.sid.map(dict(zip(streams.sid, pd.to_numeric(streams.low_channel, errors="coerce").fillna(0) > 0))
                               ).fillna(False).to_numpy(bool)
_b = both[~_lo | ~both.th_id.isin(set(both.th_id[~_lo]))]
_mid = _b.groupby("th_id")[["th_x", "th_y"]].transform("median")
_b = _b.assign(off=np.hypot(_b.th_x - _mid.th_x, _b.th_y - _mid.th_y)).sort_values(["th_id", "off", "th_x", "th_y"])
th = _b.drop_duplicates("th_id")[["th_id", "th_x", "th_y"]].rename(columns={"th_x": "x", "th_y": "y"}).reset_index(drop=True)
th["n"] = th.th_id.map(both.groupby("th_id").size()).astype(int)
th = gpd.GeoDataFrame(th, geometry=gpd.points_from_xy(th.x, th.y), crs=CRS)
# a start point is never on a freeway (see `source`), so it isn't named after one that runs beside its road either
named = drivable[drivable.name.notna() & ~drivable.highway.isin(["motorway", "motorway_link"])]
th["road"] = gpd.sjoin_nearest(th[["geometry"]], named[["name", "geometry"]], how="left",
                               max_distance=300).groupby(level=0).first().name
# (09_drive.py names it after the road its drive ends on, where that is another; a start at a site keeps the site's name)
th["site"] = False
# a start at an official access site (02e_access.py) is named after it, with its type where the name doesn't say it
if len(acc_pts):
    _a = acc_pts.assign(label=[n if re.search(r"(?i)ramp|launch|access|parking|pier|landing|marina", str(n)) else f"{n} ({t})"
                               for n, t in zip(acc_pts["name"].fillna(acc_pts.atype), acc_pts.atype)])
    _j = gpd.sjoin_nearest(th[["geometry"]], _a[["label", "geometry"]], how="left", max_distance=150).groupby(level=0).first()
    th["site"] = _j.label.notna().to_numpy(bool)
    th["road"] = _j.label.where(_j.label.notna(), th["road"])
ts = ts.merge(both[["th_x", "th_y", "th_id"]].drop_duplicates(["th_x", "th_y"]), on=["th_x", "th_y"])
td = td.merge(both[["th_x", "th_y", "th_id"]].drop_duplicates(["th_x", "th_y"]), on=["th_x", "th_y"])
ts.drop(columns=["th_x", "th_y"]).to_csv(f"{OUT}/hike_streams.csv", index=False)
td.drop(columns=["th_x", "th_y"]).to_csv(f"{OUT}/hike_drops.csv", index=False)
if tl is not None:
    tl = tl.merge(both[["th_x", "th_y", "th_id"]].drop_duplicates(["th_x", "th_y"]), on=["th_x", "th_y"])
    tl.drop(columns=["th_x", "th_y"]).to_csv(f"{OUT}/hike_lakes.csv", index=False)
    print(f"{LABEL}: lakes {len(tl)}, median approach {tl.approach_min.median():.0f} min")
th.drop(columns=["x", "y"]).to_file(f"{OUT}/trailheads.gpkg")

with rasterio.open(f"{DERIVED}/hike_minutes.tif", "w", **dict(src.profile, dtype="float32", nodata=-1,
                                                                compress="deflate")) as dst:
    dst.write(np.where(np.isfinite(fcum), fcum, -1).astype("float32").reshape(shape), 1)    # on foot: the arrival
assert source.ravel()[root[drop[np.isfinite(fcum)]]].all(), "trailhead trace did not end on a road cell"
print(f"reaches: median approach along reach {ts.approach_med_min.median():.0f} min, {(ts.bike_min >= 1).mean():.0%} use a "
      f"bike leg, {ts.bike_check.notna().sum()} flagged to double-check bike access | drops: median "
      f"{td.approach_min.median():.0f} min, {(td.bike_min >= 1).mean():.0%} use a bike leg, {td.bike_check.notna().sum()} "
      f"flagged | trailheads {len(th)}")

# ---- the routes, for the map pages (approach_routes.py): each start's fastest route from its trailhead, followed back
# on foot (ftb; a lake cell leads to its shore, JUMP) to where it left the bike, then with it (tbf), on the lines burned
# in above ----
import approach_routes
approach_routes.build(
    OUT, CRS, {k: (start_ids[k], start_cells[k]) for k in start_cells},
    tbf, offs, T, bike, on_path | faint, area, bike_lines=bl.geometry.values,          # a faint trail is a trail
    path_lines=pd.concat([trails.geometry, roads.geometry, faint_lines.geometry.to_crs(trails.crs),
                          bl.geometry.to_crs(trails.crs)]).values,                       # on_path (bike lines too)
    road_lines=open_roads[_start].geometry.values,                                                    # source
    jump=JUMP, creek_km2=1.0, creek_max_km2=CHANNEL_MAX_KM2,   # creek bottoms, as `speed` walks them (the cap too)
    label=LABEL, foot=ftb, minutes=(cumf, fcum))
