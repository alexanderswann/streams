"""the topographic maps' mark (NHD: intermittent) as a correction in the West: ln factor for creeks marked so, by size. Fitted with whole rivers left out; gauges and hand places of all maps judged"""
import numpy as np; exec(open("code/v5_coldfit.py").read().split("C=[(")[0]); fc=np.load("out/fcode.npz"); mk=np.isin(fc["fc"],(46003,46007))&(abs(np.log(fc["ar"]/z["km2"]))<np.log(1.5)); allp=ok
def run(F,train,judge,draws=5):
    out=np.zeros(n); rr=np.unique(R[allp])
    for d in range(draws):
        f=dict(zip(np.random.default_rng(d).permutation(rr),np.arange(len(rr))%10)); fold=np.array([f.get(x,-1) for x in R])
        for k in range(10): i=np.flatnonzero(allp&train&(fold!=k)); j=allp&(fold==k); out[j]+=F[j]@fit(F,i)/draws
    return out
def fit(F,i):
    w=np.minimum(vis[i]/8+.2,1)*W(np.isin(np.arange(n),i))[np.argsort(np.argsort(i))]; b=np.zeros(F.shape[1])
    for _ in range(12): r=e[i]-F[i]@b; h=w/np.maximum(1,abs(r)/.5); b=np.linalg.solve((F[i]*h[:,None]).T@F[i]+np.eye(F.shape[1])*2*0.3,(F[i]*h[:,None]).T@e[i])
    return b
dry=np.nan_to_num(z["X"][:,names.index("precip9120")]); We=(M!="")&~E_
print("marked intermittent, open, with a low flow:",(mk&ok).sum(),"| West",(mk&ok&We).sum()); C=[("West marked",We&mk),("West all",We),("East marked",E_&mk)]+[(m,M==m) for m in ("la","s_sierra","feather_yuba","or_cascades","shasta_lassen","jackson")]
miss=lambda a,v:np.average(np.minimum(abs(e-a)[v],1.5),weights=W(v))
def better(a,v):
    u,ix=np.unique(R[v],return_inverse=True); c=np.bincount(ix); d=np.bincount(ix,(np.minimum(abs(e[v]),1.5)-np.minimum(abs((e-a)[v]),1.5)))/c; k=np.random.default_rng(1).integers(0,len(u),(1000,len(u))); return 100*np.mean(d[k].mean(1)>0)
print(" "*30+" | ".join(f"{t} {int((ok&v).sum())}" for t,v in C)); print(f"{'as it is':30s}"+" | ".join(f"{miss(0*e,ok&v):.3f}" for t,v in C))
one=mk*1.; big=mk*np.clip(np.log(np.maximum(mi,.1)/5)/np.log(5),0,1)
for t,F,tr in (("one factor, West",np.c_[one],We),("over 5 sq mi, West",np.c_[big],We),("both, West",np.c_[one,big],We),("over 5 sq mi, all",np.c_[big],ok)): a=run(F,tr,ok); print(f"{t:30s}"+" | ".join(f"{miss(a,ok&v):.3f} {better(a,ok&v):3.0f}" for _,v in C)+"  b "+" ".join(f"{x:.2f}" for x in fit(F,np.flatnonzero(allp&tr))))
