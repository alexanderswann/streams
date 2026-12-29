"""the range for the page: the real flow over the estimate (learned usual flow x the page's own blend), 8 days in 10, by size, season and the neighbours' water; East's hidden rivers, each gauge the same weight; one stretch factor so that 80 % of Lexington's own hidden days are inside -> range.json; checked on rivers left out"""
import numpy as np,pandas as pd,json
z=np.load("news.npz"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); g=G.iloc[z["D"]].reset_index(drop=True); R=np.load("rainadd.npz"); w=slice(int(R["t0"]),int(R["t1"])); d=pd.date_range("2010-10-01",periods=z["Q"].shape[1])[w]; P=np.load("page.npz")["page"]; Q,new,so=[z[k][:,w].astype(float) for k in ("Q","new","so")]; cv=pd.read_pickle("cv.pkl"); riv=cv["g"][z["D"]]; mix=pd.read_csv("lowmix_all.csv",dtype={"site":str}) if False else None
est=new+P; err=np.log(np.maximum(np.exp(Q),.05))-np.log(np.maximum(np.exp(est),.05)); E_=~g["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values; sw=np.nanmedian(so,1)[:,None]; zc=np.where(P/so<-.674,0,np.where(P/so>.674,2,1)); su=np.isin(d.month,[7,8,9,10]).astype(int); mi=g.km2.values/2.59; sz=np.digitize(mi,[5,25,100]); lex=(g["map"]=="lexington_va").values
def table(use):
    T=np.zeros((4,2,3,2))
    for s in range(4):
        for a in (0,1):
            for c in range(3):
                e,wt=[],[]
                for i in np.flatnonzero(use&(sz==s)):
                    k=(su==a)&(zc[i]==c)&np.isfinite(err[i]); 
                    if k.sum()>=10: e.append(err[i,k]); wt.append(np.full(k.sum(),1/k.sum()))
                e,wt=np.concatenate(e),np.concatenate(wt); o=np.argsort(e); cw=np.cumsum(wt[o])/wt.sum(); T[s,a,c]=e[o][np.searchsorted(cw,.1)],e[o][np.searchsorted(cw,.9)]
    return T
def inside(T,f,who): return np.nanmean([np.nanmean(np.where(np.isfinite(err[i]),(err[i]>=f*T[sz[i],su,zc[i],0])&(err[i]<=f*T[sz[i],su,zc[i],1]),np.nan)) for i in np.flatnonzero(who)])
T=table(E_); f=min(np.arange(.8,2,.02),key=lambda f:abs(inside(T,f,lex)-.8)); print("Lexington's stretch",round(f,2),"inside: East",round(inside(T,1,E_),3),"Lexington",round(inside(T,f,lex),3))
# left out: rivers in ten parts, table and stretch from the others
rs=pd.Series(riv).map({r:k%10 for k,r in enumerate(np.random.default_rng(4).permutation(np.unique(riv)))}).values; A=[]
for q in range(10):
    t=E_&(rs!=q); T_=table(t); f_=min(np.arange(.8,2,.02),key=lambda f:abs(inside(T_,f,lex&(rs!=q))-.8)); [A.append((i,inside(T_,f_,np.arange(len(g))==i))) for i in np.flatnonzero(lex&(rs==q))]
A=pd.DataFrame(A,columns=["i","in"]); A["sz"]=sz[A.i]; print("Lexington, left out: inside",round(A["in"].mean(),3),A.groupby("sz")["in"].agg(["size","mean"]).round(2).to_dict())
O=np.exp(f*T).round(2); print(O.reshape(4,2,3,2).tolist()); json.dump(dict(sq_mi=[5,25,100],range=O.tolist(),inside=round(float(A["in"].mean()),2),gauges=int(E_.sum())),open("range.json","w"))
