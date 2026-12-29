"""Which banks of a creek are public land, for 11h_public.py: at points along each drawn line, what the map's land layer (and its
county parcels) say a little way out from the water on the left and on the right, facing downstream (the drawn lines run
downstream).

A bank is public only where the land layer has open land at all of DEPTHS metres from the water's edge and no private
parcel of the county's records lies there; it is unsure where only some of them do, where the land's access is limited or
not recorded, or where the county's map shows a private owner on it: the outlines are good to about 10-20 m, so a creek
that is the boundary can seem to have both banks on either side. Short pieces are not claimed: a public run under
MIN_RUN_M is unsure."""
import numpy as np, shapely

STEP_M = 20                   # a point every 20 m along a creek
DEPTHS = (8, 20, 35)          # metres from the water's edge: at the bank, past the outlines' own error, and beyond
WATER_M = (0, 5, 10, 15, 20, 30, 40, 55, 70, 90, 115, 140, 170, 210, 260, 320)   # how far out the water's edge is looked for
MIN_RUN_M = 60
NONE, UNSURE, PUBLIC = 0, 1, 2


def cells(geoms, size=1500):
    """big outlines cut on a grid, so that a point meets a small piece: (pieces, index of the outline each is from)"""
    out, idx = [], []
    b = shapely.bounds(geoms)
    for i, g in enumerate(geoms):
        x0, y0, x1, y1 = b[i]
        if not np.isfinite(x0):
            continue
        if shapely.get_num_coordinates(g) < 80 or (x1 - x0 < size and y1 - y0 < size):
            out.append([g]); idx.append([i]); continue
        gx, gy = np.arange(np.floor(x0 / size), np.ceil(x1 / size)), np.arange(np.floor(y0 / size), np.ceil(y1 / size))
        X, Y = [v.ravel() * size for v in np.meshgrid(gx, gy)]
        bx = shapely.box(X, Y, X + size, Y + size)
        shapely.prepare(g)
        inside, touch = shapely.contains_properly(g, bx), shapely.intersects(g, bx)
        cut = shapely.intersection(g, bx[touch & ~inside])
        p = np.r_[bx[inside], cut[shapely.area(cut) > 0]]
        out.append(p); idx.append(np.full(len(p), i))
    return (np.concatenate([np.asarray(o, dtype=object) for o in out]), np.concatenate(idx).astype(int)) if out else (np.array([], dtype=object), np.array([], int))


def sample(lines):
    """points along each line: (owner line, metres along, xy, unit normal to the left)"""
    n = np.maximum(2, np.ceil(shapely.length(lines) / STEP_M).astype(int) + 1)
    own = np.repeat(np.arange(len(lines)), n)
    k = np.arange(len(own)) - np.repeat(np.cumsum(n) - n, n)
    L = shapely.length(lines)[own]
    at = k * L / (n[own] - 1)
    P = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(lines[own], np.clip(d, 0, L)))
    a, b = P(at - 15), P(at + 15)
    t = b - a
    t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]
    return own, at, P(at), np.c_[-t[:, 1], t[:, 0]]


def edges(xy, nrm, water):
    """metres from each point to the water's edge on the left and on the right (0 where the line isn't on wide water)"""
    out = np.zeros((2, len(xy)))
    if not len(water):
        return out
    pc, _ = cells(water)
    tree = shapely.STRtree(pc)
    wet = np.zeros(len(xy), bool)
    wet[tree.query(shapely.points(xy), predicate="intersects")[0]] = True
    w = np.flatnonzero(wet)
    for s, sg in enumerate((1, -1)):
        left = w
        for d in WATER_M[1:]:
            if not len(left):
                break
            h = np.zeros(len(left), bool)
            h[tree.query(shapely.points(xy[left] + sg * d * nrm[left]), predicate="intersects")[0]] = True
            out[s, left] = d
            left = left[h]
    return out


def sides(xy, nrm, edge, land, value, private):
    """(state, outline index at the middle depth or -1) for the left and the right of each point. value: per outline,
    PUBLIC (open) or UNSURE (limited, closed or not recorded); private: the county's private parcels"""
    pc, src = cells(land)
    tree, ptree = shapely.STRtree(pc), shapely.STRtree(private)
    out = []
    for s, sg in enumerate((1, -1)):
        hits, idx, clash = np.zeros((len(DEPTHS), len(xy)), int), np.full(len(xy), -1), np.zeros(len(xy), bool)
        for j, d in enumerate(DEPTHS):
            p = shapely.points(xy + (sg * (edge[s] + d))[:, None] * nrm)
            q, t = tree.query(p, predicate="intersects")
            v = value[src[t]]
            np.maximum.at(hits[j], q, v)
            if j == 1:
                o = np.argsort(v, kind="stable"); idx[q[o]] = src[t[o]]
            on = np.flatnonzero(hits[j] == PUBLIC)
            if len(on) and len(private):
                clash[on[np.unique(ptree.query(p[on], predicate="intersects")[0])]] = True
        st = np.where((hits == PUBLIC).all(0) & ~clash, PUBLIC, np.where((hits > 0).any(0), UNSURE, NONE))
        out.append((st, idx, clash))
    return out


def settle(st, own, step):
    """short runs settled, line by line: a public run under MIN_RUN_M is unsure, and so is a gap that short between two"""
    st = st.copy()
    new = np.r_[True, (own[1:] != own[:-1]) | (st[1:] != st[:-1])]
    a = np.flatnonzero(new); b = np.r_[a[1:], len(st)]
    first = np.r_[True, own[a[1:]] != own[a[:-1]]]; last = np.r_[own[a[1:]] != own[a[:-1]], True]
    short = (b - a) * step[a] < MIN_RUN_M
    for i in np.flatnonzero(short):
        if st[a[i]] == PUBLIC and not (first[i] and last[i]):        # (a reach that is short itself keeps its answer)
            st[a[i]:b[i]] = UNSURE
        elif st[a[i]] == NONE and not first[i] and not last[i] and st[a[i] - 1] and st[b[i]]:
            st[a[i]:b[i]] = UNSURE
    return st


def runs(own, *cols):
    """[(first, last + 1)] of the runs of points on one line with the same values in every column"""
    ch = own[1:] != own[:-1]
    for c in cols:
        ch |= c[1:] != c[:-1]
    a = np.r_[0, np.flatnonzero(ch) + 1]
    return a, np.r_[a[1:], len(own)]
