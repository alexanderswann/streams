import pandas as pd, numpy as np
for t,m in (("lex_as","lexington_va"),("jac_as","jackson"),("vt_as","central_vt")):
    d=pd.read_pickle(f"packs/{m}.pkl").join(pd.read_csv(f"out/{t}.csv",low_memory=False).set_index("i").drop(columns=["sq"],errors="ignore")); d=d[d.lake_==0]; d["sq"]=d.a*.386102
    if "shut" in d: d=d[d.shut.isna()]
    L=d.dr.fillna("").astype(str).str.extract(r"^(\d+)% of its watershed on limestone")[0].astype(float).fillna(0); g=d.fs>=60; o={}
    for n,s in (("60+",g),("all",g|True)):
        q=d[s]; l=L[s]
        o[n]={"creek mi":q.mi.sum(),"thermometer on it":q.mi[q.tsrc=="here"].sum(),"by thermometers near":q.mi[q.tsrc=="near"].sum(),"by the weather only":q.mi[q.tsrc=="air"].sum(),"a fixed usual (below a dam)":q.mi[q.tsrc=="usual"].sum(),
              "gauge on it, reading":q.mi[q.src=="here"].sum(),"river's gauge below a dam":q.mi[q.src=="river"].sum(),"flow as usual today":q.mi[q.src=="usual"].sum(),"under 5 sq mi":q.mi[q.sq<5].sum(),"half or more on limestone":q.mi[l>=50].sum(),"springs known either way":q.mi[q.kind.isin(["spring","partly","ordinary"])].sum()}
    print("\n",m); print(pd.DataFrame(o).round(0).astype(int).to_string())
    k=d[(d.held==1)&(d.tsrc=="usual")&g]; print("  below dams, fixed water temperature:",k.groupby("n").mi.sum().sort_values(ascending=False).head(10).round(1).to_dict())
