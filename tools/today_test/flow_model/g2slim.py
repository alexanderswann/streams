"""the late-summer low as the maps define it (middle summer's lowest July-October monthly mean, handflow.places' est) learned at every place measured on all 14 maps, each river hidden: trees on what we hold of every stretch of every map (no base-flow index, no StreamCat), then the neighbours' leftover kriged. Two ways: the low itself, and what to multiply the maps' own figure by -> g2slim.csv (cmp1.csv's rows + lvl, res, avg)"""
from uf import *; import sys
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; A=pd.concat([G.assign(site=G.site_no),S],ignore_index=True); cv=pd.read_pickle("cv.pkl"); A["g"]=np.r_[cv["g"],cv["gh"]]; A["f10"]=np.r_[cv["f10"],cv["f10h"]]; XA,nm=feats(A); keep=[i for i,c in enumerate(nm) if not(c in("qv","yv","y5","unc","ssgw","s8","sa","tn","c5","ice","runoff") or "bfi" in c or c.startswith("sc_") or c in("bud","sno"))]; A["ix"]=np.arange(len(A))
C=pd.read_csv("cmp1.csv",dtype={"site":str},low_memory=False).drop_duplicates(["map","site"]).reset_index(drop=True); C=C.merge(A.drop_duplicates(["map","site"])[["map","site","ix","f10","lat","lon"]].rename(columns=dict(lat="la_",lon="lo_")),on=["map","site"]); C=C[np.isfinite(C.est)&np.isfinite(C.ours)].reset_index(drop=True); lk=C.ln_ka.values.astype(float); ours=C.ours.values-lk; y=np.clip(C.est.values,np.log(.01),None)-lk; X=np.c_[XA[C.ix.values][:,keep],ours]; X0=X[:,:-1]; g=C.g.values; f10=C.f10.values; gau=C.kind.eq("gauge").values; w=np.where(gau,1.,np.clip(C.n.values.astype(float)/8,.15,.8)); xy=np.c_[C.lo_*np.cos(np.radians(C.la_)),C.la_].astype(float)*69.0; nug=np.where(gau,.06,.25)/w
print(len(C),"places",len(set(g)),"rivers; things known",X.shape[1]); RES=np.clip(y-ours,-3,3)
def outer(f,kind):
    tr=np.flatnonzero(f10!=f); te=np.flatnonzero(f10==f); fi=pd.Series(g[tr]).map({r:i%6 for i,r in enumerate(np.random.default_rng(f).permutation(np.unique(g[tr])))}).values; XX=X; T=RES if kind=="res" else y; P=np.zeros(len(tr))
    for j in range(6): P[fi==j]=fit(XX[tr[fi!=j]],T[tr[fi!=j]],w[tr[fi!=j]],200).predict(XX[tr[fi==j]])
    p=fit(XX[tr],T[tr],w[tr],400).predict(XX[te]); return f,te,p,tr,P
O={}; ps=[(0.,)]+[(s,mi,1.5,.02,150) for s in (.05,.12) for mi in (8,15,30)]
for kind in ("lvl","res"):
    R=Parallel(3)(delayed(outer)(f,kind) for f in range(10)); T=RES if kind=="res" else y
    for p in ps:
        k=np.zeros(len(C))
        for f,te,p_,tr,P in R: k[te]=p_+(cov(xy[te],lk[te],xy[tr],lk[tr],p)@np.linalg.solve(cov(xy[tr],lk[tr],xy[tr],lk[tr],p)+np.diag(nug[tr]),T[tr]-P) if p[0] else 0)
        O[kind,p]=k+(ours if kind=="res" else 0); e=abs(O[kind,p]-y); print(kind,p,"off: all",round(float(np.exp(np.median(e))),3),"gauges",round(float(np.exp(np.median(e[gau]))),3),"hand",round(float(np.exp(np.median(e[~gau]))),3),"rms",round(float(np.sqrt(np.mean(np.minimum(e,2.5)**2))),3),flush=True)
p=(.05,15,1.5,.02,150)
for k in ("lvl","res"): C[k]=O[k,p]+lk
C["avg"]=.5*(C.lvl+C.res); C["avgcard"]=.5*(C.avg+C.card); C.to_csv("g2slim.csv",index=False)
for c in ("score","card","m_nobfi","lvl","res","avg","avgcard"): e=abs(C[c]-C.est); print(c,"all",round(float(np.exp(e.median())),3),"gauges",round(float(np.exp(e[gau].median())),3),"hand",round(float(np.exp(e[~gau].median())),3),"rms",round(float(np.sqrt(np.mean(np.minimum(e,2.5)**2))),3), "West rms",round(float(np.sqrt(np.mean(np.minimum(e[C["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"])],2.5)**2))),3))
