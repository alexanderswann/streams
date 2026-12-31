import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m=sys.argv[1:3]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); t=pd.read_pickle(f"out/frost_{m}.pkl"); D=[]
for a in t[t.few].day:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date()); x,y=(q[q.date==d].set_index("site_no").cfs for d in (a,b)); D.append([a,2*(int(a[5:7])-1)+(1 if a[8:]=="23" else 0),{s:[float(x[s]),0,0,float(y[s]) if s in y.index else None] for s in x.index if x[s]==x[s]}])
JS="""D=>{const C=troutToday.core,X=C.X,T=(window.LBL||MAP3D.lbl).cal,iceOf=g=>{let b=null,e=.02;T.gauges.forEach(q=>{const d=Math.hypot(q[1]-g.y,q[2]-g.x);if(d<e&&Math.abs(q[0]-g.a)<.15){e=d;b=q}});return b&&b[5]},ice=new Map(X.g.map(g=>[g.s,iceOf(g)])),o=[];
 for(const [day,h,fl] of D){const all={},f={};for(const s in fl){const i=ice.get(s);all[s]=fl[s];f[s]=i&&i[h]>=.5?[fl[s][0],0,1,fl[s][3]]:fl[s]}C.digest({day,t:0,flow:all,temp:{},now:{},wx:null,err:[]});const real=[...C.L.own].filter(([s])=>!X.g[X.gi.get(s)].reg).map(([s,v])=>[s,+v.r.toFixed(2)]);
  C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});const R=[500,5000,12000,20000].map(i=>C.rate(i)).filter(Boolean).map(R=>[R.src,+R.ratio.toFixed(2),+R.rating.toFixed(2),+(R.sQ||0).toFixed(2),R.cfs]);o.push([day,C.L.rows.map(r=>[r.s,+r.v[1].toFixed(2)]),R,real])}return o}"""
with page(st,m,"as",today=True) as g:
    for d,rows,R,real in g.evaluate(JS,D): print(d,"open:",rows,"| four stretches (source, times usual, rating, flow part, cfs)",R); print("    all gauges, log10 to the usual, by USGS's own figure under ice:",[r for _,r in real])
