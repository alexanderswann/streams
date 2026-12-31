"""cmp6.py's tables put side by side by place: cmp6r.py <map> <tag old> <tag new> [same: the two share the map]"""
import sys, re, pandas as pd, numpy as np, json
m,ta,tb=sys.argv[1:4]; same=len(sys.argv)>4; A,B=(pd.read_pickle(f"out/c6_{t}.pkl") for t in (ta,tb)); M=pd.read_pickle(f"out/match_{m}.pkl"); n0=B.i.max()+1
mi=M.mi.where(M.lake==0,0); old=pd.Series(np.arange(len(M)),index=M.index) if same else M.old
if same: mi=pd.Series(json.load(open(f"out/mi_{m}_test5.json"))); old=pd.Series(np.arange(len(mi)))
B["mi"]=B.i.map(mi); B["o"]=B.i.map(old); J=B.merge(A.rename(columns={"i":"o"}),on=["day","o"],suffixes=("","0"),how="left"); H=J[J.src0.notna()].copy(); nd=H.day.nunique(); print(f"== {ta} -> {tb}: {nd} days; miles a day",round(J.mi.sum()/nd,1),"compared",round(H.mi.sum()/nd,1))
for nm,q in (("stored readings",H[H.day=="as"]),("24 days, average",H[H.day!="as"])):
    q=q.reset_index(drop=True); k=q.day.nunique(); t=lambda c:round(q.mi[c].sum()/k,1); lab=lambda s,u:np.where(u==1,"not known",np.where(u==2,"was high",s))
    a,b=lab(q.src0,q.unk0),lab(q.src,q.unk); print("--",nm); print(pd.crosstab(a,b,values=q.mi,aggfunc="sum").fillna(0).div(k).round(1).to_string())
    print("  rating off by over 2 points",t((q.rating-q.rating0).abs()>2),"over 5",t((q.rating-q.rating0).abs()>5),"| too high to fish",t(q.high0==1),"->",t(q.high==1),"lost",t((q.high0==1)&(q.high==0)),"new",t((q.high0==0)&(q.high==1)),"| cfs shown",t(q.cfs0.notna()),"->",t(q.cfs.notna()))
    c=lambda v:np.where(v<0,"none",np.where(v<15,"gray","color")); print("  color: ",{f"{x}>{y}":round(z/k,1) for (x,y),z in q.groupby([c(q.score0),c(q.score)]).mi.sum().items()},"| score off by over 2",t((q.score-q.score0).abs()>2))
    x,y=q.wl0==1,q.wl==1; dx,dy=(s.fillna("").str.contains("dangerous") for s in (q.warn0,q.warn)); print("  warnings: miles",t(x),"->",t(y),"lost",t(x&~y),"new",t(y&~x),"milder",t(x&y&dx&~dy),"stronger",t(x&y&dy&~dx))
x=H[(H.day!="as")]; z=x[(x.wl0==1)&(x.wl!=1)|(x.wl0==1)&(x.wl==1)&x.warn0.str.contains("dangerous")&~x.warn.fillna("").str.contains("dangerous")]; z=z.assign(kind=np.where(z.wl==1,"milder","lost"),n=z.i.map(M.n if not same else M.n*0).fillna("-") if not same else "-",a=(z.i.map(M.a)*.386).round(1) if not same else 0)
print(z.groupby(["kind","warn0","warn"]).agg(mi=("mi","sum"),n=("n",lambda v:", ".join(v.value_counts().index[:4])),src=("src",lambda v:"/".join(sorted(set(v)))),sq=("a","max")).round(1).sort_values("mi",ascending=False).head(12).to_string(max_colwidth=100))
H.to_pickle(f"out/c6_{ta}_{tb}.pkl")
a,b=(pd.read_pickle(f"out/c6_{t}_text.pkl") for t in (ta,tb)); T=pd.DataFrame({"mi":mi.reindex(b.index)}); o=old.reindex(b.index).astype(int); ok=(o>=0)&(o<len(a)); T=T[ok]
f=lambda s:s.str.replace(r"[\d,.]*\d","#",regex=True)
for c in ("head","box"):
    p,q=f(a[c]).values[o[ok]],f(b[c])[ok]; print(c,"words the same on",round(T.mi[p==q].sum(),1),"mi, different on",round(T.mi[p!=q].sum(),1)); u=pd.DataFrame({"p":p,"q":q.values,"mi":T.mi.values}); u=u[u.p!=u.q]
    if c=="head": print(u.groupby(["p","q"]).mi.sum().sort_values(ascending=False).head(8).round(1).to_string())
    else:
        S=lambda s:set(re.split(r"(?<=[.!?:])\s*",s)); g={}
        for p1,q1,k in u.itertuples(index=False):
            for w in S(p1)-S(q1): g[("- "+w)[:150]]=g.get(("- "+w)[:150],0)+k
            for w in S(q1)-S(p1): g[("+ "+w)[:150]]=g.get(("+ "+w)[:150],0)+k
        for w,k in sorted(g.items(),key=lambda e:-e[1])[:22]: print("  ",round(k,1),w)
