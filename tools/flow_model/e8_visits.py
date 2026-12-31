"""days on which somebody only came by and measured (mostly small creeks): the day's estimate, the river hidden, against what was read. Oct 2010 - today"""
import os,sys; sys.path.insert(0,"code"); os.environ.pop("WIN",None); sys.argv=["x"]; from e1_daily import *
v=pd.read_csv(FM+"visits.csv",dtype={"site_no":str},low_memory=False) if "pd" in globals() else __import__("pandas").read_csv("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/visits.csv",dtype={"site_no":str},low_memory=False)
U=final(); hand={(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"])) if not g[i]}; v["i"]=[hand.get((s,m),-1) for s,m in zip(v.site_no,v["map"])]; v["d"]=[(dt.date.fromisoformat(x[:10])-day0).days for x in v.date]; v=v[(v.i>=0)&(v.d>=0)&(v.d<ND)&(v.cfs>=0)]; v=v[op[v.i]&np.isfinite(U[v.i]).all(1)&v["map"].isin(MAPS)]; use=live&opn; print(len(v),"visits at",v.i.nunique(),"places")
def one(i):
    global rows
    return None
import e1_daily as E
def newsat(i,ds,like=True):      # as news(), at a place without a gauge
    d=np.hypot(*(XY[rows]-XY[i]).T); reach=150 if like else 100; k=np.flatnonzero(use&(r[rows]!=r[i])&(d<=reach)); k=k[np.argsort(d[k])][:25]; a=rows[k]; f=[(E._f(c),w) for c,w in (("tmean9120",3.1),("precip9120",.36))] if like else []; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1])/60+abs(la[a][:,None]-la[a][None])/(6*np.log(10))+sum(abs(q[a][:,None]-q[a][None])/w for q,w in f); d0=d[k]/60+abs(la[a]-la[i])/(6*np.log(10))+sum(abs(q[a]-q[i])/w for q,w in f); C=np.exp(-D)+4+.08*np.eye(len(k)); c0=np.exp(-d0)+4; out=[]
    for t in ds: x=Z[k,t]; m=np.isfinite(x); out.append(solve(C[np.ix_(m,m)],c0[m])@x[m] if m.sum()>1 else np.nan)
    return np.array(out)
v["new"]=np.nan; v["newp"]=np.nan
for i,q in v.groupby("i"): u=onday(U[i][None])[0][q.d.values]+la[i]; v.loc[q.index,"new"]=u+newsat(i,q.d.values); v.loc[q.index,"newp"]=u+newsat(i,q.d.values,False)
v["o"]=np.log(np.maximum(v.cfs,.01)); v["mi2"]=z["km2"][v.i]/2.59; v["riv"]=r[v.i]; v["pg"]=v.page
def sh(e,q): a=(abs(np.exp(q[e]-q.o)-1)<=.5)|((np.exp(q[e])<.1)&(q.cfs<.1)); b=(abs(np.exp(q[e]-q.o)-1)<=.25)|((np.exp(q[e])<.1)&(q.cfs<.1)); w=1/q.groupby("i").i.transform("size"); return f"{100*np.average(b,weights=w):.0f}/{100*np.average(a,weights=w):.0f} x{np.exp(np.median(abs(q[e]-q.o))):.2f}"
for m in MAPS:
    for t,lo,hi in (("<5",0,5),("5-15",5,15),(">15",15,1e9)):
        q=v[(v["map"]==m)&(v.mi2>=lo)&(v.mi2<hi)&(v.pg.notna())]
        for s,mm in (("Jul-Oct",(7,8,9,10)),("rest",(1,2,3,4,5,6,11,12))):
            p=q[q.mo.isin(mm)]
            if len(p)>4: print(f"{m:13s} {t:5s} {s:8s} {p.i.nunique():3d} places {p.riv.nunique():3d} rivers {len(p):4d} visits | page now {sh('pg',p)} | new usual {sh('newp',p)} | and likeness {sh('new',p)}")
v.to_csv("out/e8_visits.csv",index=False)
