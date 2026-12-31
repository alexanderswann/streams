"""each natural gauge's usual monthly flow (ln cfs, middle of the years) in the climate since 1991, short and old records brought there by their neighbours' years -> out/um.npz (site, U[g,12], n[g] years, X[g,year,12] ln monthly mean)"""
from common import *; import warnings; warnings.filterwarnings("ignore")
g=pd.read_csv("out/g.csv",dtype={"site":str}); z=np.load("raw/gs.npz"); ix=pd.Series(range(len(z["site"])),index=z["site"]); Y0=1890; NY=2027-Y0; X=np.full((len(g),NY,12),np.nan,"f4"); i=ix.reindex(g.site).values; k=np.isfinite(i); X[k,:2016-Y0]=z["q"][i[k].astype(int)]
held={}
for m in os.listdir(RAW):
    d=f"{RAW}{m}/_shared/flow"
    if os.path.isdir(d) and not m.startswith("_"):
        for f in os.listdir(d):
            if f.startswith("daily_"): held[f[6:-4]]=f"{d}/{f}"
n=0; HALF=np.full((len(g),NY,24),np.nan,"f4")      # half-months: middle of the days
for j,s in enumerate(g.site):
    if s not in held: continue
    try: d=pd.read_csv(held[s],parse_dates=["date"])
    except Exception: continue
    d=d[(d.cfs>=0)&(d.date.dt.year>=Y0)]; 
    if len(d)<60: continue
    y=d.date.dt.year.values-Y0; mo=d.date.dt.month.values-1; key=y*12+mo; c=np.bincount(key,minlength=NY*12); v=np.bincount(key,d.cfs.values,minlength=NY*12); w=np.where(c>=27,v/np.maximum(c,1),np.nan).reshape(NY,12); X[j]=np.where(np.isfinite(w),w,X[j]); n+=1
    h=mo*2+(d.date.dt.day.values>15); t=pd.DataFrame(dict(k=y*24+h,v=d.cfs.values)).groupby("k").v.agg(["median","size"]); t=t[t["size"]>=12]; HALF[j].reshape(-1)[t.index.values]=t["median"].values
print("gauges",len(g),"with our own daily records",n); X=np.log(np.maximum(X,.01)); HALF=np.log(np.maximum(HALF,.01))
R=slice(1991-Y0,NY); cnt=np.isfinite(X).sum(1).min(1); rec=np.isfinite(X[:,R]).sum(1).min(1); LONG=np.flatnonzero((cnt>=25)&(rec>=12)); print("gauges with 25 years, 12 of them since 1991:",len(LONG)); A=np.nanmedian(X[LONG][:,R],1); E=X[LONG]-A[:,None]      # long gauges' anomalies from their own middle since 1991
la,lo=g.lat.values,g.lon.values; U=np.full((len(g),12),np.nan); sh=np.zeros((len(g),12))
for j in range(len(g)):
    if cnt[j]>=25 and rec[j]>=12: U[j]=np.nanmedian(X[j][R],0); continue
    d=miles(la[j],lo[j],la[LONG],lo[LONG]); o=np.argsort(d)[:12]; w=np.exp(-d[o]/60)+1e-6; e=E[o]; ok=np.isfinite(e); b=np.where(ok.sum(0)>=3,(np.where(ok,e,0)*w[:,None,None]).sum(0)/np.maximum((ok*w[:,None,None]).sum(0),1e-9),np.nan); b=np.clip(b,-1.5,1.5); r=X[j]-np.nan_to_num(b); U[j]=np.nanmedian(r,0); sh[j]=np.nanmedian(np.nan_to_num(b)[np.isfinite(X[j]).any(1)],0) if np.isfinite(X[j]).any() else 0
g["years"]=np.isfinite(X).sum(1).mean(1); g.to_csv("out/g.csv",index=False); np.savez_compressed("out/um.npz",site=g.site.values.astype("U15"),U=U.astype("f4"),X=X.astype("f4"),half=HALF,Y0=Y0); print("usual known in all months",int(np.isfinite(U).all(1).sum()),"typical shift of the short ones, x",np.exp(np.nanmedian(abs(sh[(cnt<25)]))).round(2))
