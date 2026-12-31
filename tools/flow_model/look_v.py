import pandas as pd,numpy as np
v=pd.read_csv("out/e8_visits.csv",dtype={"site_no":str},low_memory=False); z=dict(np.load("out/p.npz")); K=np.load("out/old11.npz"); s=list(K["site"]); q=v[(v["map"]=="lexington_va")&(v.mi2<40)&(v.mi2>=3)&v.mo.isin([7,8,9,10])]
K0=dict(zip(K["site"],K["K"]))
for i,p in q.groupby("i"):
    st=p.site_no.iloc[0]; k=K0.get(st); la=np.log(z["km2"][i]); print(f"{st:18s} {z['name'][i][:36]:36s} {p.mi2.iloc[0]:5.1f} mi2 n{z['n'][i]:.0f} | real {p.cfs.median():7.2f} usual col {np.exp(p.usual.median()):7.2f} est col {np.exp(p.est.median()):7.2f} page {np.exp(p.pg.median()):7.2f} new {np.exp(p.new.median()):7.2f} | low known {np.exp(z['low'][i]+la):6.2f} old11 {np.exp(k[12:20].min()+la) if k is not None else np.nan:6.2f} | {p.date.iloc[0]} {len(p)}")
