"""the card's warnings that go from one build of a map's pages to another, on 24 days: which creeks, the words before and after.  lostwords.py <site before> <site after> <map>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
a_,b_,m=sys.argv[1:4]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=D["streams"]["features"]; PR=[{k:f["properties"].get(k) for k in ("n","a","q","dr","dq","fl")} for f in F]; mi=json.load(open(f"out/mi_{m}.json"))
JS="""([D,P])=>{const C=troutToday.core,X=C.X,o={};for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});const r=[];for(let i=0;i<P.length;i++){const R=C.rate(i);if(!R){r.push(0);continue}const w=C.waterWarn(R,P[i]);r.push(w?[w[0],w[1],R.cfs==null?null:Math.round(R.cfs*10)/10,R.ucfs==null?null:Math.round(R.ucfs*10)/10,Math.round(R.sq*10)/10]:0)}o[day]=r}return o}"""
G=[]
for st in (a_,b_):
    with page(st,m,"as",today=True) as g: G.append(g.evaluate(JS,[days,PR]))
R=[]
for d in G[0]:
    for i,(x,y) in enumerate(zip(G[0][d],G[1][d])):
        x1,y1=bool(x and x[0]==1),bool(y and y[0]==1)
        if x1!=y1 or (x1 and y1 and x[1]!=y[1] and ("dangerous" in x[1])!=("dangerous" in y[1])): R.append((d,PR[i]["n"] or "",i,mi[i],"lost" if x1 and not y1 else "new" if y1 and not x1 else "milder" if "dangerous" in x[1] else "stronger",(x or y)[4],x[2] if x else None,y[2] if y else None,x[1] if x else "-",y[1] if y else "-"))
d=pd.DataFrame(R,columns="day n i mi kind sq cfs0 cfs1 before after".split()); d.to_pickle(f"out/lostwords_{m}.pkl"); pd.set_option("display.width",400); pd.set_option("display.max_colwidth",110)
print(d.groupby("kind").mi.agg(["sum","size"]).round(1).to_string()); print(d.groupby(["kind","before","after"]).agg(mi=("mi","sum"),n=("n",lambda v:", ".join(v.value_counts().index[:5])),sq=("sq","max")).round(1).sort_values("mi",ascending=False).head(14).to_string())
