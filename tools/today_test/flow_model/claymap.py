"""clay land: which stretches it is, and whether a map's estimates fail there: claymap.py <map> <ftx csv> <ranked csv> <out: clay csv>. The clay of the creek's own basin (EPA StreamCat, sc_<map>.csv) where its national segment drains
within 3 times of the creek; elsewhere that of the local catchment the creek lies in: of the first segment down its water, else of the nearest one within 2 miles. "Fail" (written down before the count: VERMONT-CFS-TEST-PLAN.md): at
least 5 measured places on 35 % clay or more, their rivers hidden, typically more than 2 times off -> claytest_<map>.json"""
import sys,os,json,numpy as np,pandas as pd; from scipy.spatial import cKDTree; FROM,PLACES,OFF=35,5,2.
m,fx,rk,out=sys.argv[1:5]; x=pd.read_csv(fx,low_memory=False); s=pd.concat([pd.read_csv(f) for f in (f"sc_{m}.csv","sc.csv") if os.path.exists(f)]).drop_duplicates("comid").set_index("comid"); n=len(x)
own=pd.Series(x.v2km2/x.area).between(1/3,3).values&x.comid.isin(s.index).values; ws,ct=s.clayws.reindex(x.comid).values,s.claycat.reindex(x.comid).values; c=np.where(own,ws,np.nan); src=np.where(own&np.isfinite(ws),"basin","")
ix=pd.Series(np.arange(n),index=x.sid); dn=np.array([ix.get(v,-1) if isinstance(v,str) and v else -1 for v in x.dn]); xy=np.c_[x.lon*np.cos(np.radians(x.lat)),x.lat]*69.; o=np.flatnonzero(own&np.isfinite(ct)); dd,jj=cKDTree(xy[o]).query(xy)
for i in np.flatnonzero(~np.isfinite(c)):
    b=i
    for _ in range(400):
        b=dn[b]
        if b<0 or (own[b] and np.isfinite(ct[b])): break
    if b>=0 and np.hypot(*(xy[b]-xy[i]))<4: c[i]=ct[b]; src[i]="below"
    elif dd[i]<2: c[i]=ct[o[jj[i]]]; src[i]="near"
r=pd.read_csv(rk,usecols=["sid","low_from"],low_memory=False).drop_duplicates("sid").set_index("sid").low_from.reindex(x.sid); meas=r.isin(["gauge","hand","short","stat"]).values; mi=x.len_m.values/1609; k=c>=FROM; a=x.area.values/2.59
print(m,"clay by the basin, the segment below, near, unknown:",[int((src==v).sum()) for v in ("basin","below","near","")],f"| {FROM} % and more: {int(k.sum())} stretches, {mi[k].sum():.0f} mi of {mi.sum():.0f}, measured themselves {int((k&meas).sum())}; from 5 sq mi up {mi[k&(a>=5)].sum():.0f} mi")
pd.DataFrame(dict(sid=x.sid,clay=np.round(c,1),src=src,on=(k&~meas).astype(int))).to_csv(out,index=False)
F=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); H=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); f=f"newcard_{m}.csv" if os.path.exists(f"newcard_{m}.csv") else f"lowmix_{m}.csv"
if os.path.exists(f):
    L=pd.read_csv(f,dtype={"site":str}); co=pd.concat([F[F["map"]==m].set_index("site_no")[["comid","v2km2","km2"]],H[H["map"]==m].assign(km2=lambda d:d.ka.where(d.ka>0,d.area)).set_index("site")[["comid","v2km2","km2"]]]); co=co[~co.index.duplicated()].reindex(L.site); w=(co.v2km2/co.km2).between(1/3,3).values; cl=np.where(w,s.clayws.reindex(co.comid).values,s.claycat.reindex(co.comid).values)
    e=(L.ours+L.c-L.est).values; q=(cl>=FROM)&np.isfinite(e); t=float(np.exp(np.median(abs(e[q])))) if q.any() else None; T=dict({"from":FROM},places=int(q.sum()),times_off=t and round(t,2),fails=bool(q.sum()>=PLACES and t>OFF)); print("hidden places on clay",T,"| said over real:",sorted(np.round(np.exp(e[q]),1).tolist())); json.dump(T,open(f"claytest_{m}.json","w"))
