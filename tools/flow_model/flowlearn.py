"""The usual flow of any creek stretch, learned from the country's natural gauges and the places measured by hand.

usual() is the one path: train.py fills a map with it, and tests it with it (the rivers to hide in `out`). It answers ln cfs a
square km for the 24 half-months of the year, and how wide apart the places it holds alike lie (a stretch's own sureness).

Two learners, both a forest that answers with the MIDDLE of the places it holds alike, not their mean: a mean of logs is
dragged down by the few creeks that sink into limestone (10 % more error at the three maps' hidden gauges, 2026-12-30):
  near     the gauges we hold day by day (24 half-months) and the places measured by hand (their late-summer low), with the
           national descriptions of the creek's own basin and four facts of the stretch; the gauges' leftover is spread to
           their neighbours (kriging by distance and size)
  around   the country's gauges within 150 miles of the map (monthly means to 2010 and since), then from the month's mean
           to the half-month's middle day
The answer is two parts near, one part around."""
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

REACH = 150.0                                  # miles around a map: farther ones make Jackson worse (T1, 2026-12-30)
TREES, LEAF, SHARE = 200, 2, 0.4
LATE = np.array([0] * 12 + [.7, .8, 1, 1, 1, 1, .9, .8] + [0] * 4)      # how much of the late-summer level each half-month takes
SUMMER = slice(12, 20)                         # July to October
SILL, NEAR, SIZE, WIDE, FAR, NOISE = .05, 15.0, 1.5, .02, 150.0, .06    # the gauges' leftover: ln2, miles, ln drainage


class Alike:
    """a forest's like places: each leaf shares its weight among the places in it"""
    def __init__(s, jobs=1, leaf=LEAF, trees=TREES):
        s.m = ExtraTreesRegressor(trees, min_samples_leaf=leaf, max_features=SHARE, n_jobs=jobs, random_state=1)

    def fit(s, x, y, w):
        s.y, s.w = (y if y.ndim == 2 else y[:, None]), w
        s.m.fit(x, y, w)
        s.leaf = s.m.apply(x)
        return s

    def weights(s, x):
        at, out = s.m.apply(x), np.zeros((len(x), len(s.w)), "f4")
        for t in range(at.shape[1]):
            a, b = s.leaf[:, t], at[:, t]
            n = max(a.max(), b.max()) + 1
            total, order = np.bincount(a, s.w, minlength=n), np.argsort(a, kind="stable")
            start = np.searchsorted(a[order], np.arange(n + 1))
            many = start[b + 1] - start[b]
            i = np.repeat(np.arange(len(b)), many)
            k = order[np.repeat(start[b] - np.r_[0, np.cumsum(many)[:-1]], many) + np.arange(many.sum())]
            np.add.at(out, (i, k), (s.w[k] / total[b[i]]).astype("f4"))
        return out / at.shape[1]

    def middle(s, x, shares=(.5,), chunk=3000):
        """the weighted middle (or other shares) of the like places: rows x columns of y x shares"""
        out, order = np.zeros((len(x), s.y.shape[1], len(shares)), "f4"), np.argsort(s.y, 0, kind="stable")
        for a in range(0, len(x), chunk):
            w = s.weights(x[a:a + chunk])
            for c in range(s.y.shape[1]):
                total = np.cumsum(w[:, order[:, c]], 1)
                total /= total[:, -1:]
                for j, q in enumerate(shares):
                    out[a:a + chunk, c, j] = s.y[order[:, c], c][np.argmax(total >= q - 1e-6, 1)]
        return out


def plane(lat, lon):
    """miles east and north (the middle of the lower 48): good enough for distances of a few hundred miles"""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    r, p1, p2 = 3958.8, np.radians(29.5), np.radians(45.5)
    n = (np.sin(p1) + np.sin(p2)) / 2
    c, rho = np.cos(p1) ** 2 + 2 * n * np.sin(p1), lambda p: r * np.sqrt(np.cos(p1) ** 2 + 2 * n * np.sin(p1) - 2 * n * np.sin(p)) / n
    t = n * np.radians(lon + 96)
    return np.c_[rho(np.radians(lat)) * np.sin(t), rho(np.radians(37.5)) - rho(np.radians(lat)) * np.cos(t)]


def far(a, b):
    return np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])


def leftover(at, size, y, w, to, to_size):
    """the gauges' leftover carried to their neighbours"""
    cov = lambda d, s: SILL * np.exp(-d / NEAR - s / SIZE) + WIDE * np.exp(-d / FAR)
    k = cov(far(at, at), abs(size[:, None] - size[None])) + np.diag(NOISE / w)
    v = np.linalg.solve(k, y)
    return np.concatenate([cov(far(to[a:a + 5000], at), abs(to_size[a:a + 5000, None] - size[None])) @ v for a in range(0, len(to), 5000)])


def parts(river, rows, k, seed=1):
    r = np.random.default_rng(seed).permutation(np.unique(river[rows]))
    n = {x: i % k for i, x in enumerate(r)}
    return np.array([n[x] for x in river[rows]])


H = np.arange(24)
_x = (H - .5) / 2
_a, _f = np.floor(_x).astype(int), (_x - np.floor(_x))
halves = lambda m: m[:, _a % 12] * (1 - _f) + m[:, (_a + 1) % 12] * _f      # twelve months -> 24 half-months


class Places:
    """the places to learn from (places.npz, made by steps/): national gauges with their usual months, ours with their usual
    half-months, places measured by hand with their late-summer low"""
    def __init__(s, file):
        z = np.load(file)
        for k in z.files:
            setattr(s, k, z[k])
        s.n, s.size, s.xy = len(s.km2), np.log(s.km2), plane(s.lat, s.lon)
        many = dict(zip(*np.unique(s.river[~s.gauge], return_counts=True)))
        years = np.clip(np.nan_to_num(s.years) / 10, .3, 1)
        s.w = np.where(s.gauge, years, np.clip(s.visits / 8, .15, .8) * np.where(s.old == 1, .7, 1) / np.array([many.get(x, 1) for x in s.river]))
        s.full = s.gauge & np.isfinite(s.t24).all(1)
        s.known = np.isfinite(s.low)
        s.month = s.gauge & np.isfinite(s.y12).all(1) & np.isfinite(s.x[:, list(s.names).index("elev")])


none = lambda a: np.nan_to_num(np.asarray(a, "f4"), nan=-99)


def usual(P, x, four, lat, lon, km2, box, out, jobs=2, shares=(.1, .9)):
    """ln cfs a km2 at the 24 half-months, and the shares of the like places' late-summer lows (ln), for any stretches.
    x: the national descriptions (columns P.names), four: height, slope, order, shade; box: w, s, e, n of the map;
    out: the places not to learn from (True)"""
    size, xy = np.log(np.asarray(km2, float)), plane(lat, lon)
    keep = ~out
    # near
    A, B = none(np.c_[P.x, P.four]), none(np.c_[x, four])
    tr = np.flatnonzero(P.known & keep)
    f = P.full[tr]

    def pair(u, to, q=(.5,)):
        v = u[P.full[u]]
        return (Alike(jobs).fit(A[v], P.t24[v], P.w[v]).middle(to)[:, :, 0], Alike(jobs).fit(A[u], P.low[u], P.w[u]).middle(to, q)[:, 0])
    level = lambda p, l: p + LATE * (l - p[:, SUMMER].min(1))[:, None]
    a, b = pair(tr, B, (.5, *shares))
    part, p, l = parts(P.river, tr, 5), np.zeros((len(tr), 24)), np.zeros(len(tr))
    for j in range(5):
        k = part == j
        u, v = pair(tr[~k], A[tr[k]])
        p[k], l[k] = u, v[:, 0]
    t = tr[f]
    near = level(a, b[:, 0]) + leftover(P.xy[t], P.size[t], P.t24[t] - level(p, l)[f], P.w[t], xy, size)
    # around
    w_, s_, e_, n_ = box
    edge = plane(np.clip(P.lat, s_, n_), np.clip(P.lon, w_, e_))
    r = np.flatnonzero(P.month & keep & (np.hypot(*(P.xy - edge).T) <= REACH))
    if len(r) < 40:
        return near, b[:, 1:]
    Ax, Bx = none(P.x), none(x)
    m = Alike(jobs).fit(Ax[r], P.y12[r], P.w[r] * np.where(P.sure[r], 1, .33)).middle(Bx)[:, :, 0]
    t = np.flatnonzero(P.full & P.month & keep)
    add = lambda z, y: np.c_[z, y, y - y.mean(1)[:, None]]
    split = Alike(jobs, 4).fit(add(Ax[t], P.y12[t]), (P.t24 - halves(P.y12))[t], P.w[t]).middle(add(Bx, m))[:, :, 0]
    return (2 * near + halves(m) + split) / 3, b[:, 1:]


def along(y, km2, down, fixed):
    """what comes in goes on: a stretch carries at least its largest inflow, unless it was measured (ln cfs a km2 in and out)"""
    q, n = y + np.log(km2)[:, None], len(km2)
    left = np.bincount(down[down >= 0], minlength=n)
    todo, moved = list(np.flatnonzero(left == 0)), np.zeros(n, bool)
    while todo:
        i = todo.pop()
        k = down[i]
        if k < 0:
            continue
        if km2[i] <= 1.02 * km2[k] and not fixed[k]:
            moved[k] |= bool((q[i] > q[k] + .1).any())
            q[k] = np.maximum(q[k], q[i])
        left[k] -= 1
        if left[k] == 0:
            todo.append(k)
    return q - np.log(km2)[:, None], moved
