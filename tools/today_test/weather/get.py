"""Past forecasts from Open-Meteo for the weather test (WEATHER-TEST-PLAN.md): the page's 35 weather points, every second day from Apr 15 to Dec 15, 2026.
Per map and day two questions: the 06 UTC run of gfs_seamless (= the page's "no model named"), NBM and gfs_global; the 00 UTC run of ECMWF. Then the page's
own past days (historical-forecast-api, no model named). Resumes. Limits: 5,000 calls in any 24 hours (a place is a call), 45 MB in all, 10 s between
questions, stops at the third fault in a row. No key, nothing about anybody in it."""
import datetime as dt,gzip,json,os,sys,time,urllib.request,urllib.parse,urllib.error
H=os.path.dirname(os.path.abspath(__file__)); L=f"{H}/ledger.json"; MB,DAY,GAP=45,5000,10
led=json.load(open(L)) if os.path.exists(L) else {"bytes":300_000,"calls":[]}      # (the trials before: under 0.3 MB)
TZ={"central_vt":"America/New_York","lexington_va":"America/New_York","jackson":"America/Denver"}
def pts(m): return [tuple(p) for p in json.load(open(f"{H}/pts.json"))["test5-"+m]]      # (the same points as test2's, whose folders are gone)
P={m:pts(m) for m in TZ}
def room(n):
    while True:
        now=time.time(); led["calls"]=[c for c in led["calls"] if now-c[0]<86400+300]; used=sum(c[1] for c in led["calls"])
        if used+n<=DAY: return
        t=led["calls"][0][0]+86400+300; print(f"{dt.datetime.now():%b %d %H:%M} {used} calls in 24 hours: waiting until {dt.datetime.fromtimestamp(t):%b %d %H:%M}",flush=True); time.sleep(max(60,t-now))
faults=0
def ask(host,out,n,q):
    global faults
    if os.path.exists(out): return
    if led["bytes"]>MB*1e6: sys.exit("45 MB reached: stopped")
    room(n); r=urllib.request.Request(f"https://{host}/v1/forecast?"+urllib.parse.urlencode(q,safe=",:/"),headers={"User-Agent":"stream-map-weather-test/1.0 (non-commercial)","Accept-Encoding":"gzip"})
    try:
        with urllib.request.urlopen(r,timeout=60) as x: b=x.read(); z=x.headers.get("Content-Encoding"); c=200
    except urllib.error.HTTPError as e: b=e.read(); z=e.headers.get("Content-Encoding"); c=e.code
    except Exception as e: b=str(e).encode(); z=None; c=0
    led["bytes"]+=len(b); led["calls"].append([time.time(),n]); json.dump(led,open(L+".new","w")); os.replace(L+".new",L)
    if c==200:
        d=json.loads(gzip.decompress(b) if z=="gzip" else b); assert isinstance(d,list) and ("hourly" in d[0] or "daily" in d[0]),str(d)[:200]
        with gzip.open(out+".new","wt") as f: json.dump(d,f,separators=(",",":"))
        os.replace(out+".new",out); faults=0
    else:
        w=(gzip.decompress(b) if z=="gzip" else b)[:200]; print("FAULT",c,os.path.basename(out),w,flush=True)
        if c==400: open(out+".none","wb").write(w)
        else: faults+=1
        if faults>=3: sys.exit("three faults in a row: stopped")
        time.sleep(120 if c in (0,429,502,503,504) else 0)
    time.sleep(GAP)
days=[dt.date(2026,4,15)+dt.timedelta(2*i) for i in range(123)]; V="temperature_2m,precipitation,snowfall"
ll=lambda m:dict(latitude=",".join(str(p[0]) for p in P[m]),longitude=",".join(str(p[1]) for p in P[m]))
D="temperature_2m_mean,temperature_2m_max,rain_sum,showers_sum,snowfall_sum,sunshine_duration,daylight_duration,cloud_cover_mean,pressure_msl_mean"
for m in TZ: ask("historical-forecast-api.open-meteo.com",f"{H}/runs/{m}_past.json.gz",19*len(P[m]),dict(ll(m),daily=D,timezone=TZ[m],start_date="2026-04-04",end_date="2026-12-20",temperature_unit="fahrenheit",precipitation_unit="inch"))
for d in days:
    for m in TZ:
        ask("single-runs-api.open-meteo.com",f"{H}/runs/{m}_{d}_06.json.gz",len(P[m]),dict(ll(m),hourly=V,models="gfs_seamless,ncep_nbm_conus,gfs_global",run=f"{d}T06:00",forecast_hours=106))
        ask("single-runs-api.open-meteo.com",f"{H}/runs/{m}_{d}_ec.json.gz",len(P[m]),dict(ll(m),hourly=V,models="ecmwf_ifs",run=f"{d}T00:00",forecast_hours=106))
n=[f for f in os.listdir(f"{H}/runs")]; print(f"done {dt.datetime.now():%b %d %H:%M}: {sum(f.endswith('.gz') for f in n)} files, {sum(f.endswith('.none') for f in n)} runs not kept, {led['bytes']/1e6:.1f} MB in all")
