"""daily flows of the gauges within 150 miles of the maps that we don't hold, running and closed, whole records, from USGS's Water Data API. As few requests as it takes: first the list of series (a request a map), then several gauges to a request, as many as fit a page (50,000 days). One at a time, PACE seconds between, the user's key by netfetch (never printed). At the first "busy" (429, 503), a refusal (401, 403), the second silence or MOST bytes it stops for the day. Every page is stored as it comes (raw/usgs/pages/, named by its address), so nothing is asked for twice, not even after a stop; a gauge's file is written only when all its pages came. Left out: the gauges we hold and those of the open bulk file (MACH). PLAN=1: only the lists, no daily flows. Not before Dec 31, 2026 (USGS answered "busy" on Dec 30)
-> raw/usgs/series_<map>.csv, sites.csv, daily/<site>.csv.gz (date, cfs). argv: maps"""
import net,os,sys,time,glob,gzip,json,hashlib,zipfile,datetime as dt,pandas as pd,numpy as np
now=lambda: dt.datetime.now(dt.timezone(dt.timedelta(hours=-8)))
if now().date()<dt.date(2026,12,31): sys.exit("USGS asked for a rest on Dec 30: not before Dec 31")
GO="usgs_go.txt"      # written by hand, with the date, only after the overview's word that the fifth version's one live look is done (its message of Dec 30, 8:30 pm PT)
if not os.path.exists(GO) or open(GO).read().strip()[:10]!=str(now().date()): sys.exit("no go for today: wait for the overview's word that the live look is done")
D=os.environ.get("A7_DIR","raw/usgs/"); [os.makedirs(D+x_,exist_ok=True) for x_ in ("daily","pages")]; MOST=4e9; STOP=D+"stopped.txt"; PACE=max(5.,float(os.environ.get("PACE",5))); MAPS=sys.argv[1:] or ["central_vt","lexington_va","jackson"]; WD="https://api.waterdata.usgs.gov/ogcapi/v1/collections/"
if os.path.exists(STOP) and open(STOP).read().startswith(str(now().date())): sys.exit("stopped for today")
quiet=[0]; asked=[0]; size=[0]; left=["?"]; HOST="https://api.waterdata.usgs.gov/"
def stop(why): open(STOP,"w").write(f"{now().date()} {why}"); sys.exit(f"{why}: stopped for today after {asked[0]} requests")
def ask(url,q=None):
    """one page, from the store or from USGS; None: no such page (an error other than a busy or a refusal)"""
    if not url.startswith(HOST): stop("a next page on another host")
    f=D+"pages/"+hashlib.sha1((url+json.dumps(q or {},sort_keys=True)).encode()).hexdigest()+".json.gz"
    if os.path.exists(f): return json.loads(gzip.open(f).read())
    while True:
        if size[0]>MOST: stop("4 GB fetched")
        time.sleep(PACE); asked[0]+=1
        try: r=net.netfetch.get(url,params=q,headers={**net.UA,**net.netfetch.usgs_key(url)},timeout=180)
        except Exception as e:
            quiet[0]+=1; print("no answer",type(e).__name__,flush=True)
            if quiet[0]>=2: stop("no answer twice")
            time.sleep(120); continue
        size[0]+=len(r.content); left[0]=r.headers.get("X-RateLimit-Remaining",left[0])
        if r.status_code in(429,503): stop(f"busy {r.status_code}")
        if r.status_code in(401,403): stop(f"refused {r.status_code}")
        if not r.ok: print("answer",r.status_code,url.split("/collections/")[-1][:60],flush=True); return None
        quiet[0]=0; j=r.json(); w=gzip.open(f+".tmp","wb",6); w.write(json.dumps(j).encode()); w.close(); os.replace(f+".tmp",f); return j
def items(coll,**q):
    """all pages of a question; None where one didn't come: half an answer is no answer"""
    j=ask(WD+coll+"/items",dict(f="json",**q)); out=[]
    while True:
        if j is None: return None
        out+=j["features"]; n=next((l["href"] for l in j.get("links",[]) if l.get("rel")=="next"),None)
        if not n or not j["features"]: return out
        j=ask(n)
b=pd.read_csv("raw/boxes.csv").set_index("map"); T=[]
for m in MAPS:
    f=f"{D}series_{m}.csv"
    if not os.path.exists(f):
        q=b.loc[m]; dy=150/69.; dx=150/(69.*np.cos(np.radians((q.s+q.n)/2))); x=items("time-series-metadata",bbox=f"{q.w-dx:.3f},{q.s-dy:.3f},{q.e+dx:.3f},{q.n+dy:.3f}",parameter_code="00060",statistic_id="00003",limit=10000)
        if not x: sys.exit("no list of series")
        pd.DataFrame([{**v["properties"],**dict(zip(("lon","lat"),(v.get("geometry") or {}).get("coordinates",(None,None))))} for v in x]).to_csv(f,index=False); print(m,len(x),"series",flush=True)
    T.append(pd.read_csv(f,low_memory=False).assign(map=m))
t=pd.concat(T,ignore_index=True); t["site"]=t.monitoring_location_id.str.removeprefix("USGS-"); t=t[t.monitoring_location_id.str.startswith("USGS-")]; t["b"],t["e"]=pd.to_datetime(t.begin,utc=True,errors="coerce"),pd.to_datetime(t.end,utc=True,errors="coerce"); t["days"]=((t.e-t.b).dt.days+1).fillna(20000); s=t.sort_values("days").groupby("site").agg(days=("days","sum"),e=("e","max"),lat=("lat","last"),lon=("lon","last"),map=("map","first")).reset_index()
held=set(); R="/Users/mac/Fishing/data/raw/"
for m in os.listdir(R):
    d=f"{R}{m}/_shared/flow"
    if os.path.isdir(d) and not m.startswith("_"): held|={f[6:-4] for f in os.listdir(d) if f.startswith("daily_")}
bulk={x_[-12:-4] for x_ in zipfile.ZipFile("raw/bulk/mach/discharge_cfs.zip").namelist() if x_.endswith(".csv")}; assert len(bulk)>1000; print("left out: held",len(held),"| in the open bulk file",len(bulk)); held|=bulk; g=pd.read_csv("out/g.csv",dtype={"site":str}).set_index("site"); known=pd.read_csv("raw/gauges.csv",dtype={"site":str}).set_index("site"); f=D+"sites.csv"; S=pd.read_csv(f,dtype={"site":str}) if os.path.exists(f) else pd.DataFrame(columns=["site","name","type","sqmi"]); new=[x for x in s.site[s.days>=700] if x not in known.index and x not in held and x not in set(S.site)]; print(len(s),"gauges with daily flow around;",len(new),"we know nothing of",flush=True)
for i in range(0,len(new),40):
    x=items("monitoring-locations",id=",".join("USGS-"+v for v in new[i:i+40]),limit=1000,skipGeometry="true",properties="monitoring_location_name,site_type_code,drainage_area")
    if x is None: continue
    S=pd.concat([S,pd.DataFrame([dict(site=v["id"].removeprefix("USGS-"),name=v["properties"].get("monitoring_location_name"),type=v["properties"].get("site_type_code"),sqmi=v["properties"].get("drainage_area")) for v in x])],ignore_index=True); S.to_csv(f,index=False)
S=S.set_index("site"); s=s[~s.site.isin(held)]; s["nat"]=s.site.isin(g.index[g.g2.notna()|True]); s["st"]=s.site.isin(S.index[S.type.astype(str).str.startswith("ST")&(pd.to_numeric(S.sqmi,errors="coerce")>0)]); s=s[(s.nat|s.st)&(s.days>=700)]; s["run"]=s.e>=pd.Timestamp("2025-06-01",tz="UTC"); s["mi"]=pd.to_numeric(S.sqmi.reindex(s.site),errors="coerce").values; s["mi"]=s.mi.fillna(pd.Series((g.km2/2.59).reindex(s.site).values,index=s.index)); s["o"]=np.where(s.run,0,1)+np.where(s.mi<25,0,.5); s=s.sort_values(["o","mi"]); s.to_csv("out/fetch2.csv",index=False); s=s[[not os.path.exists(f"{D}daily/{x}.csv.gz") for x in s.site]]; print(len(s),"to fetch,",int(s.run.sum()),"running,",int((s.mi<15).sum()),"under 15 sq mi,",round(s.days.sum()/365),"years",flush=True)
if os.environ.get("SITES"): o_={v:i for i,v in enumerate(pd.read_csv(os.environ["SITES"],dtype=str).site)}; s=s[s.site.isin(o_)]; s=s.iloc[np.argsort(s.site.map(o_).values,kind="stable")]; print("of the list given",len(s))      # (which and in what order: a column site)
B=[]
for x,d in zip(s.site,s.days):
    if not B or B[-1][1]+d>48000 or len(B[-1][0])==40: B.append([[],0])
    B[-1][0].append(x); B[-1][1]+=d
print(len(B),"requests",flush=True)
if os.environ.get("PLAN"): print("plan only:",asked[0],"requests so far,",round(size[0]/1e6,1),"MB, left this hour",left[0]); sys.exit()
for n,(ids,_) in enumerate(B,1):
    x=items("daily",monitoring_location_id=",".join("USGS-"+v for v in ids),parameter_code="00060",statistic_id="00003",properties="monitoring_location_id,time,value,time_series_id",skipGeometry="true",limit=50000)
    if x is None: print("left for another time:",len(ids),"gauges",flush=True); continue
    v=pd.DataFrame([q["properties"] for q in x],columns=["monitoring_location_id","time","value","time_series_id"])
    for i in ids:
        q=v[v.monitoring_location_id=="USGS-"+i]; q=q.assign(cfs=pd.to_numeric(q.value,errors="coerce")).dropna(subset=["cfs"])
        if len(q): q=q[q.time_series_id==q.groupby("time_series_id").size().idxmax()]
        q.rename(columns={"time":"date"}).sort_values("date")[["date","cfs"]].to_csv(f"{D}daily/{i}.csv.gz",index=False)
    if n%10==0: print(n,"of",len(B),f"{now():%H:%M}",round(size[0]/1e6),"MB, left this hour",left[0],flush=True)
print("done",asked[0],"requests,",round(size[0]/1e6),"MB, left this hour",left[0],flush=True)
