import numpy as np,pandas as pd,re,warnings; warnings.filterwarnings("ignore"); from joblib import Parallel,delayed; from sklearn.ensemble import ExtraTreesRegressor as ET
def rivers(G):
    """a number for each river: the same river line, or the same river's name within 40 miles"""
    core=lambda s:re.sub(r"[^A-Z ]","",re.split(r"\b(AT|NEAR|NR|ABOVE|ABV|BELOW|BLW|BL|AB|A)\b",str(s).upper())[0]).strip(); n=[core(s) for s in G.station_nm]; p=list(range(len(G)))
    def f(i):
        while p[i]!=i: p[i]=p[p[i]]; i=p[i]
        return i
    k={}; xy=np.c_[G.lat,G.lon*np.cos(np.radians(G.lat))]*69
    for i,(m,a) in enumerate(zip(G["map"],G.path)):
        if isinstance(a,str) or a==a: k.setdefault((m,a),[]).append(i)
    for v in k.values():
        for j in v[1:]: p[f(j)]=f(v[0])
    for i in range(len(G)):
        for j in range(i): 
            if n[i]==n[j] and len(n[i])>2 and np.hypot(*(xy[i]-xy[j]))<40: p[f(i)]=f(j)
    return np.array([f(i) for i in range(len(G))])
def feats(G,vic=True):
    a=G.km2.clip(lower=.05).values; L=lambda c,lo=1e-4: np.log(pd.to_numeric(G[c],errors="coerce").clip(lower=lo)); ok=(G.v2km2/G.km2).between(.33,40)      # a creek without a segment of its own reads the next one below, per square mile; how much bigger that is is told too (rat)
    x=dict(la=np.log(a),lat=G.lat,lon=G.lon,el=G.elev_m,be=G.be,bmx=G.bmx,bair=G.bair,h12=G.h1200,h18=G.h1800,h24=G.h2400,h30=G.h3000,gr=np.log(G.gradient_pct.clip(lower=.05)),carb=G.carb_ws,on=G.on_carb,c5=G.carb5,qv=G.qvol,yv=G.yvol,y5=G.yv5,unc=G.unc,bfi=G.bfi.fillna(G.bficat),ice=G.ice,air=G.air_aug,can=G.canopy_pct,ssgw=G.ssgw,s8=np.log((G.s8.fillna(0)/a).clip(lower=1e-4)),sa=np.log((G.s_all.fillna(0)/a).clip(lower=1e-4)),tn=np.log((G.tn_all.fillna(0)/a).clip(lower=1e-4)),so=G.so.where((G.v2km2/G.km2).between(.5,2)),rat=np.log((G.v2km2/G.km2).clip(.1,100)),pp07=G.pp07,pp08=G.pp08,pp09=G.pp09)
    for c in ["nf7","nf8","nf9","nf10","qa_07","qa_08","qa_09","qa_10","runoff"]+([f"vic{i}" for i in (1,3,4,5,6,7,8,9,10,12)] if vic else []): x[c]=(L(c) if c!="runoff" else np.log(G.runoff.clip(lower=1))).where(ok)
    global SCT
    if "SCT" not in globals(): SCT=pd.read_csv("sc.csv").drop_duplicates("comid").set_index("comid")
    for c in ("precip9120ws","tmean9120ws","tmin9120ws","tmax9120ws","elevws","hydrlcondws","wtdepws","permws","rckdepws","sandws","clayws","omws","bfiws","pctimp2019ws","runoffws"): x["sc_"+c]=(np.log if c in("precip9120ws","hydrlcondws","permws") else (lambda v:v))(SCT[c].reindex(G.comid).clip(lower=.001 if c in("precip9120ws","hydrlcondws","permws") else -99).reset_index(drop=True).set_axis(G.index)).where(ok)
    pr,tm=SCT.precip9120ws.reindex(G.comid).values,SCT.tmean9120ws.reindex(G.comid).values; pet=np.maximum(tm,0)*58.93+0*pr      # (a rough yearly thirst of the air, mm; Budyko's curve gives the water left over)
    ph=pet/np.maximum(pr,1); x["bud"]=pd.Series(np.log(np.clip(pr*(1-np.sqrt(ph*np.tanh(1/np.maximum(ph,.01))*(1-np.exp(-ph)))),5,None)),index=G.index).where(ok); x["sno"]=pd.Series(SCT.tmin9120ws.reindex(G.comid).values,index=G.index).where(ok)
    return pd.DataFrame(x).astype(float).fillna(-99).values,list(x)
def fit(X,Y,w,n=400): return ET(n,min_samples_leaf=2,max_features=.4,n_jobs=1,random_state=1).fit(X,Y,w)
def cov(xa,la,xb,lb,p):      # p: sill, miles, size (ln), a wider part
    d=np.hypot(xa[:,None,0]-xb[None,:,0],xa[:,None,1]-xb[None,:,1]); return p[0]*np.exp(-d/p[1]-abs(la[:,None]-lb[None])/p[2])+p[3]*np.exp(-d/p[4])
