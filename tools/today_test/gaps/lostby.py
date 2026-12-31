"""every big-water warning that a new flow table takes away: does a gauge back it?  lostby.py <root before> <root after> <map>"""
import sys,json,re,io,gzip,base64,numpy as np,pandas as pd
a,b,m=sys.argv[1:4]; mi=json.load(open(f"out/mi_{m}.json")); s=open(f"{a}/output/{m}/map3d_data.js").read(); P=[f["properties"] for f in json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]]
def big(r):
    t=open(f"{r}/output/{m}/stream_map.html").read(); L=json.JSONDecoder().raw_decode(t,re.search(r"TODAY_BIG\s*=\s*(?=\[)",t).end())[0]; o={}
    for bits,k,ids in L:
        v=0
        for d in ids.split(","): v+=int(d,36); q=o.setdefault(v,[0,0]); q[0 if k<2 else 1]|=bits
    return o
A,B=big(a),big(b); s=open(f"{b}/output/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; k50=T["pc"].index(50); med={g[0]:10**(g[5]+np.array(g[6]).reshape(24,-1)[:,k50]/100) for g in T["g"]}; reg={g[0]:g[4] for g in T["g"]}; own={int(i):g for i,g in T["own"].items()}
z=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{b}/data/today/{m}_flow.csv.gz.b64").read()))),dtype={"g":str}); j=json.load(open(f"{b}/data/today/{m}_flow.json"))
sys.path.insert(0,f"{b}/scripts"); S=pd.read_csv(f"{b}/output/{m}/stream_reaches_ranked.csv",usecols=["sid"],low_memory=False); z=z.set_index("sid"); sid=None
import os; os.environ["AREA"]=m; os.chdir(b); sys.path.insert(0,"scripts"); import todaylive,inspect; src=inspect.getsource(todaylive.write); os.chdir("..")
g=next(l for l in src.split("\n") if "sid" in l and "=" in l); print("sid by:",g.strip()[:200])
import pickle; json.dump(dict(A={k:v for k,v in A.items()},B={k:v for k,v in B.items()}),open(f"out/lostby_{m}.json","w"))
R=[]
for i,(w,q) in A.items():
    l=w&~B.get(i,[0,0])[0]
    if not l or i>=len(P): continue
    sq=max(P[i]["a"],.01)*.386102; line=30*sq**.37; hs=[h for h in range(24) if l>>h&1]; R.append((i,P[i].get("n") or "",mi[i],len(hs),own.get(i),sq,line,hs,bool(l&~B.get(i,[0,0])[1])))
d=pd.DataFrame(R,columns="i n mi hs own sq line h silent".split()); d["r"]=[max(med[o][h]/L for h in H) if o in med else np.nan for o,L,H in zip(d.own,d.line,d.h)]
d["mh"]=d.mi*d.hs; print("lost",round(d.mh.sum(),1),"| on a stretch with its own gauge",round(d[d.own.notna()].mh.sum(),1)); print(d.groupby(["n",d.own.fillna("-")]).agg(mh=("mh","sum"),stretches=("i","size"),sq=("sq","max"),own_ratio=("r","max")).round(2).sort_values("mh",ascending=False).to_string()); d.to_pickle(f"out/lostby_{m}.pkl")
