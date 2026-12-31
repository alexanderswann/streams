"""after lostby.py: each warning lost, the flow table's own row for it, and its gauge's usual against the line.  In root_<try>: lostby2.py <map> <root before>"""
import sys,json,io,gzip,base64,numpy as np,pandas as pd,todaylive
m,b=sys.argv[1:3]; s=open(f"output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=[f["properties"] for f in D["streams"]["features"]]+[f["properties"] for f in (D.get("streams_lake") or {}).get("features",[])]; sid=todaylive.reach_ids(F,f"output/{m}")
d=pd.read_pickle(f"../out/lostby_{m}.pkl"); s=open(f"output/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; k50=T["pc"].index(50); med={g[0]:10**(g[5]+np.array(g[6]).reshape(24,-1)[:,k50]/100) for g in T["g"]}; reg={g[0]:g[4] for g in T["g"]}
rd=lambda p:pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(p).read()))),dtype={"g":str}).drop_duplicates("sid").set_index("sid"); z=rd(f"data/today/{m}_flow.csv.gz.b64"); o=rd(f"../{b}/data/today/{m}_flow.csv.gz.b64"); J=json.load(open(f"data/today/{m}_flow.json")); Jo=json.load(open(f"../{b}/data/today/{m}_flow.json"))
use=lambda t,j,x,h:np.exp((t.l[x]+j["shapes"][int(t.s[x])][h])/100)
R=[]
for q in d.itertuples():
    x=sid[q.i]; r=z.loc[x]; own=q.own if isinstance(q.own,str) else None; g=own or (r.g if isinstance(r.g,str) else None); share=1 if own else (r.q/100 if g else np.nan)
    for h in q.h: R.append((q.n,g,100 if own else r.q,r.m,q.mi,h,med[g][h]*share/q.line if g in med else np.nan,use(o,Jo,x,h)/q.line if pd.notna(o.l[x]) else np.nan,use(z,J,x,h)/q.line if pd.notna(z.l[x]) else np.nan,r.w,int(o.keep[x])>>h&1))
r=pd.DataFrame(R,columns="n g q m mi h gauge old new w kept".split()); S=lambda k:round(r[k].mi.sum(),1)
print("lost mile-half-months",round(r.mi.sum(),1),"| gauge under the line",S(r.gauge<1),"| gauge over it",S(r.gauge>=1),"| no gauge",S(r.gauge.isna()),"| gauge at 0.9 to 1",S((r.gauge<1)&(r.gauge>=.9)),"| kept words of an earlier table",S(r.kept==1),"| gauge's size outside 67 to 150 %",S((r.q<67)|(r.q>150)))
print(r.fillna({"g":"-"}).groupby(["n","g"]).agg(mh=("mi","sum"),q_lo=("q","min"),q_hi=("q","max"),gauge_max=("gauge","max"),old_max=("old","max"),new_min=("new","min"),new_max=("new","max"),half=("h",lambda v:sorted(set(v)))).round(2).sort_values("mh",ascending=False).to_string()); print("below a store:",{g:reg.get(g) for g in r.g.dropna().unique()})
for q in d.itertuples():
    x=sid[q.i]; rr=z.loc[x]; own=q.own if isinstance(q.own,str) else None; g=own or rr.g; share=1 if own else rr.q/100
    for h in q.h:
        if med[g][h]*share>=q.line: print("over the line:",q.n,x,"stretch",q.i,"mi",round(q.mi,2),"half",h,"gauge",g,"usual",round(med[g][h]),"cfs x",share,"line",round(q.line),"cfs, sq mi",round(q.sq,1),"| m",rr.m,"keep",int(rr.keep)>>h&1,"keepq",int(rr.keepq)>>h&1,"| old",round(use(o,Jo,x,h)),"new",round(use(z,J,x,h)))
