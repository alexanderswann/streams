"""daily flows of the natural gauges around the maps, running and closed, whole records, from USGS's Water Data API: one request at a time, a pause between, the user's key by netfetch (never printed), stop for the day at a "busy" answer (429, 503) -> raw/usgs/<site>.csv.gz (date, cfs, approved or not). Not before Dec 31, 2026"""
import net,os,sys,time,json,datetime as dt,pandas as pd
if dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date()<dt.date(2026,12,31): sys.exit("USGS asked for a rest on Dec 30: not before Dec 31")
os.makedirs("raw/usgs",exist_ok=True); STOP="raw/usgs/stopped.txt"; today=str(dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date())
if os.path.exists(STOP) and open(STOP).read().startswith(today): sys.exit("stopped for today")
g=pd.read_csv("out/fetch.csv",dtype={"site":str}); n=0; PACE=float(os.environ.get("PACE",3)); LIM=int(sys.argv[1]) if len(sys.argv)>1 else 10**6
for s in g.site:
    f=f"raw/usgs/{s}.csv.gz"
    if os.path.exists(f): continue
    if n>=LIM: break
    url="https://api.waterdata.usgs.gov/ogcapi/v1/collections/daily/items"; q=dict(f="json",monitoring_location_id="USGS-"+s,parameter_code="00060",statistic_id="00003",properties="time,value,approval_status",skipGeometry="true",limit=50000)
    try: r=net.netfetch.get(url,params=q,headers={**net.UA,**net.netfetch.usgs_key(url)},timeout=120)
    except Exception as e: print(s,type(e).__name__,str(e)[:120],flush=True); time.sleep(30); n+=1; continue
    if r.status_code in(429,503): open(STOP,"w").write(today+" "+str(r.status_code)); sys.exit(f"busy ({r.status_code}): stopped for today after {n}")
    if not r.ok: print(s,r.status_code,flush=True); time.sleep(PACE); n+=1; continue
    v=r.json(); d=pd.DataFrame([x["properties"] for x in v["features"]],columns=["time","value","approval_status"]).sort_values("time"); d.to_csv(f,index=False,header=["date","cfs","status"]); n+=1
    if n%25==0: print(n,s,len(d),flush=True)
    time.sleep(PACE)
print("done",n)
