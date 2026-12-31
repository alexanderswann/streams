"""T3 on the built pages: 24 days (Dec 2025 - Dec 2026, the 8th and 23rd): every stretch's standing, number, source, wading line, cfs.  arms24.py <site> <map> <tag>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m,tag=sys.argv[1:4]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs")
days=[]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
arm=json.load(open(f"out/armmap_{m}.json"))
JS="""([D,A,O])=>{const C=troutToday.core,X=C.X,o=[],arms=new Set(A.map(a=>a[0]).concat(O)),pr={};
 for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});let s=[];for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R)continue;const w=C.waterWarn(R,{n:'X Creek',a:R.sq/.386102}),v=[R.rating,R.ratio,R.src,R.unk||0,w?w[0]:-1,R.cfs==null?0:1];
   if(arms.has(i))o.push([day,i,...v,1]);else s.push(i+':'+v[0].toFixed(3)+v[2]+v[3]+v[4]+v[5])}
   let h=0;for(const t of s.join('|'))h=(h*31+t.charCodeAt(0))|0;pr[day]=[h,s.length];
   for(const a of A){const R=C.rate(a[1]);if(R)o.push([day,a[1],R.rating,R.ratio,R.src,R.unk||0,0,0,0])}}
 return {o,pr}}"""
with page(st,m,"as",today=True) as g:
    r=g.evaluate(JS,[days,arm["arm"],arm["other"]]); pd.DataFrame(r["o"],columns="day i rating ratio src unk w cfs arm".split()).to_csv(f"out/a24_{tag}_{m}.csv",index=False); json.dump(r["pr"],open(f"out/a24_{tag}_{m}.json","w")); print(m,tag,len(days),"days",[e for e in g.err if "404" not in e][:2])
