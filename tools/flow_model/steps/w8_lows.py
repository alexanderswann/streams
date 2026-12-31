"""the usual late-summer low at every place measured by hand, from ALL its visits since 1950, in any month: each visit less the day's news (the 30 nearest gauges with a day then, other rivers', by miles, size, warmth, rain) and less the season's step (the shape the model gives the creek with its river hidden), put together by w10's weights, with an honest spread. Hand places in use (USGS, the states'), and USGS's places on creeks no map draws (w5, w6), natural ones -> out/w8.npz. Never-opened rivers: their places are left out here"""
import sys,time; sys.path[:0]=["prod","code"]; import numpy as np,pandas as pd,flowlearn as FL,train,features,csv; t0=time.time(); P=FL.Places("prod/places.npz"); W7=np.load("out/w7.npz"); Q=W7["q"]; gs={s:i for i,s in enumerate(W7["site"])}; nm=list(P.names); warm,rain=P.x[:,nm.index("tmean9120")].astype(float),P.x[:,nm.index("precip9120")].astype(float); full=np.isfinite(P.t24).all(1)
g=np.flatnonzero(P.gauge&full&~P.closed&np.array([str(s) in gs for s in P.site])&np.isfinite(warm)&np.isfinite(rain)); col=np.array([gs[str(s)] for s in P.site[g]]); keep=np.isfinite(Q[:,col]).any(0); g,col=g[keep],col[keep]; Q=Q[:,col]; ND=len(Q); days=pd.date_range("1950-01-01",periods=ND); hx=((days.month-1)*2+(days.day-8)/15).values; hi=np.floor(hx).astype(int); hf=hx-hi; on=lambda U,d:U[...,hi[d]%24]*(1-hf[d])+U[...,(hi[d]+1)%24]*hf[d]
U=(P.t24[g]+P.size[g][:,None]).astype(float); GX,GL,GW,GR=P.xy[g],np.log(P.km2[g]).astype(float),warm[g],rain[g]; EAST=["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]; WT={k:np.load(f) for k,f in ((True,"out/w10.npz"),(False,"out/w10w.npz"))}
KS=[]
for t in ("","s11","s12"):
    k=np.full((P.n,24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"]
    KS.append(k)
K=np.nanmean(KS,0); hand=np.flatnonzero(~P.gauge&~P.closed&(P.map!="")); d=pd.read_pickle("out/w6.pkl"); d=d[d.held&np.isfinite(d.comid)].copy()
# natural: the learning table's own word; and what a name says of dams
ln_=[]; rows=[]
for m,q in d.groupby("map"):
    L=train.held("raw/keep",m); r=L.reindex(q.comid); sd=(r.nabd_nrmstorws/(r.runoffws.clip(lower=5)*1000)*365).values; dry=(r.precip9120ws<650).values|(q.lon.values<-103); crop=(r.pctcrop2019ws+r.pcthay2019ws).values; ok=(r.canaldensws.values<.01)&(r.pctimp2019ws.values<15)&~(dry&(crop>2))&(np.nan_to_num(sd)<5); A=train.held("raw/keep",f"area_{m}").reindex(q.comid); e=abs(np.log(A.wsareasqkm.values/q.area_km2.values)); how=np.where(e<np.log(1.5),0,np.where(q.area_km2.values<1.5*A.catareasqkm.values,1,2)); ok&=how<2
    ws=r[[c for c in r if c.endswith("ws")]].rename(columns=lambda c:c[:-2]); ct=r[[c[:-2]+"cat" for c in r if c.endswith("ws")]].rename(columns=lambda c:c[:-3]); b=ws.where(pd.Series(how!=1,index=ws.index),ct); X=features.table(q.area_km2.values,q.lat.values,q.lon.values,b.reset_index(drop=True),fitted=False); assert list(X.columns)==nm,m; rows.append((m,q[ok],X.values[ok].astype("f4"),how[ok])); print(m,"new",len(q),"natural",int(ok.sum()),end="; ",flush=True)
shut=set(P.site[P.closed].astype(str))|{q["site"] for q in csv.DictReader(open("closed_rivers_2.csv"))}-set(P.site[~P.closed].astype(str)); BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}; T=[]
for m,q,X,how in rows:
    if not len(q): continue
    y,_=FL.usual(P,X,np.full((len(q),4),np.nan,"f4"),q.lat.values,q.lon.values,q.area_km2.values,BX[m],P.closed); T+=[dict(site=s,name=n_,map=m,lat=a,lon=o,km2=k,comid=c,X=x,how=h,y=v,new=True) for s,n_,a,o,k,c,x,h,v in zip(q.site_no,q.name,q.lat,q.lon,q.area_km2,q.comid,X,how,y)]
print(f"\nshapes of {len(T)} new places ({time.time()-t0:.0f} s)",flush=True)
T+=[dict(site=str(P.site[i]),name=str(P.name[i]),map=str(P.map[i]),lat=float(P.lat[i]),lon=float(P.lon[i]),km2=float(P.km2[i]),comid=np.nan,X=P.x[i],how=0,y=K[i],new=False,i=int(i)) for i in hand if np.isfinite(K[i]).all()]
V=pd.concat([pd.read_csv(f"{'/Users/mac/Fishing/local/test5-'+m if m in('central_vt','jackson','lexington_va') else '/Users/mac/Fishing'}/data/raw/{m}/_shared/flow/hand_flows.csv.gz",dtype={"site_no":str}) for m in BX if m in set(P.map)]).drop_duplicates(["site_no","date"]); s=pd.read_csv("raw/states/state_flows.csv.gz",low_memory=False); s=s.assign(site_no=s.place.astype(str).str[:32],date=s.date.astype(str).str[:10])[["site_no","date","cfs"]]; V=pd.concat([V,s]); V=V[V.site_no.isin({t["site"] for t in T})]; V["d"]=(pd.to_datetime(V.date,errors="coerce")-pd.Timestamp("1950-01-01")).dt.days; V["cfs"]=pd.to_numeric(V.cfs,errors="coerce"); V=V[(V.d>=0)&(V.d<ND)&(V.cfs>=0)].groupby(["site_no","d"]).cfs.median().reset_index(); V={a:(q.d.values.astype(int),np.log(np.maximum(q.cfs.values,.01))) for a,q in V.groupby("site_no")}; print("places with a visit since 1950",len(V),flush=True)
rng=np.random.default_rng(7); ip,it=nm.index("precip9120"),nm.index("tmean9120"); O=[]
river=P.river[g]; lab=P.name[g].astype(str)
from common import core
cg=np.array([core(x) for x in lab])
for t in T:
    if t["site"] not in V: continue
    dd,q=V[t["site"]]; 
    if len(dd)>60: j=rng.choice(len(dd),60,replace=False); dd,q=dd[j],q[j]
    xy=FL.plane([t["lat"]],[t["lon"]])[0]; mi=np.hypot(*(GX-xy).T); same=(river==P.river[t["i"]]) if not t["new"] else (cg==core(t["name"]))&(mi<40); k=np.flatnonzero((mi<=150)&~same&(mi>.3)); k=k[np.argsort(mi[k])][:120]; w,r=float(t["X"][it]),float(t["X"][ip]); l=np.log(t["km2"])
    if len(k)<4 or not np.isfinite(w+r): continue
    c0=np.exp(-mi[k]/60-abs(GL[k]-l)/(6*np.log(10))-abs(GW[k]-w)/3.1-abs(GR[k]-r)/.36)+4; Z=Q[np.ix_(dd,k)]-np.array([on(U[k],a) for a in dd]); N=np.full(len(dd),np.nan); cache={}
    for a in range(len(dd)):
        m=np.flatnonzero(np.isfinite(Z[a]))[:30]
        if len(m)<4: continue
        h=m.tobytes()
        if h not in cache: kk=k[m]; C=np.exp(-np.hypot(GX[kk][:,None,0]-GX[kk][None,:,0],GX[kk][:,None,1]-GX[kk][None,:,1])/60-abs(GL[kk][:,None]-GL[kk][None])/(6*np.log(10))-abs(GW[kk][:,None]-GW[kk][None])/3.1-abs(GR[kk][:,None]-GR[kk][None])/.36)+4+.08*np.eye(len(kk)); cache[h]=np.linalg.solve(C,c0[m])
        N[a]=cache[h]@Z[a,m]
    y=np.asarray(t["y"],float); e=q-np.log(t["km2"])-N-(np.array([on(y,a) for a in dd])-y[12:20].min()); ok=np.isfinite(e)&(abs(N)<3)
    if not ok.any(): continue
    e,mo,N_=e[ok],days.month.values[dd[ok]]-1,abs(N[ok]); H=WT[t["map"] in EAST]; C=H["K"][np.ix_(mo,mo)]+np.diag(H["v"][np.searchsorted(H["ed"],N_,"right")]); w=np.maximum(np.linalg.solve(C,np.ones(len(e))),0); w/=w.sum()
    # a visit far from the others (a flood, a gate shut, a slip of the pen) is drawn in: at most 1.5 times its own spread from the middle
    mid=np.median(e); s_=np.sqrt(np.diag(C)); e=np.clip(e,mid-2*s_,mid+2*s_); O.append(dict(t,low=float(w@e),sd=float(np.sqrt(w@C@w)),visits=int(ok.sum()),summer=int(np.isin(mo,[6,7,8,9]).sum()),y0=int(days.year.values[dd].min())))
new=np.array([o["new"] for o in O]); print(f"read {len(O)} places, new {new.sum()} ({time.time()-t0:.0f} s)"); arr=lambda k,t_=None:np.array([o[k] for o in O],dtype=t_)
sh=np.isin(arr("site","U32"),list(shut)); np.savez_compressed("out/w8.npz",site=arr("site","U32"),name=arr("name","U50"),map=arr("map","U15"),lat=arr("lat",float),lon=arr("lon",float),km2=arr("km2",float),comid=arr("comid",float),X=np.array([o["X"] for o in O],"f4"),how=arr("how",int),new=new,low=arr("low",float),sd=arr("sd",float),visits=arr("visits",int),summer=arr("summer",int),y0=arr("y0",int),shut=sh)
old=np.array([P.low[o["i"]] if not o["new"] else np.nan for o in O]); c=np.isfinite(old); q=arr("low",float)-old; print("against the lows in use: places",c.sum(),"middle x",round(float(np.exp(np.median(q[c]))),2),"typically apart x",round(float(np.exp(np.median(abs(q[c])))),2),"| over 2 times",int((abs(q[c])>np.log(2)).sum()),"| spread told: middle",round(float(np.median(arr("sd",float))),2))
