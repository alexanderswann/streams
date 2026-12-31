import pandas as pd, numpy as np
D=[]
for t,m in (("lex0","lexington_va"),("jac0","jackson"),("vt0","central_vt")):
    a=pd.read_pickle(f"out/hide_{t}.pkl"); a=a[a.live==1]; g=pd.read_csv(f"out/gdays_{m}.csv",dtype={"site_no":str}).set_index("site_no"); a["days"]=a.s.map(g.days).fillna(0); a["name"]=a.s.map(g.station_nm); a["map"]=t[:3]; D.append(a)
d=pd.concat(D); d["cls"]=pd.cut(d.days,[-1,3,10,30,90,1e6],labels=["natural (under 3)","3-10","10-30","30-90","over 90"])
d["poor"]=d.m<45; d["missed"]=(d.r>np.log10(2.5))&(d.er<np.log10(1.5)); d["high"]=d.r>np.log10(2.5); d["false"]=(d.er>np.log10(2.5))&(d.r<np.log10(1.5)); d["eh"]=d.er>np.log10(2.5)
G=d.groupby(["map","cls","s","name"],observed=True,dropna=False).agg(sq=("sq","first"),days=("days","first"),n=("em","size"),est=("em","mean"),usual=("um","mean")).reset_index()
print(G.groupby(["map","cls"],observed=True).agg(gauges=("s","size"),est=("est","mean"),usual=("usual","mean"),better=("est",lambda v:(v<G.loc[v.index,"usual"]).sum())).round(1).to_string())
print("\nhigh water (over 2.5 times): found or not, by class"); q=d.groupby(["cls"],observed=True).agg(high=("high","sum"),missed=("missed","sum"),said=("eh","sum"),false=("false","sum")); print(q)
print(G[G.days>=10].sort_values("days").round(1).to_string(index=False))
