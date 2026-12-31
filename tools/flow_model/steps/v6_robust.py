"""the creek's measured summer temperature as a correction of the usual flow: ln factor = -(b0 + b1 * limestone share, full at SAT) * T, T the degrees C it runs warmer than its height and size suggest, held at +-LIM, less where the thermometers are few. Fitted river by river left out (ten folds of rivers, ten draws), judged on the same three splits' hidden estimates"""
import numpy as np,pandas as pd; exec(open("code/v2_fcode.py").read().split("fc=np.full")[0].split('"""',2)[2]); q=np.load("out/cold_try.npz"); T,TW=q["T"],q["TW"]; names=list(z["names"]); ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,names.index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); E_=np.isin(M,["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]); ok=np.isfinite(e)&~z["closed"]&(M!=""); has=ok&np.isfinite(T); R=z["river"]; W=lambda v:1/np.unique(R[v],return_counts=True)[1][np.unique(R[v],return_inverse=True)[1]]; g=z["gauge"]; vis=np.where(g,8,np.clip(z["n"],1,8)); conf=TW/(TW+.5)
def feats(kind,sat,lim):
    t=np.clip(np.nan_to_num(T),-lim,lim)*np.where(np.isfinite(T),conf,0); l=np.clip(carb/sat,0,1); return {"lime":np.c_[t*l],"both":np.c_[t,t*l],"cold only, lime":np.c_[np.minimum(t,0)*l],"all":np.c_[t],"cold/warm":np.c_[t,np.minimum(t,0)*l,np.maximum(t,0)*l]}[kind]
def fit(F,i):
    w=np.minimum(vis[i]/8+.2,1)*W(np.isin(np.arange(n),i))[np.argsort(np.argsort(i))]; b=np.zeros(F.shape[1])
    for _ in range(12): r=e[i]-F[i]@b; h=w/np.maximum(1,abs(r)/.5); b=np.linalg.solve((F[i]*h[:,None]).T@F[i]+np.eye(F.shape[1])*2*0.3,(F[i]*h[:,None]).T@e[i])
    return b
def cv(F,train,draws=5):
    out=np.zeros(n); rr=np.unique(R[has])
    for d in range(draws):
        f=dict(zip(np.random.default_rng(d).permutation(rr),np.arange(len(rr))%10)); fold=np.array([f.get(x,-1) for x in R])
        for k in range(10): i=np.flatnonzero(has&train&(fold!=k)); j=has&(fold==k); out[j]+=F[j]@fit(F,i)/draws
    return out
C=[("Virginia, all",M=="lexington_va"),("Va under 25",(M=="lexington_va")&(mi<25)),("Va limestone 20+",(M=="lexington_va")&(carb>=20)),("Va lime under 25",(M=="lexington_va")&(carb>=20)&(mi<25)),("East, all",E_),("East lime 20+",E_&(carb>=20)),("East no lime",E_&(carb<2)),("West",~E_)]
miss=lambda a,v:np.average(np.minimum(abs(e-a)[v],1.5),weights=W(v)); rng=np.random.default_rng(1)
def better(a,v):
    u,ix=np.unique(R[v],return_inverse=True); c=np.bincount(ix); d=np.bincount(ix,(np.minimum(abs(e[v]),1.5)-np.minimum(abs((e-a)[v]),1.5)))/c; k=rng.integers(0,len(u),(1000,len(u))); return 100*np.mean(d[k].mean(1)>0)
print(" "*32+" | ".join(f"{t} {int((has&v).sum())}" for t,v in C)); print(f"{'as it is':32s}"+" | ".join(f"{miss(0*e,has&v):.3f}" for t,v in C))
for kind,sat,lim in (("both",20,4),("both",10,4),("both",30,4),("both",20,3),("both",20,6),("cold/warm",20,4)):
    F=feats(kind,sat,lim); a=cv(F,has); print(f"{kind+f' {sat} {lim}':32s}"+" | ".join(f"{miss(a,has&v):.3f} {better(a,has&v):3.0f}" for t,v in C)+"  b "+" ".join(f"{x:.2f}" for x in fit(F,np.flatnonzero(has))))
F=feats("both",20,4); a=cv(F,has); print("gauges only:"); print(" | ".join(f"{t} {int((has&v&g).sum())}: {miss(0*e,has&v&g):.3f} -> {miss(a,has&v&g):.3f}" for t,v in C if (has&v&g).sum()>5)); print("places on whose very segment a thermometer stood, else only on the same river line:"); sm=q["same"]
for nme,v in (("same segment",sm),("same line",~sm)): print(nme," | ".join(f"{t} {int((has&u&v).sum())}: {miss(0*e,has&u&v):.3f} -> {miss(a,has&u&v):.3f}" for t,u in (("East lime 20+",E_&(carb>=20)),("all",ok))))
