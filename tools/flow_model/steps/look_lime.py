"""late-summer low on hidden limestone places (open rivers, Virginia and its neighbours): every model tried so far, by its lean (real over estimate) and miss, stored answers only"""
import sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; import pandas as pd
O6=np.load("out/v6/places.npz"); m3=np.load("out/m3.npz"); key=lambda q:[f"{a}|{b if not c else ''}|{c}" for a,b,c in zip(q["site"],q["map"],q["gauge"])]; at={k:i for i,k in enumerate(key(O6))}; j=np.array([at.get(k,-1) for k in key(z)]); br=lambda A:np.where(j.reshape(-1,1)>=0,A[j],np.nan)
P={"new (m3)":br(m3["K"])}
for f in sorted(glob.glob("out/h1_*.npz")):
    n=os.path.basename(f)[3:-4]
    try: a=torows(np.load(f)["P"]); P[n]=a if a.shape==P["new (m3)"].shape else None
    except Exception as e: pass
P={k:v for k,v in P.items() if v is not None}; f_=lambda c:X[:,nm.index(c)]; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(f_("carbresid")),100*np.nan_to_num(L[:,ln.index("carb_ws")])); mi=z["km2"]/2.59; lo=lambda P:P[:,12:20].min(1); near=z["d_lexington_va"]
for t,v in (("Virginia's map, limestone 20 % and more",(near<=0)&(carb>=20)),("... under 25 sq mi",(near<=0)&(carb>=20)&(mi<25)),("... limestone 60 % and more",(near<=0)&(carb>=60)),("Virginia's map, no limestone",(near<=0)&(carb<5)),("within 100 miles, limestone",(near<=100)&(carb>=20))):
    b=v&op&np.isfinite(low)&np.isfinite(lo(P["old"])) if "old" in P else v&op; print("\n"+t,int(b.sum()),"places on",len(set(r[b])),"rivers")
    for n,p in P.items():
        k=b&np.isfinite(lo(p)); 
        if k.sum()<.9*b.sum(): continue
        w=1/pd.Series(r[k]).map(pd.Series(r[k]).value_counts()).values; e=low[k]-lo(p)[k]; print(f"  {n:14s} miss {np.average(np.minimum(abs(e),1.5),weights=w):.3f}  real over estimate, middle x{np.exp(np.median(e)):.2f}; under half of the real on {100*np.average(e>np.log(2),weights=w):.0f} of 100, over twice {100*np.average(e<-np.log(2),weights=w):.0f}")
