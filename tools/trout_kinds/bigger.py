"""What the score "Bigger" reads from counts and measured trout (scripts/troutkinds.bigger_score; "bigger" in data/trout_kinds.json), and its tests.

    python tools/trout_kinds/bigger.py <folder of tables> <size samples.pkl> [--save]

own, hidden  how often a survey found browns or rainbows (or cutthroats, in the Rockies) by the chances of the kinds together, one creek one vote:
             on creeks with a record of their own (the surveys after it), and on creeks whose whole basin was hidden (open surveys)
broke        the maps on whose own creeks "likely" (2 of 3) didn't hold: no score of the "likely" band there without a kind that is likely by itself
grows        the average length (fish of 4 in and longer) by the creek's drainage: inches at 1 sq mi, more for each ten times the drainage, up to 10^x
sizes        the average length as a share of the creeks measured: a tenth of them run under 6.2 in, half under 7.3, nine tenths under 9.7
allowance    how far an earlier measurement moves the size told for the creek, by the fish measured, as it told of a later year's
Tests, the bars set before (notes, round 3): the later year of creeks measured twice (B1) and creeks whose sizes and basin are hidden (B2),
pairs of creeks an inch or more apart, against today's fish score; half the basins chose the allowance, the other half is read alone."""
import json, os, sys, zlib
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit
import troutkinds as K


def rising(x, y, w):
    """y made to rise with x (pooled neighbours): the points of the curve."""
    i = np.argsort(x)
    b = [[x[j] * w[j], y[j] * w[j], w[j]] for j in i]
    out = []
    for q in b:
        out.append(q)
        while len(out) > 1 and out[-2][1] / out[-2][2] >= out[-1][1] / out[-1][2]:
            c = out.pop()
            out[-1] = [m + n for m, n in zip(out[-1], c)]
    return [round(float(q[0] / q[2]), 3) for q in out], [round(float(q[1] / q[2]), 3) for q in out]


def counted(d, u, found):
    """The chances u of the visits d against what was found, one creek one vote in each step of 0.05: a rising curve."""
    q = d.assign(u=u, f=found, b=np.minimum((np.asarray(u) * 20).astype(int), 19)).groupby(["b", "area", "creek"])[["u", "f"]].mean().reset_index()
    g = q.groupby("b").agg(u=("u", "mean"), f=("f", "mean"), n=("f", "size"))
    x, y = rising(g.u.to_numpy(), g.f.to_numpy(), g.n.to_numpy(float))
    return [[0.0, *x, 1.0], [0.0, *y, y[-1]]]


def right(c, s, least=1.0):
    """Of the pairs of creeks on one map whose trout run an inch or more apart (0 where a survey found none of these), how many the score has right."""
    s, n, k = np.asarray(s, float), 0, 0.0
    for _, i in c.groupby("area").indices.items():
        z, x = c.z.to_numpy()[i], np.round(s[i], 6)
        a, b = np.triu_indices(len(i), 1)
        m = np.abs(z[a] - z[b]) >= least
        r = np.sign(z[a] - z[b])[m] * np.sign(x[a] - x[b])[m]
        k, n = k + (r > 0).sum() + 0.5 * (r == 0).sum(), n + int(m.sum())
    return round(float(k / max(n, 1)), 3), n


def main(folder, sizes, save=False):
    model = json.load(open(K.MODEL))
    Z = pd.read_pickle(sizes)
    Z = Z[Z.mean4.notna() & Z.n4.ge(1)]
    out, G = {"allowance": K.BIG["allowance"], "heat": K.BIG["heat"], "most": K.BIG["most"]}, {}
    for reg, areas in fit.REGIONS.items():
        kinds = K.bigger_kinds(reg)
        P = {k: pd.read_pickle(f"{folder}/pred_{reg}_{k}.pkl") for k in kinds if os.path.exists(f"{folder}/pred_{reg}_{k}.pkl")}
        if not P:
            continue
        d = None
        for k, q in P.items():
            q = q[["area", "e", "sid", "creek", "year", "v", "p0", "p1", "had", "tell", "open", "fish"] if d is None else ["area", "e", "v", "p0", "p1", "had", "tell"]].rename(columns={c: f"{c}_{k}" for c in ("v", "p0", "p1", "had", "tell")})
            d = q if d is None else d.merge(q, on=["area", "e"])
        ks = list(P)
        some = lambda c: 1 - np.prod([1 - d[f"{c}_{k}"].to_numpy(float) for k in ks], axis=0)
        d["either"], d["had"], d["tell"] = d[[f"v_{k}" for k in ks]].max(axis=1), d[[f"had_{k}" for k in ks]].any(axis=1), d[[f"tell_{k}" for k in ks]].all(axis=1)
        d["u0"], d["u1"] = some("p0"), some("p1")
        a, h = d[d.had & d.tell], d[d.open]
        m = out[reg] = {}
        for n, q, u in (("own", a, "u1"), ("hidden", h, "u0")):
            if q.creek.nunique() >= 60 and 0 < q.either.mean() < 1:
                m[n] = counted(q, q[u], q.either)
        # a map whose own creeks break "likely" by more than chance
        from scipy.stats import binom
        m["broke"] = []
        for x, q in a[np.interp(a.u1, *m["own"]) >= 2 / 3].groupby("area") if "own" in m else ():
            v = q.groupby("creek").either.mean()
            if len(v) >= 20 and v.mean() < 2 / 3 and binom.cdf(np.floor(v.sum()), len(v), 2 / 3) < 0.05:
                m["broke"].append(x)
            print(f"   {reg} {x}: browns or rainbows likely by the chances together: found on {v.mean():.0%} of {len(v)} creeks" + (" -> not told there" if x in m["broke"] else ""))
        R = pd.concat([v["reach"].reset_index(drop=True).assign(area=a_) for a_, v in fit.load(folder, areas).items()]).drop_duplicates("sid").set_index("sid")
        z = Z[Z.kind.isin(kinds) & Z.sid.isin(R.index)]
        if z.sid.nunique() >= 30:
            r = R.loc[z.sid]
            sq = np.where(np.isfinite(K._num(r, "area_full_km2")), K._num(r, "area_full_km2"), K._num(r, "area_km2")) / 2.59
            z = z.assign(map=r.area.to_numpy(), cr=r.creek.to_numpy(), basin=(r.area + "|" + r.drainage.astype(str)).to_numpy(), sq=np.log10(np.clip(sq, 0.3, None)), yr=pd.to_numeric(z.day.astype(str).str[:4], errors="coerce").to_numpy())
            w = z.n4.clip(upper=60)
            c = z.assign(w=w, wm=w * z.mean4).groupby(["map", "cr", "kind"]).agg(wm=("wm", "sum"), w=("w", "sum"), n=("n4", "sum"), sq=("sq", "median")).reset_index()
            c = c.assign(m=c.wm / c.w)[c.n >= 5]
            top = 2.6 if reg == "East" else 2.0
            x, v = np.clip(c.sq.to_numpy(), -0.5, top), np.minimum(c.n.to_numpy(float), 60) ** 0.5
            up, lo = np.polyfit(x, c.m.to_numpy(), 1, w=v)
            m["grows"] = [round(float(lo), 2), round(float(up), 2), top]
            print(f"{reg}: {len(c)} creeks and kinds measured: {lo:.1f} in at 1 sq mi, {up:+.1f} for ten times the drainage, up to {10 ** top:.0f} sq mi")
            if reg == "East":
                qs = [0.02, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]
                out["sizes"] = [[round(float(t), 2) for t in c.m.quantile(qs)] + [15.0], [0.0] + qs[1:] + [1.0]]
                print("   sizes", out["sizes"])
            G[reg] = (z, d, R)
        print(reg, m)
    model["bigger"] = out
    z, d, R = G["East"]
    half = lambda b: zlib.crc32(("half" + b).encode()) % 2
    # B1: measured in two or more years
    y = []
    for (a_, c_), g in z.groupby(["map", "cr"]):
        n = g.groupby("yr").n4.sum()
        if len(n) >= 2 and n.iloc[-1] >= 10:
            l, e = g[g.yr.eq(n.index[-1])], g[g.yr.eq(n.index[-2])]
            mean = lambda q: np.average(q.mean4, weights=q.n4)
            y.append((a_, c_, l.sid.iloc[0], mean(l), mean(e), float(e.n4.sum()), half(g.basin.iloc[0])))
    D = pd.DataFrame(y, columns=["area", "creek", "sid", "z", "m0", "n0", "half"])
    er = lambda q, g, h: float(np.sqrt(np.mean((K.bigger_inches(R.loc[q.sid].reset_index(), "East", {**model, "bigger": {**out, "allowance": [g, h]}},
                                                 {(s, "brown"): (m, 0, 0, n) for s, m, n in zip(q.sid, q.m0, q.n0)})[0] - q.z) ** 2)))
    A, B = (D[D.half.eq(i)].drop_duplicates("sid") for i in (0, 1))
    # (of those within 1 % of the best, the one that trusts the measurement most)
    got = [(er(A, g, h), g, h) for g in (1.0, 1.1, 1.2, 1.3, 1.5, 1.8) for h in (3, 5, 8, 12, 20, 30, 45)]
    best = min((q for q in got if q[0] <= 1.01 * min(got)[0]), key=lambda q: q[1] + q[2] / 50)
    out["allowance"] = [best[1], float(best[2])]
    print(f"allowance {out['allowance']}: a later year's average off {best[0]:.2f} in on the half that chose it ({len(A)} creeks), {er(B, *best[1:]):.2f} on the other ({len(B)}); by the drainage alone {er(B, 1.0, 1e9):.2f}, by the earlier year alone {er(B, 1.0, 1e-9):.2f}")
    med = d.groupby("sid")[[c for c in d if c[:3] in ("p0_", "p1_")] + ["fish", "had"]].median()
    def score(q, p, sizes_=None):
        t = med.loc[q.sid]
        return K.bigger_score(R.loc[q.sid].reset_index(), {k: t[f"{p}_{k}"].to_numpy() for k in ("brown", "rainbow")}, "East", model, own=np.full(len(q), p == "p1"), sizes_=sizes_)
    D = D[D.sid.isin(med.index)].reset_index(drop=True)
    for n, q in (("all", D), ("the other half", D[D.half.eq(1)].reset_index(drop=True))):
        f = med.fish.reindex(q.sid).to_numpy()
        b = score(q, "p1", {(s, "brown"): (m, 0, 0, n_) for s, m, n_ in zip(q.sid, q.m0, q.n0)})
        print(f"B1 {n}: {len(q)} creeks, pairs an inch apart in the later year right: fish score {right(q, f)}, Bigger {right(q, b)}, without the earlier year's size {right(q, score(q, 'p1'))[0]}")
    # B2: the basin and the sizes hidden; 0 in where open surveys found neither
    o = d[d.open & d.either.eq(0)].groupby(["area", "creek"]).agg(sid=("sid", "first")).assign(z=0.0)
    o = o[~o.index.isin(d[d.either.eq(1)].groupby(["area", "creek"]).size().index)].reset_index()
    w = z[z.sid.isin(med.index)].assign(w=lambda q: q.n4.clip(upper=60)).assign(wm=lambda q: q.w * q.mean4).groupby(["map", "cr"]).agg(sid=("sid", "first"), wm=("wm", "sum"), w=("w", "sum"), n=("n4", "sum")).reset_index()
    w = w[w.n >= 5].assign(z=lambda q: q.wm / q.w).rename(columns={"map": "area", "cr": "creek"})
    C = pd.concat([o, w[["area", "creek", "sid", "z"]]], ignore_index=True)
    C["half"] = [half(f"{a_}|{b_}") for a_, b_ in zip(C.area, R.drainage.astype(str).reindex(C.sid))]
    for n, q in (("all", C), ("the other half", C[C.half.eq(1)].reset_index(drop=True))):
        print(f"B2 {n}: {len(q)} creeks, {int(q.z.gt(0).sum())} measured: fish score {right(q, med.fish.reindex(q.sid))}, Bigger {right(q, score(q, 'p0'))}")
    # A4: how often a survey found browns or rainbows by the score's band
    for n, q, p in (("own records, later surveys", d[d.had & d.tell], "p1"), ("hidden basins, open surveys", d[d.open], "p0")):
        s = K.bigger_score(R.loc[q.sid].reset_index(), {k: q[f"{p}_{k}"].to_numpy() for k in ("brown", "rainbow")}, "East", model, own=np.full(len(q), p == "p1"))
        t = q.assign(b=pd.cut(s, [-1, 10, 20, 40, 60, 80, 101], right=False)).groupby(["b", "area", "creek"], observed=True).either.mean().groupby("b", observed=True).agg(["mean", "size"])
        print(f"A4 {n}: " + " | ".join(f"{b.left:.0f} to {b.right:.0f}: {v.iloc[0]:.0%} of {int(v.iloc[1])} creeks" for b, v in t.iterrows()))
    if save:
        json.dump(model, open(K.MODEL, "w"), indent=1)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--save"]
    main(*a[:2], save="--save" in sys.argv)
