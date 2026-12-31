"""wading lines on 24 days (two a month), before and after: miles red, miles lost and by what.  warn24.py <map> [<site before> <site after>]"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
m=sys.argv[1]; A,B=(sys.argv[2:4]+['site0','site'])[:2] if len(sys.argv)>3 else ('site0','site'); q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
JS="""D=>{const C=troutToday.core,X=C.X,o={};for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});let s='';for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R){s+='-';continue}const w=C.waterWarn(R,{n:'X Creek',a:R.sq/.386102});s+=(w&&w[0]===1?'R':'n')}
 let t='';for(let i=0;i<X.n;i++){const R=C.rate(i);t+=!R?'-':R.unk?'?':R.src[0]+''}o[day]=[s,t]}return o}"""
G={}
for st in (A,B):
    with page(st,m,"as",today=True) as g: G[st]=g.evaluate(JS,days)
mi=np.array(json.load(open(f"out/mi_{m}.json"))) if "np" in globals() else __import__("numpy").array(json.load(open(f"out/mi_{m}.json")))
import numpy as np; O=[]; L={}
for d,_ in days:
    a,b=(np.array(list(G[s][d][0])) for s in (A,B)); ta,tb=(np.array(list(G[s][d][1])) for s in (A,B)); l=(a=="R")&(b!="R"); O.append((d,mi[a=="R"].sum(),mi[b=="R"].sum(),mi[l].sum(),mi[(a!="R")&(b=="R")].sum()))
    for x in set(zip(ta[l],tb[l])): k=l&(ta==x[0])&(tb==x[1]); L[x]=L.get(x,0)+mi[k].sum()
t=pd.DataFrame(O,columns="day red_before red_after lost new".split()); print(m,"sum over",len(t),"days: red",t.red_before.sum().round(),"->",t.red_after.sum().round(),"| lost",t.lost.sum().round(1),"on",(t.lost>.05).sum(),"days, most",t.lost.max().round(1),t.day[t.lost.idxmax()],"| new",t.new.sum().round(1),"| lost by source before>after",{f"{a}>{b}":round(float(v),1) for (a,b),v in L.items()})
