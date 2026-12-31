"""T1: from how far away it pays to learn. usual monthly flow, open rivers within 60 miles of a map, 5 parts by river. argv: map"""
import sys,numpy as np,time; from sklearn.ensemble import ExtraTreesRegressor as ET; t0=time.time()
z=np.load("out/t.npz"); m=sys.argv[1]; X=np.nan_to_num(z["X"],nan=-99); nm=list(z["names"]); la=np.log(z["km2"]); Y=z["U"]-la[:,None]; ok=np.isfinite(Y).all(1)&~z["closed"]; d=z["d_"+m]; w=np.clip(z["years"]/10,.3,1); r=z["river"]; te=ok&(d<=60)&(z["years"]>=5); R=np.unique(r[te]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%5)); fold=np.array([f.get(x,-1) for x in r]); keep=[i for i,n in enumerate(nm) if n not in("bfi","runoff")]; nf=[i for i,n in enumerate(nm)]; wb=np.c_[[z["X"][:,nm.index(f"wb{k}")] for k in range(1,13)]].T-np.log(2.4466*30.4)
def run(trmask,cols,res=False,n=150):
    P=np.full(Y.shape,np.nan)
    for k in range(5):
        a=trmask&(fold!=k); e=te&(fold==k); T=Y[a]-(wb[a] if res else 0); P[e]=ET(n,min_samples_leaf=2,max_features=.4,n_jobs=6,random_state=1).fit(X[a][:,cols],T,w[a]).predict(X[e][:,cols])+(wb[e] if res else 0)
    return P
su=[6,7,8,9]; mi=z["km2"]/2.59
def say(t,P,n):
    e=np.minimum(abs(P-Y),1.5)[te]; s=mi[te]<15; print(f"{m:13s}{t:34s} n={n:5d} Jul-Oct {e[:,su].mean():.3f} (x{np.exp(np.median(abs(P-Y)[te][:,su])):.2f}) small {e[s][:,su].mean():.3f}  Apr-Jun {e[:,3:6].mean():.3f}  year {e.mean():.3f}  {time.time()-t0:.0f}s",flush=True)
print(m,"tested on",te.sum(),"gauges,",len(R),"rivers, under 15 sq mi",(te&(mi<15)).sum()); i=nm.index("wbyr")
say("water balance alone, scaled",wb+np.array([[np.median((Y-wb)[ok&(d<=200)][:,j]) for j in range(12)]]),0)
for t,mask in (("box only",d==0),("30 miles",d<=30),("60",d<=60),("100",d<=100),("200",d<=200),("400",d<=400),("800",d<=800)): say(t,run(ok&mask,keep),(ok&mask).sum())
say("400, over the water balance",run(ok&(d<=400),keep,True),0); say("400, with bfi and runoff",run(ok&(d<=400),nf),0)
