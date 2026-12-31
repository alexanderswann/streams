"""T1 (a)-(c): dash and wading words on every stretch that goes by a gauge below a dam, at 1, 2.5, 4 and 8 times the usual, 24 half-months. warn1.py <map> <tag>  (FIX=t1 for after)"""
import sys, os; sys.path.insert(0,"bin"); from page import *; import fix, pandas as pd
m,tag=sys.argv[1:3]; new=len(sys.argv)>3 and sys.argv[3]!="site1"; ST=sys.argv[3] if len(sys.argv)>3 else "online"
JS="""new_=>{const core=troutToday.core,X=core.X,K=troutCal.core,o=[],P=X.P,F=__PP;const I=[];for(let i=0;i<X.n;i++)if((X.f[i]%8&4)&&(X.own.get(i)||X.rv&&X.rv.get(i)))I.push(i);const G=new Set();for(const i of I){if(X.own.get(i))G.add(X.own.get(i));else G.add(X.rv.get(i)[0])}
 for(const q of [1,2.5,4,8])for(let h=0;h<24;h++){const day=`2026-${String((h>>1)+1).padStart(2,'0')}-${h%2?'23':'08'}`,f={};X.g.forEach(g=>{const n=X.D.pc.length,k=X.D.pc.indexOf(50),v=10**(g.yr+g.q[h*n+k]/100)*(G.has(g.s)?q:1);f[g.s]=[v,0,0,v]});
  core.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});
  for(const i of I){const R=core.rate(i);if(!R)continue;const V=core.riverOf(R),w=core.waterWarn(R,F[i]);const old=V&&((V.R.hw??V.R.hi)<.92||V.R.rise>.15&&V.R.pc>60),nw=V&&(old&&(K.lin(P.high,V.R.ratio)<.92||V.R.rise>.15));
   o.push([q,h,i,R.src,R.rating,(new_?nw:old)?1:0,w?w[0]:-1,w?w[1].slice(0,60):'',core.careLine(i,R,F[i])?1:0,core.bigAt(i,h,F[i],R),R.ratio,V?V.warn:0])}}return [o,P.high,P.big,P.low]}"""
D=pd.read_pickle if False else None
props=json.load(open(f"packs/{m}_pp.json"))
with page(ST,m,"as",today=True,js=None) as g:
    g.evaluate("p=>{window.__PP=p}",props); o,hi,big,low=g.evaluate(JS,new); print(tag,len(o),"high",hi,"big",big,"low",low,g.err[:2])
    pd.DataFrame(o,columns="q h i src rating dash w words care big ratio only".split()).to_csv(f"out/warn_{tag}.csv",index=False)
