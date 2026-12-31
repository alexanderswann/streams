import pandas as pd
M={"jac":"jackson","lex":"lexington_va","vt":"central_vt"}
for t,m in M.items():
    P=pd.read_pickle(f"packs/{m}.pkl").reset_index(drop=True); a,b=(pd.read_csv(f"out/warn_{t}_{k}.csv").fillna({"words":""}) for k in (0,1)); d=a.merge(b,on=["q","h","i"],suffixes=("0","1")); d["mi"]=P.mi.reindex(d.i).values; d["n"]=P.n.reindex(d.i).values; d["lake"]=P.lake_.reindex(d.i).values
    u=d[d.q==1]; print(f"\n{m}: {d.i.nunique()} stretches, {P.mi[d.i.unique()].sum():.0f} mi going by a gauge below a dam")
    print(" (a) dash at usual flow: before",round(u[u.dash0==1].mi.sum()/24,1),"mi-average; after",round(u[u.dash1==1].mi.sum()/24,1))
    if (u.dash1==1).any(): print(u[u.dash1==1].groupby(["n","h"]).agg(mi=("mi","sum"),r=("ratio1","median")).round(2).head(12))
    for q in (2.5,4,8):
        s=d[(d.q==q)]; hit=s.ratio1>=2.45; w=s.w1==1; r=s[hit&~w]; print(f" (b) {q}x: rows that read 2.45x or more {hit.sum()}, warned {(hit&w).sum()} ({100*(hit&w).sum()/max(hit.sum(),1):.1f} %); before {(hit&(s.w0==1)).sum()}; dash after {(s.dash1==1)[hit].mean():.2f}; not reading so high {(~hit).sum()}")
        if len(r): print(r.groupby("n").agg(k=("i","size"),src=("src1","first"),words=("words1","first"),big=("big1","first"),only=("only1","first"),ratio=("ratio1","median")).head(8).to_string())
    old=u[u.w0==1]; k=lambda x:(x.w1>=0)|(x.care1==1)|(x.words1!=""); lost=old[~((old.w1>=0)|(old.care1==1))]
    print(f" (c) red line before at usual flow: {len(old)} rows; after red {int((old.w1==1).sum())}, quiet or big {int(((old.w1!=1)&((old.w1>=0)|(old.care1==1))).sum())}, none {len(lost)}"); 
    if len(lost): print(lost.groupby(["n"]).agg(rows=("i","size"),mi=("mi","sum"),w0=("words0","first"),src=("src0","first"),big=("big1","max")).sort_values("rows",ascending=False).head(10).to_string())
