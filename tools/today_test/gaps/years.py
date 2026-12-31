"""real days, 24 a year, 2020-2026: the stretches below dams that go by a gauge: miles without a score because the river is high, and the score's mean.  years.py <site> <map> <tag>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m,tag=sys.argv[1:4]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); q=q[q.date>="2019-12-30"]; w=q.pivot_table(index="date",columns="site_no",values="cfs")
days=[]
for y in range(2020,2027):
    for mo in range(1,13):
        for d in ("08","23"):
            a=f"{y}-{mo:02d}-{d}"; b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
            if a in w.index and b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
JS="""([D,mi])=>{const C=troutToday.core,X=C.X,K=troutCal.core,o=[],I=[];for(let i=0;i<X.n;i++)if((X.f[i]%8&4)&&(X.own.get(i)||X.rv&&X.rv.get(i)&&!X.rv.get(i)[2]))I.push(i);
 for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});let n=0,no=0,s=0,red=0,lo=0;for(const i of I){const R=C.rate(i);if(!R||R.src==='usual')continue;const V=C.riverOf(R);n+=mi[i];const hw=q=>q.hw===undefined?q.hi:q.hw,wd=q=>hw(q)<.92||q.rise>.15&&q.pc>60;
   const dash=V&&(V.R.hw===undefined?wd(V.R):wd(V.R)&&(K.lin(X.P.high,V.R.ratio)<.92||V.R.rise>.15));if(dash)no+=mi[i];else s+=mi[i]*R.rating;const w=C.waterWarn(R,{});if(w&&w[0]===1)red+=mi[i];if(R.rating<15&&!dash)lo+=mi[i]}o.push([day,n,no,n-no?s/(n-no):null,red,lo])}return o}"""
with page(st,m,"as",today=True) as g:
    d=pd.DataFrame(g.evaluate(JS,[days,json.load(open(f"out/mi_{m}.json"))]),columns="day mi none score red gray".split()); d.to_csv(f"out/years_{tag}.csv",index=False)
