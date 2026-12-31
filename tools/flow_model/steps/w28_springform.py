"""does a recorded spring's water above a creek tell of its low flow? The estimate gets part f of what springs above it give, over what it already has (the larger of the two, or the sum)"""
import numpy as np,pandas as pd,glob; z=np.load("out/v15/out/p.npz"); n=len(z["site"]); K=np.full((3,n),np.nan)
for t,q0 in enumerate(("","s11","s12")):
    for f in range(4): q=np.load(f"out/v15/out/m3{q0}_{f}.npz"); K[t,q["i"]]=q["y"][:,12:20].min(1)
K=K.mean(0); D=pd.concat([pd.read_pickle(f).assign(m=f[8:-4]) for f in sorted(glob.glob("out/w26_*.pkl"))],ignore_index=True); D["spr"]=D.get("spr",0).fillna(0) if "spr" in D else 0; i=D.i.values; ok=~z["closed"][i]&np.isfinite(K[i])&np.isfinite(z["low"][i]); D,i=D[ok].reset_index(drop=True),i[ok]; km=z["km2"][i].astype(float); lk,lo=K[i],z["low"][i]; r=np.char.add(D.m.values.astype(str),z["river"][i].astype(str)); u,ix=np.unique(r,return_inverse=True); carb=np.nan_to_num(z["X"][i][:,list(z["names"]).index("carbresid")]); cold=np.load("out/cold.npz")["V"][i]; rng=np.random.default_rng(0)
def riv(e,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],e[s],minlength=len(u))/np.maximum(c,1))[c>0]
q=D.qs.values; est=np.exp(lk)*km; F={"now":lk}
for f in (.25,.5,1): F[f"sum {f}"]=np.log(est+f*q)-np.log(km); F[f"larger {f}"]=np.log(np.maximum(est,f*q))-np.log(km); F[f"middle {f}"]=(lk+np.log(np.maximum(est,f*q))-np.log(km))/2
sh=q/est
east=D.m.isin("central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc".split()).values; g=z["gauge"][i]; miss=np.clip(lo-lk,-1.5,1.5); L20=carb>=20
print("limestone >= 20 %: lean of the miss (places, rivers)")
for m in sorted(set(D.m)):
    v=(D.m==m).values&L20; o=[]
    for t,s in (("spring recorded",v&(q>0)),("none",v&(q==0)),("none, thermometer",v&(q==0)&(cold!=0)),("none, no thermometer",v&(q==0)&(cold==0))):
        o.append(f"{t} {np.average(miss[s],weights=1/np.bincount(ix[s])[ix[s]]):+.2f} ({s.sum()}, {len(np.unique(ix[s]))})" if s.sum()>2 else f"{t} -")
    if v.sum()>4: print(f"  {m:13s}"," | ".join(o))
T={}
for f in (.15,.25,.35,.5):
    for c in (1,2,4,99): T[f"{f} cap {c}"]=np.log(1+f*np.minimum(sh,c))
print("sum with cap; all places below a spring | gauges | hand | East | Virginia | Pennsylvania | cold known | not")
for k,a in T.items():
    o=[]
    for s in (q>0,(q>0)&g,(q>0)&~g,(q>0)&east,(q>0)&(D.m=="lexington_va").values,(q>0)&(D.m=="central_pa").values,(q>0)&(cold!=0),(q>0)&(cold==0)):
        e0,e=riv(np.minimum(abs(lo-lk),1.5),s),riv(np.minimum(abs(lo-lk-a),1.5),s); j=rng.integers(0,len(e0),(1000,len(e0))); o.append(f"{e0.mean():.3f}>{e.mean():.3f}({100*np.mean((e0-e)[j].mean(1)>0):.0f})")
    print(f"{k:12s} "+" ".join(o))
