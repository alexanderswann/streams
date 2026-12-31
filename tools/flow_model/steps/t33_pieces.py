"""Jackson, Virginia (and Vermont beside them): the OLD usual flow with the page's kind of news and range, against the OLD usual flow with the NEW news and range. Open rivers, each hidden whole: gauges' days and hand measurements together, a place counts once. By size and limestone, as the pass line asks: no worse = mean miss (ln, capped at 1.5) not over by more than 0.03"""
import sys,json,io,gzip,base64; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import e1_daily as E,pandas as pd
O=np.load("out/v6/places.npz"); p6=np.load("out/v6/p.npz"); ln_=[str(x) for x in p6["lnames"]]; nm_=[str(x) for x in p6["names"]]; m3=np.load("out/m3.npz"); m10=np.load("out/m10.npz"); idx=m10["idx"]; v6=np.array([{s:i for i,s in enumerate(O["site"]) if O["gauge"][i]}[s] for s in m10["sites"][idx]]); lime=np.maximum(np.nan_to_num(p6["X"][:,nm_.index("carbresid")]),100*np.nan_to_num(p6["L"][:,ln_.index("carb_ws")]))>=20
now={s:i for i,s in enumerate(z["site"][rows].astype(str))}; sel=np.flatnonzero(np.isin(O["map"][v6],["jackson","lexington_va","central_vt"])); g_=np.array([now[str(O["site"][i])] for i in v6[sel]]); u=onday(p6["old11"][v6[sel]])+np.log(O["km2"][v6[sel]])[:,None]; use=live&opn; L0=E.LIKE; NW=np.array(Parallel(3)(delayed(news)(i,use) for i in g_))
def pg(i): E.LIKE=[]; return news(i,use,reach=100)
OL=np.array(Parallel(3)(delayed(pg)(i) for i in g_)); R=json.load(open("prod/range.json")); sp=m3["Q"][:,1]-m3["Q"][:,0]; oldj={m:json.load(open(f"out/page_4ae/{m}_flow.json")) for m in ("central_vt","jackson","lexington_va")}; T_=np.array(R["range"]); W=json.load(open("out/wide.json")); se=np.isin(np.round(hx).astype(int)%24,range(12,20)).astype(int)
def quart(N_):
    o=np.full(ND,1)
    for c in ([12,1,2],[3,4,5],[6,7,8],[9,10,11]): t=np.isin(mo,c); a,b=np.nanpercentile(N_[t],[25,75]); o[t]=np.where(N_[t]<=a,0,np.where(N_[t]>=b,2,1))
    return o
OLDP=load(["old"])["old"]
carb=np.nan_to_num(p6["L"][:,ln_.index("carb_ws")]); rec=[]
def add(m,src,i,t,o,f0,f1,un,w0):      # one line a day: everything the ranges need
    ok=np.isfinite(o)&np.isfinite(f0)&np.isfinite(f1); t,o,f0,f1,un,w0=[x[ok] for x in (t,o,f0,f1,un,w0)]; rec.append(pd.DataFrame(dict(map=m,src=src,i=i,mi=O["km2"][i]/2.59,lime=bool(lime[i]),c=int(carb[i]>=.3),k=int(np.searchsorted(R["spread"],sp[i],"right")),mo=mo[t],se=se[t],o=o,f0=f0,f1=f1,un=un,w0=w0)))
rg_=np.random.default_rng(0)
for a,(i,q) in enumerate(zip(v6[sel],g_)): t=np.sort(rg_.choice(np.flatnonzero(np.isfinite(Q[q])),min(900,int(np.isfinite(Q[q]).sum())),replace=False)); add(str(O["map"][i]),"gauge",int(i),t,Q[q][t],(u[a]+OL[a])[t],(u[a]+NW[a])[t],u[a][t],quart(OL[a])[t])
# hand measurements
v=pd.read_csv("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/visits.csv",dtype={"site_no":str},low_memory=False); v=v[v["map"].isin(["jackson","lexington_va","central_vt"])]; hand={(s,m):i for i,(s,m,g1) in enumerate(zip(O["site"],O["map"],O["gauge"])) if not g1}; v["i"]=[hand.get(k,-1) for k in zip(v.site_no,v["map"])]; v["d"]=[(dt.date.fromisoformat(x[:10])-day0).days for x in v.date]; v=v[(v.i>=0)&(v.d>=0)&(v.d<ND)&(v.cfs>=0)]; v=v[~O["closed"][v.i]].copy(); zi={(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"])) if not z["gauge"][i]} if "gauge" in z else {(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"])) if not g[i]}
def at(i,ds,new):
    f=[(E._f(c),w) for c,w in (("tmean9120",3.1),("precip9120",.36))] if new else []; d=np.hypot(*(XY[rows]-XY[i]).T); k=np.flatnonzero(use&(r[rows]!=r[i])&(d<=(150 if new else 100))); k=k[np.argsort(d[k])][:25]; a=rows[k]; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1])/60+abs(la[a][:,None]-la[a][None])/(6*np.log(10))+sum(abs(q[a][:,None]-q[a][None])/w for q,w in f); d0=d[k]/60+abs(la[a]-la[i])/(6*np.log(10))+sum(abs(q[a]-q[i])/w for q,w in f); C=np.exp(-D)+4+.08*np.eye(len(k)); c0=np.exp(-d0)+4; o=[]
    for t in ds: x=Z[k,t]; m=np.isfinite(x); o.append(solve(C[np.ix_(m,m)],c0[m])@x[m] if m.sum()>1 else np.nan)
    return np.array(o)
for i,q in v.groupby("i"):
    m=str(O["map"][i]); j=zi.get((str(O["site"][i]),m)); usual=OLDP[j] if j is not None else None
    if usual is None or not np.isfinite(usual).all(): continue
    ds=q.d.values; un=onday(usual)[ds]+np.log(O["km2"][i]); a0,a1=at(j,ds,False),at(j,ds,True); add(m,"hand",int(i),ds,np.log(np.maximum(q.cfs.values,.01)),un+a0,un+a1,un,np.where(a0<-.25,0,np.where(a0>.25,2,1)))
pd.concat(rec,ignore_index=True).to_pickle("out/t33.pkl"); print("days",sum(map(len,rec)),"places",len(rec))
