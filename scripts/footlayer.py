"""The on-foot half of 08_hike.py's cost-distance (the user, 2026-11-25: "make it realistic").

A route has the bike only until it leaves it: from the trailhead it rides the bike lines and walks the bike along
roads (pushes it, slower, anywhere else), and once it leaves the bike it walks on. 08_hike.py finds the minutes with
the bike by skimage's MCP from the open roads, as before; on_foot() then finds the minutes on foot by Dijkstra over
the same 8-connected grid, every cell seeded with its minutes with the bike, since the bike can be left anywhere at no
cost. Before, one cost surface let any route ride any bike line it came to, as if the bike were carried there: a
Gros Ventre reach walked 79 min to ride 3, an LA one 417 min to ride 1.
"""
import numpy as np
from numba import njit

TOL = 1e-6      # minutes: walking takes a cell from the bike only when it is sooner by more than this, so on an exact tie
                # (a steep bike line "ridden" at walking speed) the route keeps its bike, whatever the rounding between
                # skimage's sums and these (on the 12 maps it moved only two 0-minute routes to the next road cell)


@njit(cache=True)
def _push(hk, hv, n, key, val):
    """Add (key, val) to the binary heap hk/hv of n entries; returns the heap's arrays (grown when full) and n + 1."""
    if n == hk.shape[0]:
        k2 = np.empty(2 * n, np.float64)
        v2 = np.empty(2 * n, np.int64)
        k2[:n] = hk
        v2[:n] = hv
        hk, hv = k2, v2
    i = n
    hk[i] = key
    hv[i] = val
    while i > 0:
        p = (i - 1) // 2
        if hk[p] <= hk[i]:
            break
        hk[p], hk[i] = hk[i], hk[p]
        hv[p], hv[i] = hv[i], hv[p]
        i = p
    return hk, hv, n + 1


@njit(cache=True)
def _pop(hk, hv, n):
    """Remove the heap's least entry; returns n - 1 (the entry was hk[0], hv[0] before the call)."""
    n -= 1
    hk[0] = hk[n]
    hv[0] = hv[n]
    i = 0
    while True:
        a = 2 * i + 1
        if a >= n:
            break
        b = a + 1
        m = b if b < n and hk[b] < hk[a] else a
        if hk[i] <= hk[m]:
            break
        hk[m], hk[i] = hk[i], hk[m]
        hv[m], hv[i] = hv[i], hv[m]
        i = m
    return n


@njit(cache=True)
def on_foot(cum_bike, order, cost, H, W, offs, lens, res, msum_bike, via_bike, lake, fixed):
    """Minutes to every cell on foot, the bike left anywhere: cum_bike, the minutes with the bike (flat, H * W), seeds
    every cell, taken in `order` (cum_bike's argsort); cost, the walking cost per unit length (08_hike.py's minutes to
    cross a cell): a step costs the mean of its two cells' costs times its length (lens[k] for offs[k]), as skimage's
    MCP_Geometric. Returns (cum, tb, drop, msum, via): the minutes; each cell's step from the cell before it on foot
    (an index into offs, the cell before being cell - offs[tb]; -1 where the route left the bike right there); the cell
    where the route left the bike; the metres along the route (msum_bike's up to there, then res per unit length); and
    whether the route crossed a lake cell (via_bike's up to there). fixed: cells that keep their seed, never reached on foot."""
    N = H * W
    cum = cum_bike.copy()
    tb = np.full(N, -1, np.int8)
    drop = np.empty(N, np.int32)
    msum = np.empty(N, np.float32)
    via = np.zeros(N, np.bool_)
    done = np.zeros(N, np.bool_)
    hk = np.empty(1 << 16, np.float64)
    hv = np.empty(1 << 16, np.int64)
    n = 0
    si = 0
    while True:
        while si < N and (done[order[si]] or cum[order[si]] < cum_bike[order[si]]):
            si += 1                              # done, or reached sooner on foot (its heap entry stands for it)
        if si < N and (n == 0 or cum_bike[order[si]] <= hk[0]):
            x = order[si]
            si += 1
            drop[x] = x                          # the bike is left here
            msum[x] = msum_bike[x]
            via[x] = via_bike[x]
        elif n > 0:
            k0, x = hk[0], hv[0]
            n = _pop(hk, hv, n)
            if done[x] or k0 > cum[x]:
                continue                         # a stale entry
            t = tb[x]
            p = (x // W - offs[t, 0]) * W + (x % W - offs[t, 1])
            drop[x] = drop[p]
            msum[x] = msum[p] + res * lens[t]
            via[x] = via[p] or lake[x]
        else:
            break
        done[x] = True
        r, c = x // W, x % W
        for k in range(offs.shape[0]):
            rr, cc = r + offs[k, 0], c + offs[k, 1]
            if rr < 0 or rr >= H or cc < 0 or cc >= W:
                continue
            y = rr * W + cc
            if done[y] or fixed[y]:
                continue
            v = cum[x] + 0.5 * (cost[x] + cost[y]) * lens[k]
            if v < cum[y] - TOL:
                cum[y] = v
                tb[y] = k
                hk, hv, n = _push(hk, hv, n, v, y)
    return cum, tb, drop, msum, via


def inside(shut, cum, tb, drop, msum, via, cost, H, W, offs, lens, res, lake):
    """The closed land's own cells (shut) and those only reached across it: on_foot's results for them, walked at the ground's own pace (cost) from the
    nearest edge that can be reached. A route to anywhere else goes round closed land (08_hike.py bars it), so what these say is how far in from outside a
    creek nobody may go to lies, not that anybody may. Changes the arrays in place; returns the cells it set."""
    own = shut | via
    seed = np.where(own, np.inf, cum)
    c, t, d, m, v = on_foot(seed, np.argsort(seed, kind="stable").astype(np.int32), cost, H, W, offs, lens, res, msum, via & ~own, lake, ~own)
    own &= np.isfinite(c)
    cum[own], tb[own], msum[own], via[own] = c[own], t[own], m[own], v[own]
    drop[own] = drop[d[own]]
    return own
