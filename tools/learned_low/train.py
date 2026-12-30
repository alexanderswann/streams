"""Grow the trees of scripts/learned_low.npz from places.csv.gz: every place USGS or a state's crews measured on the maps, with what the build
holds of its stretch (places.py writes it).
    <a Python with scikit-learn> train.py <places.csv.gz> <learned_low.npz>
Also writes check.npz beside this file. Each place's river is hidden once (ten parts, a river whole in one) to say how far
off the figure is there: place_hidden in the .npz, which each map's own gate reads; place_square the same with its 25-mile
square hidden (handflow.py's own squares). scikit-learn is needed here only, never
by a build."""
import os, re, sys
import numpy as np, pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
sys.path.insert(0, os.environ.get("LEARNEDLOW", f"{os.path.dirname(os.path.realpath(__file__))}/../../scripts"))
import learnedlow as L

TREES, LEAF, SHARE, PARTS, SEEDS = 150, 3, 0.4, 10, 3
OVER = (0.05, 15.0, 1.5, 0.02, 150.0)       # learnedlow.near(): as in the first test (2026-12-29, 1,733 places), not fitted again


def rivers(d):
    """A number per place for its river: one NHDPlus river line, or one creek name within 40 miles"""
    core = [re.sub(r"[^A-Z ]", "", re.split(r"\b(AT|NEAR|NR|ABOVE|ABV|BELOW|BLW|BL|AB|A)\b", str(s).upper())[0]).strip() for s in d.name]
    up = list(range(len(d)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for by in (d.path.where(d.path.notna(), -1.0 - np.arange(len(d))), d.site):
        for v in pd.Series(np.arange(len(d))).groupby(by.to_numpy()).indices.values():
            for j in v[1:]:
                up[top(j)] = top(v[0])
    xy = np.column_stack([d.lat, d.lon * np.cos(np.radians(d.lat))]) * 69.0
    for v in pd.Series(np.arange(len(d))).groupby(core).indices.items():
        if len(v[0]) > 2:
            for a, i in enumerate(v[1]):
                for j in v[1][:a]:
                    if np.hypot(*(xy[i] - xy[j])) < 40:
                        up[top(i)] = top(j)
    return np.array([top(i) for i in range(len(d))])


def squares(d, side=40234.0):
    """A number per place for its 25-mile square: handflow.hidden()'s, on each map its own; two maps' that share a place are one"""
    up = list(range(len(d)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for by in (d["map"] + (d.x // side).astype(int).astype(str) + "_" + (d.y // side).astype(int).astype(str), d.site):
        for v in pd.Series(np.arange(len(d))).groupby(by.to_numpy()).indices.values():
            for j in v[1:]:
                up[top(j)] = top(v[0])
    return np.array([top(i) for i in range(len(d))])


def grow(x, y, w, seed):
    return ExtraTreesRegressor(TREES, min_samples_leaf=LEAF, max_features=SHARE, n_jobs=2, random_state=seed).fit(x, y, w)


def packed(f, which):
    feat, cut, right, first, n = [], [], [], [], 0
    for e in f.estimators_:
        t = e.tree_
        leaf = t.children_left < 0
        assert (t.children_left[~leaf] == np.flatnonzero(~leaf) + 1).all()
        c = t.threshold.astype("f4")
        c = np.where(c.astype(float) > t.threshold, np.nextafter(c, np.float32(-np.inf)), c)      # the largest float32 not over it: the same side for every float32
        first.append(n)
        feat.append(np.where(leaf, -1, t.feature).astype("i1"))
        cut.append(np.where(leaf, t.value[:, 0, 0], c).astype("f4"))
        right.append(np.where(leaf, 0, t.children_right).astype("u2"))
        n += t.node_count
    return {f"{which}_feat": np.concatenate(feat), f"{which}_cut": np.concatenate(cut), f"{which}_right": np.concatenate(right), f"{which}_first": np.array(first, "i4")}


def main(table, out):
    d = pd.read_csv(table, dtype={"site": str}, low_memory=False)
    x = d[L.NAMES].to_numpy("f4")
    km2, model = x[:, 0].astype(float), x[:, L.NAMES.index("model")].astype(float)
    y = np.log(np.maximum(np.exp(d.est), L.FLOOR)).to_numpy(float) - d.ln_ka.to_numpy(float)          # cfs a km2 of the place's own drainage
    by = np.clip(y - model, -3, 3)
    w = np.where(d.kind.eq("gauge"), 1.0, np.clip(d.n / 8, 0.15, 0.8)) / d.groupby("site").site.transform("size")      # (a site on two maps counts once)
    # what the trees left over at the other places
    xy = np.column_stack([d.lon * np.cos(np.radians(d.lat)), d.lat]) * 69.0
    far = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
    a, mi, size, b, wide = OVER
    cov = a * np.exp(-far / mi - np.abs(km2[:, None] - km2[None]) / size) + b * np.exp(-far / wide)
    rough = np.where(d.kind.eq("gauge"), 0.06, 0.25) / w

    def hide(g):
        """Per place the figure of the trees alone, and of what is told, neither having seen its group g."""
        hid, g = np.zeros(len(d)), pd.factorize(g)[0]
        for s in range(SEEDS):
            part = np.random.default_rng(s).permutation(g.max() + 1)[g] % PARTS
            for k in range(PARTS):
                a, b = part != k, part == k
                hid[b] += 0.5 * (grow(x[a], y[a], w[a], s).predict(x[b]) + model[b] + grow(x[a], by[a], w[a], s).predict(x[b])) / SEEDS
        over = np.clip(y - hid, -2, 2)
        part, add = np.random.default_rng(0).permutation(g.max() + 1)[g] % (2 * PARTS), np.zeros(len(d))
        for k in range(2 * PARTS):
            u, v = part != k, part == k
            add[v] = cov[np.ix_(v, u)] @ np.linalg.solve(cov[np.ix_(u, u)] + np.diag(rough[u]), over[u])
        return hid, hid + add
    off = lambda h: f"x{np.exp(np.median(np.abs(h - y))):.2f}"
    square = hide(squares(d))[1]
    g = rivers(d)
    trees, hid = hide(g)
    over = np.clip(y - trees, -2, 2)
    print(f"{len(d):,} places, {len(set(g)):,} rivers; each river hidden: typically {off(hid)} off (the trees alone {off(trees)}, the model {off(model)}); each 25-mile square hidden: {off(square)}")
    flow, times = grow(x, y, w, 0), grow(x, by, w, 0)
    t = {**packed(flow, "flow"), **packed(times, "times")}
    # what scikit-learn itself says on 300 places and 300 made-up stretches, for tests/test_learned_low.py
    rng = np.random.default_rng(1)
    z = np.vstack([x[rng.choice(len(x), 300, replace=False)], np.column_stack([rng.permutation(x[:, i])[:300] for i in range(x.shape[1])])]).astype("f4")
    np.savez_compressed(f"{os.path.dirname(os.path.realpath(__file__))}/check.npz", x=z, flow=flow.predict(z), times=times.predict(z))
    t.update(over=np.array(OVER, "f4"), over_place=d[["lat", "lon", "ln_km2"]].to_numpy("f4"), over_w=np.linalg.solve(cov + np.diag(rough), over).astype("f4"))
    d["hidden"], d["square"] = hid + d.ln_ka, square + d.ln_ka
    one = d.drop_duplicates(["map", "site"])
    np.savez_compressed(out, names=np.array(L.NAMES), place=(one["map"] + ":" + one.site).to_numpy("U64"), place_hidden=one.hidden.to_numpy("f4"),
                        place_square=one.square.to_numpy("f4"), **t)
    print(f"{os.path.getsize(out) / 1e6:.1f} MB, {len(t['flow_feat']) + len(t['times_feat']):,} nodes")
    return d.assign(river=g)


if __name__ == "__main__":
    main(*sys.argv[1:3])
