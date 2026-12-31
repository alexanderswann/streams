"""everything today's score says of each stretch, on the stored readings ("as") and 24 days: cmp6.py <site> <map> <root> <tag> -> out/c6_<tag>.pkl (a row a stretch and day) and out/c6_<tag>_text.pkl (the card's words, stored readings)"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
st,m,root,tag=sys.argv[1:5]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2025-10-01"].pivot_table(index="date",columns="site_no",values="cfs"); days=[["as",None]]
for a in [d for d in w.index if d[-2:] in ("08","23")][-24:]:
    b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
    if b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
s=open(f"{root}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; P=[{k:f["properties"].get(k) for k in ("n","a","q","dr","dq","fl","fs")} for f in D["streams"]["features"]]; del s,D
JS="""([D,P])=>{const T=troutToday,C=T.core,X=C.X,S0=C.L.S,o={};for(const [day,f] of D){C.digest(f?{day,t:0,flow:f,temp:{},now:{},wx:null,err:[]}:S0);const r=[];for(let i=0;i<P.length;i++){const R=C.rate(i);if(!R){r.push(0);continue}const w=C.waterWarn(R,P[i]);r.push([+R.rating.toFixed(2),+(+T.scored(P[i].fs,i)).toFixed(1),R.src,R.unk||0,R.held?1:0,w?w[0]:-1,w?w[1]:'',R.cfs==null?null:+(+R.cfs).toPrecision(3),+(C.fishes(R)).toFixed(1),C.tooHigh(R)?1:0])}o[day]=r}C.digest(S0);return o}"""
TX="""P=>{const C=troutToday.core,d=document.createElement('div'),tx=h=>{d.innerHTML=h;return d.textContent.replace(/\\s+/g,' ')},o=[];for(let i=0;i<P.length;i++){const R=C.rate(i);o.push(R?[tx(C.headBox(i,P[i])[0]),tx(C.html(P[i],i,false))]:['',''])}return o}"""
with page(st,m,"as",today=True) as g:
    G=g.evaluate(JS,[days,P]); X=g.evaluate(TX,P); print(tag,"errors",[e for e in g.err if "404" not in e][:3])
R=[(day,i,*x) for day,L in G.items() for i,x in enumerate(L) if x]; pd.DataFrame(R,columns="day i rating score src unk held wl warn cfs fishes high".split()).to_pickle(f"out/c6_{tag}.pkl"); pd.DataFrame(X,columns=["head","box"]).to_pickle(f"out/c6_{tag}_text.pkl"); print(tag,len(R),"rows,",len(days),"days")
