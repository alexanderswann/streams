"""is the gain of y5_lean.py real? the misses around are taken only from places hidden from the very same model as the creek itself (same fold), split by split, against as many places drawn from the other folds"""
import sys; import numpy as np,pandas as pd; sys.argv=["x"]; exec(open("code/y5_lean.py").read().split('if __name__')[0].replace("R={g:corr(*g) for g in G}","R={g:0 for g in G[:1]}").split("score=lambda")[0]); z=np.load("out/p.npz"); AC=np.where(z["lon"]>-100,np.log(1.16),0.); i=q.i.to_numpy(int); y=q.y.to_numpy(float); D,S,C,n0=80,5,5,1; riv=lambda v,s:(lambda k:(np.bincount(ix[s],v[s],minlength=len(u))/np.maximum(k,1))[k>0])(np.bincount(ix[s],minlength=len(u))); out={"same":[], "other":[], "all":[]}; base=[]
for t in ("","s11","s12"):
    Y=np.full(len(z["site"]),np.nan); F=np.full(len(z["site"]),-1)
    for f in range(4): a=np.load(f"out/m3{t}_{f}.npz"); Y[a["i"]]=a["y"][:,12:20].min(1); F[a["i"]]=f
    m0=(Y+AC)[i]; fo=F[i]; e0=np.clip(y-m0,-1.5,1.5); od=np.argsort(e0); es=e0[od]; z0=np.searchsorted(es,0); K=np.exp(-d/D-dL/S-dc/C)*w[None]*~same; pick=rng.random((n,n))<1/3; base.append(m0)
    for k,mask in (("same",fo[:,None]==fo[None]),("other",(fo[:,None]!=fo[None])&pick),("all",np.ones((n,n),bool))):
        W=(K*mask)[:,od]; T=W.sum(1); cs=np.cumsum(W,1); cs[:,z0:]+=n0; h=(T+n0)/2; j=np.minimum((cs<h[:,None]).sum(1),n-1); r=es[j]; lo=cs[:,z0-1]; out[k].append(np.where((lo<h)&(lo+n0>=h),0,r))
m0=np.mean(base,0); va=M=="lexington_va"; sq=q.sq.to_numpy(float); g=q.g.to_numpy(bool); nt=(c>=.2)&(q.cold.to_numpy(float)==0)
for t,s in (("all maps",va|~va),("Virginia",va),("Virginia under 25",va&(sq<25)),("Virginia gauges under 25",va&g&(sq<25)),("limestone, no thermometer",va&nt)):
    f=lambda p:riv(np.minimum(abs(y-m0-p),1.5),s).mean(); print(f"{t:28s} before {f(0):.3f} | misses from the same hidden fold {f(np.mean(out['same'],0)):.3f} | as many from the other folds {f(np.mean(out['other'],0)):.3f} | all {f(np.mean(out['all'],0)):.3f}")
