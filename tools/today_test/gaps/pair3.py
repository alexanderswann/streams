import sys,json,numpy as np,pandas as pd
W="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c"; sys.path.insert(0,W+"/scripts"); import todaylive as tl
P=tl.PAR; lin=lambda c,v:np.interp(v,np.log10([a for a,_ in c]),[b for _,b in c])
page={}
for m in ("jackson","lexington_va"):
    d=pd.read_csv(f"out/second2_{m}.csv",dtype={"silent":str,"by":str}); g=d.groupby(["silent","by"]).agg(o=("e","mean"),u=("u","mean")); page.update((g.o/g.u).round(2).to_dict())
for m in ("jackson","lexington_va"):
    q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); T=pd.read_csv(f"out/pair2_{m}.csv",dtype=str); T=T[T.ok.eq("True")&T.heldup.eq("True")]
    U=tl.usual_flow(q,sorted(set(T.silent)|set(T.by))); D=q[q.date>="2020"].assign(day=lambda x:pd.to_datetime(x.date)).pivot_table(index="day",columns="site_no",values="cfs").clip(lower=.01); i50=tl.PC.index(50)
    cal=json.load(open(f"packs/{m}_lbl.json"))["cal"]; nt=np.array([np.nan if v is None else v for v in cal["clarity"]["ntu"]],float); clar=lambda h,r: np.nan_to_num(lin(cal["clar"],np.log10(nt[h])+np.where(r<0,P["mud"][0],P["mud"][1])*r),nan=1)
    def parts(g):
        s=np.log10(D[g].dropna()); x=2*(s.index.month-1)+(s.index.day-8)/15; a=np.floor(x).astype(int); f=x-a; u=U[g][1][:,i50]; us=u[a%24]*(1-f)+u[(a+1)%24]*f; return pd.DataFrame(dict(r=s.values-us,ly=us-U[g][0]),index=s.index)
    for a,b in zip(T.silent,T.by):
        if a not in U or b not in U: print(m,a,b,"no usual"); continue
        x=parts(a).join(parts(b).r.rename("rb"),how="inner"); 
        h_=2*(x.index.month-1)+(x.index.day>15)
        def mark(r,ly,big): big,mud=big%2,big//2;h=lin(P["high"],r); h=np.minimum(h,lin(P["big"],r+ly)) if big else h; return (clar(h_,r) if mud else 1)*100*h*lin(P["low"],r+np.maximum(ly,0)/2*(r<0))
        o=[]
        for ly,big in ((0*x.ly,0),(x.ly,1),(0*x.ly,2),(x.ly,3)): t=mark(x.r,ly,big); o.append(round(np.abs(t-mark(x.rb,ly,big)).mean()/np.abs(t-mark(0*x.r,ly,big)).mean(),2))
        print(m[:7],a,"by",b,"share of 'as usual': plain",o[0],"| season",o[1],"| clearness",o[2],"| both",o[3],"| page",page.get((a,b)))
