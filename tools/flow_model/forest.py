"""Extremely randomized trees (Geurts, Ernst, Wehenkel 2006) in a few lines of numba, for several answers at once: so that the
flow model trains with what the project has. Each tree sees every place; a node tries a share of the descriptions, each at one
random cut, and keeps the cut that parts the answers best; no leaf holds fewer than `leaf` places."""
import numpy as np
from numba import njit, prange


@njit(cache=True)
def _tree(x, y, w, leaf, tries, seed):
    np.random.seed(seed)
    n, p = x.shape
    m = y.shape[1]
    size = 2 * n
    feat, cut, left, right = np.full(size, -1), np.zeros(size), np.zeros(size, np.int64), np.zeros(size, np.int64)
    order, at = np.arange(n), np.zeros(n, np.int64)
    todo, nodes = [(0, 0, n)], 1
    names = np.arange(p)
    sl, st = np.zeros(m), np.zeros(m)
    while len(todo):
        node, a, b = todo.pop()
        best, bf, bc = -1.0, -1, 0.0
        if b - a >= 2 * leaf:
            st[:] = 0.0
            tw = 0.0
            for i in range(a, b):
                k = order[i]
                tw += w[k]
                for c in range(m):
                    st[c] += w[k] * y[k, c]
            base = 0.0
            for c in range(m):
                base += st[c] * st[c]
            base /= tw
            seen, q = 0, p
            while seen < tries and q > 0:            # descriptions drawn without putting back; a constant one doesn't count
                j = np.random.randint(q)
                f = names[j]
                names[j], names[q - 1] = names[q - 1], names[j]
                q -= 1
                lo = hi = x[order[a], f]
                for i in range(a + 1, b):
                    v = x[order[i], f]
                    if v < lo:
                        lo = v
                    elif v > hi:
                        hi = v
                if hi - lo <= 1e-7:
                    continue
                seen += 1
                t = lo + (hi - lo) * np.random.random()
                if t >= hi:
                    t = lo
                sl[:] = 0.0
                wl, nl = 0.0, 0
                for i in range(a, b):
                    k = order[i]
                    if x[k, f] <= t:
                        nl += 1
                        wl += w[k]
                        for c in range(m):
                            sl[c] += w[k] * y[k, c]
                if nl < leaf or b - a - nl < leaf:
                    continue
                gain = 0.0
                for c in range(m):
                    r = st[c] - sl[c]
                    gain += sl[c] * sl[c] / wl + r * r / (tw - wl)
                if gain - base > best:
                    best, bf, bc = gain - base, f, t
        if bf < 0 or best <= 1e-12:
            for i in range(a, b):
                at[order[i]] = node
            continue
        i, j = a, b - 1
        while i <= j:
            if x[order[i], bf] <= bc:
                i += 1
            else:
                order[i], order[j] = order[j], order[i]
                j -= 1
        feat[node], cut[node], left[node], right[node] = bf, bc, nodes, nodes + 1
        todo.append((nodes, a, i))
        todo.append((nodes + 1, i, b))
        nodes += 2
    return feat[:nodes], cut[:nodes], left[:nodes], right[:nodes], at


@njit(cache=True)
def _fall(x, feat, cut, left, right):
    out = np.zeros(len(x), np.int64)
    for i in range(len(x)):
        k = 0
        while feat[k] >= 0:
            k = left[k] if x[i, feat[k]] <= cut[k] else right[k]
        out[i] = k
    return out


@njit(cache=True, nogil=True)
def _share(leaf, at, w, nodes, out):
    """adds one tree: each leaf's weight shared among its places"""
    n = len(leaf)
    total, start = np.zeros(nodes), np.zeros(nodes + 1, np.int64)
    for i in range(n):
        total[leaf[i]] += w[i]
        start[leaf[i] + 1] += 1
    for k in range(nodes):
        start[k + 1] += start[k]
    put, order = start.copy(), np.zeros(n, np.int64)
    for i in range(n):
        order[put[leaf[i]]] = i
        put[leaf[i]] += 1
    for i in range(len(at)):
        k = at[i]
        for j in range(start[k], start[k + 1]):
            out[i, order[j]] += w[order[j]] / total[k]


@njit(cache=True, parallel=True)
def _middle(weight, y, order, shares, out):
    """the weighted shares of the like places' answers"""
    for i in prange(weight.shape[0]):
        for c in range(y.shape[1]):
            tot = 0.0
            for k in range(y.shape[0]):
                tot += weight[i, k]
            for q in range(len(shares)):
                want, s = shares[q] * tot - 1e-6, 0.0
                for k in range(y.shape[0]):
                    s += weight[i, order[k, c]]
                    if s >= want:
                        out[i, c, q] = y[order[k, c], c]
                        break


class Alike:
    """a forest that answers with the middle (or other shares) of the places it holds alike"""
    def __init__(s, trees=200, leaf=2, share=.4, seed=1):
        s.trees, s.leaf, s.share, s.seed = trees, leaf, share, seed

    def fit(s, x, y, w):
        s.y, s.w = np.ascontiguousarray((y if y.ndim == 2 else y[:, None]).astype("f8")), np.ascontiguousarray(w.astype("f8"))
        x = np.ascontiguousarray(x.astype("f4"))
        c = np.ascontiguousarray(s.y - np.average(s.y, axis=0, weights=s.w))
        s.t = [_tree(x, c, s.w, s.leaf, max(1, int(s.share * x.shape[1])), s.seed * 10007 + k) for k in range(s.trees)]
        return s

    def middle(s, x, shares=(.5,), chunk=2000):
        x, q = np.ascontiguousarray(x.astype("f4")), np.array(shares, float)
        out, order = np.zeros((len(x), s.y.shape[1], len(q)), "f4"), np.argsort(s.y, 0, kind="stable")
        for a in range(0, len(x), chunk):
            w = np.zeros((min(chunk, len(x) - a), len(s.w)))
            for feat, cut, left, right, leaf in s.t:
                _share(leaf, _fall(x[a:a + chunk], feat, cut, left, right), s.w, len(feat), w)
            _middle(w, s.y, order, q, out[a:a + chunk])
        return out
