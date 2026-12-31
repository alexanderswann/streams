import glob,numpy as np,pandas as pd; P=pd.concat([pd.read_pickle(f) for f in glob.glob("out/h13g_*.pkl" if "g" in __import__("sys").argv[1:] else "out/h13_*.pkl")]).drop_duplicates(["m","riv","est","sq"]); W=["la","s_sierra","feather_yuba","shasta_lassen","or_cascades","jackson"]; rng=np.random.default_rng(3)
def row(n,p):
    if len(p)<4: return
    E={k:np.minimum(abs(p.est-p[k]),1.5).groupby(p.riv).mean() for k in ("now","mid","gated","mine")}; k=rng.integers(0,len(E["now"]),(1000,len(E["now"]))); L=np.log(p.sq*2.59); print(f"{n:22s} {len(p):5d} | "+" ".join(f"{e.mean():.3f}" for e in E.values())+f" | gated better than now in {100*np.mean((E['now'].values-E['gated'].values)[k].mean(1)>0):.0f} of 100 | wet as under .1 cfs "+" ".join(str(int(((p[c]+L<np.log(.095))&(p.est+L>=np.log(.1))).sum())) for c in E))
print(" "*29+"now, middle everywhere, middle where the test lets it, mine alone"); row("all",P); row("under 25 sq mi",P[P.sq<25]); row("no gauge there",P[P.hand]); row("limestone 20 %+",P[P.c>=.2])
for m,p in P.groupby("m"): row(m+(" *" if p.on.iloc[0] else ""),p)
