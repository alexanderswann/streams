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
sq=km/2.59; ln_=list(z["lnames"]); C=np.clip(np.fmax(carb/100,np.nan_to_num(z["L"][i][:,ln_.index("carb_ws")])),0,1); sprung=.35*np.minimum(sh,1); up=np.log(1+sprung); y1=lo-lk-up; w=1/np.bincount(ix)[ix]**.5; dry=lambda c0:np.minimum(C/c0,1)*np.clip(1-sh/.1,0,1)
MS=sorted(set(D.m)); EA="central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc".split(); SM=np.clip(np.log(60/sq)/np.log(8),0,1)
def loo(x,maps):
    p=np.zeros(len(D)); A=[]
    for m in maps:
        t=(D.m!=m).values&D.m.isin(maps).values; a=(w[t]*x[t]*np.clip(y1[t],-1.5,1.5)).sum()/((w[t]*x[t]**2).sum()+1); p[(D.m==m).values]=(x*a)[(D.m==m).values]; A.append(round(float(a),2))
    return p,A
print("after the springs, limestone without a recorded one; learned on the other maps")
lime=C>=.2
for nme,maps in (("East",EA),("all",MS)):
    for t,x in (("share",C*np.clip(1-sh/.1,0,1)),("to 30 %",dry(.3)),("to 60 %",dry(.6)),("share, small",C*np.clip(1-sh/.1,0,1)*SM),("to 60 %, no thermometer",dry(.6)*(cold==0)),("share, also with springs",C)):
        p,A=loo(x,maps); o=[]
        for s in (lime,lime&(sh<=.1),lime&(sh<=.1)&(cold==0),lime&g,lime&(D.m=="lexington_va").values,lime&(D.m=="central_pa").values,lime&(D.m=="se_pa").values,lime&(D.m=="n_georgia").values,east&(sq<25),east):
            s=s&D.m.isin(maps).values; b0,e0,e=(riv(np.minimum(abs(v),1.5),s) for v in (lo-lk,y1,y1-p)); j=rng.integers(0,len(e0),(1000,len(e0))); o.append(f"{b0.mean():.3f}>{e0.mean():.3f}>{e.mean():.3f}({100*np.mean((e0-e)[j].mean(1)>0):.0f})")
        print(f"{nme} {t:26s} a {min(A):+.2f}..{max(A):+.2f} "+" ".join(o))
print("columns: limestone | no spring | no spring, no thermometer | gauges | Virginia | PA | SE PA | GA | East under 25 | East;  now > with springs > with both")
