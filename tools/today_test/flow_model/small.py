"""a creek without a segment of its own: Lexington's small places (gauges and visits, under 25 sq mi) read as if they had none, by the next segment below that drains at least 1.8 times as much"""
from uf import *; import uf
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); U=np.load("usual.npy"); S["km2"]=S.ka.where(S.ka>0,S.area); nG=len(G); A=pd.concat([G,S],ignore_index=True); cv=pd.read_pickle("cv.pkl"); g=np.r_[cv["g"],cv["gh"]]; f10=np.r_[cv["f10"],cv["f10h"]]; low=cv["low"]; la=np.log(A.km2.values); w=np.r_[np.clip(G.yrs.fillna(1).values/10,.3,1.),np.clip(S.n.values/8,.15,.8)]
sc=pd.concat([pd.read_csv("sc.csv"),pd.read_csv("sc_lexington_va.csv")]).drop_duplicates("comid").set_index("comid"); uf.SCT=sc; X,nm=feats(A)
x=pd.read_pickle("ft_lexington_va.csv") if False else pd.read_csv("ft_lex_small.csv",low_memory=False); ix=pd.Series(np.arange(len(x)),index=x.sid); down=x.down.values
B=A.copy(); T=np.flatnonzero((A["map"]=="lexington_va")&(A.km2<64.7)&np.isfinite(low)); ok=[]; C=["comid","v2km2","nf7","nf8","nf9","nf10","qa_07","qa_08","qa_09","qa_10","runoff"]+[f"vic{i}" for i in range(1,13)]
for i in T:
    j=ix.get(A.sid[i],-1); n=0
    while j>=0 and n<400 and not (x.v2km2[j]>=1.8*A.km2[i] and x.nf8[j]==x.nf8[j]): j=down[j]; n+=1
    if j>=0 and x.v2km2[j]/A.km2[i]<40: ok.append(i); [B.__setitem__(c,B[c]) for c in ()]; B.loc[i,C]=x.loc[j,C].values
ok=np.array(ok); Xb,_=feats(B); P,Q=np.full(len(A),np.nan),np.full(len(A),np.nan); k=np.isfinite(low)
for f in range(10): tr=k&(f10!=f); te=ok[f10[ok]==f]; m=fit(X[tr],low[tr],w[tr]); P[te],Q[te]=m.predict(X[te]),m.predict(Xb[te])
mi=A.km2.values/2.59; nf=np.log(A[["nf7","nf8","nf9","nf10"]].astype(float).min(axis=1)).values; nb=np.log(B[["nf7","nf8","nf9","nf10"]].astype(float).min(axis=1)).values; f=lambda e:f"x{np.exp(np.nanmedian(abs(e))):.2f}"
for a,b in ((0,5),(5,25)): q=ok[(mi[ok]>=a)&(mi[ok]<b)]; print(f"{a}-{b} sq mi: {len(q)} places; own segment: natural flows {f(nf[q]-low[q])}, trees {f(P[q]-low[q])}; by the segment below: natural flows {f(nb[q]-low[q])}, trees {f(Q[q]-low[q])}")
