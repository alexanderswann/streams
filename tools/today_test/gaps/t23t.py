import pandas as pd, json, sys
sys.path.insert(0,"bin")
for tag,m in (("lex","lexington_va"),("jac","jackson"),("vt","central_vt")):
    import os
    if not os.path.exists(f"out/t23_{tag}_as_1.csv"): continue
    P=pd.read_pickle(f"packs/{m}.pkl").reset_index(drop=True); A={int(k):v for k,v in json.load(open(f"out/arms_{m}.json")).items()}; arm=pd.Series(P.index.isin(A)); rv=pd.Series(P.index).map(A)
    for s in ("as","g1","busy"):
        if not os.path.exists(f"out/t23_{tag}_{s}_1.csv"): continue
        a,b=(pd.read_csv(f"out/t23_{tag}_{s}_{k}.csv").set_index("i") for k in (0,1)); ch=((a.rating-b.rating).abs()>.05)
        lost=b.lost.eq(1); held=b.held.eq(1); j=rv[arm&b.r.notna()].astype(int); same=((b.loc[j.index,["r","hi","low"]].to_numpy()-b.loc[j.values,["r","hi","low"]].to_numpy()).__abs__().max(1)<1e-6)
        print(tag,s,"| lost",round(P.mi[lost].sum(),1),"mi, their colour now",a.td[lost].median(),"->",b.td[lost].max(),"| held and usual, not lost",round(P.mi[held&b.src.eq("usual")&~lost].sum(),1),"mi | number changed off arms",round(P.mi[ch&~arm].sum(),2),"on arms",round(P.mi[ch&arm].sum(),1),"| arms as their river",same.sum(),"of",len(same))
        if s!="as": print("   lost:",P.assign(l=lost)[lost].groupby("n").mi.sum().sort_values(ascending=False).round(1).head(6).to_dict())
