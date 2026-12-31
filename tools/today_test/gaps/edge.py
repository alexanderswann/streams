"""stretches the page puts in the wrong size class of the flow table because it holds their drainage in steps of a fifth: miles, and what it does to the wading words on 24 days. edge.py <site> <map>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m=sys.argv[1:3]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; P=[{k:f["properties"].get(k) for k in ("n","a","q","dr","dq","fl")} for f in D["streams"]["features"]]; mi=json.load(open(f"out/mi_{m}.json"))
JS="""([D,P,mi])=>{const C=troutToday.core,X=C.X,W=X.fl.wade,E=[...new Set([...X.fl.sq_mi,...((W||{}).sq_mi||[])])],cl=v=>E.filter(e=>v>=e).length,page=i=>(X.D.sq||{})[i]||10**(X.la[i]*.08-2)*.386102,bad=[];for(let i=0;i<P.length;i++)if(X.ql&&X.ql[i]&&P[i].a&&cl(page(i))!==cl(P[i].a*.386102))bad.push(i);
 const o={edges:E,figure:0,wrong:0,over:0,name:{}};for(let i=0;i<P.length;i++)if(X.ql&&X.ql[i])o.figure+=mi[i];for(const i of bad){o.wrong+=mi[i];if(page(i)>P[i].a*.386102)o.over+=mi[i]}
 const run=()=>{const r={};for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});for(const i of bad){const R=C.rate(i);if(!R)continue;const w=C.waterWarn(R,P[i]);r[day+'|'+i]=w&&w[0]===1?w[1]:''}}return r};
 const a=run(),old=bad.map(i=>X.la[i]);bad.forEach(i=>{X.la[i]=Math.log10(P[i].a)/.08+25});const b=run();bad.forEach((i,k)=>{X.la[i]=old[k]});
 const c={};for(const k in a){const i=+k.split('|')[1],p=a[k],q=b[k];if(p===q)continue;const t=p&&!q?'said, needn\\'t be':!p&&q?'MISSING':/dangerous/.test(q)&&!/dangerous/.test(p)?'TOO MILD':/dangerous/.test(p)&&!/dangerous/.test(q)?'too strong':'other words';c[t]=(c[t]||0)+mi[i];if(t==='MISSING'||t==='TOO MILD'){const n=P[i].n||'-';o.name[n]=(o.name[n]||0)+mi[i]}}
 o.words=c;o.stretches=bad.length;return o}"""
with page(st,m,"as",today=True) as g:
    r=g.evaluate(JS,[days,P,mi]); r["name"]=dict(sorted(r["name"].items(),key=lambda e:-e[1])[:8]); print(st,m,json.dumps(r,default=str))
