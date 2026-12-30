"""Fits how big each kind runs (scripts/troutkinds.size; the "size" part of data/trout_kinds.json) and tests it: on creeks held back, on a
state held back, the usual range, the big fish. The bar, set before: within 1.5 inches on 8 of 10 creeks held back; else the map says "size
not known". A kind whose estimate also holds on every state held back is told in its whole region; one that holds on creeks held back alone
is told only in the states whose own creeks (8 or more) it was tested on.

    python tools/trout_kinds/size.py <samples.pkl> [<weights.pkl>] [--save]

The samples: one row a survey, creek and kind on the reach it was made on (mean4: the average length in inches of its fish of 4 inches and
longer, from their lengths, or from their weights by the curve in the notes; n4: how many; p90; state; creek; the reach's columns)."""
import json, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
os.environ.setdefault("AREA", "lexington_va")
import troutkinds as K

WEST = ("WY", "ID", "OR", "WA", "CA", "MT")
BAR_IN, BAR = 1.5, 0.8


def fit(d):
    A = K.size_columns(d)
    s = d.groupby("creek").n4.transform("sum")
    w = (d.f / s * np.minimum(s, 60) / 60).to_numpy(float)
    P = np.eye(A.shape[1])
    P[0, 0] = 0
    m = {"w": np.linalg.solve((A * w[:, None]).T @ A + P, (A * w[:, None]).T @ d.mean4.to_numpy(float))}
    m["from"], m["to"] = np.quantile(A, 0.01, axis=0), np.quantile(A, 0.99, axis=0)
    m["range"] = (1, 1)
    return m


def creeks(d, p):
    g = d.assign(wm=d.mean4 * d.f, wp=p * d.f).groupby("creek").agg(f=("f", "sum"), n=("n4", "sum"), wm=("wm", "sum"), wp=("wp", "sum"), state=("state", "first"))
    g = g[g.n >= 8]
    return pd.DataFrame({"m": g.wm / g.f, "p": g.wp / g.f, "state": g.state})


def main(path, save, stocked=None):
    Z = pd.read_pickle(path)
    Z["f"] = Z.n4.clip(upper=60)
    out = {}
    for west in (False, True):
        for k in K.KINDS:
            d = Z[Z.kind.eq(k) & Z.state.isin(WEST).eq(west)].reset_index(drop=True)
            region, n = "Rockies" if west else "East", d.creek.nunique()       # (the West's samples are Wyoming's and Idaho's)
            if n < 12:
                print(region, k, "creeks", n, ": size not known")
                continue
            rng = np.random.default_rng(7)
            fold = d.creek.map(dict(zip(rng.permutation(d.creek.unique()), np.arange(n) % 10)))
            p = np.full(len(d), np.nan)
            for i in range(10):
                p[fold.eq(i)] = K.size(d[fold.eq(i)], fit(d[fold.ne(i)]))[:, 0]
            g = creeks(d, p)
            ok, off = ((g.p - g.m).abs() <= BAR_IN).mean(), (g.p - g.m).abs().mean()
            lo, hi = np.quantile(g.m / g.p, [0.1, 0.9])
            held = {}
            for s in d.state.unique():
                a, b = d[d.state.ne(s)], d[d.state.eq(s)]
                if a.creek.nunique() >= 12:
                    q = creeks(b, K.size(b, fit(a))[:, 0])
                    if len(q) >= 3:
                        held[s] = (round(float(((q.p - q.m).abs() <= BAR_IN).mean()), 2), len(q))
            own = {s: (round(float(((q.p - q.m).abs() <= BAR_IN).mean()), 2), len(q)) for s, q in g.groupby("state")}
            states = "all" if held and all(v >= BAR for v, _ in held.values()) else [s for s, (v, c) in own.items() if c >= 8 and v >= BAR]
            passed = ok >= BAR and bool(states)
            m = fit(d)
            b = d[d.p90.notna() & d.n4.ge(10)]
            good = None
            if len(b) >= 10:
                ratio = float((b.p90 / b.mean4).median())
                hit = ((K.size(b, m)[:, 0] * ratio - b.p90).abs() <= 2).mean()
                good = round(ratio, 2) if hit >= BAR else None
                print("   a good fish: x", round(ratio, 2), "within 2 in on", f"{hit:.0%}", "of", len(b), "surveys")
            print(region, k, "creeks", len(g), f"off {off:.2f} in, within {BAR_IN} in {ok:.0%}; a state held back {held}; range x{lo:.2f}-{hi:.2f};", f"each state's own creeks {own}:", f"told in {states}" if passed else "size not known")
            if passed:
                out.setdefault(region, {})[k] = {"w": [round(float(x), 4) for x in m["w"]], "from": [round(float(x), 3) for x in m["from"]], "to": [round(float(x), 3) for x in m["to"]],
                                                 "range": [round(float(lo), 3), round(float(hi), 3)], "good": good, "creeks": int(n), "states": states}
    if stocked:                                      # stocked trout weighed in a state's own surveys: the middle sample's average, and 8 of 10 samples'
        s = pd.read_pickle(stocked)
        s = s[s.dom & s.n.gt(0) & s.w.gt(0)]
        P = {"brook": (-5.186, 3.103), "brown": (-4.867, 2.960), "rainbow": (-5.023, 3.024)}          # the standard weights (g, mm)
        s = s[s.kind.isin(list(P))]
        s["inch"] = [10 ** ((np.log10(w * 1000 / n) - P[k][0]) / P[k][1]) / 25.4 for k, w, n in zip(s.kind, s.w, s.n)]
        out["stocked"] = {st: [round(float(x), 1) for x in q.inch.quantile([0.5, 0.1, 0.9])] for st, q in s.groupby("state") if len(q) >= 100}
        print("stocked trout measured in surveys:", out["stocked"], s.groupby(["state", "kind"]).inch.agg(["size", "median"]).round(1).to_dict("index"))
    if save:
        a = json.load(open(K.MODEL)) if os.path.exists(K.MODEL) else {}
        a["size"] = out
        json.dump(a, open(K.MODEL, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], "--save" in sys.argv, next((x for x in sys.argv[2:] if x.endswith(".pkl")), None))
