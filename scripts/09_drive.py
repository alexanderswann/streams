"""Drive time and distance from HOME (config.py, ZIP 90404) to every trailhead found by 08_hike.py.

Road network = regional OSM highways (motorway..secondary, cached) + the roads a car uses in mid-July in the study areas (drivenet.py, the same as
08_hike.py's: not the ones our own road layer has as closed to cars, and with the forest roads kept up for passenger cars). What a drive's roads ask of a
visitor is said on the access line too: a road open part of the year only ("Red Rock Ranch Road is open to cars May 1 to November 30"; the times are for
mid-July), how much of the drive is rough dirt (ROUGH_MI), and its miles on private service roads (PRIVATE_MI), which may be gated.
A start belongs to the road it stands on, by the road's line, never to a freeway or to the road over a river (drivenet.own_road).
The full closures still in force in mid-July (07_road_closures.py's in_season) are cut out of the roads they run along
(roadclosures.py): the times are for the season the map scores, so a winter gate or a night's road work doesn't
count. The closures in force today that the times don't count are named on the trailhead's access line instead
(closed_now: "Teton Park Road closed for winter until Apr 30 (as of Nov 22)") where the fastest drive runs on one, to
a trailhead on the closed road too. Free-flow speeds by road class, slowed on winding roads; no traffic, so LA rush
hour can add a lot.
"""
import os, re, time, json, requests, shapely, numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from shapely.geometry import Point
from config import REGIONS, CRS, ROOT, MAP_OUT, SHARED, SHARED_DERIVED, HOME, raw_dir
import drivenet, roadclosures

KMH = {"motorway": 100, "motorway_link": 60, "trunk": 80, "trunk_link": 50, "primary": 60, "primary_link": 40,
       "secondary": 50, "secondary_link": 35, "tertiary": 45, "tertiary_link": 35, "unclassified": 35, "residential": 30, "service": 15}
DOUBT_KMH = 5          # an unnamed service road on private land (drivenet.doubtful): no short cut, though it may be the only way to a public place
ROUGH_MI = 0.25        # rough dirt of a drive from this many miles on is said
PRIVATE_MI = 0.1       # ... and private service roads from this many: a gate there ends the drive, and they are timed at walking pace (DOUBT_KMH)
WINDING = 1.3          # sinuosity above which a road counts as a mountain road
WINDING_FACTOR = 0.75  # speed multiplier on winding roads
SNAP_M = 400

major_path = f"{SHARED}/osm_major_roads.gpkg"
# Major roads for every study area plus HOME, padded 0.15 degrees; re-downloaded when the areas outgrow the cache
from shapely.geometry import box as _box
_W, _S, _E, _N = gpd.GeoSeries([_box(*v["bbox"]) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds
W, S = min(_W, HOME["lon"]) - 0.15, min(_S, HOME["lat"]) - 0.15
E, N = max(_E, HOME["lon"]) + 0.15, max(_N, HOME["lat"]) + 0.15
ext_path = major_path + ".extent.json"
ext = json.load(open(ext_path)) if os.path.exists(ext_path) else None
import geomatch     # covers(): the saved box holds this one, give or take a last digit (another machine's reprojection)
if not os.path.exists(major_path) or ext is None or not geomatch.covers(ext, (W, S, E, N)):
    q = f"""[out:json][timeout:600];
    way["highway"~"^(motorway|trunk|primary|secondary)(_link)?$"]({S},{W},{N},{E}); out geom;"""
    import netfetch      # the mirrors in turn; a timed-out (cut short) answer is not taken
    feats = [{"type": "Feature", "properties": {"highway": el["tags"].get("highway"), "name": el["tags"].get("name"),
              "oneway": el["tags"].get("oneway")},
              "geometry": {"type": "LineString", "coordinates": [[g["lon"], g["lat"]] for g in el["geometry"]]}}
             for el in netfetch.overpass(q, tries=6, read=900) if el["type"] == "way"]
    gpd.GeoDataFrame.from_features(feats, crs=4326).to_crs(CRS).to_file(major_path)
    json.dump([W, S, E, N], open(ext_path, "w"))
major = gpd.read_file(major_path)

local = []
for r in REGIONS:
    local.append(gpd.read_file(f"{raw_dir(r)}/osm_roads.gpkg"))
local = pd.concat(local, ignore_index=True)
local = gpd.GeoDataFrame(local[~local.geometry.to_wkb().duplicated().values], crs=CRS)          # (two ranges carry a road between them)
_lots, _sites, _heads = drivenet.places(SHARED, CRS)
local, shut_roads = drivenet.build(local, SHARED, CRS, lots=_lots, sites=_sites, heads=_heads)
roads = gpd.GeoDataFrame(pd.concat([major[["highway", "name", "geometry"]], local], ignore_index=True), crs=CRS)
roads["rough"], roads["slow"], roads["doubt"] = (roads[c].fillna(False).astype(bool) for c in ("rough", "slow", "doubt"))
_opener = sorted(roads.contested.dropna().unique())       # who opens the road beyond one that a state's list closes (drivenet.hung)
_opener = _opener[0] if len(_opener) == 1 else "another agency"
says = [s for s in dict.fromkeys(roads.say) if isinstance(s, str)]          # the seasons of the roads, in words
names = [s for s in dict.fromkeys(roads.name) if isinstance(s, str)]        # ... and their names
roads["name_i"] = roads.name.map({s: i + 1 for i, s in enumerate(names)}).fillna(0).astype(int)
roads["say_i"] = roads.say.map({s: i + 1 for i, s in enumerate(says)}).fillna(0).astype(int)
# 02e's roads: the numbers of the roads (a closed bridge names its road by one), and the Forest Service's own that no car may use in mid-July
_ar = gpd.read_file(f"{SHARED}/access_roads.gpkg").to_crs(CRS) if os.path.exists(f"{SHARED}/access_roads.gpkg") else None
_kind = lambda d: (d["name"].tolist(), d.highway.tolist())
_gate = lambda c: (list(c.road), list(c.gate.fillna("").ne("")) if "gate" in c else [False] * len(c))
_fs = roadclosures.fs_shut(_ar) if _ar is not None and not drivenet.known(SHARED) else []      # (drivenet.py has left them out, where 02e's facts are there)
_small = roads.highway.isin(["service", "unclassified"]).values
if len(_fs) and _small.any():
    _g = roads.geometry.values.copy()
    _g[_small] = roadclosures.cut(_g[_small], _fs.geometry.values)
    roads = roads.set_geometry(gpd.GeoSeries(_g, index=roads.index, crs=CRS))
    roads = roads[~roads.is_empty].explode(index_parts=False).reset_index(drop=True)
notes, note_lines, note_roads, note_said = [], [], [], None    # today's closures the times don't count (07_road_closures.py): words,
                                                # line, the feed's name for the road
asof = None
if os.path.exists(f"{MAP_OUT}/road_closures.gpkg"):
    cl = gpd.read_file(f"{MAP_OUT}/road_closures.gpkg").to_crs(CRS)
    if "in_season" not in cl:     # written before 2026-11-22
        print("road_closures.gpkg predates the season rule (run 07_road_closures.py): today's full closures cut")
        cl["in_season"], cl["placed"], cl["note"] = cl.when.eq("active now"), True, None
    full = cl.severity.eq("full closure") & cl.placed.astype(bool)
    cut = cl[full & cl.in_season.astype(bool)]
    if len(cut):      # the roads they run along, not the roads they meet (roadclosures.py)
        roads["geometry"] = roadclosures.cut(roads.geometry.values, cut.geometry.values, _kind(roads), _gate(cut), _ar)
        roads = roads[~roads.is_empty].explode(index_parts=False)
    nt = cl[full & ~cl.in_season.astype(bool) & cl.note.notna()]
    if len(nt) > 62:
        print(f"NOTE: {len(nt)} closures to name on access lines; only the first 62 are")
        nt = nt.iloc[:62]
    notes, note_lines, note_roads, note_said = list(nt.note), nt.geometry.values, list(nt.road), _gate(nt)
    asof = pd.Timestamp(cl.fetched.iloc[0])
    print(f"closures: {len(cut)} cut for the season, {len(notes)} named on the access line where a route uses them")
print("road ways", len(roads))
# the roads that run along each of today's uncounted closures, and their segments inside it: bit j for notes[j]
along = roadclosures.closing(roads.geometry.values, note_lines, _kind(roads), note_said, _ar) if notes else [()] * len(roads)
nbuf = roadclosures.buffers(note_lines) if notes else []
# A note names the road as the map does (the trailheads' "park at" names) where the feed's name shares no word with it:
# Vermont's "TH-1" is Lincoln Gap Road
_words = lambda s: set(re.findall(r"[a-z]{3,}", str(s).lower())) - {"road", "street", "highway", "lane", "drive", "trail",
                                                                     "parkway", "avenue", "route", "the"}
_named = [dict() for _ in notes]
for g, nm, js in zip(roads.geometry, roads.name, along):
    for j in js if isinstance(nm, str) else ():
        _named[j][nm] = _named[j].get(nm, 0.0) + g.intersection(nbuf[j]).length
for j, nd in enumerate(_named):
    osm = max(nd, key=nd.get) if nd else None
    if osm and not _words(note_roads[j]) & _words(osm) and notes[j].startswith(note_roads[j]):
        notes[j] = osm + notes[j][len(note_roads[j]):]

# graph: every vertex is a node (shared coordinates join ways); edge weight = minutes
xs, ys, a_idx, b_idx, mins, dist = [], [], [], [], [], []
coords, masks, saids, flags, called = [], [], [], [], []      # flags of a segment: 1 rough dirt, 2 a private service road (drivenet.doubtful), 4 a freeway, 8 a road a state's list calls private, 16 one it closes, driven because another agency opens the road beyond it
for geom, cls, js, own_kmh, slow, doubt, say_i, rough, name_i, cont in zip(roads.geometry, roads.highway, along, roads.kmh, roads.slow, roads.doubt, roads.say_i, roads.rough, roads.name_i, roads.contested.notna()):
    c = np.round(np.asarray(geom.coords)[:, :2], 1)
    if len(c) < 2:
        continue
    seg = np.hypot(*np.diff(c, axis=0).T)
    crow = np.hypot(*(c[-1] - c[0]))
    v = (DOUBT_KMH if slow else own_kmh if own_kmh == own_kmh and own_kmh else KMH.get(cls, 30)) * (WINDING_FACTOR if crow > 0 and seg.sum() / crow > WINDING and seg.sum() > 500 else 1)
    coords.append(c)
    mk = np.zeros(len(c) - 1, np.int64)
    for j in js:
        mid = (c[:-1] + c[1:]) / 2
        mk[shapely.contains_xy(nbuf[j], mid[:, 0], mid[:, 1])] |= np.int64(1) << j
    masks.append(mk)
    saids.append(np.full(len(c) - 1, say_i, np.int32)); flags.append(np.full(len(c) - 1, rough + 2 * slow + 4 * (cls in drivenet.FREEWAY) + 8 * (doubt and not slow) + 16 * cont, np.uint8)); called.append(np.full(len(c) - 1, name_i, np.int32))
    mins.append(seg / 1000 / v * 60)
    dist.append(seg)
allc = np.vstack(coords)
uniq, inv = np.unique(allc, axis=0, return_inverse=True)
inv = inv.ravel()
pos = 0
for c in coords:
    n = len(c)
    a_idx.append(inv[pos:pos + n - 1]); b_idx.append(inv[pos + 1:pos + n]); pos += n
a, b, w, d, em, si, fl, ni = map(np.concatenate, (a_idx, b_idx, mins, dist, masks, saids, flags, called))
del masks, saids, flags, called
# One edge per pair of nodes. Every motorway-to-secondary road inside a study box is in the regional file and in that
# range's own file, and a road crossing between two boxes is in both of theirs. The sparse matrices below add up
# repeated entries, so those segments counted twice: drive times and distances came out 1.2-1.7x too long. Keep the
# fastest copy of each segment.
ea, eb = np.minimum(a, b), np.maximum(a, b)
order = np.lexsort((w, eb, ea))
ea, eb, w, d, em, si, fl, ni = ea[order], eb[order], w[order], d[order], em[order], si[order], fl[order], ni[order]
new = np.r_[True, (ea[1:] != ea[:-1]) | (eb[1:] != eb[:-1])]
# ... and what is known of it whichever copy says it: the regional file has neither a road's season nor that it is closed to cars
si, ni, fl = np.maximum.reduceat(si, np.flatnonzero(new))[np.cumsum(new) - 1], np.maximum.reduceat(ni, np.flatnonzero(new))[np.cumsum(new) - 1], np.bitwise_or.reduceat(fl, np.flatnonzero(new))[np.cumsum(new) - 1]
once = new & (ea != eb)
print(f"road segments {int(once.sum()):,} ({int((~once).sum()):,} repeats of a segment from another file dropped)")
a, b, w, d, em, si, fl, ni = ea[once], eb[once], w[once], d[once], em[once], si[once], fl[once], ni[once]
shut_keys = drivenet.segments(shut_roads.geometry.values)[1]
open_ = ~np.isin(drivenet.pair_keys(uniq[a], uniq[b]), shut_keys)
if (~open_).any():
    print(f"{int((~open_).sum()):,} segments of the regional file's roads left out, {d[~open_].sum() / 1609.344:.1f} mi: closed to cars")
    a, b, w, d, em, si, fl, ni = a[open_], b[open_], w[open_], d[open_], em[open_], si[open_], fl[open_], ni[open_]
M = len(uniq)
tree = cKDTree(uniq)
home = gpd.GeoSeries([Point(HOME["lon"], HOME["lat"])], crs=4326).to_crs(CRS).iloc[0]
hd, hi = tree.query([home.x, home.y])


def solve(a, b, w, d):
    """Minutes and distance matrices, and the fastest times and their predecessors from HOME."""
    A = coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), shape=(M, M)).tocsr()
    D = coo_matrix((np.r_[d, d], (np.r_[a, b], np.r_[b, a])), shape=(M, M)).tocsr()
    return (A, D) + dijkstra(A, indices=hi, return_predecessors=True)


A, D, t_min, pred = solve(a, b, w, d)
print(f"graph nodes {M:,}; home snapped {hd:.0f} m; reachable {np.isfinite(t_min).mean():.0%}")

# Roads that leave a study box and join the network only through local streets outside every box (Bautista Road in
# the San Jacintos) are islands the graph can't reach. Each island that holds trailheads is joined to the reachable
# network across its narrowest gap (up to BRIDGE_M), driven at GAP_KMH; its trailheads are flagged approximate.
FAR_SNAP_M, GAP_KMH, BRIDGE_M = 2000, 25, 3000
ths = {r: gpd.read_file(f"{MAP_OUT}/{r}/trailheads.gpkg") for r in REGIONS}
# the road each start stands on, by the road's line, not over a river, a lake or a freeway without a bridge (drivenet.own_road)
_rivers = []
for r in REGIONS:
    _p = f"{MAP_OUT}/{r}/streams_scored.gpkg"
    if os.path.exists(_p):
        _s = gpd.read_file(_p).to_crs(CRS)
        _rivers += list(_s.geometry[drivenet.unwaded(_s)])
_lakes = gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(CRS).geometry.values if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg") else []
walls = drivenet.barriers(_rivers, _lakes, roads)
ways = roads.geometry.values[~roads.highway.isin(drivenet.FREEWAY).to_numpy(bool)]
seg = np.c_[uniq[a], uniq[b]]
own = {r: drivenet.own_road(np.c_[th.geometry.x, th.geometry.y], seg, (fl & 4) > 0, (fl & 10) > 0, walls, ways, SNAP_M) for r, th in ths.items()}
del seg
_, comp = connected_components(A, directed=False)
bridged = np.zeros(M, bool)
for _ in range(4):
    reached = np.isfinite(t_min)
    islands = {int(c) for e, _, _ in own.values() for c in np.unique(comp[a[e[e >= 0]][~reached[a[e[e >= 0]]]]])}
    reach_idx = np.flatnonzero(reached)
    rtree = cKDTree(uniq[reach_idx])
    na, nb, ng = [], [], []
    for c in islands:
        nodes = np.flatnonzero(comp == c)
        g, j = rtree.query(uniq[nodes])
        k = int(np.argmin(g))
        if g[k] <= BRIDGE_M:
            na.append(nodes[k]); nb.append(reach_idx[j[k]]); ng.append(g[k])
            bridged[nodes] = True
    if not na:
        break
    ng = np.array(ng)
    a, b, w, d = np.r_[a, na], np.r_[b, nb], np.r_[w, ng / 1000 / GAP_KMH * 60], np.r_[d, ng]
    em, si, fl = np.r_[em, np.zeros(len(na), np.int64)], np.r_[si, np.zeros(len(na), np.int32)], np.r_[fl, np.zeros(len(na), np.uint8)]
    A, D, t_min, pred = solve(a, b, w, d)
    print(f"joined {len(na)} road islands with trailheads across gaps of {ng.min():.0f}-{ng.max():.0f} m")

# distance along each fastest route: add each node's last leg to its predecessor's total, nearest nodes first
has = np.flatnonzero(pred >= 0)
leg_km = np.zeros(M)
leg_km[has] = np.asarray(D[pred[has], has]).ravel() / 1000
# ... and beside it the rough dirt on the way, and the roads with a season: each node's own last leg's, and the node before it that has one
def leg(v):
    """The value v (one an edge) of each node's last leg."""
    nz = v != 0
    X = coo_matrix((np.r_[v[nz], v[nz]].astype(float), (np.r_[a[nz], b[nz]], np.r_[b[nz], a[nz]])), shape=(M, M)).tocsr()
    out = np.zeros(M)
    out[has] = np.asarray(X[pred[has], has]).ravel()
    return out
leg_say, leg_rough, leg_priv, leg_list, leg_cont = leg(si).astype(int), leg(np.where(fl & 1, d, 0.0)) / 1609.344, leg(np.where(fl & 2, d, 0.0)) / 1609.344, leg(np.where(fl & 8, d, 0.0)) / 1609.344, leg(np.where(fl & 16, d, 0.0)) / 1609.344
km, rough_mi, said_at = drivenet.down(t_min, pred, leg_km, leg_rough, leg_say)
(_, priv_mi, _), (_, list_mi, _), (_, cont_mi, _) = (drivenet.down(t_min, pred, leg_km, x, leg_say) for x in (leg_priv, leg_list, leg_cont))
on_the_way = lambda j, rough, priv, listed, cont: drivenet.on_the_way(j, pred, leg_say, said_at, says, rough if rough >= ROUGH_MI else 0, *(x if x >= PRIVATE_MI else 0 for x in (priv, listed, cont)), _opener)


# today's uncounted closures along each fastest drive: each node's last leg's bits, OR-ed down the tree from HOME by
# pointer doubling
pmask = np.zeros(M, np.int64)
if notes and (em != 0).any():
    nz = em != 0
    E = coo_matrix((np.r_[em[nz], em[nz]], (np.r_[a[nz], b[nz]], np.r_[b[nz], a[nz]])), shape=(M, M)).tocsr()
    pmask[has] = np.asarray(E[pred[has], has]).ravel().astype(np.int64)
    anc = np.where(pred >= 0, pred, np.arange(M))
    for _ in range(64):
        pmask |= pmask[anc]
        nxt = anc[anc]
        if np.array_equal(nxt, anc):
            break
        anc = nxt
    del E, anc, nxt

# Some trailheads sit on road pieces that only connect through streets outside the downloaded areas.
# Snap those to the nearest reachable node within FAR_SNAP_M and add the gap at GAP_KMH, flagged approximate.
reach_idx = np.flatnonzero(np.isfinite(t_min))
rtree = cKDTree(uniq[reach_idx])
driven = np.zeros(M, bool)          # the nodes on some trailhead's drive
for r in REGIONS:
    th = ths[r]
    pts = np.c_[th.geometry.x, th.geometry.y]
    e, share, _ = own[r]
    e0 = np.maximum(e, 0)
    # along its road from the end the drive comes by, and that road's far end where the drive runs on to it: what the road itself asks is said too
    ta, tb = t_min[a[e0]] + w[e0] * share, t_min[b[e0]] + w[e0] * (1 - share)
    ok = (e >= 0) & np.isfinite(np.minimum(ta, tb))
    near, on, part = np.where(ta <= tb, a[e0], b[e0]), np.where(ta <= tb, b[e0], a[e0]), np.where(ta <= tb, share, 1 - share) * d[e0]
    fd, fi = rtree.query(pts)
    fi = reach_idx[fi]
    far = ~ok & (fd < FAR_SNAP_M)
    use = ok | far
    near, part = np.where(ok, near, fi), np.where(ok, part, 0.0)
    node = np.where(ok & (pred[on] == near) & (part >= drivenet.STANDS_M), on, near)
    for j in np.unique(node[use]):
        while j >= 0 and not driven[j]:
            driven[j], j = True, pred[j]
    minutes = np.where(ok, np.minimum(ta, tb), t_min[near] + fd / 1000 / GAP_KMH * 60)
    rough, priv, listed, cont = (m_[near] + np.where(ok & (fl[e0] & k_ > 0), part, 0.0) / 1609.344 for m_, k_ in ((rough_mi, 1), (priv_mi, 2), (list_mi, 8), (cont_mi, 16)))
    # "park at" the road it stands on, not the nearest one with a name: two miles of Tate City Road's starts read "park at Rhododendron Circle". Where that road
    # has none, accesssites.starts says "by an unnamed road near ..."
    if "site" in th:
        ends = np.array([names[k - 1] if k else None for k in ni[e0]], object)
        other = ok & ~th.site.fillna(False).to_numpy(bool)
        named_now = th.road.to_numpy(object)
        n_name = int((other & (pd.Series(ends).fillna("").to_numpy() != pd.Series(named_now).fillna("").to_numpy())).sum())
        th["road"] = pd.Series(np.where(other, ends, named_now), index=th.index, dtype=object)
        print(f"{REGIONS[r]['label']}: {n_name:,} starts named after the road they stand on ({int((other & pd.isna(ends)).sum()):,} on a road without a name)")
    th["drive_min"] = np.where(use, np.round(minutes), np.nan)
    th["drive_km"] = np.where(use, np.round(km[near] + np.where(ok, part, fd) / 1000, 1), np.nan)
    th["drive_approx"] = far | (use & bridged[near])
    # the access line's dated note: today's closures the times don't count that the drive runs on (to a trailhead on
    # the closed road, too)
    bits = np.where(use, pmask[node], 0)
    day = f"{asof:%b} {asof.day}" if asof is not None else ""
    today = [("; ".join(n for j, n in enumerate(notes) if int(b_) >> j & 1) + f" (as of {day})") if b_ else "" for b_ in bits]
    way = [on_the_way(n_, *x_) if u_ else "" for n_, u_, *x_ in zip(node, use, rough, priv, listed, cont)]
    th["closed_now"] = pd.Series([" \u00b7 ".join(x for x in (t_, w_) if x) or None for t_, w_ in zip(today, way)], index=th.index, dtype=object)
    th["rough_mi"], th["private_mi"], th["listed_mi"], th["contested_mi"] = (np.where(use, np.round(x, 1), np.nan) for x in (rough, priv, listed, cont))
    th.to_file(f"{MAP_OUT}/{r}/trailheads.gpkg")
    print(f"{REGIONS[r]['label']}: {use.sum()}/{len(th)} trailheads routed ({int(th.drive_approx.sum())} approximate); drive {np.nanmin(th.drive_min):.0f}–"
          f"{np.nanmax(th.drive_min):.0f} min (median {np.nanmedian(th.drive_min):.0f}); {sum(map(bool, today))} "
          f"reached on a road closed today, {sum(' is open ' in x or ' is closed ' in x for x in way)} on one with a season, {int((th.rough_mi >= ROUGH_MI).sum())} over rough dirt, "
          f"{int((priv[use] >= PRIVATE_MI).sum())} over private service roads | off its road {int((own[r][2] > drivenet.STANDS_M).sum())}, on none {int((e < 0).sum())}")
# the roads the drives use, a row a segment (x1, y1, x2, y2 in tenths of a metre; the map's CRS): what audit/scripts/roads_say.py holds against the roads we call closed
j = np.flatnonzero(driven & (pred >= 0))
np.savez_compressed(f"{MAP_OUT}/drive_used.npz", seg=np.round(np.c_[uniq[j], uniq[pred[j]]] * 10).astype(np.int32), epsg=int(str(CRS).split(":")[-1]))
