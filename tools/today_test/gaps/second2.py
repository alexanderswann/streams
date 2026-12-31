"""the second gauge on the built pages: second2.py <map>: (a) 24 days with all gauges: site0 = site; (b) each dam gauge away on Dec 30's readings; (d) real days, 24 a year 2020-2026, the first gauge hidden"""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
m=sys.argv[1]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); w=q[q.date>="2019-12-30"].pivot_table(index="date",columns="site_no",values="cfs"); days=[]
for y in range(2020,2027):
    for mo in range(1,13):
        for d in ("08","23"):
            a=f"{y}-{mo:02d}-{d}"; b=str((pd.Timestamp(a)-pd.Timedelta(days=1)).date())
            if a in w.index and b in w.index: days.append([a,{s:[float(w.at[a,s]),0,0,float(w.at[b,s]) if pd.notna(w.at[b,s]) else None] for s in w if pd.notna(w.at[a,s])}])
mi=json.load(open(f"out/mi_{m}.json"))
A="""D=>{const C=troutToday.core,X=C.X,pr={};for(const [day,f] of D){C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});let h=0,n=0;for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R)continue;const w=C.waterWarn(R,{n:'X Creek',a:R.sq/.386102});for(const t of i+R.rating.toFixed(3)+R.src+(R.unk||0)+(w?w[1]:''))h=(h*31+t.charCodeAt(0))|0;n++}pr[day]=[h,n]}return pr}"""
B="""mi=>{const C=troutToday.core,X=C.X,S=C.L.S,o=[],all={...S.flow},I=[];for(let i=0;i<X.n;i++)if(X.f[i]%8&4)I.push(i);
 const look=()=>{let un=0,us=0,riv={},n=0;for(const i of I){const R=C.rate(i);if(!R)continue;n+=mi[i];if(R.unk)un+=mi[i];else if(R.src==='usual')us+=mi[i];else if(R.src==='river')riv[C.riverOf(R).s]=(riv[C.riverOf(R).s]||0)+mi[i]}return [n,un,us,riv]};
 o.push(['none',...look()]);for(const g of X.g.filter(g=>g.reg||[...X.rv.values()].some(q=>q[0]===g.s))){const f={...all};delete f[g.s];C.digest({...S,flow:f});o.push([g.s,...look()])}C.digest({...S,flow:all});return o}"""
D_="""([D,mi])=>{const C=troutToday.core,X=C.X,o=[],first=i=>X.own.get(i)||(X.rv.get(i)||[])[0],by={};for(const i of X.rv2.keys())(by[first(i)]=by[first(i)]||[]).push(i);
 for(const [day,f] of D)for(const s in by){if(!f[s])continue;const g={...f};delete g[s];C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});const A=by[s].map(i=>{const R=C.rate(i),V=C.riverOf(R)||{R},w=C.waterWarn(R,{});return [R.rating,V.R.ratio,w&&w[0]===1?1:0,C.rate(i,0,undefined,true).rating]});
   C.digest({day,t:0,flow:g,temp:{},now:{},wx:null,err:[]});by[s].forEach((i,k)=>{const R=C.rate(i);if(R.src!=='river')return;const w=C.waterWarn(R,{});o.push([day,s,i,C.riverOf(R).s,C.riverOf(R).mi,A[k][0],R.rating,A[k][3],A[k][1],A[k][2],w&&w[0]===1?1:0])})}return o}"""
r={}
for st in ("site0","site"):
    with page(st,m,"as",today=True) as g:
        b=g.evaluate(B,mi); r[st]=b,g.evaluate(A,days[-24:])
        if st=="site": d=pd.DataFrame(g.evaluate(D_,[days,mi]),columns="day silent i by mi own second usual ratio red red2".split())
a0,a1=r["site0"][1],r["site"][1]; print(m,"(a) the same on",sum(a0[k]==a1[k] for k in a0),"of",len(a0),"days")
for x,y in zip(r["site0"][0],r["site"][0]):
    if x[2]!=y[2] or x[0]=="none": print("   (b)",x[0],"away: below dams",round(x[1]),"mi, not known",round(x[2],1),"->",round(y[2],1),"| on usual alone",round(y[3],1),"| by",{k:round(v,1) for k,v in y[4].items()} if x[0]!="none" else "")
print("   others away: same",sum(x[2]==y[2] for x,y in zip(r["site0"][0],r["site"][0])),"of",len(r["site"][0]))
if len(d):
    d["e"]=(d.second-d.own).abs(); d["u"]=(d.usual-d.own).abs(); g=d.groupby(["silent","by"]).agg(days=("day","nunique"),miles_off=("mi","median"),off=("e","mean"),off_usual=("u","mean"),red=("red","sum"),kept=("red2",lambda v:int((v&d.red[v.index]).sum())),new=("red2",lambda v:int((v&~d.red[v.index].astype(bool)).sum()))); g["red_kept_%"]=(100*g.kept/g.red.clip(lower=1)).round(); print(g.round(1).to_string()); d.to_csv(f"out/second2_{m}.csv",index=False)
