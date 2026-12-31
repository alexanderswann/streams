import glob,sys,numpy as np,pandas as pd
P=pd.concat([pd.read_pickle(f) for f in sys.argv[1:]]); P=P[P.J&P.on]; rng=np.random.default_rng(1)
for n,v in (("all",P.c>=0),("rock under 2 %",P.c<.02),("2-20 %",(P.c>=.02)&(P.c<.2)),("20-40 %",(P.c>=.2)&(P.c<.4)),("no gauge there",P.hand)):
    p=P[v]; E={k:np.minimum(abs(p.est-p[k]),1.5).groupby(p.riv).mean() for k in p if k.startswith("w")}; b=E["wNone"]; k=rng.integers(0,len(b),(2000,len(b))); print(f"{n:16s} {len(p):5d} places {len(b):4d} rivers | "+" | ".join(f"{w[1:]}: {e.mean():.3f}"+("" if w=="wNone" else f" better in {100*np.mean((b.values-e.values)[k].mean(1)>0):.0f}") for w,e in E.items()))
