import re,json,sys,io,gzip,base64,numpy as np,pandas as pd,shapely
sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/scripts")
A=re.compile(r"^a side channel of (.*?), which drains ([\d,.]+) sq mi beside it"); B=re.compile(r"^a second outlet of ([^·]*?); it is scored on the size[^·]*?\(([\d,.]+) sq mi\)")
for m in ("jackson","central_vt","lexington_va"):
    s=open(f"root_{m}/output/{m}/map3d_data.js").read(); X=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=X["streams"]["features"]+((X.get("streams_lake") or {}).get("features") or []); n0=len(X["streams"]["features"]); del X
    a=np.array([f["properties"]["a"] for f in F])*.386102; k=np.cos(np.radians(np.median([f["properties"]["y"] for f in F])))*111320; g=[shapely.LineString(np.array(f["geometry"]["coordinates"])[:,:2]*[k,110950]) if f["geometry"]["type"]=="LineString" else shapely.MultiLineString([np.array(c)[:,:2]*[k,110950] for c in f["geometry"]["coordinates"]]) for f in F]
    c0=np.array([shapely.get_coordinates(q)[0] for q in g]); c1=np.array([shapely.get_coordinates(q)[-1] for q in g]); d=pd.Series(range(len(F)),index=[tuple(np.round(p,1)) for p in c0]); d=d[~d.index.duplicated()]
    up=[(i,d.get(tuple(np.round(c1[i],1)))) for i in range(len(F))]; ok=[a[j]>=a[i]*.98 for i,j in up if j is not None and j==j and int(j)!=i]; print(m,"lines whose end is another's start:",len(ok),"and that one drains as much or more:",round(100*np.mean(ok),1),"%; not plain lines",sum(f["geometry"]["type"]!="LineString" for f in F))
    dq=[str(f["properties"].get("dq") or "") for f in F]; chan={i:float(A.search(t).group(2).replace(",","")) for i,t in enumerate(dq) if A.search(t)}; out={i:float(B.search(t).group(2).replace(",","")) for i,t in enumerate(dq) if B.search(t)}
    if m=="jackson": print(dq[next(iter(chan))][:400]); print(dq[next(iter(out))][:400])
    G=np.array(g,dtype=object); arm={}
    def river(i,s,lim):
        j=np.flatnonzero(np.abs(a/s-1)<=.03); j=j[[int(q) not in chan and int(q) not in out for q in j]]
        if not len(j): return None,9e9
        e=shapely.distance(G[j],shapely.Point(c0[i])); return int(j[e.argmin()]),float(e.min())
    R={i:river(i,s,100) for i,s in chan.items()}; arm={i:j for i,(j,e) in R.items() if e<=100}
    n1=len(arm); 
    while True:
        new={i:next(arm[q] for q in arm if np.hypot(*(c1[q]-c0[i]))<=10) for i in chan if i not in arm and any(np.hypot(*(c1[q]-c0[i]))<=10 for q in arm)}
        if not new: break
        arm.update(new)
    mi=json.load(open(f"out/mi_{m}.json")); L=lambda q:round(sum(mi[i] for i in q),1)
    print("  channels",len(chan),L(chan),"mi | head on the river",n1,"| with chains",len(arm),L(arm),"mi | others",len(chan)-len(arm),L([i for i in chan if i not in arm]),"mi, head's distance m",np.percentile([R[i][1] for i in chan if i not in arm] or [0],[0,50,90]).round(),"| outlets",len(out),L(out),"mi")
    al="".join(chr(c) for c in range(35,126) if c!=92); s=open(f"site/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; held=[bool(al.index(c)%8&4) for c in T["cols"]["f"]]
    ro={i:river(i,s,1e9)[0] for i,s in out.items()}; h=[i for i,j in arm.items() if held[j]]; ho=[i for i,j in ro.items() if j is not None and held[j]]; print("  on a dammed river: arms",len(h),L(h),"mi, of them known as such",sum(held[i] for i in h),"| outlets",len(ho),L(ho),"mi, known",sum(held[i] for i in ho)," | arms not by the rule whose nearest river is dammed",len([i for i in chan if i not in arm and R[i][0] is not None and held[R[i][0]]]),[F[i]["properties"].get("n") for i in chan if i not in arm and R[i][0] is not None and held[R[i][0]]][:6])
