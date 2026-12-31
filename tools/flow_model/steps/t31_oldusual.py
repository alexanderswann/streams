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
rec=[]
for a,(i,q) in enumerate(zip(v6[sel],g_)):
    m=str(O["map"][i]); mi=O["km2"][i]/2.59; o=Q[q]; f0,f1=u[a]+OL[a],u[a]+NW[a]; ok=np.isfinite(o)&np.isfinite(f0)&np.isfinite(f1); r0=np.array(oldj[m]["range"])[int(np.nan_to_num(p6["L"][i,ln_.index("carb_ws")])>=.3),np.searchsorted([5,25,100],mi,"right")][se,quart(OL[a])]; w=np.where(NW[a]<-.25,0,np.where(NW[a]>.25,2,1)); r1=T_[np.searchsorted(R["spread"],sp[i],"right"),np.searchsorted(R["sq_mi"],mi,"right")][se,w]**W[m]["wide"]
    for c,t in (("Jul-Oct",ok&np.isin(mo,[7,8,9,10])),("all year",ok)):
        if t.sum()<60: continue
        X=lambda f,by:100*np.nanmean(right(f[t],o[t],by)); I=lambda f,r_:100*np.mean((o[t]>=f[t]+np.log(r_[t,0]))&(o[t]<=f[t]+np.log(r_[t,1]))); rec.append((m,"gauge",int(i),str(O["name"][i])[:34],mi,bool(lime[i]),c,np.minimum(abs(o-f0)[t],1.5).mean(),np.minimum(abs(o-f1)[t],1.5).mean(),X(f0,.5),X(f1,.5),X(f0,.25),X(f1,.25),I(f0,r0),I(f1,r1),float(r_[rows[q]]) if False else int(r[rows[q]])))
# hand measurements
v=pd.read_csv("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/visits.csv",dtype={"site_no":str},low_memory=False); v=v[v["map"].isin(["jackson","lexington_va","central_vt"])]; hand={(s,m):i for i,(s,m,g1) in enumerate(zip(O["site"],O["map"],O["gauge"])) if not g1}; v["i"]=[hand.get(k,-1) for k in zip(v.site_no,v["map"])]; v["d"]=[(dt.date.fromisoformat(x[:10])-day0).days for x in v.date]; v=v[(v.i>=0)&(v.d>=0)&(v.d<ND)&(v.cfs>=0)]; v=v[~O["closed"][v.i]].copy(); zi={(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"])) if not z["gauge"][i]} if "gauge" in z else {(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"])) if not g[i]}
def at(i,ds,new):
    f=[(E._f(c),w) for c,w in (("tmean9120",3.1),("precip9120",.36))] if new else []; d=np.hypot(*(XY[rows]-XY[i]).T); k=np.flatnonzero(use&(r[rows]!=r[i])&(d<=(150 if new else 100))); k=k[np.argsort(d[k])][:25]; a=rows[k]; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1])/60+abs(la[a][:,None]-la[a][None])/(6*np.log(10))+sum(abs(q[a][:,None]-q[a][None])/w for q,w in f); d0=d[k]/60+abs(la[a]-la[i])/(6*np.log(10))+sum(abs(q[a]-q[i])/w for q,w in f); C=np.exp(-D)+4+.08*np.eye(len(k)); c0=np.exp(-d0)+4; o=[]
    for t in ds: x=Z[k,t]; m=np.isfinite(x); o.append(solve(C[np.ix_(m,m)],c0[m])@x[m] if m.sum()>1 else np.nan)
    return np.array(o)
for i,q in v.groupby("i"):
    m=str(O["map"][i]); j=zi.get((str(O["site"][i]),m)); usual=p6["old11"][i]
    if j is None or not np.isfinite(usual).all(): continue
    ds=q.d.values; un=onday(usual)[ds]+np.log(O["km2"][i]); f0,f1=un+at(j,ds,False),un+at(j,ds,True); o=np.log(np.maximum(q.cfs.values,.01)); mi=O["km2"][i]/2.59; w=f1-un; r1=T_[np.searchsorted(R["spread"],sp[i],"right"),np.searchsorted(R["sq_mi"],mi,"right")][se[ds],np.where(w<-.25,0,np.where(w>.25,2,1))]**W[m]["wide"]; r0=np.array(oldj[m]["range"])[int(np.nan_to_num(p6["L"][i,ln_.index("carb_ws")])>=.3),np.searchsorted([5,25,100],mi,"right")][se[ds],1]
    for c,t in (("Jul-Oct",np.isin(mo[ds],[7,8,9,10])&np.isfinite(f0)&np.isfinite(f1)),("all year",np.isfinite(f0)&np.isfinite(f1))):
        if t.any(): X=lambda f,by:100*np.nanmean(right(f[t],o[t],by)); I=lambda f,r_:100*np.mean((o[t]>=f[t]+np.log(r_[t,0]))&(o[t]<=f[t]+np.log(r_[t,1]))); rec.append((m,"hand",int(i),str(O["name"][i])[:34],mi,bool(lime[i]),c,np.minimum(abs(o-f0)[t],1.5).mean(),np.minimum(abs(o-f1)[t],1.5).mean(),X(f0,.5),X(f1,.5),X(f0,.25),X(f1,.25),I(f0,r0),I(f1,r1),int(r[j])))
d=pd.DataFrame(rec,columns="map src i name mi lime season miss0 miss1 w50_0 w50_1 w25_0 w25_1 in0 in1 riv".split()); d.to_pickle("out/t31.pkl")
for m in ("lexington_va","jackson","central_vt"):
    print("\n"+m)
    for c in ("Jul-Oct","all year"):
        for n,k in (("all gauges",d.src=="gauge"),("under 25 sq mi, gauges and hand",d.mi<25),("limestone, gauges and hand",d.lime),("the rest",(d.mi>=25)&~d.lime)):
            q=d[(d["map"]==m)&(d.season==c)&k]; 
            if len(q): s=q[["miss0","miss1","w50_0","w50_1","w25_0","w25_1","in0","in1"]].mean(); print(f"  {c:8s} {n:32s} {(q.src=='gauge').sum():3d} g {(q.src=='hand').sum():3d} h {q.riv.nunique():3d} rivers | miss {s.miss0:.3f} -> {s.miss1:.3f}{'  WORSE' if s.miss1>s.miss0+.03 else ''} | within 50 % {s.w50_0:.0f} -> {s.w50_1:.0f}, 25 % {s.w25_0:.0f} -> {s.w25_1:.0f} | inside {s.in0:.0f} -> {s.in1:.0f}")
