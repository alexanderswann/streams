import sys,json,os; m,R,SC,OUT=sys.argv[1:5]; os.environ["AREA"]=m; sys.path.insert(0,SC); import todaylive as t
s=open(f"{R}/today_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; x=open(f"{R}/map3d_data.js").read(); M=json.JSONDecoder().raw_decode(x,x.index("{"))[0]
f=[a["properties"] for a in M["streams"]["features"]+((M.get("streams_lake") or {}).get("features") or [])]; sid=t.reach_ids(f,f"{R}"); K={g[0]:10**g[3] for g in D["g"]}; o={}
for i,g in D["own"].items():
    if sid[int(i)] and g in K: o.setdefault(sid[int(i)],(g,K[g]))
json.dump([[a,*b] for a,b in o.items()],open(OUT,"w")); print(m,len(o),"stretches read",len({b[0] for b in o.values()}),"gauges; reaches known",sum(v is not None for v in sid),"of",len(sid))
