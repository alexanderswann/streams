"""what the model leaves over at the measured places, spread to creeks of like rock and size nearby (river hidden): widths by miles, size, rock; all maps"""
import sys; import numpy as np,pandas as pd; MS="central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc feather_yuba jackson la or_cascades s_sierra shasta_lassen".split(); C=["carb","basalt","shale","silt","sand","quartzite","granite","gneiss","schist","loose"]; rng=np.random.default_rng(0); T=[]
CFG=[(mi,sz,rk) for mi in (10,25,60) for sz in (1.5,) for rk in (.15,.4,9)]
def one(m):
    D=pd.read_pickle(f"out/w19_{m}.pkl"); sq=(D.km2/2.59).values; east=D.lon.mean()>-100; sh=(D.shale+D.silt).values*np.clip(np.log(60/sq)/np.log(8),0,1)*(.73 if east else 0); y=D.miss.values+sh; R=np.minimum(D[C].values,1); x=np.c_[D.lon*53.5,D.lat*69]; d=np.hypot(*(x[:,None]-x[None]).transpose(2,0,1)); l=np.log(sq); ds=abs(l[:,None]-l[None]); dr=np.abs(R[:,None]-R[None]).sum(2)/2; u,ix=np.unique(D.river,return_inverse=True); o=[y0:=D.miss.values,y]
    for mi,sz,rk in CFG:
        K=.09*np.exp(-d/mi-ds/sz-dr/rk); K+=.0; p=np.zeros(len(D)); fo=np.random.default_rng(1).permutation(len(u))[ix]%12; N=np.where(D.gauge,.10,.14); same=ix[:,None]==ix[None]; KK=K+.05*same*np.exp(-ds/1.5)      # places on one river share their own miss
        for f in range(12):
            a,b=fo!=f,fo==f
            if b.any(): p[b]=K[np.ix_(b,a)]@np.linalg.solve(KK[np.ix_(a,a)]+np.diag(N[a]),y[a])
        o.append(y-p)
    return D,sq,ix,o
def riv(e,s,ix): n=ix.max()+1; c=np.bincount(ix[s],minlength=n); return (np.bincount(ix[s],e[s],minlength=n)/np.maximum(c,1))[c>0]
print("now, shale, then (miles, size, rock width):",CFG); A={}
for m in MS:
    D,sq,ix,o=one(m); s=np.ones(len(D),bool); E=[riv(abs(q),s,ix) for q in o]; print(f"{m:13s} {len(D):4d} "+" ".join(f"{e.mean():.3f}" for e in E)); g=D.lon.mean()>-100
    for k,v in (("East" if g else "West",s),(("East" if g else "West")+" u25",sq<25),(("East" if g else "West")+" gauges",D.gauge.values),(("East" if g else "West")+" limestone",D.carb.values>.2)):
        if v.any(): A.setdefault(k,[]).append([riv(abs(q),v,ix) for q in o])
for k,v in A.items(): E=[np.concatenate([w[i] for w in v]) for i in range(len(v[0]))]; j=rng.integers(0,len(E[0]),(500,len(E[0]))); print(f"{k:15s} "+" ".join(f"{e.mean():.3f}({100*np.mean((E[1]-e)[j].mean(1)>0):.0f})" for e in E))
