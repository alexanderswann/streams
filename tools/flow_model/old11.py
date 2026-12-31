"""the model of RESULTS-11 (f3b.py, its own settings) grown again without the closed rivers -> out/old11.npz (K: ln cfs a km2 at 24 half-months at F.csv's gauges, Kh at hand.csv's places; nan where closed). argv: nofit = without the natural-flows model and NHDPlus's flows"""
import os,sys,time,numpy as np,pandas as pd; HERE=os.getcwd(); FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; os.chdir(FM); sys.path.insert(0,FM); from uf import *; t0=time.time()
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; nG=len(G); A=pd.concat([G,S],ignore_index=True); cv=pd.read_pickle("cv.pkl"); g=np.r_[cv["g"],cv["gh"]]; X,nm=feats(A); al,p,hn=cv["par"]; os.chdir(HERE); print("settings",al,p,hn)
if "nofit" in sys.argv: X=X[:,[i for i,n in enumerate(nm) if n[:2] not in("nf","qa") and "bfi" not in n and "runoff" not in n]]
c=set(pd.read_csv("closed_rivers.csv",dtype={"site":str}).site); q=np.load("out/p.npz"); shut=set(q["site"][q["closed"]]); bad=set(g[:nG][G.site_no.isin(c|shut).values])|set(g[nG:][S.site.isin(shut).values]); op=~np.isin(g,list(bad)); print("open",op[:nG].sum(),"gauges",op[nG:].sum(),"by hand")
la=np.log(A.km2.values.astype(float).clip(.02)); xy=np.c_[A.lon*np.cos(np.radians(A.lat)),A.lat].astype(float)*69.0; Y=np.full((len(A),24),np.nan); Y[:nG]=U-la[:nG,None]; low=np.r_[Y[:nG,12:20].min(1),S.est.values.astype(float)-la[nG:]]; w=np.clip(G.yrs.fillna(1).values/10,.3,1.); wl=np.r_[w,np.clip(S.n.values.astype(float)/8,.15,.8)*np.where(S.old.fillna(False).astype(bool),.7,1)]; ok=np.isfinite(low)&op; f10=pd.Series(g).map({r:i%10 for i,r in enumerate(np.random.default_rng(3).permutation(np.unique(g)))}).values; ZH=np.array([0]*12+[.7,.8,1,1,1,1,.9,.8]+[0]*4); lev=lambda P,L:P+al*ZH*(L-P[:,12:20].min(1))[:,None]
def outer(f):
    tr=np.flatnonzero((f10!=f)&ok); te=np.flatnonzero((f10==f)&op); fi=pd.Series(g[tr]).map({r:i%5 for i,r in enumerate(np.random.default_rng(f).permutation(np.unique(g[tr])))}).values; P=np.zeros((len(tr),24)); L=np.zeros(len(tr))
    def pair(t,e,n): b=t[t<nG]; return fit(X[b],Y[b],w[b],n).predict(X[e]),fit(X[t],low[t],wl[t],n).predict(X[e])
    for j in range(5): P[fi==j],L[fi==j]=pair(tr[fi!=j],tr[fi==j],80)
    a,l=pair(tr,te,250); P0,p0=lev(P,L),lev(a,l); b=tr<nG; t=tr[b]; q=p0+cov(xy[te],la[te],xy[t],la[t],p)@np.linalg.solve(cov(xy[t],la[t],xy[t],la[t],p)+np.diag(.06/w[t]),Y[t]-P0[b])
    if hn is not None: r=low[tr]-P0[:,12:20].min(1); e=cov(xy[te],la[te],xy[tr],la[tr],p)@np.linalg.solve(cov(xy[tr],la[tr],xy[tr],la[tr],p)+np.diag(np.where(tr<nG,.06,hn)/wl[tr]),r); q=q+ZH*(e-(q[:,12:20].min(1)-p0[:,12:20].min(1)))[:,None]
    return te,q
K=np.full((len(A),24),np.nan)
for te,v in Parallel(5)(delayed(outer)(f) for f in range(10)): K[te]=v
e=abs(K-Y)[:nG]; k=np.isfinite(e).all(1); print("Jul-Oct",np.minimum(e[k][:,12:20],1.5).mean().round(3)); np.savez_compressed("out/old11"+("_nofit" if "nofit" in sys.argv else "")+".npz",K=K,site=np.array(list(G.site_no)+list(S.site),"U24"),fold=f10,river=g)
for m in("central_vt","jackson","lexington_va"): b=(A["map"]==m).values; E=abs(K[:,12:20].min(1)-low); s=lambda v:f"{v.sum()} {np.minimum(E[v],1.5).mean():.3f} x{np.exp(np.median(E[v])):.2f}"; v=b&np.isfinite(E); hg=np.arange(len(A))<nG; print(m,"low: gauges",s(v&hg),"| by hand",s(v&~hg),"| Jul-Oct at gauges",np.minimum(e[(b[:nG])&k][:,12:20],1.5).mean().round(3))
print(round(time.time()-t0),"s")
