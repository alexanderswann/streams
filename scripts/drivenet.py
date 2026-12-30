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
                     road, unless the road leads to a public parking lot, a trailhead or an official access site, or its tags open it. A listed road is
                     opened by a trailhead or an access site only (`led`)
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
SITE_M = 400.0         # ... and an agency's own site with parking belongs to its nearest road this far off (08_hike.py's ACCESS_ROAD_M): its lane isn't drawn to the end
OPEN_ACCESS = OPEN_TAGS | {"public", "destination"}
FACTS = ["osm_id", "name", "highway", "cls", "car", "why", "fs_id", "fs_level", "open_dates", "access_conditional", "seasonal", "say", "source", "drawn", "whose", "list", "contested"]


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


def places(shared, crs, box=None):
    """(lots, sites, heads) of a map, for build: where 02e_access.py knows public parking, trailheads and access sites; which are an agency's with parking; and
    which are trailheads or an agency's access sites, not just any lot (OpenStreetMap has many a trailhead as a parking lot of that name)."""
    p = f"{shared}/parking_trailheads.gpkg"
    if not os.path.exists(p):
        return [], [], []
    d = gpd.read_file(p).to_crs(crs)
    if box is not None:
        d = d[d.intersects(box)]
    on = d.kind.eq("access") & d.parking.fillna(False).astype(bool) if "atype" in d else np.zeros(len(d), bool)
    head = d.kind.isin(["access", "trailhead"]) | d["name"].astype(object).fillna("").astype(str).str.contains(r"(?i)\btrail ?head\b")
    return d.geometry.values, d.geometry.values[np.asarray(on, bool)], d.geometry.values[head.to_numpy(bool)]


REDRAWN_M, REDRAWN = 12.0, 0.8


def redrawn(roads, f, at):
    """attach's rows, and the roads it missed because a mapper redrew them between the two downloads (Shelburne Drive in Virginia, 45 points in one and 66 in the
    other, was driven though the newer has it closed, 2026-12-30): the same name and class as an OpenStreetMap road of `f` that no other took, and REDRAWN of
    its length within REDRAWN_M of it. A bike path beside a road has another class, a side street another name."""
    left, spare = np.flatnonzero(at < 0), np.flatnonzero(f.source.eq("OSM").to_numpy() & ~np.isin(np.arange(len(f)), at[at >= 0]))
    if not len(left) or not len(spare):
        return at
    at, lines, known_ = at.copy(), roads.geometry.values, f.geometry.values
    i, j = shapely.STRtree(known_[spare]).query(lines[left], predicate="dwithin", distance=REDRAWN_M)
    i, j = left[i], spare[j]
    text = lambda c: c.where(c.notna(), "").astype(str).to_numpy(object)
    name, cls, fname, fcls = text(roads["name"]), text(roads.highway), text(f["name"]), text(f.highway)
    made_up = np.array([x.startswith("USFS road ") for x in fname], bool)          # (02e's name for a road without one)
    same = (cls[i] == fcls[j]) & ((name[i] == fname[j]) | ((name[i] == "") & made_up[j]))
    best = {}
    for a, b in zip(i[same], j[same]):
        g = lines[a]
        p = shapely.line_interpolate_point(g, np.linspace(0, 1, max(2, int(g.length // 20) + 1)), normalized=True)
        share = float((shapely.distance(p, known_[b]) <= REDRAWN_M).mean())
        if share >= REDRAWN and share > best.get(a, (0, 0))[0]:
            best[a] = (share, b)
    for a, (_, b) in best.items():
        at[a] = b
    return at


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
def public_land(folder, open_only=False):
    """The land a public list has (PAD-US as 11c_land.py last read it: owned by the federal, a state's or a local government, or open to all whoever owns
    it, as a land trust's preserve or an easement for the public; not a forest's outer line or a scenic river's, with private land inside), or None.
    open_only: a government's own land that the list has as open to all, nothing else (roadlists.on_open_land)."""
    feats = closedwaters.padus(folder)
    if feats is None:
        return None
    own = {"FED", "STAT", "LOC", "DIST", "JNT", "TERR"}
    p = lambda f: tuple(f["properties"].get(k) for k in ("FeatClass", "Own_Type", "Pub_Access"))
    here = (lambda cls, who, access: cls == "Fee" and who in own and access == "OA") if open_only else \
        (lambda cls, who, access: cls == "Fee" and who in own or cls in ("Fee", "Easement") and access == "OA")
    g = [shapely.geometry.shape(f["geometry"]) for f in feats if f.get("geometry") and here(*p(f))]
    return shapely.make_valid(np.asarray(g, dtype=object)) if g else np.zeros(0, object)


def doubtful(roads, land, lots, sites=()):
    """Which roads are nobody's to park on, as far as is known (module docstring): unnamed service roads off public land, less the ones that lead from a
    public road to one of `lots` (points: public parking, trailheads, access sites) or to an agency's access site with parking (`sites`; SITE_M)."""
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
    if not len(i) or not len(lots) + len(sites):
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
    ji = tree.query_nearest(np.asarray(lots, dtype=object), max_distance=LOT_M, all_matches=False)[1] if len(lots) else np.zeros(0, int)
    if len(sites):
        near = np.unique(shapely.STRtree(lines).query_nearest(np.asarray(sites, dtype=object), max_distance=SITE_M, all_matches=False)[1])
        ji = np.r_[ji, np.flatnonzero(np.isin(i, near))]
    if not len(ji) or not root.any():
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
HEAD_SHARE = 0.5       # ... of a road drawn in one piece, at least this much is on the way: a trail that starts by its lower end doesn't open six miles of it
HEAD_X = 20.0          # a mile of private road counts as this many on the way to a trailhead: only where no public road comes near does the way go over it


def led(roads, who, heads):
    """[bool]: of the roads a state's list calls private (who: [bool]) the ones by which the public gets to a trailhead or an agency's access site (heads,
    points): on the quickest way there from a through road, a private mile counting HEAD_X miles. A timber company's or an association's road is the way to
    a public place then, and a way in may start on it as on any other (Middle Fork Road to the Table Rock Wilderness in Oregon: its creeks were
    80 minutes' walk from the last public road, 2026-12-30). The road's own card still says whose it is."""
    out = np.zeros(len(roads), bool)
    through = roads.highway.fillna("").str.fullmatch(closedwaters.PUBLIC_ROAD).to_numpy() & ~who
    if not who.any() or not len(heads) or not through.any():
        return out
    lines = roads.geometry.values
    heads = np.asarray(heads, dtype=object)
    hi, ji = shapely.STRtree(lines).query_nearest(heads, max_distance=LOT_M, all_matches=False)
    if not len(ji):
        return out
    xy, own = shapely.get_coordinates(lines, return_index=True)
    uniq, inv = np.unique(_nodes(xy), return_inverse=True)
    inv, n = inv.ravel(), len(uniq)
    same = own[1:] == own[:-1]
    a, b, way = inv[:-1][same], inv[1:][same], own[1:][same]
    w = np.maximum(np.hypot(*np.diff(xy, axis=0).T)[same], 0.01) * np.where(who[way], HEAD_X, 1.0)
    k = np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b)      # one edge between two points, the lightest: coo_matrix would add them up
    o = np.lexsort((w, k))
    o = o[np.r_[True, np.diff(k[o]) > 0]]
    k, a, b, w, way = k[o], a[o], b[o], w[o], way[o]
    A = coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()
    far, pred, _ = dijkstra(A, indices=np.unique(inv[through[own]]), min_only=True, return_predecessors=True)
    pred = pred.astype(np.int64)                                      # (min(x, y) * n is past 32 bits)
    first, seen, used = np.r_[0, np.flatnonzero(np.diff(own)) + 1], np.zeros(n, bool), np.zeros(len(lines))
    ends = np.r_[first[1:], len(own)]
    for p, j in zip(shapely.get_coordinates(heads[hi]), ji):          # from the road's point nearest the place
        x = inv[first[j] + np.argmin(np.hypot(*(xy[first[j]:ends[j]] - p).T))]
        while pred[x] >= 0 and not seen[x]:
            seen[x], y = True, pred[x]
            e = np.searchsorted(k, min(x, y) * n + max(x, y))
            used[way[e]] += w[e] / (HEAD_X if who[way[e]] else 1.0)
            x = y
    return who & (used > 0) & (used >= HEAD_SHARE * shapely.length(lines))


EDGE_M = 100.0         # a road that comes this near the edge of the map's boxes may go on beyond it


def hung(roads, f, only, by, opened, owner, shared, crs, within):
    """[(link, beyond)], rows of the facts `f`: the roads that a state's list alone closes to cars (`only`; `by`, whose list) over which alone a car gets to a
    road that another agency opens to cars (`opened`; `owner`, which one), and that road. Two public records contradict each other there: Vermont's list has
    2 mi of Upper Michigan Road as a legal trail, no road for cars, and the Forest Service opens the mile beyond them to cars, May 1 to December 15, a dead
    end that nothing else leads to (2026-12-30: the only one on 14 maps). 02e_access.py has the link driven then, and says so. The shortest way over such
    links, and no more of them than it takes. An agency's closing of the way to its own road stands (five pieces of the Game Commission's and the state
    parks' on central_pa): that is one record, and its keeper knows its gates. roads: osm_roads.gpkg's rows of every range; within: the map's boxes."""
    only, opened = np.asarray(only, bool), np.asarray(opened, bool)
    if not only.any() or not opened.any():
        return []
    r, _ = build(roads, shared, crs, quiet=True, f=f)
    lines, known_ = r.geometry.values, f.geometry.values
    p = pieces(lines)
    through = r.highway.fillna("").str.fullmatch(closedwaters.PUBLIC_ROAD).to_numpy(bool) | ~shapely.covered_by(lines, within.buffer(-EDGE_M))
    cut = ~np.isin(p, np.unique(p[through]))             # the pieces of the net no car gets to
    at = attach(lines, known_)
    beyond = cut & (at >= 0) & opened[at]
    got = []
    for k in sorted({owner[i] for i in at[beyond]}):
        link = np.flatnonzero(only & (np.asarray(by, object) != k))
        if not len(link):
            continue
        geo = np.r_[known_[link], lines[cut]]
        xy, own = shapely.get_coordinates(geo, return_index=True)
        node = _nodes(xy)
        uniq, inv = np.unique(node, return_inverse=True)
        inv, n = inv.ravel(), len(uniq)
        same = own[1:] == own[:-1]
        a, b, way = inv[:-1][same], inv[1:][same], own[1:][same]
        w = np.maximum(np.hypot(*np.diff(xy, axis=0).T)[same], 0.01) * np.where(way < len(link), 1.0, 0.001)       # (what is open costs nothing: the least of the closed)
        e = np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b)
        o = np.lexsort((w, e))
        o = o[np.r_[True, np.diff(e[o]) > 0]]
        e, a, b, w, way = e[o], a[o], b[o], w[o], way[o]
        root = np.flatnonzero(np.isin(uniq, _nodes(shapely.get_coordinates(lines[~cut]))))
        if not len(root):
            continue
        far, pred, _ = dijkstra(coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr(), indices=root, min_only=True, return_predecessors=True)
        pred = pred.astype(np.int64)
        for q in np.unique(p[beyond]):
            rows = np.flatnonzero(beyond & (p == q) & (np.asarray(owner, object)[at] == k))
            if not len(rows):
                continue
            ends = [inv[np.isin(node, _nodes(shapely.get_coordinates(lines[i])))] for i in rows]
            i = int(np.argmin([far[x].min() for x in ends]))       # the agency's road the way comes to first: its season is the way's
            x = ends[i][np.argmin(far[ends[i]])]
            if not np.isfinite(far[x]):
                continue
            while pred[x] >= 0:
                y = pred[x]
                j = way[np.searchsorted(e, min(x, y) * n + max(x, y))]
                if j < len(link) and (link[j], at[rows[i]]) not in got:
                    got.append((int(link[j]), int(at[rows[i]])))
                x = y
    return got


def build(roads, shared, crs, box=None, lots=(), quiet=False, sites=(), heads=(), f=None):
    """(open, shut): the roads a car uses in mid-July and the ones it doesn't, of `roads` (osm_roads.gpkg's rows: highway, name, access, motor_vehicle) and
    02e's facts. open: name, highway, kmh (None: 09's for its class), say (its season, in words), rough (high clearance advised), added (a forest road
    OpenStreetMap has as a track or not at all), doubt (no way in starts there), contested (who opens the road beyond one that a state's list closes: `hung`),
    geometry; f: the facts, where they aren't in the file yet; shut: name, highway, why, ride (it may be ridden), geometry."""
    roads = roads.reset_index(drop=True)
    n = len(roads)
    f = facts(shared, crs) if f is None else f
    if f is not None and box is not None:
        f = f[f.intersects(box)].reset_index(drop=True)
    at = redrawn(roads, f, attach(roads.geometry.values, f.geometry.values)) if f is not None and len(f) and n else np.full(n, -1)
    got = lambda c: (pd.Series([None if j < 0 else f[c].iat[j] for j in at], index=roads.index, dtype=object) if f is not None and c in f
                     else pd.Series([None] * n, index=roads.index, dtype=object))
    car, lv = got("car"), pd.to_numeric(got("fs_level"), errors="coerce")
    more = lambda c: roads[c] if c in roads else pd.Series(None, index=roads.index, dtype=object)
    tag = roads.access.isin(SHUT_TAGS) | roads.motor_vehicle.isin(SHUT_TAGS) | more("motorcar").isin(SHUT_TAGS)
    r = gpd.GeoDataFrame(dict(name=roads["name"], highway=roads.highway, access=roads.access, fs_id=got("fs_id"), say=got("say"), cls=got("cls"), lv=lv, whose=got("whose"), service=more("service"), added=False, contested=got("contested")),
                         geometry=roads.geometry.values, crs=roads.crs)
    track = roads.highway.eq("track")
    good = track & car.eq("yes") & (lv.ge(3) | r.whose.eq("public")) & r.cls.isin(GOOD) & ~tag
    r.loc[good, "added"] = True
    go = (~track | good) & ~tag & car.ne("no")
    why = pd.Series(np.where(car.eq("no"), got("why"), None), index=roads.index, dtype=object)
    if not ROUGH_DRIVEN:
        bad = go & r.cls.isin(["high_clearance", "4wd"])
        go, why = go & ~bad, why.where(~bad, "rough dirt, for high-clearance vehicles")
    out = r[~go & (~track | car.eq("no"))].assign(why=why, ride=(why.notna() & ~roads.access.eq("private") & r.cls[~go & (~track | car.eq("no"))].ne("closed")
                                                                                & (track | ~roads.motor_vehicle.eq("private") & ~got("whose").eq("private"))))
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
    r["slow"] = doubtful(r, public_land(f"{shared}/netcache"), lots, sites)      # (09_drive.py: no short cut; a company's main road that a list calls private is driven at its pace)
    own = private(r)
    r["doubt"] = r.slow | own & ~led(r, own, heads)
    if not quiet:
        mi = lambda d: f"{d.length.sum() / 1609.344:,.0f} mi"
        k = out[out.why.notna()]
        print(f"roads a car uses: {len(r):,}, {mi(r)} | closed to cars by our own layer: {mi(k)} | good forest roads added: {mi(r[r.added])} | "
              f"unnamed service roads on private land, where no way in starts: {int(r.doubt.sum()):,}, {mi(r[r.doubt])}")
    keep = ["name", "highway", "kmh", "say", "rough", "added", "doubt", "slow", "contested", "geometry"]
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


# ---- the road a start stands on (09_drive.py), and starts that belong together (08_hike.py) ----
STANDS_M = 15.0          # a start is the middle of a 10 m cell its road runs through: this near a road it stands on it
WADE_KM2 = 64.7          # a river of more drainage than this (25 sq mi: 08_hike.py's CHANNEL_MAX_KM2, the user's) isn't waded from the car to its creek
BRIDGE_NEAR_M = 60.0     # a road or a path over a barrier this near the straight way is the way over it
FREEWAY = {"motorway", "motorway_link"}


def unwaded(streams):
    """[bool]: the reaches (05_score.py's streams_scored) of rivers too big to wade; river_km2 is a river's own drainage where it comes in from outside."""
    km2 = [pd.to_numeric(streams[c], errors="coerce").fillna(0).to_numpy() for c in ("area_km2", "river_km2") if c in streams]
    return np.maximum.reduce(km2) >= WADE_KM2 if km2 else np.zeros(len(streams), bool)


def barriers(rivers=(), lakes=(), roads=None):
    """The lines nobody crosses on foot between a car and its road but by a bridge or a ford: rivers (unwaded), freeways, and lakes, from STANDS_M inside
    their shore on (a ramp's place can lie a little inside its lake)."""
    out = [g for g in rivers if g is not None and not g.is_empty] + [x for g in lakes if g is not None and not (x := g.buffer(-STANDS_M).boundary).is_empty]
    if roads is not None and len(roads):
        out += list(roads.geometry.values[roads.highway.isin(["motorway"]).to_numpy(bool)])
    return np.array(out, dtype=object)


def crossed(lines, walls, ways):
    """[bool]: which of `lines` (straight, from a start to a road or to another start) cross one of `walls` with none of `ways` (roads and paths, but no
    freeway) going over it within BRIDGE_NEAR_M of the crossing."""
    out, walls, ways = np.zeros(len(lines), bool), np.array(walls, dtype=object), np.array(ways, dtype=object)
    if not len(lines) or not len(walls):
        return out
    i, j = shapely.STRtree(walls).query(lines, predicate="intersects")
    if not len(i):
        return out
    at = shapely.intersection(lines[i], walls[j])
    over = np.zeros(len(i), bool)
    if len(ways):
        k, m = shapely.STRtree(ways).query(at, predicate="dwithin", distance=BRIDGE_NEAR_M)
        if len(k):
            x = shapely.intersection(ways[m], walls[j[k]])
            over[np.unique(k[shapely.distance(x, at[k]) <= BRIDGE_NEAR_M])] = True         # (nan where they don't meet)
    out[i[~over]] = True
    return out


def own_road(pts, seg, no, last, walls=(), ways=(), within=400.0):
    """For each start (pts: x, y) the segment of `seg` (x1, y1, x2, y2) it stands on or gets to, how far along it (0 to 1), and the metres to it: (rows, shares,
    metres); -1 for none within `within`. The road is taken by its line, not by its nearest vertex: on a long straight one that is the vertex of another
    road, over the creek (Dunlap Creek at Midland Trail was driven to by Rumsey Road, 91 minutes for 49, 2026-12-30). A start off its road (an access
    site; STANDS_M) gets to the nearest it reaches without crossing `walls` (crossed). no: [bool] segments no start belongs to (a freeway); last: [bool]
    ones taken only where there is no other as near (a private service road)."""
    n = len(pts)
    row, at, off = np.full(n, -1), np.zeros(n), np.full(n, np.inf)
    if not n or not len(seg):
        return row, at, off
    from scipy.spatial import cKDTree
    p = shapely.points(pts)
    half = np.hypot(seg[:, 0] - seg[:, 2], seg[:, 1] - seg[:, 3]) / 2
    far, _ = cKDTree(pts).query(np.c_[(seg[:, 0] + seg[:, 2]) / 2, (seg[:, 1] + seg[:, 3]) / 2])
    line = lambda k: shapely.linestrings(seg[k].reshape(-1, 2, 2))
    for ok in (~no & ~last, ~no):
        todo = np.flatnonzero(row < 0)
        k = np.flatnonzero(ok & (far <= half + STANDS_M))
        if len(todo) and len(k):
            (i, j), d = shapely.STRtree(line(k)).query_nearest(p[todo], max_distance=STANDS_M, return_distance=True, all_matches=False)
            row[todo[i]], off[todo[i]] = k[j], d
    todo = np.flatnonzero(row < 0)
    k = np.flatnonzero(~no & (far <= half + within)) if len(todo) else []
    if len(k):
        ls = line(k)
        i, j = shapely.STRtree(ls).query(p[todo], predicate="dwithin", distance=within)
        d = shapely.distance(p[todo[i]], ls[j])
        o = np.lexsort((d, i))
        i, j, d = i[o], j[o], d[o]
        way = shapely.shortest_line(p[todo[i]], ls[j])
        # the nearest twenty of each first, all of them where a wall stands before those
        rank = np.arange(len(i)) - np.flatnonzero(np.r_[True, np.diff(i) > 0])[np.cumsum(np.r_[True, np.diff(i) > 0]) - 1] if len(i) else np.zeros(0, int)
        for lot in (rank < 20, rank >= 20):
            q = np.flatnonzero(lot & (row[todo[i]] < 0))
            q = q[~crossed(way[q], walls, ways)] if len(q) else q
            u, first = np.unique(i[q], return_index=True)
            row[todo[u]], off[todo[u]] = k[j[q[first]]], d[q[first]]
        q = np.flatnonzero((rank == 0) & (row[todo[i]] < 0))          # a wall before every road: the nearest, as the list or the land has it
        row[todo[i[q]]], off[todo[i[q]]] = k[j[q]], d[q]
    on = np.flatnonzero(row >= 0)
    at[on] = shapely.line_locate_point(line(row[on]), p[on], normalized=True)
    return row, at, off


def start_places(xy, square, walls, ways):
    """The starts that are one place to park: [int] for each start point (xy), the same for those of one square (08_hike.py: 250 m) with no wall between them
    (crossed); the first point of its place's row. A square's two banks are two places: the drive to each is another."""
    d = pd.DataFrame({"x": xy[:, 0], "y": xy[:, 1], "sq": square})
    u = d.drop_duplicates(["sq", "x", "y"]).reset_index()
    place = np.arange(len(u))
    j = u[["sq"]].assign(i=np.arange(len(u))).merge(u[["sq"]].assign(j=np.arange(len(u))), on="sq")
    j = j[j.i < j.j]
    if len(j):
        P = u[["x", "y"]].to_numpy()
        free = ~crossed(shapely.linestrings(np.stack([P[j.i], P[j.j]], 1)), walls, ways)
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        _, place = connected_components(coo_matrix((np.ones(int(free.sum())), (j.i[free], j.j[free])), shape=(len(u),) * 2), directed=False)
    u["place"] = u["index"].groupby(place).transform("min") if len(u) else place
    return d.merge(u[["sq", "x", "y", "place"]], on=["sq", "x", "y"], how="left").place.to_numpy()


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


def on_the_way(j, pred, leg_say, said_at, says, rough_mi=0, private_mi=0, listed_mi=0, contested_mi=0, opener="another agency"):
    """What the drive to node j asks: the seasons of its roads (says, by leg_say - 1), the last road's first, a road once, then its rough dirt and its miles on
    private service roads (doubtful), on roads a state's list calls private and on ones it closes though another agency opens the road beyond (hung); "" for nothing."""
    out, k = [], said_at[j]
    while k >= 0:
        if says[leg_say[k] - 1] not in out:
            out.append(says[leg_say[k] - 1])
        k = said_at[pred[k]] if pred[k] >= 0 else -1
    out = _one_each(out)
    if rough_mi:
        out.append(f"{rough_mi:.1f} mi of the drive is rough dirt, high clearance advised")
    if private_mi:
        out.append(f"{private_mi:.1f} mi of the drive is on unnamed service roads that may be private or gated, timed at walking pace")
    if listed_mi:
        out.append(f"{listed_mi:.1f} mi of the drive is on roads the state has as private: look for a sign or ask before you drive them")
    if contested_mi:
        out.append(f"{contested_mi:.1f} mi of the drive is on a road that the state's list has as not for cars. It is driven here because {opener} opens the road beyond it to cars: check before you drive it")
    return " \u00b7 ".join(out)
