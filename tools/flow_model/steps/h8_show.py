import glob,numpy as np,pandas as pd; P=pd.concat([pd.read_pickle(f) for f in glob.glob("out/h7_*.pkl")]).drop_duplicates(["m","riv","est","sq"]); W=["la","s_sierra","feather_yuba","shasta_lassen","or_cascades","jackson"]; rng=np.random.default_rng(3); C=["now","half","fade","fade4","mine"]
def row(n,p):
    if len(p)<4: return
    E={k:np.minimum(abs(p.est-p[k]),1.5).groupby(p.riv).mean() for k in C}; k=rng.integers(0,len(E["now"]),(1000,len(E["now"]))); s=lambda b:f"{100*np.mean((E['now'].values-E[b].values)[k].mean(1)>0):3.0f}"; L=np.log(p.sq*2.59); print(f"{n:28s} {len(p):5d} | "+" ".join(f"{E[c].mean():.3f}" for c in C)+" | better than now in "+" ".join(s(b) for b in C[1:])+" of 100 | lean "+" ".join(f"x{np.exp((p.est-p[c]).median()):.2f}" for c in C)+" | wet as under .1 cfs "+" ".join(str(int(((p[c]+L<np.log(.095))&(p.est+L>=np.log(.1))).sum())) for c in C))
print(" "*36+"now(+like rock) half fade.2 fade.4 mine")
for t,p in (("East",P[~P.m.isin(W)]),("West",P[P.m.isin(W)])):
    row(t,p); row(" under 25 sq mi",p[p.sq<25]); row(" no gauge there",p[p.hand]); row(" limestone under 5 %",p[p.c<.05]); row(" 5-20 %",p[(p.c>=.05)&(p.c<.2)]); row(" 20-40 %",p[(p.c>=.2)&(p.c<.4)]); row(" 40 % and more",p[p.c>=.4])
for m,p in P.groupby("m"): row(m,p)
