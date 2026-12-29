"""the maps' own late-summer low against the learned one, at every place measured, its river hidden: a) the model's figure the score reads (dry_cfs), b) the figure the cards show (handflow.py as on main cf3557b), c) the learned level (g1.py), d) half and half of b and c -> cmp1.csv"""
import sys,types,os; sys.dont_write_bytecode=True; m0="lexington_va"; os.environ["AREA"]=m0; sys.path.insert(0,sys.argv[1])
c_=types.ModuleType("config"); c_.__getattr__=lambda k:{"CRS":5070,"REGIONS":{},"SHARED":"","AREA":m0}.get(k,(lambda *a,**q:"")); sys.modules["config"]=c_
import handflow as h,pandas as pd,numpy as np,warnings; warnings.filterwarnings("ignore")
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); g1=dict(np.load("g1.npz")); cv=pd.read_pickle("cv.pkl"); old=dict(np.load("cvk.npz"))
A=pd.DataFrame(dict(site=np.r_[G.site_no.values,S.site.values],map=np.r_[G["map"].values,S["map"].values],g=np.r_[cv["g"],cv["gh"]],km2=np.r_[G.km2.values,S.ka.where(S.ka>0,S.area).values],truth=cv["low"],t_cv=np.r_[old["K"][:,12:20].min(1),old["Kh"][:,12:20].min(1)],**{k:g1[k] for k in ("all","nobfi","nosc")})); D=[]
for m in sorted(G["map"].unique()):
    q=pd.read_csv(f"../sm10/lowq_{m}.csv",dtype={"site":str},low_memory=False); q=q[q.use&~q.old].reset_index(drop=True); gt=h.gate(q)
    # the river hidden: which figures stand against the trend (keep) told without the river's own gauges, else a hidden gauge would hold its own creek at the model's figure
    lim=np.max([np.clip((q.carb-h.LIMY[0])/(h.LIMY[1]-h.LIMY[0]),0,1),np.clip((q.ln_ka-np.log(h.BIG[0]))/np.log(h.BIG[1]/h.BIG[0]),0,1)],0); q["keep0"]=lim; g_=pd.factorize(q.path.where(q.path.notna(),-1.-np.arange(len(q))))[0]; k=min(h.FOLDS,g_.max()+1); out=np.zeros(len(q))
    if gt["trend"] or gt["line"]:
        for s in range(h.SEEDS):
            f=np.random.default_rng(s).permutation(g_.max()+1)[g_]%k
            for i in range(k):
                mm=h.fit(q[f!=i].reset_index(drop=True),gt["trend"],gt["line"]); t=q[f==i].copy(); t["keep"]=t.keep0; out[f==i]+=np.clip(h.predict(mm,t),-h.MOST,h.MOST)/h.SEEDS
    q["c"]=out; q["map"]=m; q["trend"]=gt["trend"]; D.append(q.drop_duplicates("site")); print(m,len(q),"correction used:",gt["trend"],gt["line"],flush=True)
D=pd.concat(D).merge(A.drop_duplicates(["map","site"]),on=["map","site"],how="inner"); la=np.log(D.km2); D["mi"]=D.km2/2.59
for v in ("t_cv","all","nobfi","nosc"): D["m_"+v]=D[v]+np.log(D.ka)
D["score"]=D.ours; D["card"]=np.where(D.free|D.ok,D.ours+D.c,D.ours); D["mix"]=.5*(D.card+D.m_nobfi); D.to_csv("cmp1.csv",index=False); print(len(D),"places; the two truths agree within",round(float((D.est-D.truth-np.log(D.km2)).abs().median()),3))
