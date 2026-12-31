"""an ordinary creek's gauge silent since h hours, each in turn, on 24 days of a year: the card's warnings with its reading still counting (36 hours) and with the 12-hours rule.
Its own creek whole; the creeks around it (without a gauge) by every 40th stretch.  oldq.py <site> <map> [h=20]"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd, numpy as np
st,m=sys.argv[1:3]; h=float(sys.argv[3]) if len(sys.argv)>3 else 20; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
f=min(h/24,1)
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b,c=(str((pd.Timestamp(a)-pd.Timedelta(days=k)).date()) for k in (1,2))
    if b not in w.index or c not in w.index: continue
    v={}
    for s in w:
        x,y,z=w.at[a,s],w.at[b,s],w.at[c,s]
        if pd.notna(x): v[s]=[float(x),0,0,float(y) if pd.notna(y) else None]
        if pd.notna(x) and pd.notna(y) and x>0 and y>0: v[s]+=[float(x**(1-f)*y**f),float(y)]
    days.append([a,v])
s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=D["streams"]["features"]; PR=[{k:f_["properties"].get(k) for k in ("n","a","q","dr","dq","fl")} for f_ in F]; mi=json.load(open(f"out/mi_{m}.json"))
JS="""([D,P,mi,h])=>{const C=troutToday.core,X=C.X,out=[],by=new Map(),T=()=>Date.now();for(const [i,s] of X.own)if(!(X.f[i]&4)){if(!by.has(s))by.set(s,[]);by.get(s).push(i)}
 const few=[];for(let i=0;i<X.n;i+=40)if(!(X.f[i]&4)&&!X.own.has(i))few.push(i);
 const own=[...by].map(([s,l])=>[s,l.reduce((a,i)=>a+mi[i],0)]);
 for(const [day,v] of D)for(const [s,l] of by){if(!v[s]||v[s].length<6)continue;const f={};for(const g in v)f[g]=[v[g][0],T()-3e5,0,v[g][3]];
   f[s]=[v[s][4],T()-h*36e5,0,v[s][5]];const S={day,t:T(),flow:f,temp:{},now:{},wx:null,err:[]},G=[];
   const all=l.concat(few);for(const lim of [36,12]){X.P.oldq=lim;C.digest(S);G.push(all.map(i=>{const R=C.rate(i);if(!R)return 0;const w=C.waterWarn(R,P[i]);return [w?w[0]:-1,w?w[1]:'',R.src,C.tooHigh(R)?1:0,R.rating]}))}
   const o={day,s,mi:0,near:0,red0:0,red1:0,lost:0,milder:0,nu:0,old:0,line0:0,line1:0,n40:0,r40:0,lost40:0,new40:0,mild40:0,ds:0,words:{}};
   all.forEach((i,k)=>{const x=G[0][k],y=G[1][k];if(!x||!y)return;const M=mi[i],mine=k<l.length,a=x[0]===1,b=y[0]===1,da=/is dangerous/.test(x[1]),db=/(is|was) dangerous/.test(y[1]);
     if(mine){o.mi+=M;if(y[2]==='near')o.near+=M;if(a)o.red0+=M;if(b)o.red1+=M;if(a&&!b){o.lost+=M;o.words[x[1]+' -> '+y[1]]=(o.words[x[1]+' -> '+y[1]]||0)+M}if(b&&!a)o.nu+=M;if(a&&b&&da&&!db){o.milder+=M;o.words[x[1]+' -> '+y[1]]=(o.words[x[1]+' -> '+y[1]]||0)+M}if(/stood high/.test(y[1]))o.old+=M;if(x[3])o.line0+=M;if(y[3])o.line1+=M;o.ds+=M*Math.abs(x[4]-y[4])}
     else{o.n40+=M;if(a)o.r40+=M;if(a&&!b)o.lost40+=M;if(b&&!a)o.new40+=M;if(a&&b&&da&&!/dangerous/.test(y[1]))o.mild40+=M}});
   out.push(o)}
 X.P.oldq=12;return [own,out]}"""
with page(st,m,"as",today=True) as g: own,out=g.evaluate(JS,[days,PR,mi,h]); err=g.err[:3]
d=pd.DataFrame(out); W=d.pop("words"); d.to_pickle(f"out/oldq_{m}.pkl"); print(m,"| gauges",len(own),"own miles",round(sum(x for _,x in own),1),"| days",d.day.nunique(),"cases",len(d),"errors",err)
t=d.sum(numeric_only=True).round(1); print("own creek, mile-cases: all",t.mi,"by the gauges near",t.near,"| warning before",t.red0,"after",t.red1,"| lost",t.lost,"milder",t.milder,"new",t.nu,"| the old reading speaks",t.old,"| solid red line before",t.line0,"after",t.line1,"| score off by",round(t.ds/t.mi,2))
print("around (every 40th): warning",t.r40,"lost",t.lost40,"new",t.new40,"milder",t.mild40)
Z={}
for x in W:
    for k,v in x.items(): Z[k]=Z.get(k,0)+v
for k,v in sorted(Z.items(),key=lambda z:-z[1])[:8]: print("  ",round(v,1),k[:300])
