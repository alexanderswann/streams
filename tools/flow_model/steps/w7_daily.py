"""the natural open gauges' days since 1950 in one table (ln cfs, float32): the maps' own daily files, USGS's fetched ones, MACH (1980-2023) -> out/w7.npz (q[day, gauge], site, day0). Never-opened rivers stay out"""
import sys,glob,os,io,zipfile,time; sys.path[:0]=["prod"]; import numpy as np,pandas as pd; t0=time.time(); P=np.load("prod/places.npz"); s=P["site"].astype(str); shut=set(s[P["closed"]]); want={a:i for i,a in enumerate(sorted(set(s[P["gauge"]&np.isfinite(P["t24"]).all(1)&~P["closed"]])-shut))}; d0=np.datetime64("1950-01-01"); ND=int((np.datetime64("2026-12-31")-d0)/np.timedelta64(1,"D"))+1; Q=np.full((ND,len(want)),np.nan,"f4"); src={}
def put(a,date,cfs,name):
    j=want[a]; i=((np.array(pd.to_datetime(pd.Series(date),errors="coerce").values,"datetime64[D]")-d0)/np.timedelta64(1,"D")).astype(int); c=np.asarray(cfs,float); k=(i>=0)&(i<ND)&np.isfinite(c)&(c>=0); i,c=i[k],np.log(np.maximum(c[k],.01)); e=~np.isfinite(Q[i,j]); Q[i[e],j]=c[e]; src.setdefault(a,set()).add(name)
for f in sorted(glob.glob("/Users/mac/Fishing/data/raw/*/_shared/flow/gauges_daily.csv.gz")):
    v=pd.read_csv(f,dtype={"site_no":str,"cfs":"float32"}); v=v[v.site_no.isin(want)]
    for a,q in v.groupby("site_no"): put(a,q.date.values,q.cfs.values,"maps")
print("maps",len(src),round(time.time()-t0),"s",flush=True)
for f in sorted(glob.glob("raw/usgs/daily/*.csv.gz"))+sorted(glob.glob("/Users/mac/Fishing/data/raw/*/_shared/flow/daily_*.csv")):
    a=os.path.basename(f).replace("daily_","").split(".")[0]
    if a in want and not (a in src and "maps" in src[a]):
        v=pd.read_csv(f)
        if len(v): put(a,v.date.values,pd.to_numeric(v.cfs,errors="coerce").values,"own")
print("own files",len(src),round(time.time()-t0),"s",flush=True); zf=zipfile.ZipFile("raw/bulk/mach/discharge_cfs.zip")
for f in sorted(zf.namelist()):
    a=f[-12:-4]
    if f.endswith(".csv") and a in want and a not in src: q=pd.read_csv(io.BytesIO(zf.read(f)),usecols=["dateTime","X_00060_00003"]); put(a,q.dateTime.astype(str).str[:10].values,pd.to_numeric(q.X_00060_00003,errors="coerce").values,"mach")
site=np.array(sorted(want),"U15"); has=np.isfinite(Q).sum(0); print("gauges",len(site),"with days",int((has>0).sum()),"| days in all",int(has.sum()),"| running in 1955, 1975, 1995, 2015:",[int(np.isfinite(Q[int((np.datetime64(y)-d0)/np.timedelta64(1,'D'))]).sum()) for y in ("1955-08-01","1975-08-01","1995-08-01","2015-08-01")],round(time.time()-t0),"s"); np.savez("out/w7.npz",q=Q,site=site,day0="1950-01-01")
