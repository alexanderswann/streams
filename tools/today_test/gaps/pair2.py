"""T11 as the build will do it: pairs of live gauges on one river, below dams, walked down the map's own lines, no store between, at most 35 miles; each direction by the bar"""
import sys,io,gzip,base64,json,numpy as np,pandas as pd
W="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c"; sys.path.insert(0,W+"/scripts"); import todaylive as tl
lin=lambda c,v:np.interp(np.log(v),np.log([a for a,_ in c]),[b for _,b in c]); H=[[2,1],[3,.8],[5,.5],[8,.25],[15,.1]]; L=[[.1,.15],[.25,.25],[.5,.5],[.7,.72],[1,.9],[1.3,1]]; mark=lambda r:100*lin(H,r)*lin(L,r)
for m in ("lexington_va","jackson","central_vt"):
    s=open(f"site/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; own={int(i):g for i,g in T["own"].items()}; al="".join(chr(c) for c in range(35,126) if c!=92); held=[bool(al.index(c)%8&4) for c in T["cols"]["f"]]
    s=open(f"root_{m}/output/{m}/map3d_data.js").read(); X=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=X["streams"]["features"]+((X.get("streams_lake") or {}).get("features") or []); del X; P=[f["properties"] for f in F]; C=[f["geometry"]["coordinates"] for f in F]
    k=np.cos(np.radians(np.median([p["y"] for p in P]))); ln=[69.05*sum(np.hypot((b[0]-a[0])*k,b[1]-a[1]) for a,b in zip(c,c[1:])) for c in C]; key=lambda p:(round(p[0],5),round(p[1],5)); st={}
    for i,c in enumerate(C):
        if key(c[0]) not in st or P[i]["a"]>P[st[key(c[0])]]["a"]: st[key(c[0])]=i
    dn=[st.get(key(c[-1]),-1) for c in C]; dn=[-1 if j==i or (j>=0 and P[j]["a"]<.95*P[i]["a"]) else j for i,j in enumerate(dn)]
    sid=tl.reach_ids(P,f"root_{m}/output/{m}"); z=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{W}/data/today/{m}_flow.csv.gz.b64").read()))),dtype={"g":str}).drop_duplicates("sid").set_index("sid").reindex(sid); zg,zm=z.g.values,z.m.values
    q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); q["date"]=pd.to_datetime(q.date); D=q.pivot_table(index="date",columns="site_no",values="cfs"); D=D[D.index>="1995"].clip(lower=.01)
    def ratio(g): s=np.log10(D[g]); u=s.groupby(s.index.dayofyear).median().rolling(31,center=True,min_periods=1).median(); return 10**(s-u.reindex(s.index.dayofyear).values)
    by={}; [by.setdefault(g,[]).append(i) for i,g in own.items()]; O=[]; n0=T["n0"]
    for a,Q in by.items():
        i=max(Q,key=lambda j:P[j]["a"]); d,j,store,seen=0,dn[i],0,0
        while j>=0 and d<35 and seen<4000:
            seen+=1
            if j in own and own[j]!=a:
                b=own[j]
                if held[i] or held[j]:
                    x=pd.concat([ratio(a),ratio(b)],axis=1).dropna(); x.columns=["a","b"]; y=x[x.index>="2020"]; O+= [(a,b,P[i].get("n"),round(d,1),store,held[i],held[j],s_,g_,*[None]*0,round(np.abs(mark(y[u])-mark(y[v])).mean(),1),round(np.abs(mark(y[u])-90).mean(),1),*(lambda h:(len(h),round(100*(h[v]>=2).mean()) if len(h) else None))(y[y[u]>=2.5]),*(lambda h:(len(h),round(100*(h[v]>=2).mean()) if len(h) else None))(x[x[u]>=2.5])) for u,v,s_,g_ in (("a","b",a,b),("b","a",b,a))]
                break
            d+=ln[j]; store+=int(j>=n0 or not(zm[j]==zm[j]) or zg[j] not in (a,)+tuple(own.values())); j=dn[j]
    t=pd.DataFrame(O,columns="up low river mi store heldup heldlow silent by off usual n20 hi20 n95 hi95".split()); t["ok"]=(t.off<=t.usual/2)&((t.n20>=10)&(t.hi20>=90)|(t.n20<10)&((t.n95<10)|(t.hi95>=90))); print(m); print(t.to_string(index=False)); t.to_csv(f"out/pair2_{m}.csv",index=False)
