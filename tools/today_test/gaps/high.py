"""which stretches are too high to fish, on 24 days (two a month) and on Dec 30's readings: by the rule (h), the same without "high for the date or rising" (s: snowmelt too),
the score's share (percent) and the season's score -> out/high_<map>.json.  high.py <site> <map>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m=sys.argv[1:3]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2024-12-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
JS="""D=>{const C=troutToday.core,X=C.X,S0=C.L.S,o={};for(const [day,f] of [["now",null],...D]){C.digest(f?{day,t:0,flow:f,temp:{},now:{},wx:null,err:[]}:S0);const r=[];for(let i=0;i<X.n;i++){const mine=X.own.get(i),hd=X.f[i]%8&4;if(!mine&&!hd)continue;const R=C.rate(i);if(!R||R.unk)continue;const V=R.mine?null:C.riverOf(R),G=R.mine?R:V&&!V.warn?V.R:null;if(!G)continue;
 const w=C.waterWarn(R,{n:'X River',a:R.sq/.386102})||[0,''],h=C.tooHigh(R)?1:0,d=/dangerous/.test(w[1])?1:0;if(h||d||w[0]===1)r.push([i,h,d,+R.rating.toFixed(1),+G.ratio.toFixed(2),+G.hw.toFixed(2),+G.hi.toFixed(2),R.mine?1:0,hd?1:0,R.T,V?V.s:mine,w[1]])}o[day]=r}return o}"""
with page(st,m,"as",today=True) as g: G=g.evaluate(JS,days)
json.dump(G,open(f"out/high_{m}.json","w")); mi=json.load(open(f"out/mi_{m}.json"))
s=lambda r,f:round(sum(mi[x[0]] for x in r if f(x)),1)
print(m,"day: miles too high | dangerous by the words, measured | of the too high those over 15 % | gauges")
for d,r in G.items(): print("  ",d,s(r,lambda x:x[1]),s(r,lambda x:x[2]),s(r,lambda x:x[1] and x[3]>=15),sorted({x[10] for x in r if x[1]}))
n=len(G)-1; T=[r for d,r in G.items() if d!="now"]; print("   a day on average: too high",round(sum(s(r,lambda x:x[1]) for r in T)/n,1),"| dangerous by the words",round(sum(s(r,lambda x:x[2]) for r in T)/n,1),"| too high, 15 % and more",round(sum(s(r,lambda x:x[1] and x[3]>=15) for r in T)/n,1))
