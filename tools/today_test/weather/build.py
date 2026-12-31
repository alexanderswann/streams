"""the weather the page would have had, for every day of the test and every source -> days_<map>.json : {t:[days], src:{name:{day:{a,ax,r,sn per point for D..D+3}}}, past:{...}}"""
import json,gzip,os,sys,re,datetime as dt,numpy as np,sta
from zoneinfo import ZoneInfo
H=os.path.dirname(os.path.abspath(__file__))+"/"; U=dt.timezone.utc; TZ={"central_vt":"America/New_York","lexington_va":"America/New_York","jackson":"America/Denver"}; P=json.load(open(H+"pts.json"))
def go(m):
    z=ZoneInfo(TZ[m]); p=np.array([q[:2] for q in P["test5-"+m]]); n=len(p); past=[x["daily"] for x in json.load(gzip.open(H+f"runs/{m}_past.json.gz"))]; T=past[0]["time"]; ix={d:i for i,d in enumerate(T)}
    A=lambda k: np.array([[np.nan if v is None else v for v in x[k]] for x in past],float); arch=dict(a=A("temperature_2m_mean"),ax=A("temperature_2m_max"),r=A("rain_sum")+np.nan_to_num(A("showers_sum")),sn=A("snowfall_sum"),cl=A("cloud_cover_mean"),pr=A("pressure_msl_mean"),sun=A("sunshine_duration")/A("daylight_duration"))
    days=sorted({f[len(m)+1:len(m)+11] for f in os.listdir(H+"runs") if f.startswith(m+"_20") and f.endswith("_06.json.gz") and os.path.exists(H+"runs/"+f.replace("_06","_ec"))})
    out={"t":T,"arch":{k:np.round(v,3).tolist() for k,v in arch.items()},"src":{},"days":days}; NM=dict(now="gfs_seamless",nbm="ncep_nbm_conus",gfs="gfs_global"); hours={}; gaps=0
    for D in days:
        d0=dt.date.fromisoformat(D); s6=json.load(gzip.open(H+f"runs/{m}_{D}_06.json.gz")); ec=json.load(gzip.open(H+f"runs/{m}_{D}_ec.json.gz"))
        def table(x,suf):          # {local day: {hour: (t, p, s) per point}}
            tm=[dt.datetime.fromisoformat(t).replace(tzinfo=U).astimezone(z) for t in x[0]["hourly"]["time"]]; f=lambda k: np.array([[np.nan if v is None else v for v in y["hourly"][k+suf]] for y in x],float); return tm,np.stack([f("temperature_2m"),f("precipitation"),f("snowfall")])
        E_=table(ec,""); eh={(t.date(),t.hour):E_[1][:,:,i] for i,t in enumerate(E_[0])}; one={}
        for s in ("now","nbm","gfs","ecmwf"):
            tm,v=(E_ if s=="ecmwf" else table(s6,"_"+NM[s])); h={(t.date(),t.hour):v[:,:,i] for i,t in enumerate(tm)}; o={k:[] for k in ("a","ax","r","sn")}
            for k in range(4):
                g=d0+dt.timedelta(k); c=[]
                for q in range(24):
                    x=h.get((g,q)); e=eh.get((g,q))
                    if x is None: x=e if e is not None else np.full((3,n),np.nan)
                    elif e is not None and k==0 and np.isnan(x).any(): x=np.where(np.isnan(x),e,x)
                    c.append(x)
                    if k<2 and (k==0 or (g,q) not in hours or True): hours.setdefault((g,q),{})[(s,k)]=x[1]
                c=np.stack(c,2); miss=np.isnan(c).sum(2); gaps+=int((miss[:, :]>1).any()); f=c[0]*9/5+32
                o["a"].append(np.nanmean(f,1)); o["ax"].append(np.nanmax(f,1)); sn=np.nansum(c[2],1); o["sn"].append(sn/2.54); o["r"].append(np.maximum(np.nansum(c[1],1)-sn*10/7,0)/25.4)
            one[s]=o
        one["avg3"]={k:[np.mean([one[s][k][j] for s in ("nbm","ecmwf","gfs")],0) for j in range(4)] for k in ("a","ax","r","sn")}
        for s,o in one.items(): out["src"].setdefault(s,{})[D]={k:np.round(np.array(v),3).tolist() for k,v in o.items()}
    # the rain that fell: each station's readings on calendar days, then the points
    share={}                      # {(day,hour): mean rain of the four, by point}, the newest run's
    for k,v in hours.items():
        b=min(q for _,q in v); share[k]=np.nanmean([x for (_,q),x in v.items() if q==b],0)
    S=sta.load(m); N=len(T); off=(dt.date.fromisoformat(T[0])-sta.D0).days; R=np.full((len(S),N+1),np.nan); C=np.zeros((len(S),N+1))
    for i,s in enumerate(S):
        j=int(np.argmin(np.hypot(p[:,0]-s["lat"],(p[:,1]-s["lon"])*.75))); h=s["h"]; own=np.zeros(N+1); cov=np.zeros(N+1)
        for x in range(N):
            v=s["r"][off+x] if off+x<len(s["r"]) else np.nan
            if v!=v: continue
            if h in (0,24): own[x]+=v; cov[x]+=24; continue
            g=dt.date.fromisoformat(T[x]); y=g-dt.timedelta(1); a=[share.get((y,q)) for q in range(h+1,24)]+[share.get((g,0))]; b=[share.get((g,q)) for q in range(1,h+1)]
            a_=sum(q[j] for q in a if q is not None); b_=sum(q[j] for q in b if q is not None); f=a_/(a_+b_) if a_+b_>.1 else (24-h)/24
            if x: own[x-1]+=v*f; cov[x-1]+=24-h
            own[x]+=v*(1-f); cov[x]+=h
        R[i]=np.where(cov>=24,own,np.nan)
    real=np.full((n,N),np.nan); cnt=[]
    for j in range(n):
        d=np.array([69*np.hypot(p[j,0]-s["lat"],(p[j,1]-s["lon"])*np.cos(np.radians(p[j,0]))) for s in S]); w=np.exp(-d/12)
        for x in range(N):
            ok=np.isfinite(R[:,x])&(d<60)
            if ok.sum()>=3: real[j,x]=(w[ok]*R[ok,x]).sum()/w[ok].sum()
        cnt.append(int((d<25).sum()))
    ar,as_=np.nan_to_num(arch["r"]),np.nan_to_num(arch["sn"])/7; fr=np.where(ar+as_>.01,ar/np.maximum(ar+as_,1e-9),1.); out["real"]=np.round(real*fr,3).tolist(); out["real_all"]=np.round(real,3).tolist()
    json.dump(out,open(H+f"days_{m}.json","w")); c=np.isfinite(real)&np.isfinite(arch["r"])
    print(m,len(days),"days",days[0],days[-1],"| days with holes in a run:",gaps,"| stations",len(S),"within 25 mi of a point (median)",int(np.median(cnt)),"| rain in all, inches a point: stations",round(float(np.nansum(real,1).mean()),1),"archive (rain + melted snow)",round(float((ar+as_).sum(1).mean()),1),"| daily correlation",round(float(np.corrcoef(real[c],(ar+as_)[c])[0,1]),2))
for m in TZ: go(m)
