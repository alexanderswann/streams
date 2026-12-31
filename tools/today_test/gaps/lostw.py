import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd, numpy as np
m=sys.argv[1]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
JS="""D=>{const C=troutToday.core,X=C.X,o={},F=(window.MAP3D||{}).streams;for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});const r=[];for(let i=0;i<X.n;i++){const R=C.rate(i);const p={n:'X River',a:R?R.sq/.386102:0},w=R&&C.waterWarn(R,p);r.push(R?[w?w[0]:-1,w?w[1]:'',R.src,R.ratio]:null)}o[day]=r}return o}"""
mi=json.load(open(f"out/mi_{m}.json")); G={}
for st in ("site0","site"):
    with page(st,m,"as",today=True) as g: G[st]=g.evaluate(JS,days)
C={}
for d,_ in days:
    for i,(a,b) in enumerate(zip(G["site0"][d],G["site"][d])):
        if a and b and a[0]==1 and b[0]!=1: k=(a[1][:70],b[1][:95],b[2]); C.setdefault(k,[0,[]]); C[k][0]+=mi[i]; C[k][1].append(b[3])
for k,v in sorted(C.items(),key=lambda t:-t[1][0])[:12]: print(round(v[0],1),"mile-days | before:",k[0],"| now:",k[1] or "(no line)","|",k[2],"ratio",round(min(v[1]),2),"to",round(max(v[1]),2))
