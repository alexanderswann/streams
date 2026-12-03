"""The creek's bed on lidar: a profile along a drawn line, and the steps in it.

bed_profile(line, read): stations every STEP m down the line; at each, the lowest lidar ground on a +-HALF m line
square to the creek (the channel bottom, wherever the 10 m line sits on its bank); then the running minimum
downstream, so a road fill, a log or a bridge abutment the ground model kept never makes a step (the water can only go
down), and a step is where the bed itself drops.

steps(bed): runs of the bed steeper than a slope over a short distance, merged across short flat gaps; each with its
height (top to base), length, sharpness (the steepest drop over 4 m), and what lies below (a flat wide spot: a pool).
"""
import numpy as np, shapely

STEP = 1.0        # m between stations
HALF = 15.0       # m either side of the line searched for the channel bottom
SMOOTH = 10.0     # m: the line's direction from this far either side
VERT = 1.0        # rise/run over 2 m that counts as near-vertical (a plunge)


def _dirs(xy):
    n = len(xy)
    k = max(1, int(SMOOTH / STEP))
    a = xy[np.clip(np.arange(n) - k, 0, n - 1)]
    b = xy[np.clip(np.arange(n) + k, 0, n - 1)]
    d = b - a
    L = np.hypot(d[:, 0], d[:, 1])
    L[L == 0] = 1
    return d / L[:, None]


def stations(line, step=STEP):
    n = max(2, int(line.length / step) + 1)
    s = np.linspace(0, line.length, n)
    p = shapely.line_interpolate_point(line, s)
    return s, np.c_[shapely.get_x(p), shapely.get_y(p)]


def sample(arr, T, x, y):
    """Nearest-cell values of a north-up grid (T: affine, 1 m cells) at x, y; NaN outside."""
    c = np.floor((x - T.c) / T.a).astype(int)
    r = np.floor((y - T.f) / T.e).astype(int)
    ok = (r >= 0) & (r < arr.shape[0]) & (c >= 0) & (c < arr.shape[1])
    out = np.full(x.shape, np.nan, np.float32)
    out[ok] = arr[r[ok], c[ok]]
    return out


def cross(arr, T, xy, half=HALF, step=1.0):
    """For each station: the lowest ground across (+-half), its offset, and the width of ground within 0.3 m / 0.6 m of
    that lowest (the low flat: water or a gravel bar)."""
    u = _dirs(xy)
    nrm = np.c_[-u[:, 1], u[:, 0]]
    off = np.arange(-half, half + step / 2, step)
    X = xy[:, 0][:, None] + nrm[:, 0][:, None] * off[None, :]
    Y = xy[:, 1][:, None] + nrm[:, 1][:, None] * off[None, :]
    z = sample(arr, T, X, Y)
    allnan = np.isnan(z).all(axis=1)
    zmin = np.where(allnan, np.nan, np.nanmin(np.where(np.isnan(z), np.inf, z), axis=1))
    zmin[allnan] = np.nan
    w3 = np.sum(z <= zmin[:, None] + 0.3, axis=1) * step
    w6 = np.sum(z <= zmin[:, None] + 0.6, axis=1) * step
    k = np.argmin(np.where(np.isnan(z), np.inf, z), axis=1)
    return zmin, off[k], w3, w6


def bed_profile(line, arr, T):
    """(s, xy, raw bottom, bed = running min downstream, w3, w6, oriented) for a line drawn either way: the end that
    lies higher on lidar is taken as upstream (oriented True when the line was drawn from it)."""
    s, xy = stations(line)
    zmin, off, w3, w6 = cross(arr, T, xy)
    n = len(s)
    k = max(3, n // 10)
    a, b = np.nanmedian(zmin[:k]) if np.isfinite(zmin[:k]).any() else np.nan, \
        np.nanmedian(zmin[-k:]) if np.isfinite(zmin[-k:]).any() else np.nan
    down = not (np.isfinite(a) and np.isfinite(b) and b > a)
    if not down:
        zmin, w3, w6, xy = zmin[::-1], w3[::-1], w6[::-1], xy[::-1]
        s = s[-1] - s[::-1]
    filled = zmin.copy()
    if np.isnan(filled).any():
        good = np.flatnonzero(~np.isnan(filled))
        if len(good) == 0:
            return None
        filled = np.interp(np.arange(n), good, filled[good])
    bed = np.minimum.accumulate(filled)
    return dict(s=s, xy=xy, raw=zmin, bed=bed, w3=w3, w6=w6, down=down, nan=float(np.isnan(zmin).mean()))


def drop_over(bed, L):
    """At each station: how far the bed falls in the next L m (stations STEP m apart)."""
    k = max(1, int(round(L / STEP)))
    out = np.zeros(len(bed))
    if len(bed) > k:
        out[:-k] = bed[:-k] - bed[k:]
    return out


def steps(bed, s, w3=None, steep=0.35, gap=3.0, min_h=1.0, run_slope_over=2.0):
    """Steps in a bed profile: runs where the bed falls at least `steep` (rise/run) over `run_slope_over` m, merged
    across flat gaps up to `gap` m, at least `min_h` m high. Each: dict(i0, i1 station indices, top, base, h, length,
    sharp: the most the bed falls over 4 m in it, h4/h10: the most over 4 / 10 m, pool: flat run below, pool_w)."""
    g = drop_over(bed, run_slope_over) / run_slope_over
    on = g >= steep
    # a station i that is steep covers i .. i + run_slope_over
    k = int(round(run_slope_over / STEP))
    cov = np.zeros(len(bed), bool)
    for j in np.flatnonzero(on):
        cov[j:j + k + 1] = True
    out = []
    n = len(bed)
    G = int(round(gap / STEP))
    runs = _runs(cov)
    merged = []
    for a, b in runs:
        if merged and a - merged[-1][1] - 1 <= G:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    for i, j in merged:
        h = bed[i] - bed[j]
        if h >= min_h:
            seg = bed[i:j + 1]
            d4 = drop_over(bed[i:min(n, j + 5)], 4.0)[:j - i + 1]
            d10 = drop_over(bed[i:min(n, j + 11)], 10.0)[:j - i + 1]
            # below the base: how far the bed stays within 0.3 m of the base (a pool's still water), and its width
            jb = j
            while jb + 1 < n and bed[j] - bed[jb + 1] < 0.3 and (jb - j) * STEP < 60:
                jb += 1
            pw = float(np.nanmedian(w3[j:min(n, j + 11)])) if w3 is not None else np.nan
            aw = float(np.nanmedian(w3[max(0, i - 20):i])) if w3 is not None and i > 0 else np.nan
            # the near-vertical part: the highest run in the step where the bed falls 1 m or more a metre (45 degrees,
            # as a plunge shows on 2 m lidar), and the most the bed falls over 20 m (a short fall's height over its rim
            # and plunge, the same span the 10 m finder's shown height uses at 30 m)
            vert = 0.0
            for a_, b_ in _runs(g[i:j + 1] >= VERT):
                a_, b_ = i + a_, min(n - 1, i + b_ + k)
                vert = max(vert, float(bed[a_] - bed[b_]))
            d20 = drop_over(bed[i:min(n, j + 21)], 20.0)[:j - i + 1]
            out.append(dict(i0=i, i1=j, top=float(bed[i]), base=float(bed[j]), h=float(h), length=float(s[j] - s[i]),
                            vert=vert, h20=float(d20.max()) if len(d20) else 0.0,
                            h4=float(d4.max()) if len(d4) else 0.0, h10=float(d10.max()) if len(d10) else 0.0,
                            sharp=float(d4.max() / 4.0) if len(d4) else 0.0, pool=float((jb - j) * STEP),
                            pool_w=pw, above_w=aw))
    return out


def _runs(mask):
    """[(start, end)] inclusive index runs of True."""
    m = np.r_[False, mask, False].astype(int)
    d = np.diff(m)
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1))
