"""trout as a sign of springs, on top of the thermometers: ln factor = features @ b, fitted with whole rivers left out (ten folds, five draws), judged on the hidden misses (three splits' mean)"""
import numpy as np,pandas as pd; d=pd.read_pickle("out/w1.pkl"); d=d[~d.closed&np.isfinite(d.e)].reset_index(drop=True); n=len(d); e=d.e.values; R=np.unique(d.river,return_inverse=True)[1]; EA=["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]; E=d["map"].isin(EA).values; va=(d["map"]=="lexington_va").values; carb=d.carb.values; mi=d.mi.values; l=np.clip(carb/20,0,1); vis=np.where(d.gauge,8,np.clip(d.n,1,8))
f=d.trout_found.notna().values; s=d.trout_survey.notna().values; tw=d.trout_water.fillna("").astype(str); wild=tw.str.contains(r"(?i)wild trout|class A|natural reprod|brook trout patch|population|class VI|native",regex=True).values; any_=(tw!="").values; warm=np.clip((d.water_aug.astype(float).values-19)/3,0,1)
print("found",f.sum(),"wild class",wild.sum(),"any class",any_.sum(),"warm expected",round(float(warm.mean()),2)); 
def W(v): return 1/np.bincount(R[v])[R[v]]
def fit(F,i):
    w=np.minimum(vis[i]/8+.2,1)*W(i); b=np.zeros(F.shape[1])
    for _ in range(12): r=e[i]-F[i]@b; h=w/np.maximum(1,abs(r)/.5); b=np.linalg.solve((F[i]*h[:,None]).T@F[i]+np.eye(F.shape[1])*.6,(F[i]*h[:,None]).T@e[i])
    return b
def cv(F,tr=None,draws=5):
    out=np.zeros(n); u=np.unique(R); tr=np.ones(n,bool) if tr is None else tr
    for q in range(draws):
        fo=np.random.default_rng(q).permutation(len(u))%10
        for k in range(10): j=fo[R]==k; out[j]+=F[j]@fit(F,np.flatnonzero(tr&~j))/draws
    return out
def miss(a,v): return np.average(np.minimum(abs(e-a)[v],1.5),weights=W(v))
def better(a,v):
    u,ix=np.unique(R[v],return_inverse=True); c=np.bincount(ix); q=np.bincount(ix,(np.minimum(abs(e[v]),1.5)-np.minimum(abs((e-a)[v]),1.5)))/c; k=np.random.default_rng(1).integers(0,len(u),(1000,len(u))); return 100*np.mean(q[k].mean(1)>0)
nt=(d.cold==0).values; C=[("Va",va),("Va <25",va&(mi<25)),("Va lime",va&(carb>=20)),("Va lime no therm",va&(carb>=20)&nt),("East lime",E&(carb>=20)),("E lime no therm",E&(carb>=20)&nt),("East rest",E&(carb<20)),("East",E),("West",~E),("West <25",~E&(mi<25))]
print(" "*30+" | ".join(f"{t} {v.sum()}" for t,v in C)); print(f"{'as it is':30s}"+" | ".join(f"{miss(0*e,v):.3f}" for t,v in C)); one=np.ones(n)
S={"found x lime":np.c_[f*l],"found, found x lime":np.c_[f*1.,f*l],"found|wild, x lime":np.c_[(f|wild)*1.,(f|wild)*l],"found x warm":np.c_[f*1.,f*warm],"found|wild x warm":np.c_[(f|wild)*1.,(f|wild)*warm],"found x warm, x lime":np.c_[f*1.,f*warm,f*l],"any class x warm":np.c_[any_*1.,any_*warm],"no trout class x lime":np.c_[(~any_&~f)*l],"all":np.c_[f*1.,f*l,f*warm,wild*1.,wild*l,wild*warm]}
for t,F in S.items(): a=cv(F); print(f"{t:30s}"+" | ".join(f"{miss(a,v):.3f} {better(a,v):3.0f}" for _,v in C)+"  b "+" ".join(f"{x:+.2f}" for x in fit(F,np.arange(n))))
