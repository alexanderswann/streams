"""NOAA's stations (daily rain, mean and highest air temperature, Apr 1 to Dec 20, 2026) around a map's weather points, through ACIS, the regional climate centers' keyless service: one
question a map, one at a time -> stations/<map>.json.gz. Counted in the test's 45 MB."""
import sys,os,json,time,gzip; H=os.path.dirname(os.path.abspath(__file__)); S="/Users/mac/Fishing/local/work.noindex/live-score/wt11/scripts"; os.environ.setdefault("AREA","lexington_va"); sys.path.insert(0,S); sys.dont_write_bytecode=True; os.chdir(S); import netfetch
P=json.load(open(f"{H}/pts.json")); L=f"{H}/ledger_noaa.json"; led=json.load(open(L)) if os.path.exists(L) else {"bytes":0,"calls":0}
for m in ("central_vt","lexington_va","jackson"):
    out=f"{H}/stations/{m}.json.gz"
    if os.path.exists(out): continue
    p=P["test5-"+m]; la=[a[0] for a in p]; lo=[a[1] for a in p]; b=f"{min(lo)-.35:.2f},{min(la)-.25:.2f},{max(lo)+.35:.2f},{max(la)+.25:.2f}"
    q=dict(bbox=b,sdate="2026-04-01",edate="2026-12-20",elems=[dict(name="pcpn",add="t"),dict(name="avgt"),dict(name="maxt")],meta="sids,ll,elev")
    r=netfetch.fetch("GET","https://data.rcc-acis.org/MultiStnData",params=dict(params=json.dumps(q)),timeout=180,tries=2); led["bytes"]+=len(r.content); led["calls"]+=1; json.dump(led,open(L,"w"))
    d=r.json()["data"]
    with gzip.open(out,"wt") as f: json.dump(d,f)
    print(m,len(d),"stations",round(len(r.content)/1e6,2),"MB",flush=True); time.sleep(10)
print(led)
