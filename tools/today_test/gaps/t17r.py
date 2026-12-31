"""T17's bars: the share of the drainage behind dams, on the gauges with 3-10 and 30-90 days"""
import pandas as pd, numpy as np
g=pd.read_pickle("out/all_t16b.pkl"); s=pd.read_csv("out/t17_gauges.csv",dtype={"site_no":str}); g=g.merge(s[["map","site_no","share"]].rename(columns={"site_no":"s"}).drop_duplicates(["map","s"]),on=["map","s"],how="left")
n=g[g.cls=="under 3"]; nm=n.groupby(["map","size"])[["hi","miss"]].sum(); nm=(100*nm.miss/nm.hi.clip(lower=1)); g["nmiss"]=[nm.get((a,b),np.nan) for a,b in zip(g["map"],g["size"])]; g["nmiss"]=g.nmiss.fillna(100*n.miss.sum()/n.hi.sum())
def show(x,t):
    if len(x): print(f"{t:44} gauges {len(x):3} | off {x.em.mean():5.1f}, natural {x.nat.mean():5.1f}: x{x.em.mean()/x.nat.mean():.2f} | better than usual {100*(x.em<x.um).mean():3.0f} | high days {int(x.hi.sum())}, missed {100*x.miss.sum()/max(x.hi.sum(),1):.1f}, natural {np.average(x.nmiss,weights=x.hi.clip(lower=1)):.1f}")
T=g[g.cls.isin(["3-10","30-90"])]; show(T[T.share<=.5],"TEST 3-10 and 30-90 days, share to 50 %"); show(T[T.share>.5],"TEST 3-10 and 30-90 days, share over 50 %")
for c in ("3-10","30-90"): show(T[(T.cls==c)&(T.share<=.5)],f"  {c}, to 50 %"); show(T[(T.cls==c)&(T.share>.5)],f"  {c}, over 50 %")
U=T[T.sq<95]; show(U[U.share<=.5],"  under 95 sq mi, to 50 %"); show(U[U.share>.5],"  under 95 sq mi, over 50 %")
print("(where it was seen, no proof)"); X=g[(g.cls=="10-30")&(g.sq<95)]; show(X[X.share<=.5],"10-30 days, under 95 sq mi, to 50 %"); show(X[X.share>.5],"10-30 days, under 95 sq mi, over 50 %"); Y=g[(g.cls=="10-30")&(g.sq>=95)]; show(Y[Y.share<=.5],"10-30 days, over 95 sq mi, to 50 %"); show(Y[Y.share>.5],"10-30 days, over 95 sq mi, over 50 %")
