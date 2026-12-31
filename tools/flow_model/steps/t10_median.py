"""the late-summer level: the forest's mean, or the middle of the places it thinks alike (a dry karst creek pulls a mean of logs far down); how big its leaves, how much a place by hand counts. Whole rivers hidden, errors with each river once"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; import h1; from h1 import *; from sklearn.ensemble import ExtraTreesRegressor as ET
from forest_sk import Alike
i0=np.flatnonzero(own); cc=np.nan_to_num(L[:,list(z["lnames"]).index("carb_ws")]); cnt=dict(zip(*np.unique(r[i0],return_counts=True))); wr=np.array([1/cnt[x] if x in cnt else 0 for x in r]); hw=np.where(g,wy,1.0); hw2=np.where(g,wy,np.array([1/max(1,((r==x)&~g).sum()) for x in r]))
def one(k,leaf,wn,S="XL"):
    F=SETS[S]; tr=np.flatnonzero(own&(fold!=k)); te=np.flatnonzero(own&(fold==k)); w={"now":wl,"hand as gauges":hw2}[wn]; m=Alike(200,leaf).fit(F[tr],low[tr],w[tr]); W=m.weights(F[te]); return te,W@low[tr],m.share(F[te],.5,W)[:,0],W@np.maximum(low[tr],np.log(.02/2.59))
J=[(l,w) for l in (2,4,8) for w in ("now","hand as gauges")]; R_=Parallel(4)(delayed(one)(k,*j) for j in J for k in range(10)); mi=z["km2"]/2.59
box={m:(z["d_"+m]<=0) for m in MAPS}; b3=np.any(list(box.values()),0)
def sc(p,v): e=np.minimum(abs(p-low),1.5); v=v&own; return f"{np.average(e[v],weights=wr[v]):.3f}"
print("columns: all far from the three | gauges near | by hand near | Vermont, Jackson, Lexington | limestone (>.6) near, lean")
for a,(l,w) in enumerate(J):
    for c,t in ((1,"mean"),(2,"middle"),(3,"mean, floor .02")):
        p=np.full(len(low),np.nan)
        for q in R_[a*10:(a+1)*10]: p[q[0]]=q[c]
        k=b3&own&(cc>.6); print(f"leaf {l} {w:15s} {t:16s} {sc(p,~b3)} | {sc(p,b3&g)} | {sc(p,b3&~g)} | "+" ".join(sc(p,box[m]) for m in MAPS)+f" | {sc(p,b3&(cc>.6))} x{np.exp(np.median((p-low)[k])):.2f}")
