"""T18: the Corps' readings at the moments of the USGS readings the builds hold. One request a gauge, 30 s apart, never over 20 in all (corps/requests.log); a refusal ends it."""
import csv,json,subprocess,time,datetime as dt,sys
UA="stream-map-research/0.1 (automated reader; academic)"; B="https://cwms-data.usace.army.mil/cwms-data/timeseries"; H=json.load(open("corps/usgs_held.json")); S={r["site"]:(r["office"],r["series"]) for r in csv.DictReader(open("out/corps.csv")) if float(r["within5"] or 0)>=95}
p=lambda t:dt.datetime.fromisoformat(t.replace("Z","+00:00")).timestamp(); W=("2026-12-29T03:30:00Z","2026-12-31T09:30:00Z")
for s in "02011800 02011470 02011500 02019500 02024752 02034000 02013000 02016000 02018000 13022500".split():
    if len(open("corps/requests.log").read().splitlines())>=20: print("20 reached"); break
    o,n=S[s]; b,e=W if s!="13022500" else ("2026-12-17T05:00:00Z","2026-12-17T06:00:00Z")
    open("corps/requests.log","a").write(f"{dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))):%m-%d %H:%M} {len(open('corps/requests.log').read().splitlines())+1} timeseries {s}\n")
    r=subprocess.run(["curl","-s","-m","40","-A",UA,"-H","Accept: application/json;version=2","-w","\n%{http_code}","-G",B,"--data-urlencode",f"office={o}","--data-urlencode",f"name={n}","--data-urlencode",f"begin={b}","--data-urlencode",f"end={e}","--data-urlencode","unit=EN","--data-urlencode","page-size=1000"],capture_output=True,text=True).stdout; t,c=r.rsplit("\n",1); open(f"corps/{s}.json","w").write(t)
    if c in ("403","429") or "<html" in t[:200].lower(): print("REFUSED",s,c,"- ended for good"); open("corps/ENDED","w").write(c); sys.exit()
    if c!="200": print(s,"answer",c,t[:200]); time.sleep(30); continue
    j=json.loads(t); v=[(a[0]/1000,a[1]) for a in j["values"] if a[1] is not None]; out=[]
    for k,q in sorted(H[s].items()):
        if not b<=k<=e: continue
        z=min(v,key=lambda a:abs(a[0]-p(k)),default=None); out.append((k[5:16],q,round(z[1],1) if z and abs(z[0]-p(k))<=900 else None,round(100*(z[1]/q-1),1) if z and abs(z[0]-p(k))<=900 else None))
    print(s,j.get("units"),len(v),"values |",out,flush=True); time.sleep(30)
