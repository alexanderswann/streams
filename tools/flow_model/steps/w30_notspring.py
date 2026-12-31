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
import re
t=pd.read_csv("hf0/data/spring_flows.csv.gz"); la,lg=z["lat"][i].astype(float),z["lon"][i].astype(float); nm=z["name"][i].astype(str); a=np.log(1+.35*np.minimum(sh,1)); d=np.array([np.min(np.hypot((t.lon.values-b)*54,(t.lat.values-c)*69)) for b,c in zip(lg,la)]); isq=np.array([bool(re.search("SPRING",x.upper())) for x in nm]); biggest=q*0
near=(d<.5); src=t.source.astype(str).str.split(";").str[0].value_counts(); print(src.head(8).to_dict(), t.how.value_counts().to_dict())
for n_,s in (("all below a spring",q>0),("not within half a mile of a spring",(q>0)&~near),("... and no SPRING in the name",(q>0)&~near&~isq),("Virginia, these",(q>0)&~near&~isq&(D.m=="lexington_va").values),("Pennsylvania, these",(q>0)&~near&~isq&(D.m=="central_pa").values),("no thermometer, these",(q>0)&~near&~isq&(cold==0)),("gauges, these",(q>0)&~near&~isq&g),("under 25 sq mi, these",(q>0)&~near&~isq&(km<65))):
    e0,e=riv(np.minimum(abs(lo-lk),1.5),s),riv(np.minimum(abs(lo-lk-a),1.5),s); j=rng.integers(0,len(e0),(2000,len(e0))); print(f"{n_:38s} {s.sum():4d} places {len(e0):3d} rivers {e0.mean():.3f} > {e.mean():.3f} ({100*np.mean((e0-e)[j].mean(1)>0):.0f})")
