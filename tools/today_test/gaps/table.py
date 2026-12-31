import sys, numpy as np, pandas as pd, re, json
pd.set_option("display.width", 220); M = {"lex": "lexington_va", "jac": "jackson", "vt": "central_vt"}
def load(t):
    d = pd.read_pickle(f"packs/{M[t]}.pkl"); z = np.load(f"out/gaps_{t}.npz"); d["sq"] = d.a * .386102; d["held"] = z["held"]; return d, z
NAMES = ["A1 no number: high water by the river's gauge", "A2 no number: closed to the public", "A3 no number: no temperature estimate", "B1 as usual: below a dam, no gauge on the river", "B2 as usual: below a dam, its gauge only warns", "B3 as usual: below a dam, its gauge gives nothing", "B4 as usual: too few gauges near",
         "C1 doubtful: side arm or second outlet", "C2 doubtful: its own gauge is iced over", "C3 doubtful: below a smaller dam or pond (10 to 30 days of water)", "C4 doubtful: no gauge within 30 miles", "D number stands"]
def cause(d, z, h):
    a, n = z["a"][h], z["n"][h]; c = np.full(len(d), 11); w = d.fl_w.values; dry = d.lake_.values == 0
    side = (w == "s") | d.dq.fillna("").astype(str).str.match(r"a (side channel|second outlet)").values
    c[(a == 4) & (n > 30)] = 10; c[(a == 4) & (w == "d")] = 9; c[a == 5] = 8; c[(a == 4) & side] = 7
    c[a == 9] = 6; c[a == 8] = 5; c[a == 7] = 4; c[a == 6] = 3; c[a == 0] = 2; c[a == 1] = 0
    if "shut" in d: c[d.shut.notna().values] = 1
    c[~dry] = -1; return c
if __name__ == "__main__":
    for t in sys.argv[1:]:
        d, z = load(t); good = ((d.fs.fillna(0) >= 60)).values; out = {}
        for tag, sel in (("60+", good), ("all", np.ones(len(d), bool))):
            K = np.array([cause(d, z, h) for h in range(24)]); mi = d.mi.values
            for k, n in enumerate(NAMES):
                v = np.array([mi[(K[h] == k) & sel].sum() for h in range(24)]); out[(n, tag + " winter")] = v[[0, 1, 2, 3, 4, 22, 23]].mean(); out[(n, tag + " spring")] = v[5:12].mean(); out[(n, tag + " summer-fall")] = v[12:22].mean(); out[(n, tag + " worst day")] = v.max()
        q = pd.Series(out).unstack()[[f"{a} {b}" for a in ("60+", "all") for b in ("winter", "spring", "summer-fall", "worst day")]]; print(f"\n=== {M[t]}: {d.mi[d.lake_==0].sum():.0f} mi of creek, {d.mi[good & (d.lake_==0)].sum():.0f} mi at 60 or more; in lakes {d.mi[d.lake_==1].sum():.0f}"); print(q.round(0).astype(int).to_string())
        for k in (0, 3, 4, 5, 6, 7, 8, 9, 10):
            v = (K == k).mean(0) * mi * good; g = pd.Series(v).groupby(d.n.fillna("(no name)").values).sum().sort_values(ascending=False); print("  ", NAMES[k][:44], "->", ", ".join(f"{a} {b:.1f}" for a, b in g.head(9).items() if b > .15))
