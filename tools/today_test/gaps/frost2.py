"""what is at stake on frost days with too few open gauges: the best rating anywhere, miles rated over 2, 5 and 15 %, against the same day with every gauge open. frost2.py <site> <map>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m=sys.argv[1:3]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2021-11-01"].pivot_table(index="date",columns="site_no",values="cfs"); D=[]
for a in w.index:
    if a[8:] in ("08","23") and a[5:7] in ("11","12","01","02","03","04"): D.append([a,2*(int(a[5:7])-1)+(1 if a[8:]=="23" else 0),{s:[float(w.at[a,s]),0,0,None] for s in w if pd.notna(w.at[a,s])}])
mi=json.load(open(f"out/mi_{m}.json"))
JS="""([D,mi])=>{const C=troutToday.core,X=C.X,T=(window.LBL||MAP3D.lbl).cal,iceOf=g=>{let b=null,e=.02;T.gauges.forEach(q=>{const d=Math.hypot(q[1]-g.y,q[2]-g.x);if(d<e&&Math.abs(q[0]-g.a)<.15){e=d;b=q}});return b&&b[5]},ice=new Map(X.g.map(g=>[g.s,iceOf(g)])),o=[];
 for(const [day,h,fl] of D){const f={};for(const s in fl){const i=ice.get(s);f[s]=i&&i[h]>=.5?[fl[s][0],0,1,fl[s][3]]:fl[s]}C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});let max=0,us=0,a=0,b=0,c=0;const nat=C.L.rows.filter(r=>!X.g[X.gi.get(r.s)].reg).length;
  for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R||R.held)continue;if(R.src!=='usual')continue;us+=mi[i];max=Math.max(max,R.rating);a+=mi[i]*(R.rating>2);b+=mi[i]*(R.rating>5);c+=mi[i]*(R.rating>15)}o.push([day,nat,C.L.rows.length,us,max,a,b,c])}return o}"""
with page(st,m,"as",today=True) as g: t=pd.DataFrame(g.evaluate(JS,[D,mi]),columns="day natural_open open usual_mi best over2 over5 over15".split())
t=t[t.usual_mi>1]; print(m,"days with ordinary creeks on 'usual' for want of open gauges:",len(t),"of",len(D)); t["half"]=t.day.str[5:]; print(t.groupby("half").mean(numeric_only=True).round(1).to_string())
