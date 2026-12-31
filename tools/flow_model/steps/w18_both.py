"""the present reading (July-October visits near the usual) and visits.py's together, at gauges: which share"""
import sys; sys.path[:0]=["prod","code"]; import numpy as np,visits; from w13_test import *; from concurrent.futures import ProcessPoolExecutor
SH=(0,.25,.4,.5,.6,.75,1)
def one(k):
    rng=np.random.default_rng(1); O=[]
    for g in G:
        q=by[g]; q=q[np.isfinite(q[:,3])]
        for _ in range(3):
            j=q[rng.choice(len(q),min(k,len(q)),replace=False)]; j=j[~visits.flood(j[:,2],j[:,4],z["year"][g])]
            if not len(j): continue
            s=j[np.isin(j[:,1],[7,8,9,10])&(abs(j[:,5])<.7)]
            if not len(s): continue
            m,sd,b=visits.low(j[:,2],j[:,4],j[:,3]); t=max(low[g],np.log(.01)); a=max(np.median(s[:,2]-s[:,5]),np.log(.01)); O.append([g,sd,len(s)]+[h*a+(1-h)*m-t for h in SH])
    return np.array(O)
if __name__=="__main__":
    print("share of the present reading:",SH)
    with ProcessPoolExecutor(5) as P:
        for k,O in zip((1,2,4,8,16),P.map(one,(1,2,4,8,16))):
            g=O[:,0].astype(int)
            for n,v in (("East",E[g]),("East <25",E[g]&(km[g]<65)),("limestone",E[g]&(z["rock"][g]>=.2)),("West",~E[g]),("West <25",~E[g]&(km[g]<65))): print(f"k={k:2d} {n:10s} {v.sum():4d} "+" ".join(f"{cap(O[v,3+i]).mean():.3f}" for i in range(len(SH))))
