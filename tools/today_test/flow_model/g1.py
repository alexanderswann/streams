"""the learned late-summer level again, each river hidden, with fewer things known (fixed settings of cv.pkl): all; without the base-flow index (its national map was drawn from gauges, hidden ones too); without StreamCat's rain, air, soil and rock too (not held for every stretch) -> g1.npz (rows as cvk.npz's low: gauges, then hand places)"""
from uf import *; import time
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; nG=len(G); A=pd.concat([G,S],ignore_index=True); cv=pd.read_pickle("cv.pkl"); g=np.r_[cv["g"],cv["gh"]]; f10=np.r_[cv["f10"],cv["f10h"]]; al,p,hn=cv["par"]; print(al,p,hn)
la=np.log(A.km2.values.astype(float).clip(.02)); X0,nm=feats(A); xy=np.c_[A.lon*np.cos(np.radians(A.lat)),A.lat].astype(float)*69.0; Y=U-la[:nG,None]; low=cv["low"]; ok_=np.isfinite(low); w=np.clip(G.yrs.fillna(1).values/10,.3,1.); wl=np.r_[w,np.clip(S.n.values.astype(float)/8,.15,.8)*np.where(S.old.fillna(False).astype(bool),.7,1)]; ZH=np.array([0]*12+[.7,.8,1,1,1,1,.9,.8]+[0]*4); O={}
for v,drop in (("all",lambda c:False),("nobfi",lambda c:"bfi" in c),("nosc",lambda c:"bfi" in c or c.startswith("sc_") or c in("bud","sno"))):
    t0=time.time(); X=X0[:,[i for i,c in enumerate(nm) if not drop(c)]]
    def outer(f):
        tr=np.flatnonzero((f10!=f)&ok_); te=np.flatnonzero(f10==f); fi=pd.Series(g[tr]).map({r:i%6 for i,r in enumerate(np.random.default_rng(f).permutation(np.unique(g[tr])))}).values; P=np.zeros((len(tr),24)); L=np.zeros(len(tr))
        def pair(t,e,n): b=t[t<nG]; return fit(X[b],Y[b],w[b],n).predict(X[e]),fit(X[t],low[t],wl[t],n).predict(X[e])
        for j in range(6): P[fi==j],L[fi==j]=pair(tr[fi!=j],tr[fi==j],200)
        a,b=pair(tr,te,400); return f,te,a,b,tr,P,L
    K=np.zeros((len(A),24)); lev=lambda P,L:P+al*ZH*(L-P[:,12:20].min(1))[:,None]; cv2=lambda a,b:cov(xy[a],la[a],xy[b],la[b],p)
    for f,te,p_,l_,tr,P,L in Parallel(3)(delayed(outer)(f) for f in range(10)):
        P0,p0=lev(P,L),lev(p_,l_); b=tr<nG; t=tr[b]; q=p0+cv2(te,t)@np.linalg.solve(cv2(t,t)+np.diag(.06/w[t]),Y[t]-P0[b])
        if hn: e=cv2(te,tr)@np.linalg.solve(cv2(tr,tr)+np.diag(np.where(tr<nG,.06,hn)/wl[tr]),low[tr]-P0[:,12:20].min(1)); q=q+ZH*(e-(q[:,12:20].min(1)-p0[:,12:20].min(1)))[:,None]
        K[te]=q
    O[v]=K[:,12:20].min(1); O["K_"+v]=K.astype("f4"); e=abs(O[v]-low); print(v,X.shape[1],"things known; times off: gauges",round(float(np.exp(np.nanmedian(e[:nG]))),3),"hand places",round(float(np.exp(np.nanmedian(e[nG:]))),3),"seconds",round(time.time()-t0),flush=True)
np.savez_compressed("g1.npz",**O)
