"""the reading as a weighed middle of the visits, each brought to the low by the creek's own swing b (visits.low), a visit the lighter the further the day stood from the low season: which width h, against the plain reading and handflow's"""
import sys; sys.path[:0]=["prod","code"]; import numpy as np,visits; from w13_test import *; from concurrent.futures import ProcessPoolExecutor
def wm(v,w): o=np.argsort(v); c=np.cumsum(w[o])-w[o]/2; return np.interp(.5*w.sum(),c,v[o]) if len(v)>1 else v[0]
H=(.25,.4,.6,.9)
def one(k,reps=3,seed=1):
    rng=np.random.default_rng(seed); O=[]
    for g in G:
        q=by[g]; q=q[np.isfinite(q[:,3])]
        for _ in range(reps):
            j=q[rng.choice(len(q),min(k,len(q)),replace=False)]; j=j[j[:,2]<np.log(5)+z["year"][g]]
            if not len(j): continue
            m,sd,b=visits.low(j[:,2],j[:,4],j[:,3]); s=j[np.isin(j[:,1],[7,8,9,10])&(abs(j[:,5])<.7)]; a=np.median(s[:,2]-s[:,5]) if len(s) else np.nan; y=max(low[g],np.log(.01)); e=np.maximum(j[:,2],np.log(.01))-(1+b)*j[:,4]; row=[g,a-y,max(m,np.log(.01))-y]
            for h in H:
                w=1/(1+(j[:,4]/h)**2)**1.; mm=max(wm(e,w),np.log(.01)); row.append(mm-y); W=w.sum(); f=W/(W+1.5); row.append(max(f*mm+(1-f)*max(m,np.log(.01)),np.log(.01))-y)
            O.append(row)
    return np.array(O)
if __name__=="__main__":
    with ProcessPoolExecutor(4) as P: R=dict(zip((1,3,8,20),P.map(one,(1,3,8,20))))
    names=["as now","plain"]+[f"{t} h {h}" for h in H for t in ("middle","blend")]
    for n,v in (("East",lambda g:E[g]),("East, limestone",lambda g:E[g]&(z["rock"][g]>=.2)),("East <25",lambda g:E[g]&(km[g]<65)),("low under .1 cfs",lambda g:low[g]<np.log(.1)),("West",lambda g:~E[g])):
        print(n)
        for k,O in R.items(): g=O[:,0].astype(int); s=v(g); h=np.isfinite(O[:,1]); print(f"  k={k:2d} all: "+" ".join(f"{cap(O[s,c]).mean():.3f}" if c>1 else "  -  " for c in range(1,O.shape[1]))+" || where now counts: "+" ".join(f"{cap(O[s&h,c]).mean():.3f}" for c in range(1,O.shape[1])))
    print(names)
