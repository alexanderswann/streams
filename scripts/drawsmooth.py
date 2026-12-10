"""Creek lines for drawing: lidar's line where it traced the channel, NHD HR's line where the line would otherwise run on
the 10 m grid path, smoothed, never moved far (06_map.py; the user's Mad River screenshot, 2026-12-03: "when i zoom in
the streams are still quite jagged").

A reach's network line is the 10 m grid's flow path: steps at 0, 45 and 90 degrees. Where lidar traced the channel
(05e_trace_lines.py) the drawn line follows that trace. Where it didn't (no lidar; a river that is hydro-flattened water
in the lidar; a road crossing's window; a lake) the line was the grid path, which cuts across a river's bends.

draw_all(lines, grid_lines, names, areas, nhd) for a map's pieces (draw(line, grid_line, nhd) for one):
1. each stretch still on the grid path (within ON_M of it) of NHD_MIN_M or more is drawn on NHD HR's flowline where
   one matches it: within NHD_CORR_M all along (Hausdorff), its ends near the stretch's ends, flowing the same way, of a
   like length (NHD_RATIO). NHD's artificial paths are the centerlines of its river and lake polygons, so a river that
   is water in the lidar is drawn on its water's centerline.
2. a moving average along the line (1 m steps): K_GRID m either side where it still lies on the grid path, K_NHD m on
   NHD's line, K_LIDAR m on lidar's; each point moved at most CLAMP_M. Across each node the window runs on into the
   neighbouring piece: a piece into the piece that starts where it ends (the same name, else the larger drainage), and
   that piece back into it; so the line bends smoothly through the node instead of a corner where two reaches meet
   (2026-12-10). The node itself never moves (the network's node: routing, profiles and popups meet there); the
   smoothing's shift there is taken back over the next K_GRID m. Then simplified at TOL_M.
Drawing only: lengths, routing and every score keep the network line.
"""
import numpy as np, shapely, shapely.ops, scipy.ndimage as ndi

STATS = dict(m=0.0, grid_m=0.0, nhd_m=0.0)      # drawn length, of it left on the grid path, of it on NHD's line (06_map prints)
K_GRID, K_NHD, K_LIDAR, CLAMP_M, ON_M, TOL_M = 20, 8, 2, 3.0, 0.75, 1.0
NHD_MIN_M, NHD_GAP_M, NHD_CORR_M, NHD_END_M, NHD_RATIO, ART_M = 50.0, 30.0, 30.0, 30.0, (0.7, 1.5), 15.0


def _dens(c, step=1.0):
    g = shapely.LineString(c)
    n = max(2, int(np.ceil(g.length / step)) + 1)
    p = shapely.line_interpolate_point(g, np.linspace(0, g.length, n))
    return np.column_stack([shapely.get_x(p), shapely.get_y(p)])


class NHD:
    """NHD HR flowlines (lines in the area's CRS, with their FType) with a spatial index; ArtificialPath (558): the
    centerlines NHD draws through its river and lake polygons."""

    def __init__(self, lines, ftype=None):
        ok = [k for k, g in enumerate(lines) if g is not None and not g.is_empty]
        self.g = np.array([lines[k] for k in ok], dtype=object)
        self.tree = shapely.STRtree(self.g)
        ft = np.array([ftype[k] for k in ok]) if ftype is not None else np.zeros(len(ok))
        self.art = self.g[ft == 558]
        self.art_tree = shapely.STRtree(self.art)

    def on_water(self, pts):
        """Points within ART_M of an ArtificialPath: on NHD's river or lake water."""
        if not len(self.art):
            return np.zeros(len(pts), bool)
        a, _ = self.art_tree.query(pts, predicate="dwithin", distance=ART_M)
        m = np.zeros(len(pts), bool)
        m[a] = True
        return m

    def near(self, geom, d):
        k = self.tree.query(geom, predicate="dwithin", distance=d)
        if not len(k):
            return []
        m = shapely.line_merge(shapely.union_all(shapely.force_2d(self.g[k])))
        return [p for p in shapely.get_parts(m) if p.geom_type == "LineString"]


def _runs(mask):
    i, n = 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            yield i, j
            i = j + 1
        else:
            i += 1


def _nhd_for(seg, parts):
    """NHD's line for a stretch (downstream order), or None."""
    a0, b0 = shapely.Point(seg.coords[0]), shapely.Point(seg.coords[-1])
    best = None
    for p in parts:
        a, b = p.project(a0), p.project(b0)
        if b - a < NHD_RATIO[0] * seg.length or b - a > NHD_RATIO[1] * seg.length:
            continue                                # too short, too long, or flowing the other way
        sub = shapely.ops.substring(p, a, b)
        if sub.geom_type != "LineString" or sub.length < 1:
            continue
        if a0.distance(shapely.Point(sub.coords[0])) > NHD_END_M or b0.distance(shapely.Point(sub.coords[-1])) > NHD_END_M:
            continue
        h = shapely.hausdorff_distance(sub, seg)
        if h <= NHD_CORR_M and (best is None or h < best[0]):
            best = (h, sub)
    return None if best is None else best[1]


def prepare(g, grid_line=None, nhd=None):
    """(points at 1 m, source per point: 0 lidar, 1 grid path, 2 NHD's line) of one line, NHD's line spliced in;
    None for a line not drawn this way (not a LineString, under 3 m)."""
    if g is None or g.is_empty or g.geom_type != "LineString" or g.length < 3:
        return None
    xy = _dens(np.asarray(g.coords)[:, :2])
    n = len(xy)
    if grid_line is not None and not grid_line.is_empty:
        on = shapely.distance(shapely.points(xy), grid_line) < ON_M
    else:
        on = np.ones(n, bool)
    src = on.astype(int)
    # 1. NHD HR's line over the stretches still on the grid path, and over NHD's river water (where the lidar is
    # hydro-flattened and its path wanders on the flat surface); gaps shorter than NHD_GAP_M closed
    if nhd is not None:
        want = on | nhd.on_water(shapely.points(xy))
        want = ndi.binary_closing(np.r_[False, want, False], np.ones(int(NHD_GAP_M)))[1:-1] | want
        if want.sum() >= NHD_MIN_M:
            parts = nhd.near(shapely.LineString(xy), NHD_CORR_M)
            pieces, flags, last = [], [], 0
            for i, j in (_runs(want) if parts else ()):
                if j - i < NHD_MIN_M:
                    continue
                sub = _nhd_for(shapely.LineString(xy[i:j + 1]), parts)
                if sub is None:
                    continue
                pieces.append(xy[last:i]); flags.append(src[last:i])
                s = _dens(np.asarray(sub.coords)[:, :2])
                if i == 0:
                    s[0] = xy[0]                    # the line's ends stay the network's nodes
                if j == n - 1:
                    s[-1] = xy[-1]
                pieces.append(s); flags.append(np.full(len(s), 2))
                STATS["nhd_m"] += sub.length
                last = j + 1
            if pieces:
                pieces.append(xy[last:]); flags.append(src[last:])
                xy, src = np.vstack([p for p in pieces if len(p)]), np.concatenate(flags)
    STATS["m"] += float(np.hypot(*np.diff(xy, axis=0).T).sum())
    STATS["grid_m"] += float((src == 1).sum())
    return xy, src


def finish(xy, src, up=None, down=None):
    """The drawn line from prepare()'s points: smoothed (strong on what is left of the grid path, medium on NHD's line,
    whose vertices some 13 m apart show as facets at zoom 17, light on lidar's), the window running on into the pieces
    up and down ((points, sources) of the neighbouring pieces, or None), each point moved at most CLAMP_M, the two ends
    exactly where they were; simplified at TOL_M."""
    c = 2 * K_GRID + 1
    a = up[0][-c - 1:-1] if up is not None else np.zeros((0, 2))
    b = down[0][1:c + 1] if down is not None else np.zeros((0, 2))
    X = np.vstack([a, xy, b])
    sr = np.concatenate([up[1][-c - 1:-1] if up is not None else np.zeros(0, int), src,
                         down[1][1:c + 1] if down is not None else np.zeros(0, int)])
    n, o, m = len(X), len(a), len(xy)
    k = np.where(sr == 1, K_GRID, np.where(sr == 2, K_NHD, K_LIDAR))
    k = np.maximum(k, np.round(ndi.uniform_filter1d(k.astype(float), 7, mode="nearest")).astype(int))
    i = np.arange(n)
    k = np.minimum(k, np.minimum(i, n - 1 - i))      # the window shrinks towards the ends it can't run past
    cs = np.vstack([[0.0, 0.0], np.cumsum(X, axis=0)])
    d = ((cs[i + k + 1] - cs[i - k]) / (2 * k + 1)[:, None] - X)[o:o + m]
    # the node back where it was: the shift there taken back over the next K_GRID m along a cosine, flat at the node,
    # so the line keeps the smoothed direction through it (a linear taper would cancel the rounding and leave the corner)
    t = np.arange(m, dtype=float)
    L = float(K_GRID + 1)
    for j, tt in ((0, t), (m - 1, m - 1 - t)):
        w = np.where(tt < L, 0.5 * (1 + np.cos(np.pi * np.minimum(tt, L) / L)), 0.0)
        d = d - d[j] * w[:, None]
    dl = np.hypot(d[:, 0], d[:, 1])
    out = xy + d * np.where(dl > CLAMP_M, CLAMP_M / np.maximum(dl, 1e-9), 1.0)[:, None]
    out[0], out[-1] = xy[0], xy[-1]
    return shapely.LineString(out).simplify(TOL_M)


def draw(g, grid_line=None, nhd=None):
    """One line on its own (no neighbours): g, grid_line (the reach's network line; None: g is all grid path) and nhd in
    metres, the area's CRS."""
    if g is not None and g.geom_type == "MultiLineString":
        return shapely.MultiLineString([draw(p, grid_line, nhd) for p in g.geoms])
    p = prepare(g, grid_line, nhd)
    return g if p is None else finish(*p)


def links(lines, names, areas):
    """(down, up) per piece: the piece its window runs on into at its downstream end (of those starting where it ends:
    the same name, else the largest drainage) and at its upstream end (of those ending where it starts: the same name,
    else the largest); -1 where none."""
    def key(p):
        return (round(p[0], 2), round(p[1], 2))
    starts, ends = {}, {}
    for j, g in enumerate(lines):
        if g is None or g.is_empty or g.geom_type != "LineString":
            continue
        c = g.coords
        starts.setdefault(key(c[0]), []).append(j)
        ends.setdefault(key(c[-1]), []).append(j)
    nm = [n if isinstance(n, str) and n else None for n in names]
    ar = [a if a == a else 0.0 for a in areas]       # (NaN: 0)

    def pick(cands, j):
        if not cands:
            return -1
        same = [c for c in cands if nm[j] is not None and nm[c] == nm[j]]
        return max(same or cands, key=lambda c: ar[c])
    down, up = np.full(len(lines), -1), np.full(len(lines), -1)
    for j, g in enumerate(lines):
        if g is None or g.is_empty or g.geom_type != "LineString":
            continue
        down[j] = pick([c for c in starts.get(key(g.coords[-1]), []) if c != j], j)
        up[j] = pick([c for c in ends.get(key(g.coords[0]), []) if c != j], j)
    return down, up


def draw_all(lines, grid_lines, names, areas, nhd=None, join=True):
    """Every piece of a map drawn: lines, grid_lines (each piece's network line or None), names and drainage areas in
    the order of the pieces; join=False: each on its own, as draw()."""
    prep = [prepare(g, r, nhd) if g is not None and g.geom_type == "LineString" else None
            for g, r in zip(lines, grid_lines)]
    down, up = links(lines, names, areas) if join else (np.full(len(lines), -1), np.full(len(lines), -1))
    out = []
    for j, g in enumerate(lines):
        if prep[j] is None:
            out.append(draw(g, grid_lines[j], nhd) if g is not None and g.geom_type == "MultiLineString" else g)
            continue
        out.append(finish(*prep[j], up=prep[up[j]] if up[j] >= 0 and prep[up[j]] is not None else None,
                          down=prep[down[j]] if down[j] >= 0 and prep[down[j]] is not None else None))
    return out


def joint_turns(lines, down, step=5.0):
    """The turn (degrees) where each piece runs on into its downstream piece: its last step-m against that piece's first
    (a measure of the corner where two reaches meet)."""
    out = []
    for j, g in enumerate(lines):
        if down[j] < 0 or g is None or g.geom_type != "LineString" or lines[down[j]] is None:
            continue
        h = lines[down[j]]
        if g.length < 2 * step or h.geom_type != "LineString" or h.length < 2 * step:
            continue
        p0, p1 = g.interpolate(g.length - step), g.interpolate(g.length)
        q0, q1 = h.interpolate(0.0), h.interpolate(step)
        a = np.degrees(np.arctan2(p1.y - p0.y, p1.x - p0.x) - np.arctan2(q1.y - q0.y, q1.x - q0.x))
        out.append(abs((a + 180) % 360 - 180))
    return np.array(out)


def smooth(g, grid_line=None):
    """draw() without NHD."""
    return draw(g, grid_line, None)
