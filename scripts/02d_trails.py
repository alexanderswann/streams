"""Hiking trails and fire roads for the maps, for all study areas. No REGION needed.

Base geometry is OpenStreetMap: ways tagged highway=path / bridleway / footway / steps and highway=cycleway (trails; a bike path
is a trail unless OSM names it a road, which 02e_access.py draws as a road closed to cars) and highway=track (fire
roads, truck trails), with the tags that matter for hiking and the names of the route=hiking relations they belong to.
Official data enriches it (both public domain):
  - USGS National Digital Trails (USFS, NPS, State Parks and county trails in one service): official name, trail
    number, managing agency and allowed uses for OSM ways that follow an official trail; named official trails missing
    from OSM are added.
  - USFS roads closed to public vehicles (EDW RoadBasic, layer 1): fire roads gated to cars but open to walking.
Dropped: sidewalks and other footway=* street furniture; ways on flat ground (under MIN_RELIEF_M of relief within 1 km) unless they are named,
part of a hiking route or an official trail, or run along a creek or lake the map draws (trailrules.py); private or
no-access fire roads unless walking is allowed or they are USFS roads. Official water trails (canoe and paddle routes)
are not walking trails: they name no OSM way, and the pieces OSM lacks stay in the layer only for the parking test (a lot
by a river's put-in), undrawn. A sidepath (an unnamed footway, path or bike path beside a car road: trailrules.py) stays
in the layer for the approach times and the parking test, undrawn too (the basemap draws its road): `undrawn`.
Unnamed OSM paths that follow no official trail or hiking route are flagged "possibly unofficial" (use trails,
firebreaks); the maps draw them dotted and only up close.
Each way gets a rank, used by the maps to reveal detail with zoom:
  1 hiking route or named trail, 2 named fire road, 3 unnamed trail, 4 unnamed fire road or possibly unofficial path.

Writes data/raw/_shared/trails.gpkg (EPSG:4326). Needs every region's DEM (01_download_dem.py) for the relief test.
Map attribution: trails and fire roads (c) OpenStreetMap contributors (ODbL), USGS National Digital Trails, USFS.
"""
import json, os, re, time, requests, numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from scipy.ndimage import maximum_filter, minimum_filter
from config import REGIONS, CRS, ROOT, SHARED, raw_dir, has
from areaterrain import min_relief_m
MIN_RELIEF_M = min_relief_m()     # worked out from the map's own creeks' relief (areaterrain.py)
from geomatch import wilderness_path
import bikerules, closedwaters, trailrules

MATCH_M = 25            # an OSM way follows an official line if most of it lies within this distance
MATCH_SHARE = 0.6
TAGS = ["name", "ref", "highway", "footway", "sac_scale", "mtb:scale", "trail_visibility", "informal", "surface", "access", "foot",
        "bicycle", "horse", "motor_vehicle", "operator", "tracktype", "is_sidepath"]
READ = {}               # the day each source's copy on this map was read: trails_read.json, for the trail cards (06_map.py)
STREET = {"sidewalk", "crossing", "traffic_island", "access_aisle", "link", "alley"}
WALK_OK = {"yes", "designated", "permissive"}
UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}
USGS = "https://partnerships.nationalmap.gov/arcgis/rest/services/USGSTrails/MapServer/0"
USFS_CLOSED_ROADS = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/1"
# downloads are cached for a week (REFRESH=1 to force), so re-runs skip the slow public servers
CACHE = f"{SHARED}/cache"
CACHE_DAYS = 7
os.makedirs(CACHE, exist_ok=True)


def cached(name, fetch, days=CACHE_DAYS, need=(), src=None):
    """copy() (below), and the day its answer was read, for the cards (src: the source's name there)."""
    out = copy(name, fetch, days, need)
    if src and os.path.exists(f"{CACHE}/{name}"):
        READ.setdefault(src, []).append(time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(f"{CACHE}/{name}"))))
    return out


def copy(name, fetch, days=CACHE_DAYS, need=()):
    """fetch() result cached as JSON (OSM elements) or GeoJSON (GeoDataFrame) under data/raw/_shared/cache. Written
    through a temporary file, and only from a whole answer (an empty one too); when a refresh fails, the earlier copy
    is used (with a dated NOTE, netfetch.keep_old). A GeoJSON copy without one of the columns in `need` (saved before
    the step asked for them) is out of date however new it is."""
    import json
    import netfetch
    path = f"{CACHE}/{name}"
    fresh = os.path.exists(path) and time.time() - os.path.getmtime(path) < max(days, float(os.environ.get("TRAILS_KEEP_DAYS", 0))) * 86400 \
        and os.environ.get("REFRESH") != "1"
    if name.endswith(".json"):
        if fresh:
            return json.load(open(path))
        def refresh():
            out = fetch()
            json.dump(out, open(path + ".tmp", "w"))
            os.replace(path + ".tmp", path)
            return out
        out = netfetch.keep_old(path, refresh, f"{name} (trails)")
        return json.load(open(path)) if out is None else out
    if fresh:
        got = gpd.read_file(path)
        if len(got) == 0 or all(c in got for c in need):
            return got
    def refresh_gj():      # an empty answer is kept too (no closed USFS roads in NE Connecticut's box): it is the
        out = fetch()      # box's last good copy, and without one the step can't run offline
        out.to_file(path + ".tmp", driver="GeoJSON")
        os.replace(path + ".tmp", path)
        return out
    out = netfetch.keep_old(path, refresh_gj, f"{name} (trails)") if os.path.exists(path) else refresh_gj()
    return gpd.read_file(path) if out is None else out


def overpass(q):
    """An Overpass query's elements (netfetch.overpass: the mirrors in turn; a timed-out answer is not taken)."""
    import netfetch
    return netfetch.overpass(q)


import netfetch


def esri_lines(url, bbox, fields, where="1=1"):
    """All features of an ArcGIS layer in a lon/lat box, paging through the server's record limit."""
    feats, off, page, short = [], 0, 1000, False
    while True:
        for attempt in range(4):
            try:
                r = netfetch.get(f"{url}/query", headers=UA, timeout=300, params=dict(
                    where=where, geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope", inSR=4326,
                    spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=4326, f="geojson",
                    resultOffset=off, resultRecordCount=page))
                js = r.json()
                if "features" in js:
                    break
            except (requests.RequestException, ValueError):
                js = {}
            page = max(page // 4, 25)       # a page too big for the server is asked for again smaller (geomatch.esri)
            if attempt < 3:
                netfetch.wait(10 * (attempt + 1), url)
        if "features" not in js:    # a server that is down is not a layer with nothing in the box: stop, don't return less
            raise netfetch.FetchError(f"{url}: no usable answer after 4 tries ({str(js)[:200]})")   # a network failure (netretry.sh)
        batch = js["features"]
        feats += [f for f in batch if f.get("geometry")]
        if not netfetch.more(js, len(batch), page):
            break
        short = short or len(batch) < page
        off += len(batch)
    feats = netfetch.once(feats) if short else feats
    return gpd.GeoDataFrame.from_features(feats, crs=4326) if feats else gpd.GeoDataFrame(geometry=[], crs=4326)


def norm(s):
    """Name for comparing: lower case, no punctuation or trail / road / fork words."""
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    return " ".join(w for w in s.split() if w not in {"trail", "tr", "road", "rd", "motorway", "fire", "truck", "the",
                                                       "national", "recreation", "nrt", "fork", "spur", "connector"})


# ---- OSM ----
ways, route_of = {}, {}
boxes = {}
for key, reg in REGIONS.items():
    box = gpd.GeoSeries([shapely.box(*reg["bbox"])], crs=CRS).to_crs(4326)
    W, S, E, N = boxes[key] = box.total_bounds   # all four corners, so the lon/lat box covers the whole UTM box
    els = cached(f"trails_osm_{key}.json", lambda: overpass(f"""[out:json][timeout:600];
way["highway"~"^(path|footway|bridleway|track|steps)$"]({S},{W},{N},{E})->.w;
.w out geom;
rel(bw.w)["route"~"^(hiking|foot)$"];
out body;"""), src="OpenStreetMap")
    n0 = len(ways)
    for e in els:
        if e["type"] == "way" and "geometry" in e and len(e["geometry"]) >= 2:
            t = e.get("tags", {})
            ways[e["id"]] = dict(osm_id=e["id"], **{k: t.get(k) for k in TAGS},
                                 geometry=shapely.LineString([(p["lon"], p["lat"]) for p in e["geometry"]]))
        elif e["type"] == "relation":
            nm = e.get("tags", {}).get("name")
            if nm:
                for m in e.get("members", []):
                    if m["type"] == "way":
                        route_of.setdefault(m["ref"], set()).add(nm)
    # bike paths: the download 02e_access.py reads too (one copy, trailrules.cycleway_elements). A bike path OSM names
    # as a road (Old Pass Road, Mount Hollywood Drive: a paved road closed to cars) is left to the road layer
    n1 = len(ways)
    for e in trailrules.cycleway_elements(key, (W, S, E, N)):
        t = e.get("tags", {})
        if e["type"] == "way" and "geometry" in e and len(e["geometry"]) >= 2 and e["id"] not in ways \
                and not re.search(trailrules.ROAD_NAME, t.get("name") or "", re.I):
            ways[e["id"]] = dict(osm_id=e["id"], **{k: t.get(k) for k in TAGS},
                                 geometry=shapely.LineString([(p["lon"], p["lat"]) for p in e["geometry"]]))
    print(f"{reg['label']}: {n1 - n0} OSM ways, {len(ways) - n1} bike paths")

g = gpd.GeoDataFrame(list(ways.values()), crs=4326)
g["route"] = [", ".join(sorted(route_of.get(i, ()))) or None for i in g.osm_id]
g = g[~g.footway.isin(STREET)]
gu = g.to_crs(CRS).reset_index(drop=True)
twice = trailrules.mapped_twice(gu)              # one trail that OpenStreetMap holds as two ways (Third Divide, Downieville): drawn and named once
if twice.any():
    print(f"mapped twice in OpenStreetMap, one left out: {int(twice.sum())} ways, {round(gu.length[twice].sum() / 1000)} km "
          f"({', '.join(sorted(set(gu['name'][twice].dropna()))[:6])})")
    gu = gu[~twice].reset_index(drop=True)
gu["kind"] = np.where(gu.highway == "track", "fire road", "trail")
gu["source"] = "OSM"

# ---- official lines (regions' lon/lat boxes overlap a little, so de-duplicate on the services' own ids) ----
off_parts, gated_parts = [], []
for key, bb in boxes.items():
    off_parts.append(cached(f"trails_usgs_{key}.geojson", lambda: esri_lines(
        USGS, bb, "permanentidentifier,name,trailnumber,sourceoriginator,hikerpedestrian,bicycle,packsaddle,trailtype,"
                  "trailsurface"), need=("trailtype", "trailsurface"), src="USGS National Digital Trails"))
    gated_parts.append(cached(f"usfs_closed_roads_{key}.geojson", lambda: esri_lines(
        USFS_CLOSED_ROADS, bb, "objectid,id,name,openforuseto"), src="U.S. Forest Service"))
def stack(parts, key):
    parts = [p for p in parts if len(p)]
    if not parts:
        return gpd.GeoDataFrame(geometry=[], crs=CRS)
    out = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
    return out.pipe(lambda d: d.drop_duplicates(key) if key in d else d[~d.geometry.to_wkb().duplicated()]).to_crs(CRS).reset_index(drop=True)
off = stack(off_parts, "permanentidentifier")
for c in ("hikerpedestrian", "bicycle", "packsaddle"):       # "Y", "Yes", "N", "No", and "Null" (the Fish and Wildlife Service's: read as "no" until 2026-12-30)
    if c in off:
        off[c] = off[c].map(lambda v: {"y": "Y", "yes": "Y", "n": "N", "no": "N"}.get(str(v).strip().lower()))
gated = stack(gated_parts, "objectid")
# official water trails (canoe and paddle routes down a river: the Chattooga River and Toccoa canoe trails, the
# Schuylkill River and Tidal Delaware water trails, Tennessee's river segments such as "Little River | Peery's Mill to
# Coulters Bridge", the Forest Service's Rochester water trail) are no walking or biking trails: an OSM path along the
# bank doesn't take their name, and they add no line and no way in the approach times. NDT marks them: trail type
# "Water Trail" or trail surface "Water". A line with no trail type (in a copy saved before the step asked for it:
# cached(need=...) refreshes one when online, 2026-11-25) goes by the name ("... canoe trail", "... water trail"; a
# canoe carry or portage is a trail on land and stays). They stay in the list the ways are matched against, so a way
# between two land trails takes the one it took before
water = np.zeros(len(off), bool)
if len(off):
    col = lambda c: off[c] if c in off else pd.Series(None, index=off.index)
    tagged = col("trailtype").eq("Water Trail") | col("trailsurface").eq("Water")
    by_name = off["name"].fillna("").str.contains(r"\b(?:canoe|paddl\w*|kayak\w*|water)\s+(?:trail|route|way)\b|\bblueway\b",
                                                  case=False) & col("trailtype").isna()     # a line with no type
    water = (tagged | by_name).values
    print(f"official water trails left out: {int(water.sum())} lines, {round(off.length[water].sum() / 1000)} km "
          f"({int((by_name & ~tagged).sum())} of them by name, having no trail type)")
# winter trails (NDT's type "Snow Trail": the Forest Service's groomed snowmobile, ski and snowshoe routes) are no summer trails either: no OSM way takes
# their name, uses or bikes; where nothing else has a path they stay, named for what they are (`winter`), and no way in uses them (08_hike.py)
snow = (off["trailtype"].eq("Snow Trail") | off["trailsurface"].eq("Snow")).to_numpy(bool) if "trailtype" in off else np.zeros(len(off), bool)
print(f"official trail lines {len(off) - int(water.sum())} ({int(snow.sum())} winter trails), gated USFS road lines {len(gated)}")


def follow(lines, ref):
    """For each line, the index of the ref line it mostly follows (within MATCH_M over MATCH_SHARE of its length),
    else -1. Uses points every 25 m along each line."""
    if not len(ref):
        return np.full(len(lines), -1)
    tree = shapely.STRtree(ref.geometry.values)
    pts, owner = [], []
    for i, ln in enumerate(lines.geometry.values):
        n = max(2, int(ln.length // 25) + 1)
        pts.append(shapely.line_interpolate_point(ln, np.linspace(0, ln.length, n)))
        owner.append(np.full(n, i))
    pts, owner = np.concatenate(pts), np.concatenate(owner)
    hit_pt, hit_ref = tree.query_nearest(pts, max_distance=MATCH_M, all_matches=False)
    share = np.bincount(owner[hit_pt], minlength=len(lines)) / np.bincount(owner, minlength=len(lines))
    best = np.full(len(lines), -1)
    if len(hit_pt):
        pairs = pd.DataFrame({"line": owner[hit_pt], "ref": hit_ref})
        top = pairs.groupby(["line", "ref"]).size().reset_index().sort_values(0).drop_duplicates("line", keep="last")
        best[top.line.values] = top.ref.values
    best[share < MATCH_SHARE] = -1
    return best


# ---- the agencies' own trail lines (trailtable.py: state parks and forests, wildlife agencies, counties, regional trail
# groups). A line that mostly follows an NDT line fills only the uses NDT leaves blank; the others join the official
# lines. A source that can't be read and has no saved copy is left out with a note ----
import trailtable
from accesspoints import area_states
ag_parts = []
for s_ in trailtable.take(set(area_states())):
    for key, bb in boxes.items():
        try:
            ag_parts.append(cached(f"agency_trails_{s_['key']}_{key}.geojson",
                                   lambda s_=s_, bb=bb: trailtable.read(s_, bb, esri_lines), src=s_["source"]))
        except Exception as e:          # noqa: BLE001
            netfetch.note(f"{s_['source']} trails not read and no saved copy ({str(e)[:80]}): left out")
ag = stack(ag_parts, "permanentidentifier")
if len(ag):
    on_ndt = follow(ag, off) if len(off) else np.full(len(ag), -1)
    for c in ("hikerpedestrian", "bicycle", "packsaddle"):
        for j, i in zip(np.flatnonzero(on_ndt >= 0), on_ndt[on_ndt >= 0]):
            if c in off and isinstance(ag[c].iat[j], str) and (pd.isna(off[c].iat[i]) or trailtable.own_word(ag.permanentidentifier.iat[j], off.sourceoriginator.iat[i])):
                off.loc[off.index[i], c] = ag[c].iat[j]
    # what is left of NDT's copy where the agency's own layer has no such line: its "N" is the road bike's column, no word on mountain bikes ("L")
    if "bicycle" in off:
        off.loc[off.sourceoriginator.map(trailtable.copied_by_ndt).astype(bool) & off.bicycle.eq("N") & ~off.index.isin(off.index[on_ndt[on_ndt >= 0]]), "bicycle"] = "L"
    new_ = ag[on_ndt < 0]
    print(f"agency trail lines {len(ag)}: {int((on_ndt >= 0).sum())} on NDT's lines, {len(new_)} added "
          f"({new_.sourceoriginator.value_counts().to_dict()})")
    off = gpd.GeoDataFrame(pd.concat([off, new_], ignore_index=True), crs=CRS)
    water = np.concatenate([water, new_.trailtype.eq("Water Trail").values])
    snow = np.concatenate([snow, np.zeros(len(new_), bool)])

yn = lambda v: str(v).upper().startswith("Y")
uses = [", ".join(u for u, flag in (("hikers", r.hikerpedestrian), ("bikes", r.bicycle), ("horses", r.packsaddle))
                  if yn(flag)) or None for r in off.itertuples()] if len(off) else []
summer = np.flatnonzero(~snow)
m_off = follow(gu, off.iloc[summer])          # (matched to the winter trails too, until 2026-12-30: a road under a groomed ski loop took its name and its bikes)
m_off = np.where(m_off >= 0, summer[np.maximum(m_off, 0)], -1) if len(summer) else m_off
if water.any():           # a way along a water trail takes nothing from it
    m_off = np.where((m_off >= 0) & water[np.maximum(m_off, 0)], -1, m_off)
# a footway closed to bikes beside a trail its agency lists for bikes, where a bike path or another way open to bikes follows the same line, is the walk next
# to the trail, not the trail (the Schuylkill River Trail's footways in Philadelphia): it takes nothing from the trail's record
beside_ = trailrules.walk_beside(gu, m_off, off["bicycle"].to_numpy(dtype=object) if "bicycle" in off else np.full(len(off), None, dtype=object))
if beside_.any():
    print(f"footways beside an official bike trail, not the trail: {int(beside_.sum())} ways, {round(gu.length[beside_].sum() / 1000, 1)} km")
    m_off = np.where(beside_, -1, m_off)
m_gate = np.where(gu.kind == "fire road", follow(gu, gated), -1)
gu["official"] = [off.sourceoriginator.iat[i] if i >= 0 else None for i in m_off]
gu["trail_no"] = [None if i < 0 or pd.isna(off.trailnumber.iat[i]) else str(off.trailnumber.iat[i]) for i in m_off]
gu["uses"] = [uses[i] if i >= 0 else None for i in m_off]
gu["own_name"] = gu["name"]                                                                         # OpenStreetMap's, or none
gu["off_name"] = [off.name.iat[i] if i >= 0 and isinstance(off.name.iat[i], str) else None for i in m_off]
gu["name"] = gu["name"].where(gu["name"].notna(), [off.name.iat[i] if i >= 0 else None for i in m_off])
gu["gated"] = [gated.id.iat[i] if i >= 0 else None for i in m_gate]     # USFS road number, e.g. 2N50
gu["off_bike"] = [off.bicycle.iat[i] if i >= 0 and "bicycle" in off else None for i in m_off]   # Y / N / None

# ---- named official trails missing from OSM: parts more than 40 m from any OSM way, at least 400 m long, whose
# median distance to the nearest OSM way is at least 300 m (closer pieces were mostly offset copies of trails OSM
# already has, e.g. the Gabrielino 80-90 m off its OSM line), and not a same-named OSM trail within 150 m ----
add = []
if len(off):
    otree = shapely.STRtree(gu.geometry.values)
    # the 300 m test reads the OSM paths and tracks (as before bike paths and steps joined the layer, 2026-11-25); a piece
    # with its median within 100 m of a bike path or stair is that one's copy (La Conchita Beach, by the coast bike path)
    old_ways = gu.geometry.values[~gu.highway.isin(["cycleway", "steps"]).values]
    old_tree = shapely.STRtree(old_ways)
    new_ways = gu.geometry.values[gu.highway.isin(["cycleway", "steps"]).values]
    new_tree = shapely.STRtree(new_ways) if len(new_ways) else None
    names_n = gu["name"].fillna("").map(norm).values
    lengths = shapely.length(gu.geometry.values)
    old_idx = np.flatnonzero(~gu.highway.isin(["cycleway", "steps"]).values)
    for r in off[off.name.notna()].itertuples():
        wet_trail, snow_trail = bool(water[r.Index]), bool(snow[r.Index])   # a water trail's piece: undrawn, for the parking test only (as before 2026-11-25)
        near = old_tree.query(r.geometry, predicate="dwithin", distance=40)      # (a bike path crossing it cuts nothing)
        rest = r.geometry.difference(shapely.union_all(shapely.buffer(old_ways[near], 40))) if len(near) \
            else r.geometry
        for piece in shapely.get_parts(rest):
            if piece.geom_type != "LineString" or piece.length < 400:
                continue
            sample_pts = shapely.line_interpolate_point(piece, np.linspace(0, piece.length, max(3, int(piece.length // 50))))
            if np.median(old_tree.query_nearest(sample_pts, return_distance=True, all_matches=False)[1]) < 300:
                continue
            if not wet_trail and new_tree is not None and np.median(new_tree.query_nearest(
                    sample_pts, return_distance=True, all_matches=False)[1]) < 100:
                continue
            # OSM has the trail where ways of its name lie within 150 m (the paths and tracks, as before bike paths and
            # steps joined), a quarter of the piece's length or more: an 11 m stub that took the name at a junction left out
            # 1.85 mi of the Browns Tract Trail (2026-11-25). A piece with no name to compare ("-") goes by any such way
            nm_n = norm(r.name)
            close = old_idx[old_tree.query(piece, predicate="dwithin", distance=150)]
            same = close[names_n[close] == nm_n]
            if len(same) and (not nm_n or lengths[same].sum() >= 0.25 * piece.length):
                continue
            add.append(dict(name=r.name, kind="trail", official=r.sourceoriginator, source="official only",
                            trail_no=None if pd.isna(r.trailnumber) else str(r.trailnumber), uses=uses[r.Index],
                            off_bike=getattr(r, "bicycle", None), water_trail=wet_trail, snow_trail=snow_trail, geometry=piece))
if add:
    # a winter trail where the agencies have a summer trail too is that trail's, as far as it goes (another source has a path there)
    land_ = [a["geometry"] for a in add if not a["snow_trail"] and not a["water_trail"]]
    if land_ and any(a["snow_trail"] for a in add):
        near_ = trailrules.share_near(np.array([a["geometry"] for a in add], dtype=object), land_, 40.0) >= MATCH_SHARE
        add = [a for a, n_ in zip(add, near_) if not (a["snow_trail"] and n_)]
    gu = gpd.GeoDataFrame(pd.concat([gu, gpd.GeoDataFrame(add, crs=CRS)], ignore_index=True), crs=CRS)
    print(f"added {len(add)} official trail pieces missing from OSM, "
          f"{round(sum(a['geometry'].length for a in add) / 1000)} km")

# ---- relief within ~1 km of each way's middle, from 50 m blocks of every region's DEM ----
mid = gu.geometry.interpolate(0.5, normalized=True)
relief = np.full(len(gu), np.nan)
for key in REGIONS:
    p = f"{raw_dir(key)}/dem_10m.tif"
    if not os.path.exists(p):
        continue
    with rasterio.open(p) as src:
        z, T = src.read(1).astype("float32"), src.transform
    z[z < -100] = np.nan
    k = 5
    h, w = z.shape[0] // k * k, z.shape[1] // k * k
    blk = z[:h, :w].reshape(h // k, k, w // k, k)
    hi = maximum_filter(np.nan_to_num(np.nanmax(blk, axis=(1, 3)), nan=-1e4), size=21)
    lo = minimum_filter(np.nan_to_num(np.nanmin(blk, axis=(1, 3)), nan=1e4), size=21)
    rel = hi - lo
    cols, rows = ~T * (mid.x.values, mid.y.values)
    rows, cols = (rows // k).astype(int), (cols // k).astype(int)
    inside = (rows >= 0) & (rows < rel.shape[0]) & (cols >= 0) & (cols < rel.shape[1]) & np.isnan(relief)
    relief[inside] = rel[rows[inside], cols[inside]]

name = gu["name"].fillna("")
mountain = pd.Series(relief, index=gu.index) >= MIN_RELIEF_M
listed = name.ne("") | gu.route.notna() | gu.official.notna() | gu.gated.notna()   # named (any name), routed or official
# a sidepath (trailrules.py): an unnamed footway, path or bike path beside a car road, anywhere (OSM's own sidewalk tags
# are dropped above)
side_c = (~listed & gu.highway.isin(["footway", "path", "cycleway"])).values
sidepath = pd.Series(False, index=gu.index)
sidepath[side_c] = trailrules.beside_road(gu.geometry.values[side_c]) | (gu.is_sidepath.values[side_c] == "yes")
# flat ground: what is named, routed or official, or runs along the water the map draws (trailrules.py)
flat_c = (~mountain & ~listed).values
wet = pd.Series(False, index=gu.index)
wet[flat_c] = trailrules.along_water(gu.geometry.values[flat_c])
keep = mountain | listed | wet
water_piece = gu.get("water_trail", pd.Series(False, index=gu.index)).fillna(False).astype(bool)
# in the layer for the approach times and the parking test, not drawn (06_map.py): sidepaths, water trails' pieces
gu["undrawn"] = sidepath.values | water_piece.values
# the ways the trail rule kept before 2026-11-25 (mountain terrain, a route or an official record, a name like a trail's;
# a bike path only where it follows an official trail, whose dotted copy the layer drew before): the parking test counts
# only these (02e_access.py), so a town lot by a greenway is no trail parking, and a rail trail's lot stays one
gu["old_rule"] = (mountain | gu.route.notna() | gu.official.notna() | gu.gated.notna() |
                  name.str.contains(r"\b(?:trail|fire road|truck trail|motorway)\b", case=False)) & \
    (gu.highway.ne("cycleway") | gu.official.notna())
private_road = (gu.kind == "fire road") & gu.access.isin(["private", "no"]) & ~gu.foot.isin(WALK_OK) & gu.gated.isna()
km_ = gu.length / 1000
print(f"flat ground: kept along the water {round(km_[wet & ~sidepath].sum())} km, dropped {round(km_[~mountain & ~listed & ~wet].sum())} km"
      f" | sidepaths kept undrawn {round(km_[sidepath & keep].sum())} km (on flat ground {round(km_[sidepath & keep & ~mountain].sum())})"
      f" | bike paths kept {round(km_[keep & ~private_road & gu.highway.eq('cycleway')].sum())} km")
gu = gu[keep & ~private_road].copy()
gu["name"] = gu["name"].fillna(gu.route.str.split(", ").str[0])   # an unnamed piece of a named route takes its name
named = gu["name"].notna()
gu["unofficial"] = (gu.kind == "trail") & ~named & gu.official.isna() & gu.route.isna() & gu.highway.ne("cycleway")
# (a way closed to walkers and open to bikes is a bikes-only trail, not a closed one: Powerline Jumps near Jackson)
gu["closed"] = (gu.foot.isin(["no", "private"]) | (gu.access.isin(["no", "private"]) & ~gu.foot.isin(WALK_OK))) & ~gu.bicycle.isin(WALK_OK)
# ---- agency designations and current closures (matched like the official lines: 25 m over 60 % of the way) ----
#   USFS trails (EDW TrailNFSPublish): allowed_terra_use digits 1 hiker, 2 pack and saddle, 3 bicycle, 4+ motorized,
#     so "3" in it means bikes allowed; <use>_managed and _accpt hold the months a use is kept up for or accepted, _restricted those of an order
#     against it ("01/01-12/31" = all year); trail_type SNOW is a winter trail. Many records are "N/A" throughout: no information, not a
#     ban (forest trails are open to bikes unless an order closes them). bikerules.forest() reads a record
#   NPS Public Trails: the parks' own lines with the uses they list (TRLUSE), and their park
#   CA State Parks RecreationalRoutes: TRAILDES "Hike, Bike and Horse" / "Hike and Bike" vs "Hike" / "Hike and Horse"
#   NPS Santa Monica Mountains trail inventory: CU multi-use (MU) vs hikers / horses only (HE, HO); CS existing
#     official (EO) vs existing unofficial (EU)
#   Connecticut's blue-blazed trails (the Connecticut Forest and Park Association's, published by the state): walkers only
#   LA County Eaton Fire impacted trails and roads: Status Open / Closed / Closed Vehicles, plus closure areas
# Closures are re-read daily, designations weekly.
EDW_ = "https://apps.fs.usda.gov/arcx/rest/services/EDW"
CSP_ = "https://services2.arcgis.com/AhxrK3F6WM8ECvDi/arcgis/rest/services"
LAC_ = "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Eaton_Fire_Impacted_Trails_and_Roads_WFL1/FeatureServer"
NPS_ = "https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_Trails/FeatureServer/0"
CTB_ = "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/BlueBlazedHikingTrails/FeatureServer/0"
FS_FIELDS = "objectid,trail_name,trail_no,trail_type,allowed_terra_use,allowed_snow_use," + ",".join(
    f"{u}_{k}" for u in ("bicycle", "hiker_pedestrian", "e_bike_class1", "e_bike_class2", "e_bike_class3") for k in ("managed", "accpt", "disc", "restricted")) + \
    ",snowmobile_managed,xcountry_ski_managed,snowshoe_managed"
def layer(name, url, fields, key, days=CACHE_DAYS, src=None, without=None):
    """An agency's lines over the map's boxes. without: what the map does without a box that can't be read and has no saved copy (a note, and that box from
    `without`'s own layer(...) where it is one, or empty), for a layer the step can work without; else such a box stops the step."""
    parts = []
    for k, bb in boxes.items():
        try:
            parts.append(cached(f"{name}_{k}.geojson", lambda bb=bb: esri_lines(url, bb, fields), days, src=src))
        except Exception as e:         # noqa: BLE001
            if without is None:
                raise
            netfetch.note(f"{name} ({k}) not read and no saved copy ({str(e)[:80]}): {without[0]}")
            if without[1]:
                parts.append(cached(f"{without[1]}_{k}.geojson", lambda bb=bb: esri_lines(url, bb, without[2]), days, src=src))
    return stack(parts, key)
none = gpd.GeoDataFrame(geometry=[], crs=CRS)
fs_tr = layer("usfs_trails_v3", f"{EDW_}/EDW_TrailNFSPublish_01/MapServer/0", FS_FIELDS, "objectid", src="U.S. Forest Service",
              without=("its earlier copy is used, without months, e-bikes and winter trails", "usfs_trails_v2",
                       "objectid,trail_name,trail_no,allowed_terra_use,bicycle_restricted"))
np_tr = layer("nps_public_trails", NPS_, "OBJECTID,TRLNAME,TRLSTATUS,TRLTYPE,TRLFEATTYPE,TRLUSE,UNITCODE,UNITNAME,OPENTOPUBLIC,SEASONAL,SEASDESC,NOTES,ACCESSNOTES,EDITDATE",
              "OBJECTID", src="National Park Service", without=("its park trails go by the general rule", None))
blue = layer("ct_blue_blazed", CTB_, "OBJECTID,TrailName,Par_Name,Blaze", "OBJECTID", src="Connecticut DEEP",
             without=("the blue-blazed trails are left out", None)) if "CT" in area_states() else none
LA = has("la_trail_layers")     # the State Parks, NPS Santa Monica Mountains and Eaton Fire layers exist only there
csp = layer("csp_routes", f"{CSP_}/RecreationalRoutes/FeatureServer/0", "*", "OBJECTID", src="California State Parks") if LA else none
nps = layer("nps_trail_inventory", f"{CSP_}/NPS_Trail_Inventory__Current_Trail_Usage/FeatureServer/0", "FID,NAME1,CS,CU", "FID", src="National Park Service") if LA else none
eaton = layer("eaton_lines", f"{LAC_}/14", "OBJECTID,Name,Agency,Status,Line_Type", "OBJECTID", days=1, src="LA County, Eaton Fire closures") if LA else none
eaton_areas = layer("eaton_areas", f"{LAC_}/16", "OBJECTID,Agency,Closure_Date", "OBJECTID", days=1, src="LA County, Eaton Fire closures") if LA else none
print(f"USFS trails {len(fs_tr)}, NPS trails {len(np_tr)}, State Parks routes {len(csp)}, NPS inventory {len(nps)}, Eaton Fire lines {len(eaton)}, "
      f"closure areas {len(eaton_areas)}")

# ---- land closed to everybody (closedwaters.py: a city's drinking water, military land): a way that runs into it is cut at its edge, so that the part outside
# keeps its own label ----
places = closedwaters.areas(CRS, f"{SHARED}/netcache")
gu = trailrules.cut_at(gu.reset_index(drop=True), [g_.buffer(-e_) for _, g_, e_ in places])
row_ = closedwaters.inside(gu.geometry.interpolate(0.5, normalized=True).values, places)      # (its middle, clear of the edge)
gu["shut"] = pd.Series([r_ and r_["t"] for r_ in row_], index=gu.index, dtype=object)
gu["kept"] = gu.shut.notna() & gu.official.notna() & ~gu.closed & ~gu.get("snow_trail", pd.Series(False, index=gu.index)).fillna(False).astype(bool)   # as closedwaters.ways has it
if gu.shut.notna().any():
    print(f"in land closed to everybody: {round(gu.length[gu.shut.notna()].sum() / 1000, 1)} km, of which on trails an agency keeps through it "
          f"{round(gu.length[gu.kept].sum() / 1000, 1)} km ({', '.join(sorted(set(gu['name'][gu.kept].dropna()))[:8])})")

val = lambda df, m, c: pd.Series([df[c].iat[i] if i >= 0 and c in df else None for i in m], index=gu.index)
fs_kind = [bikerules.forest(r_) for r_ in fs_tr.drop(columns="geometry").to_dict("records")]
fs_snow = np.array([bool(r_["winter"]) for r_ in fs_kind], bool)
m_fs = trailrules.by_name(gu, follow(gu, fs_tr[~fs_snow]), fs_tr[~fs_snow], ("trail_name",))
m_fs = np.where(m_fs >= 0, np.flatnonzero(~fs_snow)[np.maximum(m_fs, 0)], -1) if (~fs_snow).any() else np.full(len(gu), -1)
for c_, k_ in (("fs_bike", "bike"), ("fs_why", "why"), ("fs_when", "when"), ("fs_ebike", "ebike")):
    gu[c_] = [fs_kind[i][k_] or None if i >= 0 else None for i in m_fs]
# what a winter trail is (the Forest Service's own record of it: for skis, snowmobiles or snowshoes)
gu["winter"] = None
sn_ = np.flatnonzero(gu.get("snow_trail", pd.Series(False, index=gu.index)).fillna(False).to_numpy(bool))
if len(sn_):
    m_sn = follow(gu.iloc[sn_], fs_tr[fs_snow]) if fs_snow.any() else np.full(len(sn_), -1)
    # (not one the Forest Service also has a summer record of, with its uses: Swan's Mill, a bike trail in summer)
    gu.iloc[sn_, gu.columns.get_loc("winter")] = [None if w_ else fs_kind[np.flatnonzero(fs_snow)[i]]["winter"] if i >= 0 else "snow trail"
                                                  for i, w_ in zip(m_sn, gu.fs_bike.iloc[sn_].notna())]
m_np = follow(gu, np_tr)
gu["park_use"] = [bikerules.park_use(v) for v in val(np_tr, m_np, "TRLUSE")]
gu["uses_park"] = [None if not isinstance(v, str) else "walkers and horses" if re.search(r"(?i)pack|saddle|horse", v) else "walkers" for v in val(np_tr, m_np, "TRLUSE")]
tdes = val(csp, follow(gu, csp), "TRAILDES").fillna("")
gu["csp"] = np.where(tdes.str.contains("Bike"), "Y", np.where(tdes.isin(["Hike", "Hike and Horse"]), "N", ""))
m_nps = follow(gu, nps)
cu, cs = val(nps, m_nps, "CU").fillna(""), val(nps, m_nps, "CS").fillna("")
gu["inv"] = np.where(cu.eq("MU"), "Y", np.where(cu.isin(["HE", "HO"]), "N", ""))
gu["unofficial"] = gu.unofficial | cs.eq("EU")                       # NPS lists it as an unofficial trail
gu["blue"] = trailrules.by_name(gu, follow(gu, blue), blue, ("TrailName", "Par_Name"), whole=False) >= 0

# ---- whose land it runs on (PAD-US, the kept copy of 11c_land.py): national parks, Connecticut's state parks and forests, Pennsylvania's game lands ----
bike_rows = bikerules.table()
land = trailrules.land_units(f"{SHARED}/netcache", CRS)
mid_pts = gu.geometry.interpolate(0.5, normalized=True)
park_land = trailrules.unit_at(mid_pts.values, land, "park")
gu["state_open"] = trailrules.unit_at(mid_pts.values, land, "ct").astype(bool)
gu["game"] = trailrules.unit_at(mid_pts.values, land, "game").astype(bool)
codes = {r_["land"]: r_["where"] for r_ in bike_rows if r_["kind"] == "park"}
unit_ = val(np_tr, m_np, "UNITCODE")
# (not of a trail the park only draws on its map, "Non-NPS Trail": the Mountains-to-Sea Trail beyond the Blue Ridge Parkway's own land)
rec_ = (gu.official.fillna("").str.contains("National Park Service|NPS", case=False) | (m_np >= 0)) & val(np_tr, m_np, "TRLFEATTYPE").fillna("").ne("Non-NPS Trail")
gu["park"] = [codes.get(u_, u_) if u_ else None for u_ in park_land]
# a park's record of a trail that the land layer has outside the park is still the park's word, unless the forest keeps the trail there
gu["park_rec"] = rec_ & (gu.park.notna() | (m_fs < 0))
gu["park"] = gu.park.where(gu.park.notna(), unit_.where(gu.park_rec, None))
gu["park_use"] = gu.park_use.where(gu.park_rec | gu.park.notna(), "")
gu["park_list"] = bikerules.lists(bike_rows, gu.park, zip(gu["name"], gu.off_name, val(np_tr, m_np, "TRLNAME"), val(nps, m_nps, "NAME1"), "(" + gu.kind + ")"))

e_status = val(eaton, follow(gu, eaton), "Status").fillna("")
in_area = mid_pts.within(eaton_areas.union_all()) if len(eaton_areas) else pd.Series(False, index=gu.index)
gu["closed_why"] = np.select([e_status.eq("Closed"), in_area], ["Eaton Fire closure (LA County / USFS)",
                                                                 "inside the Eaton Fire closure area"], None)
gu.loc[gu.closed & gu.closed_why.isna(), "closed_why"] = "closed or private (OpenStreetMap)"
gu["closed"] = gu.closed | gu.closed_why.notna()
if len(eaton_areas):   # for the road layer (02e_access.py) and the maps
    eaton_areas.to_crs(4326).to_file(f"{SHARED}/closure_areas.tmp.gpkg", driver="GPKG")
    os.replace(f"{SHARED}/closure_areas.tmp.gpkg", f"{SHARED}/closure_areas.gpkg")

# ---- mountain bikes: one label per way, the first rule that applies (bikerules.py) ----
wild = gpd.read_file(wilderness_path()).to_crs(CRS).union_all()   # downloaded here if 08_hike.py hasn't yet
gu["wild"] = gu.geometry.interpolate(0.5, normalized=True).within(wild)
mtb = gu["mtb:scale"] if "mtb:scale" in gu else pd.Series(None, index=gu.index)
gu["mtb"] = mtb
said = bikerules.decide(gu, bike_rows)
for c_ in said:
    gu[c_] = said[c_]
print(f"labels carried along a trail nobody speaks of piece by piece: {bikerules.carry(gu)} ways")
gu["mtb_scale"] = mtb
named = gu["name"].notna()
gu["rank"] = np.select([gu.route.notna() | (named & (gu.kind == "trail")), named, (gu.kind == "trail") & ~gu.unofficial],
                       [1, 2, 3], 4)
cols = ["osm_id", "name", "ref", "kind", "rank", "route", "official", "trail_no", "uses", "gated", "unofficial", "closed_why",
        "closed", "bike", "bike_why", "bike_odds", "bike_when", "ebike", "rule", "winter", "mtb_scale", "sac_scale", "trail_visibility", "informal", "surface", "access", "foot", "source",
        "highway", "old_rule", "undrawn", "geometry"]
gu = gu[[c for c in cols if c in gu]]
gu.to_crs(4326).to_file(f"{SHARED}/trails.tmp.gpkg", driver="GPKG")
os.replace(f"{SHARED}/trails.tmp.gpkg", f"{SHARED}/trails.gpkg")   # the map build may be reading the old file
with open(f"{SHARED}/trails_read.json.tmp", "w") as f_:      # the oldest day over the map's ranges
    json.dump({k: min(v) for k, v in sorted(READ.items())}, f_, indent=1)
os.replace(f"{SHARED}/trails_read.json.tmp", f"{SHARED}/trails_read.json")
km = gu.length / 1000
print("kept", len(gu), "ways,", round(km.sum()), "km | km by rank:", km.groupby(gu["rank"].values).sum().round().to_dict())
print("mountain bikes (km):", km.groupby(gu["bike"].values).sum().round().to_dict())
print("following an official trail:", f"{km[gu.official.notna()].sum() / km.sum():.0%}", "of km | gated USFS fire roads:",
      round(km[gu.gated.notna()].sum()), "km | possibly unofficial:", round(km[gu.unofficial].sum()), "km")
