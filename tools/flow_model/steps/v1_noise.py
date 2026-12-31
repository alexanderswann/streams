"""Virginia: how much of the miss at small creeks is the measurement's own? by days measured, size, rock; mean of three splits; ln, not clipped for the variance"""
import numpy as np,pandas as pd; z=dict(np.load("out/p.npz")); n=len(z["site"]); K=np.nanmean([np.load(f"out/m3{t}.npz")["K_new" if t=="" else "K"] if False else k for t,k in ()] or [0],0) if False else None
KS=[]
for t in ("","s11","s12"):
    k=np.full((n,24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"]
    KS.append(k[:,12:20].min(1))
y=np.mean(KS,0); low=z["low"]; e=low-y; ok=np.isfinite(e)&(z["map"]=="lexington_va")&~z["closed"]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,list(z["names"]).index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); hand=~z["gauge"]; N=np.where(hand,z["n"],99); st=~np.char.isdigit(z["site"].astype(str))
W=lambda v:1/np.unique(z["river"][v],return_counts=True)[1][np.unique(z["river"][v],return_inverse=True)[1]]
print("days measured        places  mean miss (clipped 1.5)  spread sd (robust)  middle real/estimate")
for t,v in (("gauge",ok&~hand),("1 day",ok&(N==1)),("2",ok&(N==2)),("3-4",ok&(N>2)&(N<5)),("5-9",ok&(N>4)&(N<10)),("10 and more",ok&(N>9)&hand)):
    for u,s in (("",v),("  under 25",v&(mi<25)),("  under 5",v&(mi<5))):
        if s.sum()>4: print(f"{t+u:20s} {s.sum():5d}  {np.average(np.minimum(abs(e[s]),1.5),weights=W(s)):.3f}   {1.4826*np.median(abs(e[s]-np.median(e[s]))):.2f}   x{np.exp(np.median(e[s])):.2f}")
import sys
if len(sys.argv)>1:
    L=lambda k:z["L"][:,ln.index(k)]; X=lambda k:z["X"][:,list(z["names"]).index(k)]; s=np.flatnonzero(ok&~hand&(mi<25)); O=np.full((n,24),np.nan); t=np.load("out/m3.npz"); o=z["old11"][:,12:20].min(1); print(list(z["names"])[:60]); print(list(z["lnames"]))
    d=pd.DataFrame(dict(site=z["site"][s],name=[v[:38] for v in z["name"][s]],mi=mi[s].round(1),real=np.exp(low[s])*z["km2"][s],est=np.exp(y[s])*z["km2"][s],old=np.exp(o[s])*z["km2"][s],miss=e[s],carb=carb[s].round(),yrs=z["years"][s],y0=z["y0"][s],lat=z["lat"][s].round(2),lon=z["lon"][s].round(2),how=z["how"][s])).sort_values("miss"); print(d.round(2).to_string(index=False))
