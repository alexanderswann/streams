"""August and September day by day: the same shape of the season and the same news of the day for all, only the level of the low differs: what the score reads, what the cards show, the learned one, half and half. At the gauges (Oct 2019 - Sep 2024, river hidden) and at the places USGS visited since Oct 2010 -> cmp5.csv"""
import pandas as pd,numpy as np; C=pd.read_csv("g2.csv",dtype={"site":str},low_memory=False).drop_duplicates(["map","site"]).set_index(["map","site"]); ME=dict(score="score",card="card",learned="avg",mix="avgcard"); W=["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]; rng=np.random.default_rng(2); O=[]
z=np.load("news.npz"); P=np.load("page.npz")["page"]; G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False).iloc[z["D"]].reset_index(drop=True); d=pd.date_range("2010-10-01",periods=z["Q"].shape[1]); T=P.shape[1]; t0=int(np.load("rainadd.npz")["t0"]); w=slice(t0,t0+T); dd=d[w]; Q,own,new=[z[k][:,w].astype(float) for k in ("Q","own","new")]; as_=np.isin(dd.month,[8,9]); Z=Q-own; hx=np.isin(d.month,[7,8,9,10]); ZA=(z["Q"]-z["own"]).astype(float)[:,hx]
def one(e,t):
    a,b=np.exp(e),np.exp(t); dry=(a<.1)&(b<.1); er=np.where(dry,0,e-t); return np.median(abs(er)),((abs(a/b-1)<=.25)|dry).mean(),((abs(a/b-1)<=.5)|dry).mean()
for i,(m,s,k) in enumerate(zip(G["map"],G.site_no,G.km2)):
    if (m,s) not in C.index: continue
    c=C.loc[(m,s)]; lo=np.nanpercentile(ZA[i],25)
    for wa,q in (("Aug-Sep",as_&np.isfinite(Q[i])),("Aug-Sep low water",as_&np.isfinite(Q[i])&(Z[i]<lo))):
        if q.sum()<15: continue
        for n,v in ME.items(): O.append(("gauges",wa,m,s,c.g,k/2.59,n,int(q.sum()),*one(new[i,q]-c.m_t_cv+c[v]+P[i,q],Q[i,q])))
V=pd.read_csv("visits.csv",dtype={"site_no":str}); V=V[V.mo.isin([8,9])&V.est.notna()]; V=V[[k in C.index for k in zip(V["map"],V.site_no)]]
for wa,u in (("Aug-Sep",V),("Aug-Sep low water",V[V.est<V.usual-.2])):
    for (m,s),q in u.groupby(["map","site_no"]):
        c=C.loc[(m,s)]
        for n,v in ME.items(): O.append(("visited",wa,m,s,c.g,c.km2/2.59,n,len(q),*one(q.est.values-c.m_t_cv+c[v],q.obs.values)))
r=pd.DataFrame(O,columns="where water map site river sq_mi method days off in25 in50".split()); r.to_csv("cmp5.csv",index=False); r["size"]=pd.cut(r.sq_mi,[0,5,25,100,1e9],labels=["under 5","5-25","25-100","over 100"]).astype(str)
def line(q,nm):
    n=q.site.nunique(); o=dict(what=nm,places=n)
    if n<5: return None
    for v,f in (("off",lambda x:round(float(np.exp(x.median())),2)),("in25",lambda x:round(100*x.mean())),("in50",lambda x:round(100*x.mean()))):
        for me in ME: o[f"{v} {me}"]=f(q[q.method==me][v])
    p=q.assign(rv=q["map"]+q.river.astype(str)).pivot_table(index=["rv","map","site"],columns="method",values="in50"); 
    for a in ("score","card"): g=(p.learned-p[a]).groupby("rv").sum().values; o["sure>"+a]=round(100*np.mean([g[rng.integers(0,len(g),len(g))].sum()>0 for _ in range(1500)]))
    return o
pd.set_option("display.width",300)
for wh in ("gauges","visited"):
    for wa in ("Aug-Sep","Aug-Sep low water"):
        q=r[(r["where"]==wh)&(r.water==wa)]; L=[line(q,"all"),line(q[~q["map"].isin(W)],"East"),line(q[q["map"].isin(W)],"West")]+[line(q[q["size"]==s],s) for s in ("under 5","5-25","25-100","over 100")]+[line(q[q["map"]==m],m) for m in sorted(q["map"].unique())]; print("\n",wh,wa); print(pd.DataFrame([x for x in L if x]).to_string(index=False))
