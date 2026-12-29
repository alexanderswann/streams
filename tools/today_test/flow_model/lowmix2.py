import pandas as pd,numpy as np
cv=dict(np.load("cvk.npz")) ; G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); a=pd.DataFrame(dict(site=np.r_[G.site_no.values,S.site.values],map=np.r_[G["map"].values,S["map"].values],k=np.r_[cv["K"][:,12:20].min(1),cv["Kh"][:,12:20].min(1)],low=cv["low"],km2=np.r_[G.km2.values,S.ka.where(S.ka>0,S.area).values],hand=np.r_[np.zeros(len(G)),np.ones(len(S))]))
D=[]
for m in ("lexington_va","central_pa","w_nc","n_georgia","se_pa","smokies","central_vt"):
    q=pd.read_csv(f"lowmix_{m}.csv",dtype={"site":str}).drop_duplicates("site"); b=a[a["map"]==m].drop_duplicates("site").merge(q,on="site"); b["mine"]=b.k+np.log(b.km2); b["card"]=b.ours+b.c; b["raw"]=b.ours; D.append(b)
D=pd.concat(D); D=D[np.isfinite(D.mine)&np.isfinite(D.card)&np.isfinite(D.est)]; f=lambda e:f"x{np.exp(np.median(abs(e))):.2f} ({np.exp(np.median(e)):.2f}) {np.sqrt(np.mean(np.clip(e,-2.5,2.5)**2)):.2f}"
for nm,Q in (("Lexington",D[D["map"]=="lexington_va"]),("other East",D[D["map"]!="lexington_va"]),("all",D)):
    for lo,hi in ((0,1),(1,2.5),(2.5,5),(5,25),(25,1e5),(0,5),(0,1e5)):
        q=Q[(Q.km2/2.59>=lo)&(Q.km2/2.59<hi)]
        if len(q)>9: print(f"{nm:10s} {lo}-{hi} n={len(q)}","card before",f(q.raw-q.est),"| card corrected",f(q.card-q.est),"| mine",f(q.mine-q.est),"|",*[f"{v}: {f((1-v)*q.mine+v*q.card-q.est)}" for v in (.25,.4,.5)])
