import sys, numpy as np, pandas as pd
M = {"lex": "lexington_va", "jac": "jackson", "vt": "central_vt"}
for t in sys.argv[1:]:
    d = pd.read_pickle(f"packs/{M[t.split('_')[0]]}.pkl"); z = np.load(f"out/atusual_{t}.npz"); cr = (d.lake_ == 0).values; mi = d.mi.values; r, u, a = z["r"] / 10, z["u"] / 10, z["a"]; off = r - .9 * u
    print(f"\n{t}: {mi[cr].sum():.0f} mi"); 
    for c, n in ((1, "no number"), (2, "gauge on it"), (3, "river's gauge"), (4, "by gauges near"), (5, "as usual")):
        s = cr & (a == c); w = (s * mi).sum(1); 
        if s.any(): b = ((off < -5) & s) * mi; print(f"  {n:15s} mean mi {w.mean():8.1f} | live - 0.9 x calendar: mean {np.average(off[s], weights=(np.ones((24,1))*mi)[s]):6.2f} | over 5 under: mi by half-month {' '.join(f'{x:.0f}' for x in b.sum(1))}")
    bad = ((off < -5) | (a == 1)) & cr; q = pd.Series((bad * mi).mean(0)).groupby(d.n.fillna("(no name)").values).sum().sort_values(ascending=False); print("  bad miles, mean over the year:", round((bad * mi).mean(0).sum(), 1), q.head(12).round(1).to_dict())
