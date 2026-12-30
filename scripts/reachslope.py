"""Each reach's slope, measured over enough of its creek that the terrain's own error doesn't decide it (05_score.py).

Until 2026-12-29 a reach's slope was the 10 m terrain's height at its start less the height at its own last cell, over
its length, and nothing under 0. On the 14 maps 13,830 reaches (2,930 mi, lakes left out) read 0.0 %. Most of those
miles are flat (rice fields, swamps, big rivers), but:
- a reach of one cell's step (46 ft or less) starts and ends in the same cell, so it read 0.0 whatever the creek does
  (the Downie River above Downieville, which falls 2.4 %); every short reach's drop was divided by one step too many;
- the terrain's heights along a creek carry an error: against 2 m lidar (7 maps, 20,000 reaches) the drop between two
  cells is off by up to about 1 m either way at 9 of 10 reaches (a road's fill at one end, a bank, the lidar's age).
  On a reach of 100 ft that is 3 points of slope, and a climb read 0.0.
So a slope is measured on the reach itself where it is LEAST_M long and falls DROP_M (the terrain's error), or falls
SURE_M however short; else on past its two ends, a cell at a time up and down the same creek (the reach of most water
ending at its start, the one that starts at its end) while that reach carries between 1 / LIKE and LIKE times its water
and lies in no lake, until the stretch is as long and falls as far. After FAR_M the creek is too flat to measure and
what the terrain gives stands (0.0 or 0.1 %; the cards say "too flat to measure" for 0.0). The reach's own drop, DROP_M
either way, bounds what its creek may give it. Either way over the cells between the two heights, not one step more.

Against the lidar along the same creek, points of slope off, before -> now (half within; 9 of 10 within): reaches under
100 ft 1.8 -> 0.4; 11.3 -> 5.9. 100 to 330 ft 0.9 -> 0.4; 4.7 -> 3.1. 330 to 660 ft 0.4 -> 0.3; 2.3 -> 1.6. Longer ones
0.10 -> 0.08; 0.5 -> 0.4. Reaches that read 0.0 though the lidar falls 0.5 % or more: 171 of 765 -> 18 of 360. Against USGS's
own slopes (NHDPlus HR, 242,000 reaches) every length is nearer too. Tried and not taken, as none did better on both: a
line fitted to all heights, the ends averaged over 3 or 5 cells, 100 or 300 m, 0.5 or 2 m, 2,000 m, water within 1.5, 3
or 5 times, a sure drop of 3 or 10 m, and a drop that must beat the largest climb along the stretch.
"""
from collections import defaultdict
import numpy as np, shapely

LEAST_M = 200.0     # m of creek a slope is measured over, at least (650 ft)
DROP_M = 1.0        # m: the terrain's error in a drop; a creek that fell less is measured further
SURE_M = 5.0        # m: a drop this big is known to a fifth, however short the reach: measured on itself
FAR_M = 1000.0      # m: how far (3,300 ft)
CELL_M = 10.0       # m: the terrain's cell: two heights of it are never nearer to each other. A piece that starts 3 ft before
                    # a cell's edge read 1,121 % (the San Joaquin below its dam: 37 ft of fall "in 3 ft")
NEAR_M = 30.0       # m: a stretch past a reach's ends is this long at least (100 ft), whatever it falls: a dam's face is
                    # one cell, and a piece of 3 ft at its foot took it for its own slope (302 % on the South Fork American)
LIKE = 2.0          # times more or less water: still the same creek
LEVEL_M = 0.001     # m: three cells or more all at one height lie on water the terrain itself draws level (a pond, a pool
                    # behind a dam, a wide river's level stretch; lidar reads 0.00 % there): flat, and no error in it


def slopes(lines, height, km2, lake, whole=None, low=None):
    """(slope %, metres it was measured over, how) of each reach. lines: LineStrings in metres, head to mouth, whose
    last point is the next reach's first (05_score.py's pieces). height(x, y): the terrain's heights (nan: none).
    km2: each reach's water. lake: lies in a lake (measured on itself). whole: an id shared by neighbouring rows that
    are pieces of one line and keep the line's slope (05_score.py's cuts below lakes and at names' ends). low: 03b's
    lines laid lower (low_channel), which other reaches are never measured along. how: "own" the reach itself, "level"
    its water drawn level, "on" along its creek, "flat" fell under DROP_M in FAR_M, "end" the creek ran out (a lake, a
    fork, its head) first."""
    lines, km2 = np.asarray(lines, dtype=object), np.asarray(km2, float)
    n = len(lines)
    lake = np.asarray(lake, bool)
    low = np.zeros(n, bool) if low is None else np.asarray(low, bool)
    whole = np.arange(n) if whole is None else np.asarray(whole)
    xy, count = shapely.get_coordinates(lines), shapely.get_num_coordinates(lines)
    at = np.r_[0, np.cumsum(count)]
    z = np.asarray(height(xy[:, 0], xy[:, 1]), float)
    step = np.r_[0.0, np.hypot(*np.diff(xy, axis=0).T)]
    # each reach's cells but its last point (the cell of the stream it joins), and their distance from its start
    Z, X, long = [], [], np.zeros(n)
    for i in range(n):
        d = np.cumsum(np.r_[0.0, step[at[i] + 1:at[i + 1]]])
        Z.append(z[at[i]:at[i + 1] - 1].tolist())
        X.append(d[:-1].tolist())
        long[i] = d[-1]
    key = lambda p: (round(float(p[0]), 1), round(float(p[1]), 1))
    begin, end = defaultdict(list), defaultdict(list)
    for i in range(n):
        begin[key(xy[at[i]])].append(i)
        end[key(xy[at[i + 1] - 1])].append(i)

    def beyond(i, up, size):
        """(distances from reach i's start or end, heights) of the creek's cells past it, near to far."""
        got_x, got_z, far, seen = [], [], 0.0, {i}
        j = i
        while far < FAR_M:
            near = end[key(xy[at[j]])] if up else begin[key(xy[at[j + 1] - 1])]
            near = [k for k in near if k not in seen and (low[i] or not low[k])]
            if not near:
                break
            k = max(near, key=lambda q: km2[q])
            if lake[k] or not size / LIKE <= km2[k] <= size * LIKE:
                break
            got_x += [far + long[k] - x for x in reversed(X[k])] if up else [far + x for x in X[k]]
            got_z += reversed(Z[k]) if up else Z[k]
            far += long[k]
            seen.add(k)
            j = k
        return got_x, got_z

    pct, over, how = np.zeros(n), np.zeros(n), np.empty(n, dtype=object)
    i = 0
    while i < n:
        b = i                                    # rows i .. b: the pieces of one line
        while b + 1 < n and whole[b + 1] == whole[i]:
            b += 1
        x, h, off = [], [], 0.0
        for k in range(i, b + 1):
            x += [off + v for v in X[k]]
            h += Z[k]
            off += long[k]
        top, bottom, x0, x1 = h[0], h[-1], x[0], x[-1]
        own, own_m = top - bottom, x1 - x0
        what = "own"
        if not lake[i:b + 1].all() and len(h) >= 3 and max(h) - min(h) <= LEVEL_M:
            what = "level"
        elif not lake[i:b + 1].all():
            size = max(km2[b], 0.01)
            ux, uz, dx, dz = [], [], [], []
            nu = nd = 0
            asked = turn = False
            while not (x1 - x0 >= LEAST_M and top - bottom >= DROP_M
                       or top - bottom >= SURE_M and (not asked or x1 - x0 >= NEAR_M)):
                if x1 - x0 >= FAR_M:
                    what = "flat"
                    break
                if not asked:
                    ux, uz = beyond(i, True, size)
                    dx, dz = beyond(b, False, size)
                    asked = True
                more_u, more_d = nu < len(ux), nd < len(dx)
                if not (more_u or more_d):
                    what = "end"
                    break
                what = "on"
                if more_u and (not turn or not more_d):      # a cell above, a cell below, in turn
                    x0, top, nu, turn = -ux[nu], uz[nu], nu + 1, True
                else:
                    x1, bottom, nd, turn = off + dx[nd], dz[nd], nd + 1, False
        if x1 <= x0:                             # one cell and no creek past it: down to its last point
            x1, bottom = off, z[at[b + 1] - 1]
        p = (top - bottom) / max(x1 - x0, CELL_M) * 100 if x1 > x0 else 0.0
        if what in ("on", "flat", "end") and own_m > 0 and np.isfinite(own):
            # no more, nor less, than the reach itself allows, DROP_M either way: past its end may be a dam or a fall
            # (the Tallulah below Burton Dam, level for 1,370 ft, read 1.6 % with the dam's face in its stretch)
            own_m = max(own_m, CELL_M)
            p = min(max(p, (own - DROP_M) / own_m * 100), (max(own, 0.0) + DROP_M) / own_m * 100)
        pct[i:b + 1] = max(p, 0.0) if np.isfinite(p) else 0.0
        over[i:b + 1], how[i:b + 1] = x1 - x0, what
        i = b + 1
    return pct, over, how
