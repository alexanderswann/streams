"""frost days (8th and 23rd, November to April, five winters), the gauges iced over left out where their record says so half the time or more: miles with an estimate and the card's warnings, before and after. frost.py <site before> <site after> <map>"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd, numpy as np
a_,b_,m=sys.argv[1:4]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2021-11-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for a in w.index:
    if a[8:] not in ("08","23") or a[5:7] not in ("11","12","01","02","03","04"): continue
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,2*(int(a[5:7])-1)+(1 if a[8:]=="23" else 0),{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; PR=[{k:f["properties"].get(k) for k in ("n","a","q","dr","dq","fl")} for f in D["streams"]["features"]]; mi=np.array(json.load(open(f"out/mi_{m}.json")))[:len(PR)]
JS="""([D,P])=>{const C=troutToday.core,X=C.X,T=(window.LBL||MAP3D.lbl).cal,iceOf=g=>{let b=null,e=.02;T.gauges.forEach(q=>{const d=Math.hypot(q[1]-g.y,q[2]-g.x);if(d<e&&Math.abs(q[0]-g.a)<.15){e=d;b=q}});return b&&b[5]},ice=new Map(X.g.map(g=>[g.s,iceOf(g)])),o=[];
 for(const [day,h,fl] of D){const f={};for(const s in fl){const i=ice.get(s);f[s]=i&&i[h]>=.5?[fl[s][0],0,1,fl[s][3]]:fl[s]}C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});const r=[];
  for(let i=0;i<P.length;i++){const R=C.rate(i);if(!R){r.push(0);continue}const w=C.waterWarn(R,P[i]);r.push([w?w[0]:-1,w?w[1]:'',R.src[0],R.cfs==null?0:1,Math.round(R.rating*10)/10])}o.push([day,C.L.rows.length,r])}return o}"""
G=[]
for st in (a_,b_):
    with page(st,m,"as",today=True) as g: G.append(g.evaluate(JS,[days,PR]))
R=[]; W={}
for x,y in zip(*G):
    d,n,_=x; near0=near1=red0=red1=lost=new=mild=ch=0
    for i,(p,z) in enumerate(zip(x[2],y[2])):
        if not p or not z: continue
        M=mi[i]; r0,r1=p[0]==1,z[0]==1; near0+=M*(p[2]=="n"); near1+=M*(z[2]=="n"); red0+=M*r0; red1+=M*r1; k=None
        if r0 and not r1: lost+=M; k="lost"
        elif r1 and not r0: new+=M; k="new"
        elif r0 and "dangerous" in p[1] and "dangerous" not in z[1]: mild+=M; k="milder"
        if k: W[(k,p[1],z[1])]=W.get((k,p[1],z[1]),0)+M
        ch+=M*abs(p[4]-z[4])
    R.append((d,n,near0,near1,red0,red1,lost,mild,new,ch/max(mi.sum(),1)))
t=pd.DataFrame(R,columns="day open near0 near1 red0 red1 lost milder new score".split()); t["few"]=t.open<3; t.to_pickle(f"out/frost_{m}.pkl"); print(m,len(t),"days, with fewer than 3 open:",int(t.few.sum())); print(t.groupby("few").mean(numeric_only=True).round(1).to_string()); print("sum over the days with fewer than 3 open:",t[t.few].sum(numeric_only=True).round(0).to_dict())
for k,v in sorted(W.items(),key=lambda z:-z[1])[:14]: print(round(v,1),k)
