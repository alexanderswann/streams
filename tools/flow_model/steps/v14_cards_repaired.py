"""the card's late-summer flow against the gauge standing on that very stretch, by the CARD'S definition (each summer's driest month's mean, July to October, the middle summer since 2011; handflow.usual_lows; out/w32.npz) -> out/cards_at_gauges3.csv. Cards: the sixth's step (188ca839) on the test5 builds (out/cards_hf0_*.pkl). Open gauges with five such summers"""
import sys; sys.path[:0]=["prod"]; import numpy as np,pandas as pd,stretches as S; z=np.load("out/p.npz"); w=np.load("out/w32.npz"); C=dict(zip(w["site"].astype(str),w["card"])); o=[]
for m in ("central_vt","lexington_va","jackson"):
    s=S.table(f"/Users/mac/Fishing/local/test5-{m}/output/{m}"); c=pd.read_pickle(f"out/cards_hfg_{m}.pkl").drop_duplicates("sid").set_index("sid").low_cfs.astype(float); i=np.flatnonzero((z["map"]==m)&z["gauge"]&~z["closed"]); q=S.standing(s,s.line.values,z["lat"][i],z["lon"][i],z["km2"][i],[""]*len(i))
    for a,k in zip(i,q):
        g=C.get(str(z["site"][a]),np.nan)
        if k and np.isfinite(g): o.append(dict(map=m,site=str(z["site"][a]),name=str(z["name"][a])[:44],sq_mi=round(float(z["km2"][a]/2.59),1),gauge=round(float(np.exp(g)),2),half_month=round(float(np.exp(z["low"][a])*z["km2"][a]),2),card=round(float(c.get(k,np.nan)),2)))
d=pd.DataFrame(o); r=np.log(d.card.clip(lower=.05)/d.gauge.clip(lower=.05)); d["times"]=np.exp(r).round(2); d.to_csv("out/cards_at_gauges3.csv",index=False); bad=(abs(r)>np.log(1.25))&(abs(d.card-d.gauge)>.3)
for m,x in d.groupby("map"): print(m,len(x),"gauges; card within 1.05 times:",int((abs(np.log(x.times))<=np.log(1.05)).sum()),"within 1.25:",int((abs(np.log(x.times))<=np.log(1.25)).sum()))
print(d[bad].sort_values("times").to_string(index=False))
