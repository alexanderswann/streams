"""does a recorded spring's water above a creek tell of its low flow? The estimate gets part f of what springs above it give, over what it already has (the larger of the two, or the sum)"""
import numpy as np,pandas as pd,glob; z=np.load("out/v15/out/p.npz"); n=len(z["site"]); K=np.full((3,n),np.nan)
for t,q0 in enumerate(("","s11","s12")):
    for f in range(4): q=np.load(f"out/v15/out/m3{q0}_{f}.npz"); K[t,q["i"]]=q["y"][:,12:20].min(1)
K=K.mean(0); D=pd.concat([pd.read_pickle(f).assign(m=f[8:-4]) for f in sorted(glob.glob("out/w26_*.pkl"))],ignore_index=True); D["spr"]=D.get("spr",0).fillna(0) if "spr" in D else 0; i=D.i.values; ok=~z["closed"][i]&np.isfinite(K[i])&np.isfinite(z["low"][i]); D,i=D[ok].reset_index(drop=True),i[ok]; km=z["km2"][i].astype(float); lk,lo=K[i],z["low"][i]; r=np.char.add(D.m.values.astype(str),z["river"][i].astype(str)); u,ix=np.unique(r,return_inverse=True); carb=np.nan_to_num(z["X"][i][:,list(z["names"]).index("carbresid")]); cold=np.load("out/cold.npz")["V"][i]; rng=np.random.default_rng(0)
def riv(e,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],e[s],minlength=len(u))/np.maximum(c,1))[c>0]
q=D.qs.values; est=np.exp(lk)*km; F={"now":lk}
for f in (.25,.5,1): F[f"sum {f}"]=np.log(est+f*q)-np.log(km); F[f"larger {f}"]=np.log(np.maximum(est,f*q))-np.log(km); F[f"middle {f}"]=(lk+np.log(np.maximum(est,f*q))-np.log(km))/2
sh=q/est
for t,s in (("below a spring with a flow",q>0),("springs over a third of the estimate",sh>.33),("... Virginia",(sh>.33)&(D.m=="lexington_va").values),("... Pennsylvania",(sh>.33)&(D.m=="central_pa").values),("... Jackson",(sh>.33)&(D.m=="jackson").values),("... West, not Jackson",(sh>.33)&D.m.isin(["feather_yuba","la","or_cascades","s_sierra","shasta_lassen"]).values),("... no thermometer",(sh>.33)&(cold==0)),("VA limestone without spring or thermometer",(D.m=="lexington_va").values&(carb>=20)&(q==0)&(cold==0))):
    if s.sum()<5: print(t,s.sum()); continue
    e0=riv(np.minimum(abs(lo-lk),1.5),s); j=rng.integers(0,len(e0),(1000,len(e0))); print(f"{t}: {s.sum()} places, {len(e0)} rivers, lean of the miss {np.mean(np.clip(lo-lk,-1.5,1.5)[s]):+.2f} | "+" ".join(f"{k} {riv(np.minimum(abs(lo-v),1.5),s).mean():.3f}({100*np.mean((e0-riv(np.minimum(abs(lo-v),1.5),s))[j].mean(1)>0):.0f})" for k,v in F.items()))
