"""the card's own late-summer low (learned_low.npz, river hidden) against this model's, at the same places"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; import pandas as pd
q=np.load("/Users/mac/Fishing/scripts/learned_low.npz",allow_pickle=False); print({k:q[k].shape for k in q.files if q[k].ndim and len(q[k])>1000}); d=pd.read_csv("/Users/mac/Fishing/tools/learned_low/places.csv.gz",dtype={"site":str},low_memory=False); print(len(d)); h=q["place_hidden"]; print(h[:5],d.est[:5].values)
d["hid"]=h if len(h)==len(d) else np.nan
P=load(["p_g","around_t"]); U=(2*P["p_g"]+P["around_t"])/3; U=np.where(np.isfinite(U),U,P["p_g"]); at={(s,m):i for i,(s,m) in enumerate(zip(z["site"],z["map"]))}; d["i"]=[at.get((s,m),-1) for s,m in zip(d.site,d["map"])]; d=d[(d.i>=0)&d.hid.notna()]; d=d[op[d.i]&np.isfinite(U[d.i]).all(1)]; my=U[d.i][:,12:20].min(1)+la[d.i]; tr=low[d.i]+la[d.i]; print(len(d),"places; est same as low",np.median(abs(tr-d.est)))
for guess in ("hid",): print("hid - est",np.percentile(d.hid-d.est,[10,50,90]).round(2),"| hid alone",np.percentile(d.hid,[10,50,90]).round(2))
e2=abs(d.hid) if abs(d.hid).median()<1 else abs(d.hid-d.est)
R1=np.minimum(e2,1.5); R2=np.minimum(abs(my-tr),1.5); R3=np.minimum(abs((my+np.where(abs(d.hid).median()<1,d.est+d.hid,d.hid))/2-tr),1.5); w=1/d.groupby(r[d.i]).i.transform("size")
for m in ["all"]+MAPS:
    for t,k in (("gauges",g[d.i]),("by hand",~g[d.i])):
        v=k&((d["map"]==m)|(m=="all")); print(f"{m:13s} {t:8s} {v.sum():4d} | the card's {np.average(R1[v],weights=w[v]):.3f} | this {np.average(R2[v],weights=w[v]):.3f} | half and half {np.average(R3[v],weights=w[v]):.3f}")
