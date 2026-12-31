"""each rock by size, one term at a time beside shale, learned on the OTHER maps: which one helps small creeks, limestone, gauges. argv: east | west"""
import sys; import numpy as np,pandas as pd; EA="central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc".split(); WE="feather_yuba jackson la or_cascades s_sierra shasta_lassen".split(); MS=EA if sys.argv[1]=="east" else WE; D=pd.concat([pd.read_pickle(f"out/w19_{m}.pkl").assign(m=m) for m in MS],ignore_index=True); D["r"]=D.m+D.river.astype(str); sq=(D.km2/2.59).values; y0=D.miss.values; w=(1/D.groupby("r").r.transform("size")**.5).values; u,ix=np.unique(D.r,return_inverse=True); g_=D.gauge.values; rng=np.random.default_rng(0); D["shale"]+=D.silt
Z={"flat":np.ones(len(D)),"small":np.clip(np.log(60/sq)/np.log(8),0,1),"big":np.clip(np.log(sq/15)/np.log(10),0,1)}
def riv(e,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],e[s],minlength=len(u))/np.maximum(c,1))[c>0]
def out(X,y):
    q=np.zeros(len(D)); A=[]
    for m in MS:
        t=(D.m!=m).values
        for f in range(1): W=X[t]*w[t,None]; a=np.linalg.solve(W.T@W+np.eye(X.shape[1])*2,W.T@(y[t]*w[t])); q[~t]=X[~t]@a; A.append(a[-1])
    return q,A
S=(("all",sq>0),("u25",sq<25),("u5",sq<5),("gauges",g_),("gauges u25",g_&(sq<25)),("limestone",D.carb.values>.2),("VA",(D.m=="lexington_va").values),("Jackson",(D.m=="jackson").values)); base=[np.zeros(len(D))]
if sys.argv[1]=="east": base=[D.shale.values*Z["small"]]
def show(t,X):
    q,A=out(X,y0); o=[]
    for n,s in S:
        s=np.asarray(s)
        if s.sum()<8: continue
        e0,e=riv(abs(y0-qb),s),riv(abs(y0-q),s); j=rng.integers(0,len(e),(500,len(e))); o.append(f"{n} {e0.mean():.3f}>{e.mean():.3f} ({100*np.mean((e0-e)[j].mean(1)>0):.0f})")
    print(f"{t:18s} a {np.mean(A):+.2f} [{min(A):+.2f} {max(A):+.2f}] | "+" | ".join(o))
qb=np.zeros(len(D)); show("base",np.c_[base[0]]); qb=out(np.c_[base[0]],y0)[0]
for c in ("carb","basalt","shale","sand","quartzite","granite","gneiss","schist"):
    for z in Z:
        x=D[c].values*Z[z]
        if (x>.3).sum()>15: show(f"{c} {z}",np.c_[base[0],x])
for z in Z: show(f"any rock {z}",np.c_[base[0],Z[z]])
