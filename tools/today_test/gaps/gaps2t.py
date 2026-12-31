"""the table of gaps, before and after, miles outside lakes; creeks of 60 and more, and all"""
import json,io,gzip,base64,sys,numpy as np,pandas as pd
W="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c"; sys.path.insert(0,W+"/scripts"); import todaylive as tl
al="".join(chr(c) for c in range(35,126) if c!=92); o={}
for m in ("lexington_va","jackson","central_vt"):
    s=open(f"root_{m}/output/{m}/map3d_data.js").read(); F=json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]; P=[f["properties"] for f in F]; n0=len(P); mi=np.array(json.load(open(f"out/mi_{m}.json")))[:n0]; fs=np.array([p.get("fs") or 0 for p in P]); km2=np.array([p["a"] or 0 for p in P])
    A,B=(np.load(f"out/gaps_{k}_{m}.npz",allow_pickle=True) for k in "ba"); sid=tl.reach_ids(P,f"root_{m}/output/{m}"); z=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{W}/data/today/{m}_flow.csv.gz.b64").read())))).drop_duplicates("sid").set_index("sid").reindex(sid); small=(z.w=="d").values; arm=(z.w=="s").values
    for g,name in ((fs>=60,"60+"),(fs>=0,"all")):
        M=lambda x:mi[g&x].sum(); T={}; T["creeks"]=(M(fs>=0),)*2
        for lab,f in (("dash: high by the river's gauge",lambda G,h,a:a==1),("below a dam, nothing known today",lambda G,h,a:(h==1)&np.isin(a,(6,7,8))),("ordinary, only the usual (too few gauges)",lambda G,h,a:(h==0)&(a==9)),("by the river's own gauge",lambda G,h,a:np.isin(a,(2,3))),("smaller dam (10-30 days), by creeks near",lambda G,h,a:(h==0)&small&np.isin(a,(4,5))),("side arm or 2nd outlet, by creeks near",lambda G,h,a:(h==0)&arm&np.isin(a,(4,5)))):
            r=[]
            for G in (A,B): v=[M(f(G,G["held"][:n0],G["a"][d][:n0])) for d in range(24)]; r.append((np.mean(v),max(v)))
            T[lab]=r
        for k,v in T.items(): o[(k,name,m)]= f"{v[0]:,.0f}" if k=="creeks" else f"{v[0][0]:,.0f} ({v[0][1]:,.0f}) -> {v[1][0]:,.0f} ({v[1][1]:,.0f})"
t=pd.Series(o).unstack()[["lexington_va","jackson","central_vt"]]; print(t.to_string()); t.to_csv("out/gaps2_table.csv")
