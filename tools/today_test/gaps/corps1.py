"""which of the maps' live gauges the Corps' open service also has: by place (400 m), then by its catalogue of flow series"""
import json, re, subprocess, time, math
UA="stream-map-research/0.1 (automated reader; academic)"; B="https://cwms-data.usace.army.mil/cwms-data"
loc=json.load(open("/Users/mac/Fishing/local/work.noindex/sources197/tmp-water/cwms/loc.json")); R={"lexington_va":"test4-lexington_va","jackson":"test3-jackson","central_vt":"test3-central_vt"}
C={}; K={}
for m,r in R.items():
    T=open(f"/Users/mac/Fishing/local/{r}/output/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(T,T.index("{"))[0]
    for g in T["g"]:
        for o,l in loc.items():
            for x in l:
                if x.get("latitude") is None: continue
                d=math.hypot((x["latitude"]-g[1])*111,(x["longitude"]-g[2])*111*math.cos(math.radians(g[1])))
                if d<.4: C.setdefault(o,{}).setdefault(x["name"],set()).add((m,g[0],round(d,2)))
for o,q in C.items(): print(o,len(q),"places")
P=[(o,q) for o,q in C.items()]
for o,q in P:
    names=sorted(q); E=[]
    for i in range(0,len(names),25):
        like="("+"|".join(re.escape(n) for n in names[i:i+25])+r")\.Flow[^.]*\..*"
        t=subprocess.run(["curl","-s","-m","40","-A",UA,"-H","Accept: application/json;version=2","-G",f"{B}/catalog/TIMESERIES","--data-urlencode",f"office={o}","--data-urlencode",f"like={like}","--data-urlencode","page-size=1000"],capture_output=True,text=True).stdout
        try: E+=json.loads(t).get("entries",[])
        except Exception: print(o,"answer not read:",t[:120])
        time.sleep(1.5)
    K[o]=[(e["name"],((e.get("extents") or [{}])[0].get("latest-time") or "")[:10]) for e in E]; print(o,"flow series",len(E))
json.dump(dict(places={o:{n:sorted(v) for n,v in q.items()} for o,q in C.items()},series=K),open("cwms/match.json","w"),indent=0)
cov={}
for o,q in C.items():
    for n,v in q.items():
        s=[a for a,_ in K[o] if a.split(".")[0]==n and not re.search("FCST|Forecast",a,re.I)]
        if s:
            for m,g,d in v: cov.setdefault(m,{}).setdefault(g,[]).append((o,n,len(s)))
for m,q in cov.items(): print(m,len(q),"of our live gauges:",{g:[f"{o}:{n}" for o,n,_ in v] for g,v in q.items()})
