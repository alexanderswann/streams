"""Re-trace a drawn creek line along the lowest path in lidar (2 m, on a 1 m grid), within a corridor around today's
line: the rules of 05e_trace_lines.py (the lidar-lines prototype, 2026-11-25/12-01; report lidar-lines-two-maps-report.md).

trace(line, read, others, roads, lakes)  ->  dict(geom, kept, stats)

The line's two ends stay where they are (they are the network's nodes). Each stretch where the lidar path leaves
today's line (more than DEV_IN m off) is taken only where it is clearly better: it runs lower than today's line by
DH_MIN m or more on average, lies on the valley floor itself (HT_MAX), never climbs more than RISE m going downstream
(a road fill: lidar shows the road, not the pipe), stays off hydro-flattened water and drawn lakes, and doesn't follow
a road longer than today's line does (a roadside ditch). Every other stretch keeps today's line.

Height h of a cell: its elevation (lightly smoothed) above the lowest cell of the corridor's cross-section at the
nearest point of today's line, so the valley's fall along the creek doesn't count. Cost of a 1 m step:
1 + A*h + C*max(0, d - D0), d being the distance from today's line: the path keeps to the channel bottom and, where the
floor is flat and shows no channel, to today's line.
"""
import warnings
from collections import OrderedDict
import numpy as np, shapely, scipy.ndimage as ndi
from skimage.graph import MCP_Geometric
from rasterio import features

P = dict(W=40.0, D0=8.0, C=0.05, A=4.0, HCAP=5.0, SIG=1.0, NEAR_END=8.0, SLACK=3.0, FLOOR_R=10.0, FLOOR="local",
         DEV_IN=4.0, DEV_OUT=2.0, DH_MIN=0.3, HT_MAX=0.5, RISE_ROAD=0.5, ROAD_KEEP=25.0, MIN_KEEP_RUN=30, ROAD_M=12.0, ROAD_EXTRA=15.0,
         FLAT_SHARE=0.2, CHUNK=1200.0, OVERLAP=300.0, SMOOTH=5, MEASURE=False)


def _rc(T, x, y):
    return ((T.f - np.asarray(y)) // 1).astype(int), ((np.asarray(x) - T.c) // 1).astype(int)


def _xy(T, r, c):
    return T.c + np.asarray(c) + 0.5, T.f - np.asarray(r) - 0.5


def _smooth_nan(z, sig):
    v = np.isfinite(z)
    zf = np.where(v, z, 0.0)
    num = ndi.gaussian_filter(zf, sig)
    den = ndi.gaussian_filter(v.astype(np.float32), sig)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = num / den
    out[~v] = np.nan
    return out


def _flattened(z, min_cells=150):
    """Hydro-flattened water: cells whose 3 x 3 neighbourhood is one value (natural ground never is, to the mm)."""
    v = np.isfinite(z)
    zf = np.where(v, z, -1e6)
    rng = ndi.maximum_filter(zf, 3) - ndi.minimum_filter(zf, 3)
    flat = v & (rng < 0.002)
    lab, n = ndi.label(flat)
    if not n:
        return flat
    size = np.bincount(lab.ravel())
    keep = size >= min_cells
    keep[0] = False
    return keep[lab]


class Grid:
    """The lidar window around one line (or chunk) and the rasters the trace needs."""

    def __init__(self, line, z, T, others, P):
        self.T, self.P = T, P
        H, W_ = z.shape
        self.z = z
        self.zs = _smooth_nan(z, P["SIG"])
        L = line
        s = np.linspace(0, L.length, max(2, int(np.ceil(L.length)) + 1))
        pts = shapely.line_interpolate_point(L, s)
        x, y = shapely.get_x(pts), shapely.get_y(pts)
        r, c = _rc(T, x, y)
        ok = (r >= 0) & (r < H) & (c >= 0) & (c < W_)
        lab = np.zeros((H, W_), np.int32)
        lab[r[ok], c[ok]] = np.flatnonzero(ok) + 1
        self.D, (ir, ic) = ndi.distance_transform_edt(lab == 0, return_indices=True)
        self.st = lab[ir, ic] - 1
        self.s = s
        corr = self.D <= P["W"]
        valid = np.isfinite(self.zs)
        m = corr & valid
        zmin = np.full(len(s), np.inf)
        np.minimum.at(zmin, self.st[m], self.zs[m])
        zmin = ndi.minimum_filter1d(np.where(np.isfinite(zmin), zmin, 1e9), size=7)
        bad = zmin >= 1e8
        if bad.all():
            raise ValueError("no lidar in the corridor")
        if bad.any():
            zmin[bad] = np.interp(np.flatnonzero(bad), np.flatnonzero(~bad), zmin[~bad])
        self.h = np.clip(self.zs - zmin[self.st], 0, P["HCAP"])
        self.flat = _flattened(z)
        # other drawn lines: the corridor stops half way to them (a creek alongside a river keeps to its own side),
        # except near this line's ends, where it meets them
        allowed = m.copy()
        if len(others):
            o = features.rasterize([(g, 1) for g in others], out_shape=(H, W_), transform=T, all_touched=True,
                                   dtype="uint8")
            if o.any():
                Do = ndi.distance_transform_edt(o == 0)
                ends = np.zeros((H, W_), bool)
                for px, py in (L.coords[0][:2], L.coords[-1][:2]):
                    rr, cc = _rc(T, px, py)
                    if 0 <= rr < H and 0 <= cc < W_:
                        ends[rr, cc] = True
                De = ndi.distance_transform_edt(~ends) if ends.any() else np.full((H, W_), np.inf)
                allowed &= (self.D <= Do + P["SLACK"]) | (De <= P["NEAR_END"])
        cost = 1.0 + P["A"] * self.h + P["C"] * np.maximum(0.0, self.D - P["D0"])
        cost[~allowed] = np.inf
        self.cost = cost

    def compact(self):
        """Only what judging a path reads (zs, h, flat): the rest, needed only to find the path, freed."""
        for k in ("z", "D", "st", "s", "cost"):
            self.__dict__.pop(k, None)
        return self


    def path(self, p0, p1):
        r0, c0 = _rc(self.T, *p0)
        r1, c1 = _rc(self.T, *p1)
        H, W_ = self.cost.shape
        for rr, cc in ((r0, c0), (r1, c1)):
            if not (0 <= rr < H and 0 <= cc < W_) or not np.isfinite(self.cost[rr, cc]):
                return None
        m = MCP_Geometric(self.cost, fully_connected=True)
        cs, _ = m.find_costs([(int(r0), int(c0))], [(int(r1), int(c1))])
        if not np.isfinite(cs[r1, c1]):
            return None
        rc = np.array(m.traceback((int(r1), int(c1))))
        x, y = _xy(self.T, rc[:, 0], rc[:, 1])
        xy = np.column_stack([x, y])
        xy[0], xy[-1] = p0, p1
        return xy

    def across(self, xy, R=None):
        """Height of each point of a path above the lowest ground on a line square to the path, +-R m: the floor test.
        The cross-section minimum of today's line took in a neighbouring deeper ravine within the +-40 m corridor, and
        a disk around the point the creek's own fall (Smokies, 2026-11-30)."""
        R = R or self.P["FLOOR_R"]
        xy = np.asarray(xy, float)
        if len(xy) < 2:
            return np.full(len(xy), np.nan)
        t = np.gradient(xy, axis=0)
        t = np.vstack([ndi.uniform_filter1d(t[:, 0], 5), ndi.uniform_filter1d(t[:, 1], 5)]).T
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        nrm = np.column_stack([-t[:, 1], t[:, 0]])
        offs = np.arange(-R, R + 1, 1.0)
        pts = xy[:, None, :] + offs[None, :, None] * nrm[:, None, :]
        zz = self.sample(self.zs, pts.reshape(-1, 2)).reshape(len(xy), len(offs))
        z0 = zz[:, len(offs) // 2]
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)       # all-NaN rows (off the lidar) give NaN
            return np.clip(z0 - np.nanmin(zz, axis=1), 0, self.P["HCAP"])

    def sample(self, arr, xy):
        r, c = _rc(self.T, xy[:, 0], xy[:, 1])
        H, W_ = arr.shape
        r, c = np.clip(r, 0, H - 1), np.clip(c, 0, W_ - 1)
        return arr[r, c]


class _Chunks:
    """A long reach's chunk grids for judging its path: at most KEEP of them held (compacted); one dropped is made
    again from the store when needed (the same lidar gives the same grid), so a worker's memory doesn't grow with the
    reach's length."""
    KEEP = 12       # about 28 MB each at most (a 1.2 km chunk, compacted): only reaches over ~11 km make one again

    def __init__(self, line, read, P):
        self.L, self.read, self.P = line, read, P
        self.spec, self.held = [], OrderedDict()

    def __len__(self):
        return len(self.spec)

    def add(self, g, sub, a, b, wu, others):
        self.spec.append((sub, a, b, wu, others))
        self._hold(len(self.spec) - 1, g.compact())

    def _hold(self, k, g):
        self.held[k] = g
        self.held.move_to_end(k)
        while len(self.held) > self.KEEP:
            self.held.popitem(last=False)

    def grid(self, k):
        k = k % len(self.spec)
        if k in self.held:
            self.held.move_to_end(k)
            return self.held[k]
        sub, a, b, wu, others = self.spec[k]
        corr = sub.buffer(self.P["W"] + 2)
        z, T, _ = self.read(corr.bounds, corr)
        g = Grid(sub, z, T, others, self.P).compact()
        self._hold(k, g)
        return g

    def index_for(self, p):
        s_ = self.L.project(shapely.Point(p))
        for k, (sub, a, b, wu, others) in enumerate(self.spec):
            if a <= s_ <= b:
                return k
        return len(self.spec) - 1


def _densify(xy, step=1.0):
    g = shapely.LineString(xy)
    n = max(2, int(np.ceil(g.length / step)) + 1)
    p = shapely.line_interpolate_point(g, np.linspace(0, g.length, n))
    return np.column_stack([shapely.get_x(p), shapely.get_y(p)])


def _smooth_path(xy, k):
    """Moving average over k cells either side (ends fixed): the 1 m stair steps out, the bends kept."""
    if len(xy) <= 2 * k + 2 or k <= 0:
        return xy
    out = xy.copy()
    cs = np.cumsum(np.vstack([[0, 0], xy]), axis=0)
    w = 2 * k + 1
    out[k:-k] = (cs[w:] - cs[:-w]) / w
    # taper towards the fixed ends
    for i in range(1, k):
        out[i] = xy[: 2 * i + 1].mean(axis=0)
        out[-1 - i] = xy[-2 * i - 1:].mean(axis=0)
    out[0], out[-1] = xy[0], xy[-1]
    return out


def _rise(z):
    """The most the profile climbs above its lowest point so far (downstream order), m."""
    z = z[np.isfinite(z)]
    if len(z) < 2:
        return 0.0
    return float(np.max(z - np.minimum.accumulate(z)))


def trace(line, read, others=(), roads=None, lakes=None, P=P, extra=None):
    """line: LineString (area CRS, m). read(bounds, geom) -> (z, T, workunit). others: other drawn lines nearby.
    roads, lakes: shapely geometries (unions) or None."""
    L = line
    if L.length < 30:
        return dict(geom=L, kept="short", stats={})
    # chunks (long reaches): traced separately, pinned to today's line, and joined where they agree in the overlap
    n_ch = max(1, int(np.ceil((L.length - P["OVERLAP"]) / (P["CHUNK"] - P["OVERLAP"]))))
    bounds_s = np.linspace(0, L.length, n_ch + 1)
    parts, grids = [], _Chunks(L, read, P)
    for k in range(n_ch):
        a = max(0.0, bounds_s[k] - (P["OVERLAP"] / 2 if k else 0))
        b = min(L.length, bounds_s[k + 1] + (P["OVERLAP"] / 2 if k < n_ch - 1 else 0))
        sub = shapely.ops.substring(L, a, b)
        corr = sub.buffer(P["W"] + 2)
        z, T, wu = read(corr.bounds, corr)
        if z is None:
            return dict(geom=L, kept="no_lidar", stats={})
        oth = [o for o in others if o.intersects(corr)]
        g = Grid(sub, z, T, oth, P)
        xy = g.path(sub.coords[0][:2], sub.coords[-1][:2])
        if xy is None:
            return dict(geom=L, kept="no_path", stats={})
        parts.append(xy)
        grids.add(g, sub, a, b, wu, oth)
        del g, z
    xy = parts[0]
    for k in range(1, n_ch):
        nxt = parts[k]
        # join in the overlap where the two paths come nearest each other
        A_ = shapely.LineString(xy)
        best, bi, bj = np.inf, None, None
        lo = bounds_s[k] - P["OVERLAP"] / 2 + 50
        hi = bounds_s[k] + P["OVERLAP"] / 2 - 50
        tree = shapely.STRtree(shapely.points(xy))
        for j in range(len(nxt)):
            sj = L.project(shapely.Point(nxt[j]))
            if not lo <= sj <= hi:
                continue
            i = tree.nearest(shapely.Point(nxt[j]))
            d = np.hypot(*(xy[i] - nxt[j]))
            if d < best:
                best, bi, bj = d, i, j
        if bi is None or best > 2.0:
            return dict(geom=L, kept="chunks_disagree", stats={})
        xy = np.vstack([xy[:bi + 1], nxt[bj + 1:]])
    raw = xy
    raw_line = shapely.LineString(raw)
    xy = _densify(_smooth_path(xy, P["SMOOTH"]), 1.0)
    # --- judge each stretch that leaves today's line ---
    def grid_for(p):
        return grids.grid(grids.index_for(p))
    def h_along(pts, nm="h"):
        if nm == "hl":      # across-the-path height, chunk by chunk
            if n_ch == 1:
                return grids.grid(0).across(pts)
            gi = np.array([grids.index_for(p) for p in pts])
            res = np.full(len(pts), np.nan)
            for j in range(len(grids)):
                k = gi == j
                if k.sum() >= 2:
                    res[k] = grids.grid(j).across(pts[k])
            return res
        if n_ch == 1:
            return grids.grid(0).sample(grids.grid(0).h, pts)
        out_ = []
        for k, p in enumerate(pts):
            g = grid_for(p)
            out_.append(g.sample(g.h, pts[k:k + 1])[0])
        return np.array(out_)
    Lpts = _densify(np.asarray(L.coords)[:, :2], 1.0)
    P_ = shapely.points(xy)
    dev = shapely.distance(P_, L)
    st = np.maximum.accumulate(shapely.line_locate_point(L, P_))     # where each trace point sits along today's line
    n = len(xy)
    out = dict(n_dep=0, n_acc=0, m_acc=0.0, m_rej=0.0, why={}, max_dev_acc=0.0, n_cross=0)
    dgeoms = []
    acc = np.ones(n, bool)
    # Road crossings of today's line (culverts, bridges): today's line is kept within ROAD_KEEP m of each, since lidar
    # shows the road over a pipe and the lowest way across the fill is a guess
    forced = np.zeros(n, bool)
    if roads is not None and not roads.is_empty:
        X = L.intersection(roads)
        for q in shapely.get_parts(X):
            if q.geom_type != "Point":
                q = q.centroid
            sq = L.project(q)
            forced |= np.abs(st - sq) <= P["ROAD_KEEP"]
            out["n_cross"] += 1
    g0, g1 = grids.grid(0), grids.grid(-1)
    zA, zB = g0.sample(g0.zs, xy[:1])[0], g1.sample(g1.zs, xy[-1:])[0]
    down = not (np.isfinite(zA) and np.isfinite(zB) and zA < zB - 1.0)
    run = dev > P["DEV_IN"]
    i = 0
    while i < n:
        if not run[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and run[j + 1]:
            j += 1
        i0, i1 = i, j
        while i0 > 0 and dev[i0] > P["DEV_OUT"]:
            i0 -= 1
        while i1 < n - 1 and dev[i1] > P["DEV_OUT"]:
            i1 += 1
        seg = xy[i0:i1 + 1]
        sa, sb = st[i0], st[i1]
        osub = shapely.ops.substring(L, sa, sb)
        oxy = _densify(np.asarray(osub.coords)[:, :2], 1.0) if osub.length > 1 else seg[:1]
        g = grid_for(seg[len(seg) // 2])
        ra, rb = raw_line.project(shapely.Point(seg[0])), raw_line.project(shapely.Point(seg[-1]))
        rsub = shapely.ops.substring(raw_line, min(ra, rb), max(ra, rb))
        rseg = _densify(np.asarray(rsub.coords)[:, :2], 1.0) if rsub.length > 1 else seg
        ht = float(np.nanmean(g.sample(g.h, rseg)))
        htl = float(np.nanmean(g.across(rseg)))
        ho = float(np.nanmean(g.sample(g.h, oxy)))
        zt = g.sample(g.zs, rseg)
        rise = _rise(zt if down else zt[::-1])
        flat = float(np.mean(g.sample(g.flat, rseg)))
        sg = shapely.LineString(seg)
        lake = 0.0
        if lakes is not None and not lakes.is_empty:
            lake = sg.intersection(lakes).length / max(sg.length, 1e-6)
        road_extra, near_road, x_t, x_o = 0.0, False, 0, 0
        if roads is not None and not roads.is_empty:
            rb_ = roads.buffer(P["ROAD_M"])
            road_extra = sg.intersection(rb_).length - (osub.intersection(rb_).length if osub.length > 1 else 0.0)
            near_road = sg.distance(roads) <= 20
            x_t = len(shapely.get_parts(sg.intersection(roads)))
            x_o = len(shapely.get_parts(osub.intersection(roads))) if osub.length > 1 else 0
        why = None
        if ho - ht < P["DH_MIN"]:
            why = "not_lower"
        elif (htl if P["FLOOR"] == "local" else ht) > P["HT_MAX"]:
            why = "not_floor"
        elif forced[i0:i1 + 1].any():
            why = "road_crossing"
        elif x_t != x_o:
            why = "crosses_road_elsewhere"
        elif near_road and rise > P["RISE_ROAD"]:
            why = "rise_by_road"
        elif flat > P["FLAT_SHARE"]:
            why = "flattened_water"
        elif lake > 0:
            why = "lake"
        elif road_extra > P["ROAD_EXTRA"]:
            why = "along_road"
        seg_len = sg.length
        out.setdefault("deps", []).append([round(seg_len), round(ht, 2), round(ho, 2), round(rise, 2), round(flat, 2),
                                           round(lake, 2), round(road_extra), int(near_road), why or "ok", round(htl, 2)])
        zz = zt if down else zt[::-1]
        kk = int(np.argmax(zz - np.minimum.accumulate(zz))) if np.isfinite(zz).all() and len(zz) > 1 else 0
        kk = kk if down else len(zt) - 1 - kk
        dgeoms.append((sg, why or "ok", tuple(rseg[min(kk, len(rseg) - 1)]), round(rise, 2)))
        out["n_dep"] += 1
        if why is None:
            out["n_acc"] += 1
            out["m_acc"] += seg_len
            out["max_dev_acc"] = max(out["max_dev_acc"], float(dev[i:j + 1].max()))
        else:
            out["m_rej"] += seg_len
            out["why"][why] = out["why"].get(why, 0) + 1
            acc[i0:i1 + 1] = False
        i = i1 + 1
    acc &= ~forced
    # short stretches of trace between two kept pieces of today's line go too (no flicking back and forth)
    k = 0
    while k < n:
        if acc[k]:
            j = k
            while j + 1 < n and acc[j + 1]:
                j += 1
            if k > 0 and j < n - 1 and (j - k) < P["MIN_KEEP_RUN"]:
                acc[k:j + 1] = False
            k = j + 1
        else:
            k += 1
    # assemble: the trace where taken, today's line between the same points elsewhere; then one light smoothing pass
    # rounds the joins (at most DEV_OUT m apart, or DEV_IN within a road's window)
    res, k = [], 0
    while k < n:
        if acc[k]:
            res.append(xy[k:k + 1]); k += 1
            continue
        j = k
        while j + 1 < n and not acc[j + 1]:
            j += 1
        a_, b_ = st[k], st[j]
        sub = shapely.ops.substring(L, a_, b_)
        res.append(np.asarray(sub.coords)[:, :2] if sub.geom_type == "LineString" and sub.length > 0
                   else np.array([L.interpolate(a_).coords[0][:2]]))
        k = j + 1
    res = np.vstack(res)
    res[0], res[-1] = L.coords[0][:2], L.coords[-1][:2]
    res = _densify(res, 1.0)
    res = _smooth_path(res, P["SMOOTH"])
    geom = shapely.LineString(res).simplify(0.3)
    hb = h_along(Lpts)
    ha = h_along(_densify(np.asarray(geom.coords), 1.0))
    # the same measure on other versions of the line (today's as drawn, the smoothed one, the trace as drawn)
    ev = dict(extra or {})
    if P.get("MEASURE"):            # the prototype's measures of each drawn version (not needed by the step)
        for tol in (2.0, 3.0, 4.0, 8.0):
            ev[f"traced{int(tol)}"] = geom.simplify(tol)
    for nm, gg in ev.items():
        if gg is None or gg.is_empty or gg.length < 2:
            continue
        hh = h_along(_densify(np.asarray(gg.coords)[:, :2], 1.0))
        hh = hh[np.isfinite(hh)]
        if len(hh):
            out[f"hmed_{nm}"] = float(np.median(hh))
            out[f"off05_{nm}"] = float(np.mean(hh > 0.5))
            out[f"off1_{nm}"] = float(np.mean(hh > 1.0))
            out[f"len_{nm}"] = float(gg.length)
        hh = h_along(_densify(np.asarray(gg.coords)[:, :2], 1.0), "hl")
        hh = hh[np.isfinite(hh)]
        if len(hh):
            out[f"lmed_{nm}"] = float(np.median(hh))
            out[f"loff05_{nm}"] = float(np.mean(hh > 0.5))
            out[f"loff1_{nm}"] = float(np.mean(hh > 1.0))
    out.update(h_before=float(np.nanmedian(hb)), h_after=float(np.nanmedian(ha)),
               h90_before=float(np.nanpercentile(hb, 90)), h90_after=float(np.nanpercentile(ha, 90)),
               hd=float(shapely.hausdorff_distance(geom, L)), workunit=grids.spec[0][3], down=bool(down),
               len_before=L.length, len_after=geom.length, share_traced=float(acc.mean()))
    for nm, hh in (("raw", hb),):
        hh = hh[np.isfinite(hh)]
        out[f"hmed_{nm}"], out[f"off05_{nm}"], out[f"off1_{nm}"] = float(np.median(hh)), float(np.mean(hh > 0.5)), float(np.mean(hh > 1.0))
    # the survey the reach was read from: the one that read most of it (a chunk can fall back to an older survey where the
    # newest one holds no ground)
    span = {}
    for _, a_, b_, wu_, _ in grids.spec:
        span[wu_] = span.get(wu_, 0.0) + (b_ - a_)
    read_wu = max(span, key=span.get) if span else None
    return dict(geom=geom, kept="traced" if out["n_acc"] else "same", stats=out, raw=raw, deps=dgeoms, read_wu=read_wu)
