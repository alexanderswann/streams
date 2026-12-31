"""T9: the Corps' daily means against the USGS daily record we hold, Oct 2 to Nov 30, 2026 -> out/corps.csv. One request at a time, a pause between."""
import json, re, subprocess, time, csv, gzip, collections, datetime as dt
UA="stream-map-research/0.1 (automated reader; academic)"; B="https://cwms-data.usace.army.mil/cwms-data"; M=json.load(open("cwms/match.json"))
def rank(n):
    p=n.split("."); return (bool(re.search("FCST|Forecast",n,re.I)),"TW" in p[1] or "In" in p[1],{"15Minutes":0,"~15Minutes":0,"30Minutes":1,"1Hour":2,"~1Hour":2,"0":3}.get(p[3],9),0 if re.search("Best|Rev",p[5]) else 1,"RAW" in p[5].upper(),n)
U=collections.defaultdict(dict)
for m in ("lexington_va","jackson"):
    for r in csv.DictReader(gzip.open(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz","rt")):
        if "2026-10-02"<=r["date"]<="2026-11-30" and r["cfs"]: U[r["site_no"]][r["date"]]=float(r["cfs"])
out=csv.writer(open("out/corps.csv","w")); out.writerow("map site office series days med_ratio within5 within10 worst".split()); L=[]
for o,q in M["places"].items():
    for n,v in q.items():
        s=sorted((a for a,_ in M["series"].get(o,[]) if a.split(".")[0]==n),key=rank)
        if s: L.append((v[0][0],v[0][1],o,s[0],-8 if False else (-7 if v[0][0]=="jackson" else -5)))
for m,g,o,s,tz in L:
    t=subprocess.run(["curl","-s","-m","60","-A",UA,"-H","Accept: application/json;version=2","-G",f"{B}/timeseries","--data-urlencode",f"office={o}","--data-urlencode",f"name={s}","--data-urlencode","begin=2026-10-02T06:00:00Z","--data-urlencode","end=2026-12-01T06:00:00Z","--data-urlencode","unit=cfs","--data-urlencode","page-size=8000"],capture_output=True,text=True).stdout
    try: V=json.loads(t).get("values") or []
    except Exception: V=[]
    D=collections.defaultdict(list)
    for a in V:
        if a[1] is not None and a[1]>=0: D[(dt.datetime.utcfromtimestamp(a[0]/1000)+dt.timedelta(hours=tz)).strftime("%Y-%m-%d")].append(a[1])
    r=sorted(sum(D[d])/len(D[d])/U[g][d] for d in D if len(D[d])>=12 and U[g].get(d,0)>0); k=len(r)
    out.writerow([m,g,o,s,k]+([round(r[k//2],3),round(100*sum(abs(x-1)<=.05 for x in r)/k),round(100*sum(abs(x-1)<=.1 for x in r)/k),round(max(r,key=lambda x:abs(x-1)),2)] if k else ["","","",""])); time.sleep(1.2)
print("done",len(L))
