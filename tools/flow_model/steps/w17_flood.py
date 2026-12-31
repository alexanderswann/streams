import sys; sys.path[:0]=["prod","code"]; import numpy as np,visits; from w13_test import *; from concurrent.futures import ProcessPoolExecutor
def one(a):
    rule,k=a; rng=np.random.default_rng(1); O=[]
    for g in G:
        q=by[g]; q=q[np.isfinite(q[:,3])]
        for _ in range(2):
            j=q[rng.choice(len(q),min(k,len(q)),replace=False)]; j=j[~((j[:,2]>np.log(5)+z["year"][g])&((j[:,4]>.5) if rule=="new" else True))] if rule!="none" else j
            if len(j): m,sd,b=visits.low(j[:,2],j[:,4],j[:,3]); O.append((g,m-max(low[g],np.log(.01)),sd))
    return np.array(O)
if __name__=="__main__":
    A=[(r,k) for r in ("all five times","new","none") for k in (1,3,8,20)]
    with ProcessPoolExecutor(5) as P:
        for a,O in zip(A,P.map(one,A)): g=O[:,0].astype(int); u=O[:,2]; print(a,f"{len(O)} | "+" ".join(f"{n} {cap(O[v,1]).mean():.3f} (lean {np.median(O[v,1]):+.2f})" for n,v in (("East",E[g]),("limestone",E[g]&(z["rock"][g]>=.2)),("low <.1",low[g]<np.log(.1)),("West",~E[g])))+" | miss by told spread "+" ".join(f"<{b}: {np.sqrt(np.mean(np.minimum(abs(O[(u>=a_)&(u<b),1]),2.5)**2)):.2f}" for a_,b in ((0,.2),(.2,.3),(.3,.5),(.5,1),(1,9)) if ((u>=a_)&(u<b)).sum()>9))
