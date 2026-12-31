"""the water below dams whose gauge is none, by name.  unkby.py <site> <map>"""
import sys,json,pandas as pd
st,m=sys.argv[1:3]; al="".join(chr(c) for c in range(35,126) if c!=92)
s=open(f"{st}/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; s=open(f"root_{m}/output/{m}/map3d_data.js").read(); P=[f["properties"] for f in json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]]; mi=json.load(open(f"out/mi_{m}.json"))
def rv(l):
    o={}
    for r in l or []:
        v=0
        for n,d in enumerate(r[1].split(",")): v+=int(d,36); o[v]=(r[0],int(r[2][n],36),r[3] if len(r)>3 else 0)
    return o
a,own=rv(T["rv"]),{int(k):v for k,v in T["own"].items()}; R=[]
for i,p in enumerate(P):
    if al.index(T["cols"]["f"][i])%8&4: g=own.get(i) or (a.get(i) or (None,))[0]; R.append((p.get("n") or "(no name)",p.get("d"),mi[i],p["a"]*.386,p.get("fs") or 0,p.get("dq") or "",g or "none",(p.get("y"),p.get("x"))))
d=pd.DataFrame(R,columns="n d mi sq fs dq g at".split()); print(m,"n",T["n"],len(P),"below dams",round(d.mi.sum(),1)); print(d.groupby(["n","g"]).agg(mi=("mi","sum"),n_=("mi","size"),sq=("sq","max"),best=("fs","max"),dq=("dq","first"),at=("at","first")).round(1).sort_values("mi",ascending=False).head(16).to_string())
