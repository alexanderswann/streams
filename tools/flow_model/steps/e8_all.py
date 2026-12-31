"""e8_visits for all 14 maps with m3's hidden usual -> out/e8_all.csv (i, date, o, new, nw)"""
import os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import e1_daily as E,pandas as pd
v=pd.read_csv("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/visits.csv",dtype={"site_no":str},low_memory=False); U=np.load("out/m3.npz")["K"]; hand={(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"])) if not g[i]}; v["i"]=[hand.get((s,m),-1) for s,m in zip(v.site_no,v["map"])]; v["d"]=[(dt.date.fromisoformat(x[:10])-day0).days for x in v.date]; v=v[(v.i>=0)&(v.d>=0)&(v.d<ND)&(v.cfs>=0)]; v=v[op[v.i]&np.isfinite(U[v.i]).all(1)].copy(); use=live&opn
def newsat(i,ds):
    d=np.hypot(*(XY[rows]-XY[i]).T); k=np.flatnonzero(use&(r[rows]!=r[i])&(d<=150)); k=k[np.argsort(d[k])][:25]; a=rows[k]; f=[(E._f(c),w) for c,w in (("tmean9120",3.1),("precip9120",.36))]; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1])/60+abs(la[a][:,None]-la[a][None])/(6*np.log(10))+sum(abs(q[a][:,None]-q[a][None])/w for q,w in f); d0=d[k]/60+abs(la[a]-la[i])/(6*np.log(10))+sum(abs(q[a]-q[i])/w for q,w in f); C=np.exp(-D)+4+.08*np.eye(len(k)); c0=np.exp(-d0)+4; out=[]
    for t in ds: x=Z[k,t]; m=np.isfinite(x); out.append(solve(C[np.ix_(m,m)],c0[m])@x[m] if m.sum()>1 else np.nan)
    return np.array(out)
v["new"]=np.nan; v["nw"]=np.nan
for i,q in v.groupby("i"): w=newsat(i,q.d.values); v.loc[q.index,"nw"]=w; v.loc[q.index,"new"]=onday(U[i][None])[0][q.d.values]+la[i]+w
v["o"]=np.log(np.maximum(v.cfs,.01)); v["mi2"]=z["km2"][v.i]/2.59; v["riv"]=r[v.i]; v["day"]=v.date.str[:10]; v[["i","map","site_no","day","mo","cfs","o","new","nw","mi2","riv"]].to_csv("out/e8_all.csv",index=False)
for t,k in (("all",v.i>=0),*((m,v["map"]==m) for m in sorted(v["map"].unique()))):
    s=f"{t:14s}"
    for a,b in ((0,5),(5,15),(15,1e9)):
        q=v[k&(v.mi2>=a)&(v.mi2<b)&v.mo.isin([7,8,9,10])&v.new.notna()]
        if len(q)<3: s+=" | -"; continue
        w=1/q.groupby("i").i.transform("size"); f=lambda by:100*np.average((abs(np.exp(q.new-q.o)-1)<=by)|((np.exp(q.new)<.1)&(q.cfs<.1)),weights=w); s+=f" | {a}-{b:.0f} mi2: {q.i.nunique()} places {q.riv.nunique()} rivers {f(.25):.0f}/{f(.5):.0f} x{np.exp(np.median(abs(q.new-q.o))):.2f}"
    print(s)
