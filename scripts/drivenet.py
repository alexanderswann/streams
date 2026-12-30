"""The roads a visitor's car uses in mid-July: one network for the ways in (08_hike.py, a range at a time) and the drives (09_drive.py, the whole map).

OpenStreetMap's roads (02_download_vectors.py), as before, less every road our own road layer knows to be closed to cars, and with the good forest
roads it calls tracks or doesn't have. What is known of a road beyond its OpenStreetMap class is in road_facts.gpkg (02e_access.py, by the rules of
roadrules.py): whether cars may use it in mid-July, its maintenance level, its season. Both steps used to read the raw OpenStreetMap roads and never asked.

  closed to cars     by OpenStreetMap's tags, the Forest Service's record, its vehicle map's months, or on land closed to the public (closedwaters.py: a
                     city's drinking water, military land) off the public roads through it: not driven
  forest roads       a track, or a road only the Forest Service has, that it keeps up for passenger cars (level 3 to 5), nothing says is closed and no
                     mapper found rough: driven at FOREST_KMH. One that meets no other driven road is not; one only the Forest Service has is joined to
                     the road it starts from (JOIN_M). Level 2 roads stay out: high clearance is advised there
  whose road is it   a road a state's list calls private (roadlists.py) is; and an unnamed service road without a number, on land no public list has, is a
                     driveway, a farm's or a timber company's road: where
                     OpenStreetMap's mappers wrote down who may use one, 92 % of them in the Oregon Cascades and 82 % in northeastern Connecticut are closed
                     to visitors (of those marked driveways 98 % and 94 %; 2026-12-30). No way in starts there (`doubt`): the drive ends at the last public
                     road, unless the road leads to a public parking lot, a trailhead or an official access site, or its tags open it
"""
import os, re
import geopandas as gpd, numpy as np, pandas as pd, shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
import closedwaters
from roadrules import MONTHS, OPEN_TAGS, SHUT_TAGS

FOREST_KMH = {3: 32, 4: 35, 5: 35}      # 20 and 22 mph, on a winding road three quarters of it (09_drive.py): gravel
GOOD = {"paved", "graded"}
ROUGH_DRIVEN = True    # an ordinary road of OpenStreetMap's that the Forest Service keeps for high-clearance vehicles (level 2), or its mappers found rough, is
                       # driven as before, and the card says how many miles of it (09_drive.py). False: the drive ends where it begins, and it is ridden:
                       # the user's choice, not made (2026-12-30)
JOIN_M = 60.0          # a Forest Service road's end is this near the road it starts from: 02e cuts it 130 ft from the way, and draws it on by as much
LOT_M = 60.0           # a public lot or an access site this near a service road is what the road leads to
OPEN_ACCESS = OPEN_TAGS | {"public", "destination"}
FACTS = ["osm_id", "name", "highway", "cls", "car", "why", "fs_id", "fs_level", "open_dates", "access_conditional", "seasonal", "say", "source", "drawn", "whose", "list"]


def known(shared):
    """Has 02e_access.py written what is known of this map's roads?"""
    return os.path.exists(f"{shared}/road_facts.gpkg")


def facts(shared, crs):
    """02e's facts about the roads, or None where the road layer was made before them."""
    if not known(shared):
        print("NOTE no road_facts.gpkg: 02e_access.py hasn't run since 2026-12-30; the drives go by OpenStreetMap's tags alone")
        return None
    return gpd.read_file(f"{shared}/road_facts.gpkg").to_crs(crs)


# ---- the same road in two files ----
def _nodes(xy):
    k = np.round(np.asarray(xy) * 2).astype(np.int64)
    return k[:, 0] * (1 << 25) + k[:, 1]


def _pair(m, n):
    a, b = np.minimum(m, n).astype(np.uint64), np.maximum(m, n).astype(np.uint64)
    return a * np.uint64(1000003) + b * np.uint64(9176741)


def pair_keys(p, q):
    """The segments' numbers (segments()) of the pairs of points p, q (n x 2 each)."""
    return _pair(_nodes(p), _nodes(q))


def segments(lines):
    """Every segment of the lines (LineStrings) as (its line's index, a number that is the same for the same segment in any file, its length)."""
    lines = np.asarray(lines, dtype=object)
    xy, own = shapely.get_coordinates(lines, return_index=True)
    if len(xy) < 2:
        return np.zeros(0, int), np.zeros(0, np.uint64), np.zeros(0)
    n, same = _nodes(xy), own[1:] == own[:-1]
    return own[1:][same], _pair(n[1:], n[:-1])[same], np.hypot(*np.diff(xy, axis=0).T)[same]


def attach(lines, known):
    """For each line the index of the known line that is the same road (it shares most of its length, vertex for vertex), or -1."""
    out = np.full(len(lines), -1)
    own, key, d = segments(lines)
    kown, kkey, _ = segments(known)
    if not len(own) or not len(kown):
        return out
    o = np.argsort(kkey, kind="stable")
    kkey, kown = kkey[o], kown[o]
    at = np.minimum(np.searchsorted(kkey, key), len(kkey) - 1)
    hit = kkey[at] == key
    if hit.any():
        g = pd.DataFrame({"w": own[hit], "k": kown[at[hit]], "d": d[hit]}).groupby(["w", "k"]).d.sum().reset_index().sort_values("d").drop_duplicates("w", keep="last")
        full = np.bincount(own, weights=d, minlength=len(lines))
        g = g[g.d.values >= 0.5 * full[g.w.values]]
        out[g.w.values] = g.k.values
    return out


# ---- joining what only the Forest Service has ----
def _insert(line, p):
    """line with the point p (x, y), which lies on it, as a vertex."""
    s = shapely.line_locate_point(line, shapely.Point(p))
    xy = np.asarray(line.coords)[:, :2]
    d = np.r_[0.0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    i = int(np.searchsorted(d, s))
    if min(abs(d - s)) < 0.5:
        return line, tuple(xy[int(np.argmin(abs(d - s)))])
    return shapely.LineString(np.insert(xy, i, p, axis=0)), tuple(p)


def join(extra, base, within=JOIN_M):
    """The lines `extra`, each end that lies within `within` m of a line of base (or of another of extra) but on no vertex of it led on to it; and base with
    those points as vertices, so that a network of vertices holds together. Returns (extra, base) as arrays."""
    extra, base = np.asarray(extra, dtype=object).copy(), np.asarray(base, dtype=object).copy()
    if not len(extra):
        return extra, base
    every = np.concatenate([base, extra])
    tree, nb = shapely.STRtree(every), len(base)
    for i in range(len(extra)):
        for end in (0, -1):
            xy = np.asarray(every[nb + i].coords)[:, :2]
            p = shapely.Point(xy[end])
            near = [j for j in tree.query(p, predicate="dwithin", distance=within) if j != nb + i]
            if not near:
                continue
            dist = [shapely.distance(every[j], p) for j in near]
            j = near[int(np.argmin(dist))]
            if min(dist) < 0.05 and np.hypot(*(np.asarray(every[j].coords)[:, :2] - xy[end]).T).min() < 0.05:
                continue                                      # (they share a vertex)
            q = every[j].interpolate(every[j].project(p))
            every[j], q = _insert(every[j], np.round([q.x, q.y], 1))
            every[nb + i] = shapely.LineString(np.vstack([xy, q]) if end else np.vstack([q, xy]))
    return every[nb:], every[:nb]


def pieces(lines):
    """The connected piece each line belongs to, by shared vertices (to the nearest decimetre, as 09's graph has them)."""
    xy, own = shapely.get_coordinates(np.asarray(lines, dtype=object), return_index=True)
    if not len(xy):
        return np.zeros(len(lines), int)
    _, node = np.unique(np.round(xy, 1), axis=0, return_inverse=True)
    node = node.ravel() + len(lines)
    n = node.max() + 1
    return connected_components(coo_matrix((np.ones(len(own)), (own, node)), shape=(n, n)), directed=False)[1][:len(lines)]


# ---- whose road is it ----
def public_land(folder):
    """The land a public list has (PAD-US as 11c_land.py last read it: owned by the federal, a state's or a local government, or open to all whoever owns
    it, as a land trust's preserve or an easement for the public; not a forest's outer line or a scenic river's, with private land inside), or None."""
    feats = closedwaters.padus(folder)
    if feats is None:
        return None
    own = {"FED", "STAT", "LOC", "DIST", "JNT", "TERR"}
    p = lambda f: tuple(f["properties"].get(k) for k in ("FeatClass", "Own_Type", "Pub_Access"))
    here = lambda cls, who, access: cls == "Fee" and who in own or cls in ("Fee", "Easement") and access == "OA"
    g = [shapely.geometry.shape(f["geometry"]) for f in feats if f.get("geometry") and here(*p(f))]
    return shapely.make_valid(np.asarray(g, dtype=object)) if g else np.zeros(0, object)


def doubtful(roads, land, lots):
    """Which roads are nobody's to park on, as far as is known (module docstring): unnamed service roads off public land, less the ones that lead from a
    public road to one of `lots` (points: public parking, trailheads, access sites)."""
    named = roads["name"].notna().to_numpy()
    drive = roads["service"].eq("driveway").to_numpy() if "service" in roads else np.zeros(len(roads), bool)      # (the tag is kept since 2026-12-30's 02)
    svc = roads.highway.eq("service").to_numpy() & (~named | drive) & ~roads.access.isin(OPEN_ACCESS).to_numpy()
    if "fs_id" in roads:
        svc &= roads.fs_id.isna().to_numpy()
    if land is None or not svc.any():
        return np.zeros(len(roads), bool)
    lines, i = roads.geometry.values, np.flatnonzero(svc)
    mid = shapely.line_interpolate_point(lines[i], 0.5, normalized=True)
    if len(land):
        svc[i[np.unique(shapely.STRtree(land).query(mid, predicate="intersects")[0])]] = False
        i = np.flatnonzero(svc)
    if not len(i) or not len(lots):
        return svc
    # the service roads as a graph, from the public roads they leave to each lot
    xy, own = shapely.get_coordinates(lines[i], return_index=True)
    node = _nodes(xy)
    uniq, inv = np.unique(node, return_inverse=True)
    inv = inv.ravel()
    rest = np.flatnonzero(~svc)
    root = np.isin(uniq, _nodes(shapely.get_coordinates(lines[rest])))
    same = own[1:] == own[:-1]
    a, b, w = inv[:-1][same], inv[1:][same], np.maximum(np.hypot(*np.diff(xy, axis=0).T)[same], 0.01)
    way = own[1:][same]
    n = len(uniq)
    tree = shapely.STRtree(lines[i])
    (li, ji) = tree.query_nearest(np.asarray(lots, dtype=object), max_distance=LOT_M, all_matches=False)
    if not len(li) or not root.any():
        return svc
    first = np.r_[0, np.flatnonzero(np.diff(own)) + 1]
    ends = np.r_[first[1:], len(own)]
    A = coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()
    far, pred, _ = dijkstra(A, indices=np.flatnonzero(root), min_only=True, return_predecessors=True)
    edge = {}
    for x, y, k in zip(a, b, way):
        edge[(x, y)] = edge[(y, x)] = k
    used = set()
    for j in np.unique(ji):
        used.add(j)
        v = inv[first[j]:ends[j]]
        x = v[np.argmin(far[v])]
        while pred[x] >= 0:
            used.add(edge[(x, pred[x])])
            x = pred[x]
    svc[i[sorted(used)]] = False
    return svc


def private(roads):
    """The roads a state's list calls private (roadlists.py), whatever their name, but not a through road (OpenStreetMap's tertiary and up), one the Forest
    Service has a record of, or one whose tags open it."""
    if "whose" not in roads:
        return np.zeros(len(roads), bool)
    return (roads.whose.eq("private") & ~roads.highway.fillna("").str.fullmatch(closedwaters.PUBLIC_ROAD) & roads.fs_id.isna() & ~roads.access.isin(OPEN_ACCESS)).to_numpy(bool)


# ---- the network ----
def build(roads, shared, crs, box=None, lots=(), quiet=False):
    """(open, shut): the roads a car uses in mid-July and the ones it doesn't, of `roads` (osm_roads.gpkg's rows: highway, name, access, motor_vehicle) and
    02e's facts. open: name, highway, kmh (None: 09's for its class), say (its season, in words), rough (high clearance advised), added (a forest road
    OpenStreetMap has as a track or not at all), doubt (no way in starts there), geometry; shut: name, highway, why, ride (it may be ridden), geometry."""
    roads = roads.reset_index(drop=True)
    n = len(roads)
    f = facts(shared, crs)
    if f is not None and box is not None:
        f = f[f.intersects(box)].reset_index(drop=True)
    at = attach(roads.geometry.values, f.geometry.values) if f is not None and len(f) and n else np.full(n, -1)
    got = lambda c: (pd.Series([None if j < 0 else f[c].iat[j] for j in at], index=roads.index, dtype=object) if f is not None and c in f
                     else pd.Series([None] * n, index=roads.index, dtype=object))
    car, lv = got("car"), pd.to_numeric(got("fs_level"), errors="coerce")
    more = lambda c: roads[c] if c in roads else pd.Series(None, index=roads.index, dtype=object)
    tag = roads.access.isin(SHUT_TAGS) | roads.motor_vehicle.isin(SHUT_TAGS) | more("motorcar").isin(SHUT_TAGS)
    r = gpd.GeoDataFrame(dict(name=roads["name"], highway=roads.highway, access=roads.access, fs_id=got("fs_id"), say=got("say"), cls=got("cls"), lv=lv, whose=got("whose"), service=more("service"), added=False),
                         geometry=roads.geometry.values, crs=roads.crs)
    track = roads.highway.eq("track")
    good = track & car.eq("yes") & (lv.ge(3) | r.whose.eq("public")) & r.cls.isin(GOOD) & ~tag
    r.loc[good, "added"] = True
    go = (~track | good) & ~tag & car.ne("no")
    why = pd.Series(np.where(car.eq("no"), got("why"), None), index=roads.index, dtype=object)
    if not ROUGH_DRIVEN:
        bad = go & r.cls.isin(["high_clearance", "4wd"])
        go, why = go & ~bad, why.where(~bad, "rough dirt, for high-clearance vehicles")
    out = r[~go & (~track | car.eq("no"))].assign(why=why, ride=(why.notna() & ~roads.access.eq("private") & (track | ~roads.motor_vehicle.eq("private"))))
    r = r[go]
    if f is not None:                    # what only the Forest Service has
        open_to_all = f.whose.eq("public") if "whose" in f else False
        o = f[f.source.ne("OSM") & f.car.eq("yes") & (pd.to_numeric(f.fs_level, errors="coerce").ge(3) | open_to_all) & f.cls.isin(GOOD)]
        if len(o):
            o = gpd.GeoDataFrame(dict(name=o["name"], highway="track", access=None, fs_id=o.fs_id, say=o.say, cls=o.cls, lv=pd.to_numeric(o.fs_level), whose=o.get("whose"), added=True, only=True),
                                 geometry=o.geometry.values, crs=roads.crs)
            r = pd.concat([r.assign(only=False), o], ignore_index=True)
    r = r[r.geom_type.eq("LineString")].reset_index(drop=True)
    # land closed to the public, off the public roads through it
    shut_land = np.array([x is not None for x in land_rows(r, closed_areas(shared, crs))], bool)
    if shut_land.any():
        out = pd.concat([out, r[shut_land].assign(why=SHUT_LAND, ride=False)], ignore_index=True)
        r = r[~shut_land].reset_index(drop=True)
    if "only" in r and r.only.any():
        ex = r.only.to_numpy(bool)
        g = r.geometry.values.copy()
        g[ex], g[~ex] = join(g[ex], g[~ex])
        r = r.set_geometry(gpd.GeoSeries(g, crs=roads.crs))
    if r.added.any():                    # a forest road that meets no other driven road is a floating piece
        p = pieces(r.geometry.values)
        loose = r.added.to_numpy(bool) & ~np.isin(p, np.unique(p[~r.added.to_numpy(bool)]))
        out = pd.concat([out, r[loose].assign(why="a forest road that meets no road a car can use", ride=True)], ignore_index=True)
        r = r[~loose].reset_index(drop=True)
    r["kmh"] = np.where(r.added, r.lv.map(FOREST_KMH).fillna(FOREST_KMH[3]).astype(float), np.nan)
    r["rough"] = r.cls.isin(["high_clearance", "4wd"])
    r["slow"] = doubtful(r, public_land(f"{shared}/netcache"), lots)      # (09_drive.py: no short cut; a company's main road that a list calls private is driven at its pace)
    r["doubt"] = r.slow | private(r)
    if not quiet:
        mi = lambda d: f"{d.length.sum() / 1609.344:,.0f} mi"
        k = out[out.why.notna()]
        print(f"roads a car uses: {len(r):,}, {mi(r)} | closed to cars by our own layer: {mi(k)} | good forest roads added: {mi(r[r.added])} | "
              f"unnamed service roads on private land, where no way in starts: {int(r.doubt.sum()):,}, {mi(r[r.doubt])}")
    keep = ["name", "highway", "kmh", "say", "rough", "added", "doubt", "slow", "geometry"]
    out = gpd.GeoDataFrame(out, geometry="geometry", crs=roads.crs)
    return r[keep], out[["name", "highway", "cls", "why", "ride", "geometry"]].reset_index(drop=True)


ON_ROAD_M, OPEN_BY_M = 3.0, 125.0


def site_shut(points, shut, open_):
    """[bool]: a listed place to park that stands on a road closed to cars (shut: build's; by a record, not only by not being known), with no open road within
    400 ft: a car doesn't get there, whatever the list says, so the drive ends on the open road and the rest is walked (1 of 526 listed sites on six maps:
    Roaring Run in Virginia, on a road the Forest Service has closed, 2026-12-30)."""
    out = np.zeros(len(points), bool)
    s = shut.geometry.values[shut.why.notna().to_numpy(bool)] if len(shut) else []
    if not len(points) or not len(s):
        return out
    out[np.unique(shapely.STRtree(s).query(points, predicate="dwithin", distance=ON_ROAD_M)[0])] = True
    if len(open_):
        out[np.unique(shapely.STRtree(open_.geometry.values).query(points, predicate="dwithin", distance=OPEN_BY_M)[0])] = False
    return out


SHUT_LAND = "on land closed to the public"
_areas = {}


def closed_areas(shared, crs):
    """closedwaters.areas for this map, read once: [(row, outline, edge)]."""
    k = (shared, str(crs))
    if k not in _areas:
        _areas[k] = closedwaters.areas(crs, f"{shared}/netcache")
    return _areas[k]


def land_rows(roads, places):
    """For each road the row of the closed area it lies in (by its middle, clear of the edge), or None: off the public roads that run through one
    (closedwaters.ways: OpenStreetMap's tertiary and up). roads and places (closedwaters.areas) in one CRS."""
    out = [None] * len(roads)
    if not len(roads):
        return out
    mid = shapely.line_interpolate_point(roads.geometry.values, 0.5, normalized=True)
    public = roads.highway.fillna("").str.fullmatch(closedwaters.PUBLIC_ROAD).to_numpy(bool)
    for row, g, edge in places:
        core = g.buffer(-edge)
        if not core.is_empty:
            shapely.prepare(core)
            for i in np.flatnonzero(shapely.intersects(core, mid) & ~public):
                out[i] = out[i] or row
    return out


# ---- what a drive asks of a visitor (09_drive.py's tree of fastest drives: pred, each node's node before it, -1 at home) ----
def down(t_min, pred, leg_km, leg_rough, leg_say):
    """Down the tree, from home on: each node's miles and rough miles, summed (km, mi: in the units given), and the nearest node on its drive, itself first,
    whose last leg is a road with a season (leg_say > 0), or -1."""
    n = len(pred)
    km, rough, at = np.zeros(n), np.zeros(n), np.full(n, -1)
    for j in np.argsort(t_min)[:int(np.isfinite(t_min).sum())]:
        if pred[j] >= 0:
            km[j], rough[j] = km[pred[j]] + leg_km[j], rough[pred[j]] + leg_rough[j]
            at[j] = j if leg_say[j] else at[pred[j]]
    return km, rough, at


def _one_each(out):
    """Seasons with a road said once: where two stretches of it have different ones, the one it is open the fewest days by."""
    road = lambda x: re.split(r" is (?:open|closed) ", x)[0]
    best = {}
    for x in out:
        r = road(x)
        if r not in best or _days(x) < _days(best[r]):
            best[r] = x
    return list(best.values())


def _days(say):
    """About how many days a year a season's words leave a road open (May 1 to November 30: 214); 200 where they give no days."""
    at = lambda m, d: sum(_LEN[:_MONTH[m]]) + (int(d) if d else 0)
    n = 0
    for a, b, c, e in re.findall(rf"({'|'.join(_MONTH)})(?: (\d+))? to (?:the end of )?({'|'.join(_MONTH)})(?: (\d+))?", say):
        n += (at(c, e or _LEN[_MONTH[c]]) - at(a, b or 1)) % 366 + 1
    return 200 if not n else 366 - n if " is closed " in say else n


_MONTH = {m: i for i, m in enumerate(MONTHS)}
_LEN = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def on_the_way(j, pred, leg_say, said_at, says, rough_mi=0):
    """What the drive to node j asks: the seasons of its roads (says, by leg_say - 1), the last road's first, a road once, then its rough dirt; "" for nothing."""
    out, k = [], said_at[j]
    while k >= 0:
        if says[leg_say[k] - 1] not in out:
            out.append(says[leg_say[k] - 1])
        k = said_at[pred[k]] if pred[k] >= 0 else -1
    out = _one_each(out)
    if rough_mi:
        out.append(f"{rough_mi:.1f} mi of the drive is rough dirt, high clearance advised")
    return " \u00b7 ".join(out)
