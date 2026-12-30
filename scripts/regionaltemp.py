"""One summer water temperature model for all maps, learned from every map's thermometers together (2026-12-29; the switch
config.WATER_REGIONAL, "off" until the owner decides; it needs WATER_SUMMERS on, whose normal-summer readings it learns from).
Each map's own fit (watertemp.py) reads two or three things on its own thermometers. This one reads what is held of a stretch
all at once (COLS) from the 8,000 places of all maps, so a map with few thermometers learns from the others what shade, a lake
above, ground water or height do to a creek.

The model
  a Gaussian process (kriging with covariates): a straight-line effect of each input, a smooth joint one, and what places near
      by on creeks of like size and height leave over. A place counts by how well its water is known (its readings' scatter over
      their number); one more than 3 standard deviations off what the others say of it counts for less.
  boosted trees (gradient boosting on histograms, written here: the build has no scikit-learn) keep it in bounds: it may
      stray FENCE from them at most. The process can carry a line far past anything measured (Coe Branch below Mount Hood's
      glaciers came out 31 F too cold), trees can't.
What a map takes of it is decided by one test for all maps (learn): whole rivers hidden and 25-mile squares hidden, against the
map's own fit hidden the same way. First half of each, then the model alone, each step only where the error falls by
watertemp.PART_GAIN in both. On 2026-12-29's places all 14 maps take it, seven of them alone: the mean miss at a hidden river
fell from 4.1 to 3.6 F on the seven maps that were over 3 F, from 2.2 to 1.9 F on the others.
Tried and left out, as hidden rivers gained nothing: the late-summer flow learned from gauges, the flow of measured springs,
natural flows, snow heights. Half the rivers teach the western maps as much as all of them: more thermometers of the same kind
would not help, only what tells a spring creek from its neighbour.

Above a map's highest thermometers the share is what did best when its highest fifth and tenth of places were hidden together
(`top`; never more than the map's own share). On 2026-12-29's places the maps' own fits do better there in Los Angeles, Jackson and
Shasta-Lassen, where the model reads 3 to 6 F too warm, and worse in Oregon, Feather-Yuba and the Southern Sierra, where they read
4 to 7 F too cold.

The range (`width`): what holds the water of 8 of 10 hidden places, by map, size and kind; tested on rivers the widths never saw.
The 74 F mark: what places read by hand too seldom or too long ago (watertemp._may_mark) add to a stretch near them does not
count for it (`mark`).

  AREA=x python watertemp.py          (with WATER_SUMMERS on) writes the map's places, <SHARED>/water_temp_places.csv
  python regionaltemp.py learn        all maps' places -> <NATIONAL>/water_temp_regional.npz (about 5 minutes, once for all maps)
"""
import hashlib, json, os, sys, time
import numpy as np, pandas as pd
from numba import njit
from config import AREAS, NATIONAL, RAW_ROOT, SHARED

MODEL = f"{NATIONAL}/water_temp_regional.npz"
PLACES = "water_temp_places.csv"
STREAMCAT = f"{SHARED}/streamcat_temp.csv"
# what EPA's StreamCat gives of the watershed above a flowline (ws) or the land within 100 m of its own banks (catrp100)
SC = {"precip": ["precip9120ws"], "elev_ws": ["elevws"], "open_water": ["pctow2019ws"], "conduct": ["hydrlcondws"], "water_table": ["wtdepws"],
      "sand": ["sandws"], "paved": ["pctimp2019ws"], "crops": ["pctcrop2019ws"], "dam_store": ["damnrmstorws"],
      "bank_forest": [f"pct{k}2019catrp100" for k in ("conif", "decid", "mxfst")], "forest": [f"pct{k}2019ws" for k in ("conif", "decid", "mxfst")]}
COLS = ["air", "july", "year", "winter", "swing", "elev", "size", "slope", "canopy", "lake", "bfi", "wet", "lava", "carb", "dam", "dam_store",
        "above", "precip", "open_water", "conduct", "water_table", "sand", "paved", "crops", "bank_forest", "forest"]
# what is read of a stretch's flowline; for one without a line of its own (watertemp.own_line: 38 % of the maps' miles) guessed from what is known
# of the stretch itself (OWN and where it lies) by trees learned on the places that have a line. At 6,100 hidden places, 2026-12-30, the
# line taken from all: 3.5 F off with the guess, 3.8 with the map's middle values, 3.4 with the true line, 3.7 the maps' own fits; at the 624
# without a line 4.3, 4.3, and 5.0 the own fits; left empty where no thermometer's was, the trees read 3.3 F too cold. The soil under it adds nothing
LINE = ["bfi", "wet", "above", "precip", "open_water", "conduct", "water_table", "sand", "paved", "crops", "bank_forest", "forest"]
OWN = ["air", "july", "winter", "swing", "elev", "size", "slope", "canopy", "carb", "lava", "lake"]
AT = [f"at_{c}" for c in (*COLS, "x", "y")]     # ... and the same of the drawn stretch each place stands on, as a card's estimate reads it
FENCE = 1.5                  # C the process may stray from the trees
SAME_M, NAME_M = 150.0, 8000.0       # one river for the test: places this near each other; on creeks of one name this near
SQUARE = 40234.0             # 25 miles
SAMPLE, PER_RIVER, STEPS = 3000, 6, 50       # the settings are learned on so many places, so many a river at most, in so many steps
ODD = 3.0                    # standard deviations off its neighbours' word a place is trusted less from
HIGH = {0.8: "own_high80", 0.9: "own_high90"}       # a map's highest fifth and tenth of places, hidden together: what its own fit says of them (watertemp.py)
HIGH_MIN = 8                 # fewer places than this among them: the half at most above the map's highest thermometers
COVER = 0.95                 # from this height among a map's places the share goes over to that above the highest of them
NEAR_M = 10000.0             # a thermometer this near on the same river narrows the range
KM = 1000.0
MILE = 1609.344

BINS = 63                    # the trees' histogram: 62 cuts and one bin for "not known"
TREES, LEAVES, RATE, MIN_LEAF, L2 = 300, 15, 0.05, 20, 5.0


# ---- boosted trees
@njit(cache=True)
def _grow(B, g, h, leaves, min_leaf, l2, nb):
    """One regression tree on binned inputs B (n, p; nb: not known), gradients g and weights h, best leaf first.
    -> feature (-1: a leaf), cut, side of the unknown (1 left), left, right, value; and each row's leaf."""
    n, p = B.shape
    m = 2 * leaves
    feat, cut, miss = np.full(m, -1), np.zeros(m, np.int64), np.zeros(m, np.int64)
    left, right, val = np.zeros(m, np.int64), np.zeros(m, np.int64), np.zeros(m)
    order, lo, hi = np.arange(n), np.zeros(m, np.int64), np.zeros(m, np.int64)
    gain, bf, bc, bm = np.full(m, -1.0), np.zeros(m, np.int64), np.zeros(m, np.int64), np.zeros(m, np.int64)
    hi[0], nodes, made = n, 1, 1
    todo = [0]
    while True:
        for q in todo:
            a, b = lo[q], hi[q]
            G = H = 0.0
            for i in range(a, b):
                G += g[order[i]]
                H += h[order[i]]
            val[q] = -G / (H + l2)
            if b - a < 2 * min_leaf:
                continue
            for f in range(p):
                sg, sh, sc = np.zeros(nb + 1), np.zeros(nb + 1), np.zeros(nb + 1)
                for i in range(a, b):
                    r = order[i]
                    k = B[r, f]
                    sg[k] += g[r]
                    sh[k] += h[r]
                    sc[k] += 1
                for side in range(2):                    # the unknown go right, then left
                    if side and sc[nb] == 0:
                        break
                    gl, hl, cl = (sg[nb], sh[nb], sc[nb]) if side else (0.0, 0.0, 0.0)
                    for k in range(nb - 1):
                        gl, hl, cl = gl + sg[k], hl + sh[k], cl + sc[k]
                        if cl < min_leaf:
                            continue
                        if b - a - cl < min_leaf:
                            break
                        w = gl * gl / (hl + l2) + (G - gl) ** 2 / (H - hl + l2) - G * G / (H + l2)
                        if w > gain[q]:
                            gain[q], bf[q], bc[q], bm[q] = w, f, k, side
        if made >= leaves:
            break
        q = int(np.argmax(np.where(feat[:nodes] < 0, gain[:nodes], -1.0)))
        if gain[q] <= 1e-9 or feat[q] >= 0:
            break
        f, k, side = bf[q], bc[q], bm[q]
        a, b = lo[q], hi[q]
        part = order[a:b].copy()
        go = np.array([(B[r, f] <= k) if B[r, f] != nb else side == 1 for r in part])
        c = a + int(go.sum())
        order[a:c], order[c:b] = part[go], part[~go]
        feat[q], cut[q], miss[q], left[q], right[q] = f, k, side, nodes, nodes + 1
        lo[nodes], hi[nodes], lo[nodes + 1], hi[nodes + 1] = a, c, c, b
        todo = [nodes, nodes + 1]
        nodes, made = nodes + 2, made + 1
    at = np.zeros(n, np.int64)
    for q in range(nodes):
        if feat[q] < 0:
            for i in range(lo[q], hi[q]):
                at[order[i]] = q
    return feat[:nodes], cut[:nodes], miss[:nodes], left[:nodes], right[:nodes], val[:nodes], at


@njit(cache=True)
def _walk(B, start, feat, cut, miss, left, right, val, nb):
    out = np.zeros(len(B))
    for t in range(len(start) - 1):
        o = start[t]
        for i in range(len(B)):
            q = o
            while feat[q] >= 0:
                k = B[i, feat[q]]
                q = o + (left[q] if ((k <= cut[q]) if k != nb else miss[q] == 1) else right[q])
            out[i] += val[q]
    return out


def _bins(X, cuts):
    B = np.empty(X.shape, np.int64)
    for f, c in enumerate(cuts):
        B[:, f] = np.where(np.isfinite(X[:, f]), np.searchsorted(c, X[:, f], side="left"), BINS)
    return B


def boost(X, y, w, trees=TREES, rate=RATE):
    """Boosted trees of y (weights w) on the inputs X (rows, columns; NaN: not known)."""
    X, y, w = np.asarray(X, float), np.asarray(y, float), np.asarray(w, float) / np.mean(w)
    cuts = [np.unique(np.nanquantile(x, np.linspace(0, 1, BINS + 1)[1:-1])) if np.isfinite(x).any() else np.zeros(1) for x in X.T]
    B, base = _bins(X, cuts), float(np.average(y, weights=w))
    p, parts, start = np.full(len(y), base), [], [0]
    for _ in range(trees):
        t = _grow(B, w * (p - y), w, LEAVES, MIN_LEAF, L2, BINS)
        p = p + rate * t[5][t[6]]
        parts.append(t[:6])
        start.append(start[-1] + len(t[0]))
    c = [np.concatenate(v) for v in zip(*parts)]
    return dict(base=base, start=np.array(start), feat=c[0], cut=c[1], miss=c[2], left=c[3], right=c[4], val=c[5] * rate,
                cuts=np.concatenate(cuts), ncut=np.array([len(q) for q in cuts]))


def boosted(m, X):
    """boost()'s estimate at the inputs X."""
    cuts = np.split(m["cuts"], np.cumsum(m["ncut"])[:-1])
    return m["base"] + _walk(_bins(np.asarray(X, float), cuts), m["start"], m["feat"], m["cut"], m["miss"], m["left"], m["right"], m["val"], BINS)


# ---- what is held of a stretch
def streamcat(comids):
    """SC's figures of each NHDPlus V2 flowline (NaN where there are none): asked of EPA's service (public domain) once, 250 a
    request, kept in STREAMCAT."""
    want = pd.to_numeric(pd.Series(np.asarray(comids)), errors="coerce")
    t = pd.read_csv(STREAMCAT).set_index("comid") if os.path.exists(STREAMCAT) else pd.DataFrame(columns=list(SC), dtype=float)
    new = sorted(set(want.dropna().astype("int64")) - set(t.index))
    if new:
        import netfetch, tempsites
        names, parts = ",".join(sorted({k.replace("catrp100", "").removesuffix("ws") for v in SC.values() for k in v})), []
        for i in range(0, len(new), 250):
            js = netfetch.fetch("GET", "https://api.epa.gov/StreamCat/streams/metrics", headers=tempsites.UA, tries=3, timeout=180,
                                params=dict(name=names, areaOfInterest="ws,catrp100", comid=",".join(map(str, new[i:i + 250])))).json()
            q = pd.DataFrame(js.get("items") or [{"comid": new[i]}]).set_index("comid")
            parts.append(pd.DataFrame({k: q.reindex(columns=v).sum(axis=1, min_count=1) for k, v in SC.items()}).reindex(new[i:i + 250]))
            if len(parts) == 20 or i + 250 >= len(new):          # (kept as it comes: Lexington's 60,000 take a while)
                t, parts = pd.concat([x for x in [t, *parts] if len(x)]).astype(float).round(4), []
                t.rename_axis("comid").to_csv(STREAMCAT + ".tmp")
                os.replace(STREAMCAT + ".tmp", STREAMCAT)
            time.sleep(0.5)
    return t.reindex(want).reset_index(drop=True)


def inputs(t):
    """COLS of each row of t, which has lat, lon, air (August, C), elev (m), da_km2, slope_pct, canopy, lake, carb, bfi, wet, lava,
    comid (of its own flowline, NaN where it has none that fits) and dam (does a dam of 25 ft or more stand above it?)."""
    import summerair
    num = lambda c: pd.to_numeric(t[c], errors="coerce").to_numpy(float)
    m, sc = summerair.months(num("lat"), num("lon")), streamcat(t["comid"])
    d = num("air") - m[:, 7]                 # (the months' normals are of a 4 km grid, August's of an 800 m one)
    x = dict(air=num("air"), july=m[:, 6] + d, year=m.mean(1) + d, winter=m[:, [0, 1, 11]].mean(1) + d, swing=m[:, 6] - m[:, 0], elev=num("elev"),
             size=np.log10(np.clip(num("da_km2"), 0.05, None)), slope=np.log(np.clip(num("slope_pct"), 0.05, None)), canopy=num("canopy"),
             lake=np.nan_to_num(num("lake")), carb=num("carb"), bfi=num("bfi"), wet=num("wet"), lava=num("lava"), dam=t["dam"].astype(float).to_numpy(),
             above=sc.elev_ws.to_numpy() - num("elev"), **{k: sc[k].to_numpy() for k in SC if k != "elev_ws"})
    x["dam_store"] = np.log(np.clip(np.nan_to_num(x["dam_store"]), 0.1, None))
    return pd.DataFrame(x)[COLS]


def line_guess(X, lat, lon):
    """The trees that guess LINE's figures of a stretch without a line of its own, from the rows of X (inputs()) that have them."""
    Z, out = _of_itself(X, lat, lon), {}
    for c in LINE:
        y = X[c].to_numpy(float)
        k = np.isfinite(y)
        if k.sum() >= 50:
            out[c] = boost(Z[k], y[k], np.ones(k.sum()))
    return out


def _of_itself(X, lat, lon):
    return np.c_[X[OWN].to_numpy(float), np.asarray(lat, float), np.asarray(lon, float)]


def with_line(X, lat, lon, trees):
    """X with LINE's figures guessed (line_guess) where they aren't known."""
    X, Z = X.copy(), None
    for c, m in trees.items():
        no = X[c].isna().to_numpy()
        if no.any():
            Z = _of_itself(X, lat, lon) if Z is None else Z
            X.loc[no, c] = boosted(m, Z[no])
    return X


# ---- the process
def _sq(a, b):
    return np.maximum((a * a).sum(1)[:, None] + (b * b).sum(1)[None] - 2 * a @ b.T, 0)


def _parts(h, a, P, b, Q):
    """The process's covariance between the rows (a, P) and (b, Q) in two parts: by what the stretches are, and by place (h: the
    settings; a: the inputs, scaled; P: miles east, miles north, size, height in km)."""
    s, l = h["s"].astype("f4"), h["l"].astype("f4")
    far = np.sqrt(_sq(P[:, :2], Q[:, :2]))
    near = h["sp"] * np.exp(-far / h["spl"] - np.abs(P[:, 2][:, None] - Q[:, 2][None]) / h["sps"] - np.abs(P[:, 3][:, None] - Q[:, 3][None]) / h["spe"])
    return 25 + (a * l) @ (b * l).T + h["rbf"] * np.exp(-_sq(a * s, b * s) / 2) + h["wide"] * np.exp(-far / h["wl"]), near


def _noise(h, t):
    return h["tau"] + h["th"] * t.hand.to_numpy(float) + (t.sigma_n2.fillna(4.0) / t.n).to_numpy(float)


_REST = ["rbf", "sp", "spl", "sps", "spe", "wide", "wl", "riv", "tau", "th"]


def settings(a, P, y, t, sample=SAMPLE, steps=STEPS, seed=1):
    """The process's settings with the highest marginal likelihood on a sample of the places (at most PER_RIVER a river; the
    western maps' first, whose rivers differ most), by its gradient."""
    from scipy.optimize import minimize
    i = np.random.default_rng(seed).permutation(len(t))
    i = i[pd.Series(i).groupby(t.river.to_numpy()[i]).cumcount().to_numpy() < PER_RIVER]
    west = t.lon.to_numpy()[i] < -100
    i = np.sort(np.r_[i[west], i[~west]][:sample] if west.sum() <= 0.7 * sample else np.r_[i[west][:int(0.7 * sample)], i[~west]][:sample])
    a, P, y, q = a[i].astype(float), P[i].astype(float), y[i] - y[i].mean(), t.iloc[i]
    n, p = a.shape
    d, dz, de = np.sqrt(_sq(P[:, :2], P[:, :2])), np.abs(P[:, 2][:, None] - P[:, 2][None]), np.abs(P[:, 3][:, None] - P[:, 3][None])
    same, hand = q.river.to_numpy()[:, None] == q.river.to_numpy()[None], q.hand.to_numpy(float)
    base = (q.sigma_n2.fillna(4.0) / q.n).to_numpy(float)

    def f(v):
        s, l = np.exp(v[:p]), np.exp(v[p:2 * p])
        rbf, sp, spl, sps, spe, wide, wl, riv, tau, th = np.exp(v[2 * p:])
        K1 = rbf * np.exp(-_sq(a * s, a * s) / 2)
        K2 = sp * np.exp(-d / spl - dz / sps - de / spe)
        K3 = wide * np.exp(-d / wl)
        K4 = riv * same * np.exp(-d / 15 - dz)         # (one river's places say less than as many of different rivers)
        K = 25 + (a * l) @ (a * l).T + K1 + K2 + K3 + K4
        K[np.diag_indices(n)] += tau + th * hand + base
        L = np.linalg.inv(np.linalg.cholesky(K))
        Ki = L.T @ L
        al = Ki @ y
        G = Ki - np.outer(al, al)
        W, g, h = G * K1, np.empty_like(v), lambda M: 0.5 * (G * M).sum()
        g[:p] = -s ** 2 * ((a * a * W.sum(1)[:, None]).sum(0) - (a * (W @ a)).sum(0))
        g[p:2 * p] = l ** 2 * (a * (G @ a)).sum(0)
        g[2 * p:] = [h(K1), h(K2), h(K2 * d / spl), h(K2 * dz / sps), h(K2 * de / spe), h(K3), h(K3 * d / wl), h(K4),
                     0.5 * tau * np.trace(G), 0.5 * th * (np.diag(G) * hand).sum()]
        small = 2.0 * np.exp(v[:2 * p])                # (an input that says nothing is drawn to nothing)
        g[:2 * p] += small
        return 0.5 * y @ al - np.log(np.diag(L)).sum() + small.sum(), g
    lo = [1e-3] * (2 * p) + [0.05, 0.02, 2, 0.1, 0.05, 0.02, 40, 0.02, 0.05, 0.01]
    hi = [3.0] * (2 * p) + [60, 20, 80, 5, 5, 20, 600, 20, 10, 10]
    v0 = np.log(np.r_[np.full(2 * p, 0.15), [4, 1.5, 15, 0.8, 0.5, 1, 120, 1, 1, 1]])
    v = np.exp(minimize(f, v0, jac=True, method="L-BFGS-B", bounds=list(zip(np.log(lo), np.log(hi))), options=dict(maxiter=steps)).x)
    return dict(s=v[:p], l=v[p:2 * p], **dict(zip(_REST, map(float, v[2 * p:]))))


def hold(Ki, r, group):
    """What the process misses at each place when its whole group is hidden (y less its guess), and that guess's variance, from the
    inverse of the full covariance: no fit a group."""
    al, e, v = Ki @ r, np.empty(len(r)), np.empty(len(r))
    o = np.argsort(group, kind="stable")
    for k in np.split(o, np.unique(np.asarray(group)[o], return_index=True)[1][1:]):
        c = np.linalg.inv(Ki[np.ix_(k, k)])
        e[k], v[k] = c @ al[k], np.diag(c)
    return e, v


def hold_at(h, Ki, r, group, a, P, A, Q, rows):
    """hold()'s guess, not at the places (a, P) but at the stretch each stands on as a card reads it (A, Q), for the rows asked: with
    the place's whole group hidden."""
    al, out, rows = Ki @ r, np.full(len(r), np.nan), np.asarray(rows, bool)
    o = np.argsort(group, kind="stable")
    parts = [(k, k[rows[k]]) for k in np.split(o, np.unique(np.asarray(group)[o], return_index=True)[1][1:]) if rows[k].any()]
    for i in range(0, len(parts), 200):
        some = parts[i:i + 200]
        k = np.concatenate([q for _, q in some])
        K, near = _parts(h, A[k], Q[k], a, P)
        K, n = (K + near).astype(float), 0
        for b, q in some:
            c = K[n:n + len(q)]
            n += len(q)
            c[:, b] = 0
            out[q] = c @ al - (c @ Ki[:, b]) @ np.linalg.solve(Ki[np.ix_(b, b)], al[b])
    return out


def _inverse(K, diag):
    """The inverse of the symmetric K + diag, in one matrix of memory (8,500 places: 0.6 GB)."""
    from scipy.linalg import lapack
    M = np.array(K, dtype=float, order="F")
    M[np.diag_indices(len(M))] += diag
    M, bad = lapack.dpotrf(M, lower=1, overwrite_a=1)
    if not bad:
        M, bad = lapack.dpotri(M, lower=1, overwrite_c=1)
    if bad:
        raise np.linalg.LinAlgError(f"the covariance of the places can't be inverted ({bad})")
    for i in range(0, len(M), 512):             # (it fills the lower half)
        k = slice(i, i + 512)
        M[k, i + 512:] = M[i + 512:, k].T
        q = M[k, k]
        M[k, k] = np.tril(q) + np.tril(q, -1).T
    return M


def _solve(h, a, P, r, t):
    """(the covariance's inverse, the noise added for places far off their neighbours' word)"""
    K = np.empty((len(a), len(a)), "f4")
    for i in range(0, len(a), 500):             # (one matrix in memory, not six)
        k = slice(i, i + 500)
        K[k] = sum(_parts(h, a[k], P[k], a, P))
    nz, more = _noise(h, t), np.zeros(len(t))
    for again in (True, False):
        Ki = None
        Ki = _inverse(K, nz + more)
        if again:
            e, v = hold(Ki, r, t.river.to_numpy())
            more = np.maximum(e ** 2 - ODD ** 2 * v, 0)
    return Ki, more


def _fence(g, b):
    return np.clip(g, b - FENCE, b + FENCE)


# ---- learning
def places():
    """Every map's places (PLACES, written by watertemp.py), one table: those in a lake or a hot spring left out."""
    out = []
    for m in AREAS:
        f = f"{os.path.dirname(RAW_ROOT)}/{m}/_shared/{PLACES}"
        if os.path.exists(f):
            out.append(pd.read_csv(f, low_memory=False).assign(map=m))
    if not out:
        raise SystemExit(f"no map has a {PLACES}: run watertemp.py with WATER_SUMMERS on for each map first")
    t = pd.concat(out, ignore_index=True)
    return t[~t.in_lake.astype(bool) & (t.wn <= 30) & t.n.gt(0)].reset_index(drop=True)


def rivers(t):
    """A number for the river of each place, over all maps: the same main line of NHDPlus, the same drawn stretch, a creek's name
    within NAME_M, or one thermometer under two names (SAME_M)."""
    import shapely
    up, xy = list(range(len(t))), shapely.points(t.x, t.y)

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for c in ("path", "sid"):
        for _, k in t[t[c].notna()].groupby(c if c == "path" else ["map", c]).groups.items():
            for i in k[1:]:
                up[top(i)] = top(k[0])
    w, tree = t.water.to_numpy(object), shapely.STRtree(xy)
    for far, ok in ((SAME_M, lambda i, j: True), (NAME_M, lambda i, j: isinstance(w[i], str) and w[i] == w[j])):
        for i, j in zip(*tree.query(xy, predicate="dwithin", distance=far)):
            if i < j and top(i) != top(j) and ok(i, j):
                up[top(i)] = top(j)
    return pd.factorize(np.array([top(i) for i in range(len(t))]))[0]


def _scaled(X, sc, area):
    """X in the model's units; what isn't known is the map's middle value (else all maps')."""
    X = X.fillna(sc["med"].reindex(np.asarray(area)).set_index(X.index)).fillna(sc["all"])
    return ((X.clip(sc["lo"], sc["hi"], axis=1) - sc["mu"]) / sc["sd"]).to_numpy("f4")


def _place(t):
    return np.c_[t.x / MILE, t.y / MILE, np.log10(np.clip(pd.to_numeric(t.da_km2, errors="coerce").fillna(10.0), 0.05, None)), t.elev / KM].astype("f4")


def _tree_weight(t):
    return 1 / (4.0 + t.sigma_n2.fillna(4.0) / t.n).to_numpy(float)


KINDS = {"under 3 sq mi": lambda x: x["size"] < 0.89, "3-30 sq mi": lambda x: x["size"].between(0.89, 1.89), "30-300 sq mi": lambda x: x["size"].between(1.89, 2.89),
         "over 300 sq mi": lambda x: x["size"] >= 2.89, "ground water 70 % of the flow or more": lambda x: x.bfi >= 0.7, "a lake just above": lambda x: x.lake >= 0.25,
         "open to the sun": lambda x: x.canopy < 30, "shaded": lambda x: x.canopy >= 70}
SIZES = 4                    # (the first four of KINDS)


def _holds(e, noise, scale=1.0):
    """The width (C, each way) that holds 8 of 10 misses e once the readings' own scatter (noise, a standard deviation) is taken out."""
    if len(e) < 15:
        return np.nan
    lo, hi = 0.01, 20.0
    for _ in range(40):
        w = (lo + hi) / 2
        lo, hi = (w, hi) if np.quantile(np.abs(e) / np.sqrt((w * scale) ** 2 + (1.2816 * noise) ** 2), 0.8) > 1 else (lo, w)
    return w


def _widths(e, noise, t, x):
    """The range's widths: by map (drawn to all maps' of its half of the country where it has few places), times a factor by size,
    times the root of one by kind."""
    west, by = t.lon.to_numpy() < -100, {}
    for m in t["map"].unique():
        k = (t["map"] == m).to_numpy()
        side = west == west[k].mean().round().astype(bool)
        c = (np.where(t.hand, 0.5, 1.0))[k].sum()
        w = _holds(e[k], noise[k])
        by[m] = float((np.nan_to_num(w) * c * np.isfinite(w) + 20 * _holds(e[side], noise[side])) / (c * np.isfinite(w) + 20))
    own = t["map"].map(by).to_numpy(float)
    f = {k: _holds(e[g(x).to_numpy()], noise[g(x).to_numpy()], own[g(x).to_numpy()]) for k, g in KINDS.items()}
    return by, {k: float(np.nan_to_num(np.clip(v, 0.7, 1.5) if i < SIZES else np.clip(v, 0.8, 2.0) ** 0.5, nan=1.0)) for i, (k, v) in enumerate(f.items())}


def _width(by, kinds, area, x):
    w = pd.Series(np.asarray(area)).map(by).to_numpy(float)
    for k, g in KINDS.items():
        w = np.where(g(x).to_numpy(), w * kinds[k], w)
    return w


def learn(t=None, write=True, log=print):
    """The model from all maps' places -> its dict (what MODEL holds). The hidden test's settings are learned on the other half of
    the rivers; the trees are held out in ten folds of whole rivers, or squares."""
    from watertemp import PART_GAIN
    t = places() if t is None else t.reset_index(drop=True)
    t["river"] = rivers(t)
    t["square"] = pd.factorize(pd.Series(list(zip((t.x // SQUARE).astype(int), (t.y // SQUARE).astype(int)))))[0]
    X = t[COLS].astype(float)
    guess = line_guess(X, t.lat, t.lon)
    X = with_line(X, t.lat, t.lon, guess)
    sc = dict(lo=X.quantile(0.003), hi=X.quantile(0.997), med=X.groupby(t["map"]).median(), all=X.median())
    c = X.fillna(sc["med"].reindex(t["map"]).set_index(X.index)).fillna(sc["all"]).clip(sc["lo"], sc["hi"], axis=1)
    sc.update(mu=c.mean(), sd=c.std().clip(lower=1e-6))
    a, P, y = _scaled(X, sc, t["map"]), _place(t), t.wn.to_numpy(float)
    # what is judged is what a card would say: the guess at the drawn stretch each place stands on, from what the card reads there
    if not set(AT) <= set(t):
        raise SystemExit(f"the maps' {PLACES} are of before 2026-12-30, without the drawn stretches: run watertemp.py for each map again")
    there = t[AT].set_axis([c[3:] for c in AT], axis=1).astype(float)
    stands = there[["size", "x", "y"]].notna().all(axis=1).to_numpy()
    Xs = with_line(there[COLS], t.lat, t.lon, guess).where(pd.Series(stands), X)
    As = _scaled(Xs, sc, t["map"])
    Ps = np.where(stands[:, None], np.c_[there.x / MILE, there.y / MILE, there["size"], there.elev / KM], P).astype("f4")
    xs = Xs.to_numpy()
    mean, w, x = float(y.mean()), _tree_weight(t), X.to_numpy()
    T, half, rng = time.time(), t.river.to_numpy() % 2, np.random.default_rng(5)
    got = {f"{k}_{g}": np.full(len(t), np.nan) for k in ("gp", "tree") for g in ("river", "square")} | {"gp_place": np.full(len(t), np.nan)}
    for one in (0, 1):
        me = half != one
        h = settings(a[~me], P[~me], y[~me], t[~me])
        Ki, _ = _solve(h, a, P, y - mean, t)
        for g in ("river", "square", "place"):
            got[f"gp_{g}"][me] = (mean + hold_at(h, Ki, y - mean, np.arange(len(t)) if g == "place" else t[g].to_numpy(), a, P, As, Ps, me))[me]
        log(f"  settings from half the rivers, the others hidden: {time.time() - T:.0f} s")
    for g in ("river", "square"):
        fold = rng.permutation(t[g].max() + 1)[t[g].to_numpy()] % 10
        for k in range(10):
            got[f"tree_{g}"][fold == k] = boosted(boost(x[fold != k], y[fold != k], w[fold != k]), xs[fold == k])
    model = {g: _fence(got[f"gp_{g}"], got[f"tree_{g}"]) for g in ("river", "square")}
    judge, share, table = t.judge.astype(bool).to_numpy() & t.own_river.notna().to_numpy(), {}, []
    for m in t["map"].unique():
        k = judge & (t["map"] == m).to_numpy()
        err = lambda s: [float(np.sqrt(np.average((s * model[g] + (1 - s) * t[f"own_{g}"].to_numpy(float) - y)[k] ** 2, weights=w[k]))) for g in model]
        s, now = 0.0, err(0.0) if k.sum() >= 15 else None
        for try_ in (0.5, 1.0) if now else ():
            new = err(try_)
            if all(b <= q * (1 - PART_GAIN) for b, q in zip(new, now)):
                s, now = try_, new
        share[m] = s
        miss = lambda v: float(np.mean(np.abs(v - y)[k]) * 1.8) if k.any() else np.nan
        mix = {g: s * model[g] + (1 - s) * t[f"own_{g}"].to_numpy(float) for g in model}
        table.append(dict(map=m, places=int(k.sum()), share=s, **{f"{n}_{g}": round(miss(v[g]), 2) for n, v in
                          (("own", {g: t[f"own_{g}"].to_numpy(float) for g in model}), ("model", model), ("taken", mix)) for g in model}))
    s = t["map"].map(share).to_numpy(float)
    e, noise = (y - s * model["river"] - (1 - s) * t.own_river.to_numpy(float)), np.sqrt((t.sigma_n2.fillna(4.0) / t.n).to_numpy(float))
    inside, wide = np.full(len(t), np.nan), None
    for one in (0, 1):                       # (each half of the rivers held to the widths of the other)
        k, q = judge & (half == one), judge & (half != one)
        wd = _width(*_widths(e[k], noise[k], t[k], Xs[k]), t["map"][q], Xs[q])
        inside[q] = np.abs(e[q]) <= np.sqrt(wd ** 2 + (1.2816 * noise[q]) ** 2)
    by, kinds = _widths(e[judge], noise[judge], t[judge], Xs[judge])
    # (a stretch with a thermometer near by on its own river: the same, with only the place itself hidden)
    near = judge & _beside(t, t, True)
    e2 = y - _fence(got["gp_place"], got["tree_river"])
    kinds["a thermometer near by on the river"] = float(np.clip(_holds(e2[near], noise[near], _width(by, kinds, t["map"][near], Xs[near])), 0.4, 1.0)) if near.sum() >= 15 else 1.0
    h = settings(a, P, y, t)
    Ki, more = _solve(h, a, P, y - mean, t)
    top, cover, far = _tops(t, x, y, w, Ki, mean, share, noise, _width(by, kinds, t["map"], Xs), xs, lambda rows, drop: hold_at(h, Ki, y - mean, drop, a, P, As, Ps, rows))
    kinds["above the highest thermometers of the map"] = far
    # what the 74 F mark reads: the same from the places alone whose readings may say so. (Taking off what the doubtful ones add
    # took 2 F from the New River, 78 F at 36 places. Each place hidden alone, 6,691: 531 marks 88 % right, not 469 at 90 %;
    # at 1,893 loggers 95 %, not 92 %.)
    may, sure = t.may_mark.astype(bool).to_numpy(), np.zeros(len(t))
    if may.any():
        sure[may] = _solve(h, a[may], P[may], (y - mean)[may], t[may])[0] @ (y - mean)[may]
    out = dict(area=np.array(t["map"], dtype="U20"), a=a, P=P, path=t.path.to_numpy(float), alpha=(Ki @ (y - mean)).astype("f8"), mean=mean, sure=sure,
               s=h["s"], l=h["l"], rest=np.array([h[k] for k in _REST]), lo=sc["lo"].to_numpy(), hi=sc["hi"].to_numpy(), mu=sc["mu"].to_numpy(), sd=sc["sd"].to_numpy(),
               med=sc["med"].to_numpy(), med_maps=np.array(sc["med"].index, dtype="U20"), all=sc["all"].to_numpy(),
               **{f"tree_{k}": v for k, v in boost(x, y, w).items()}, **{f"line_{c}_{k}": v for c, m in guess.items() for k, v in m.items()},
               record=json.dumps(dict(cols=COLS, share=share, top=top, cover=cover, test=table, width=by, kinds=kinds, inside=round(float(np.nanmean(inside)) * 100, 1),
                                      places=len(t), rivers=int(t.river.max() + 1), trusted_less=int((more > 0).sum()), learned=time.strftime("%Y-%m-%d"),
                                      stamp=hashlib.sha1(np.r_[y, a.ravel(), h["s"], h["l"], list(share.values()), list(top.values()), sure].astype("f4").tobytes()).hexdigest()[:16])))
    if write:
        np.savez_compressed(MODEL + ".tmp.npz", **out)
        os.replace(MODEL + ".tmp.npz", MODEL)
    log(f"  {len(t):,} places on {t.river.max() + 1:,} rivers; the range held {np.nanmean(inside) * 100:.0f} % of the hidden places; {time.time() - T:.0f} s")
    return dict(out, held=pd.DataFrame({**got, "inside": inside}, index=t.index).assign(river=t.river, model_river=model["river"], model_square=model["square"], e=e))


def _tops(t, x, y, w, Ki, mean, share, noise, width, xs, at):
    """What a map takes of the model above its highest thermometers: {map: share}, {map: [the height from which it goes over to it,
    the highest place's]} (m), and how much wider the range is there. xs, at: the drawn stretches, and the process's guess at those of
    the rows asked with a group hidden (hold_at)."""
    from watertemp import PART_GAIN
    top, cover, e_, n_, w_ = {}, {}, [], [], []
    for m in share:
        me = (t["map"] == m).to_numpy()
        cover[m] = [round(float(v), 1) for v in np.quantile(t.elev[me], [COVER, 1.0])]
        judge, own, new = me & t.judge.astype(bool).to_numpy(), {}, {}
        for u, k in HIGH.items():
            hid = judge & (t.elev > np.quantile(t.elev[judge], u)).to_numpy() & t[k].notna().to_numpy() if judge.any() and k in t else judge & False
            if hid.sum() < HIGH_MIN:
                break
            drop = me & np.isin(t.river, t.river[hid])
            g = mean + at(hid, np.where(drop, -1, np.arange(len(t))))[hid]
            new[u] = hid, _fence(g, boosted(boost(x[~drop], y[~drop], w[~drop]), xs[hid]))
            own[u] = t[k].to_numpy(float)[hid]
        if len(new) < len(HIGH):
            top[m] = min(share[m], 0.5)
            continue
        err = lambda s: [float(np.sqrt(np.average((s * v + (1 - s) * own[u] - y[hid]) ** 2, weights=w[hid]))) for u, (hid, v) in new.items()]
        s, now = 0.0, err(0.0)
        for try_ in (0.5, 1.0):
            if all(b <= q * (1 - PART_GAIN) for b, q in zip(err(try_), now)):
                s, now = try_, err(try_)
        top[m] = min(s, share[m])
        u, (hid, v) = list(new.items())[-1]
        e_.append(y[hid] - top[m] * v - (1 - top[m]) * own[u]), n_.append(noise[hid]), w_.append(width[hid])
    far = _holds(np.concatenate(e_), np.concatenate(n_), np.concatenate(w_)) if e_ else np.nan
    return top, cover, float(np.clip(np.nan_to_num(far, nan=1.25), 1.0, 2.0))


def _beside(t, sites, itself=False):
    """Does a thermometer stand on the same river (NHDPlus's main line) within NEAR_M of each row of t? itself: not counting its own."""
    import shapely
    out, P = np.zeros(len(t), bool), shapely.points(sites.x, sites.y)
    i, j = shapely.STRtree(P).query(shapely.points(t.x.fillna(-1e8), t.y.fillna(-1e8)), predicate="dwithin", distance=NEAR_M)
    k = (t.path.to_numpy(float)[i] == sites.path.to_numpy(float)[j]) & ((i != j) | (not itself))
    out[i[k]] = True
    return out


# ---- the estimate
_kept = {}


def model():
    """What learn() wrote, or None (then every map keeps to its own fit)."""
    if MODEL not in _kept:
        if not os.path.exists(MODEL):
            print(f"NOTE: WATER_REGIONAL is on and there is no {MODEL}: the map keeps to its own fit (python regionaltemp.py learn)")
            return None
        with np.load(MODEL) as z:
            m = {k: z[k] for k in z.files}
        m["record"] = json.loads(str(m["record"]))
        if m["record"]["cols"] != COLS:
            raise SystemExit(f"{MODEL} was learned on other inputs: python regionaltemp.py learn")
        _kept[MODEL] = m
    return _kept[MODEL]


def share(area):
    """How much of the estimate the model is on this map (0, a half, 1), by its hidden test."""
    m = model()
    return float(m["record"]["share"].get(area, 0.0)) if m else 0.0


def estimate(t, area, X=None):
    """The model's water temperature (C, a normal summer) of each row of t (inputs()'s columns, and x, y in CONUS Albers metres, path):
    est; mark, the one the 74 F mark reads; width, C each way that hold 8 of 10; share, how much of the reach's estimate it is. X: inputs(t), where the caller has it."""
    m = model()
    X = (inputs(t) if X is None else X).reset_index(drop=True)
    t = t.reset_index(drop=True)
    X = with_line(X, t.lat, t.lon, {c: {k[len(c) + 6:]: v for k, v in m.items() if k.startswith(f"line_{c}_")} for c in LINE if f"line_{c}_feat" in m})
    cols = lambda k: pd.Series(m[k], index=COLS)
    sc = dict(lo=cols("lo"), hi=cols("hi"), mu=cols("mu"), sd=cols("sd"), all=cols("all"), med=pd.DataFrame(m["med"], index=m["med_maps"], columns=COLS))
    a, P, h = _scaled(X, sc, [area] * len(t)), _place(t), dict(s=m["s"], l=m["l"], **dict(zip(_REST, m["rest"])))
    g, sure = np.empty(len(t)), np.empty(len(t))
    for i in range(0, len(t), 500):          # (0.2 GB at a time)
        k = slice(i, i + 500)
        K, near = _parts(h, a[k], P[k], m["a"], m["P"])
        K += near
        g[k], sure[k] = K @ m["alpha"], K @ m["sure"]
    b, g = boosted({k[5:]: v for k, v in m.items() if k.startswith("tree_")}, X.to_numpy(float)), g + m["mean"]
    sure += m["mean"]
    rec, ok = m["record"], np.isfinite(P).all(1)
    w = _width(rec["width"], rec["kinds"], [area] * len(t), X)
    beside = _beside(t, pd.DataFrame(dict(x=m["P"][:, 0] * MILE, y=m["P"][:, 1] * MILE, path=m["path"])))
    w = np.where(beside, w * rec["kinds"]["a thermometer near by on the river"], w)
    nan = lambda v: np.where(ok, v, np.nan)
    whole = rec["share"].get(area, 0.0)
    lo, hi = rec["cover"].get(area, [np.inf, np.inf])
    up = np.clip((P[:, 3] * KM - lo) / max(hi - lo, 1.0), 0, 1) if np.isfinite(hi) else np.zeros(len(t))
    w = w * (1 + up * (rec["kinds"]["above the highest thermometers of the map"] - 1))
    return pd.DataFrame(dict(est=nan(_fence(g, b)), mark=nan(_fence(np.fmin(g, sure), b)), width=nan(w),
                             share=nan(whole + up * (rec["top"].get(area, whole) - whole))))


if __name__ == "__main__":
    if sys.argv[1:] != ["learn"]:
        raise SystemExit(__doc__)
    r = json.loads(learn()["record"])
    print(pd.DataFrame(r["test"]).to_string(index=False))
    print("above the highest thermometers:", r["top"], "from, to (m):", r["cover"])
    print("the range, F each way:", {k: round(v * 1.8, 1) for k, v in r["width"].items()}, {k: round(v, 2) for k, v in r["kinds"].items()})
