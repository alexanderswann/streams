"""the slope of the hidden miss on the creek's temperature sign, half-month by half-month, at gauges with their own year (limestone 20 %+ and the rest)"""
import numpy as np; exec(open("code/v5_coldfit.py").read().split("C=[(")[0]); Y=np.full((n,24),np.nan); KK=[]
for t in ("","s11","s12"):
    k=np.full((n,24),np.nan)
    for f in range(4): qq=np.load(f"out/m3{t}_{f}.npz"); k[qq["i"]]=qq["y"]
    KK.append(k)
E24=z["T24"]-np.mean(KK,0); t=np.clip(np.nan_to_num(T),-4,4)*np.where(np.isfinite(T),conf,0)
for a,v in (("limestone 20 %+, East",has&g&E_&(carb>=20)),("the rest, East",has&g&E_&(carb<20)),("West",has&g&~E_)):
    v=v&np.isfinite(E24).all(1); w=W(v); o=[]
    for h in range(0,24,2): r=np.clip(E24[v][:,h:h+2].mean(1),-1.5,1.5); o.append(np.polyfit(t[v],r,1,w=np.sqrt(w))[0])
    print(f"{a:24s} {v.sum():3d} gauges, slope Jan..Dec: "+" ".join(f"{x:+.2f}" for x in o))
