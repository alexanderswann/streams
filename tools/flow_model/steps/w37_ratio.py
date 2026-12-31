"""what lies between the card's low (the driest month's mean, the middle summer) and mine (the lowest half-month's middle day): can it be told creek by creek? rivers hidden"""
import numpy as np; from sklearn.ensemble import RandomForestRegressor as RF; P=np.load("prod/places.npz"); w=np.load("out/w32b.npz"); g,d=w["g"],w["d"]; ok=np.isfinite(d); g,d=g[ok],np.clip(d[ok],-1.2,1.2); X=np.nan_to_num(P["x"][g],nan=-99); nm=[str(a) for a in P["names"]]; low=P["low"][g]+np.log(P["km2"][g]); T=P["t24"][g]; lon=P["lon"][g]; riv=P["river"][g]; u,ix=np.unique(riv,return_inverse=True); wt=1/np.bincount(ix)[ix]; E=lon>-100
sh=T-T.mean(1)[:,None]; fo=np.random.default_rng(0).permutation(len(u))[ix]%10; year=T.mean(1); y=lambda c:X[:,nm.index(c)]
F={"nothing":None,"one figure":np.c_[np.ones(len(d))],"east, west":np.c_[E,~E].astype(float),"how far the low lies under the year":np.c_[E,~E,(P["low"][g]-year)*E,(P["low"][g]-year)*~E].astype(float),"low a sq mi":np.c_[E,~E,P["low"][g]*E,P["low"][g]*~E].astype(float),"both":np.c_[E,~E,P["low"][g]*E,P["low"][g]*~E,(P["low"][g]-year)*E,(P["low"][g]-year)*~E].astype(float)}
def show(n,p):
    o=[]
    for t,s in (("East",E),("West",~E),("Appalachian and New England maps",np.isin(P["map"][g],["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]))): o.append(f"{t} {np.average(abs(d-p)[s],weights=wt[s]):.3f}")
    print(f"{n:38s}"," | ".join(o))
print(len(d),"gauges; lean East x%.2f West x%.2f"%(np.exp(np.median(d[E])),np.exp(np.median(d[~E]))))
for n,x in F.items():
    if x is None: show(n,0*d); continue
    p=np.zeros(len(d))
    for f in range(10): a,b=fo!=f,fo==f; W=x[a]*wt[a,None]; c=np.linalg.solve(W.T@x[a]+1e-3*np.eye(x.shape[1]),W.T@d[a]); p[b]=x[b]@c
    show(n,p); 
    if n in("low a sq mi","both"): print("    ",np.round(np.linalg.solve((x*wt[:,None]).T@x+1e-3*np.eye(x.shape[1]),(x*wt[:,None]).T@d),3))
p=np.zeros(len(d)); Z=np.c_[X,T,P["low"][g]]; Z2=X
for n,z_ in (("forest, descriptions",Z2),("forest, with my own year",Z)):
    for f in range(10): a,b=fo!=f,fo==f; p[b]=RF(300,min_samples_leaf=8,max_features=.3,n_jobs=4,random_state=0).fit(z_[a],d[a],wt[a]).predict(z_[b])
    show(n,p)
q=np.quantile(P["low"][g][E]-year[E],[0,.2,.4,.6,.8,1]); print("East, by how far the low lies under the yearly middle:"," ".join(f"[{a:.1f},{b:.1f}] x{np.exp(np.median(d[E&(P['low'][g]-year>=a)&(P['low'][g]-year<=b)])):.2f}" for a,b in zip(q,q[1:])))
