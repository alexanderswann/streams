"""every description there is, alone and on small creeks only, against what the model with shale still misses; learned on the other maps. argv east|west"""
import sys; import numpy as np; z=np.load("out/v15/out/p.npz"); n=len(z["site"]); K=np.full((3,n),np.nan)
for t,q0 in enumerate(("","s11","s12")):
    for f in range(4): q=np.load(f"out/v15/out/m3{q0}_{f}.npz"); K[t,q["i"]]=q["y"][:,12:20].min(1)
K=K.mean(0); M=z["map"].astype(str); EA="central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc".split(); WE="feather_yuba jackson la or_cascades s_sierra shasta_lassen".split(); MS=EA if sys.argv[1]=="east" else WE; SH={}
for m in MS: q=np.load(f"out/shale_{m}.npz"); SH.update({(a,m):b for a,b in zip(q["site"],q["share"])})
i=np.flatnonzero(np.isin(M,MS)&~z["closed"]&np.isfinite(K)&np.isfinite(z["low"])); sq=(z["km2"][i]/2.59).astype(float); sm=np.clip(np.log(60/sq)/np.log(8),0,1); sh=np.array([SH.get((a,b),0) for a,b in zip(z["site"][i],M[i])]); K1=K[i]-(.73*sh*sm if sys.argv[1]=="east" else 0); y=np.clip(z["low"][i]-K1,-1.5,1.5); mp=M[i]; r=np.char.add(mp,z["river"][i].astype(str)); u,ix=np.unique(r,return_inverse=True); w=1/np.bincount(ix)[ix]**.5; g=z["gauge"][i]; X=np.c_[z["X"][i],z["L"][i]].astype(float); nm=[str(a) for a in z["names"]]+["our_"+str(a) for a in z["lnames"]]; cold=np.load("out/cold.npz")["V"][i]; carb=np.nan_to_num(X[:,nm.index("carbresid")]); rng=np.random.default_rng(0)
lp=K1; X=np.c_[X,lp,cold]; nm+=["the estimate itself","cold"]
def riv(e,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],e[s],minlength=len(u))/np.maximum(c,1))[c>0]
S=(("all",sq>0),("u25",sq<25),("gauges",g),("no-thermometer limestone",(carb>=20)&(cold==0))); R=[]
for j,a in enumerate(nm):
    v=X[:,j]; ok=np.isfinite(v)
    if ok.mean()<.7 or np.nanstd(v)==0: continue
    rk=np.zeros(len(v)); rk[ok]=np.argsort(np.argsort(v[ok]))/ok.sum()-.5
    for t,x in (("",np.c_[rk]),(" small",np.c_[rk*sm]),(" bent",np.c_[rk,rk**2-1/12])):
        q=np.zeros(len(y)); A=[]
        for m in MS: tr=mp!=m; W=x[tr]*w[tr,None]; c=np.linalg.solve(W.T@W+np.eye(x.shape[1])*2,W.T@(y[tr]*w[tr])); q[~tr]=x[~tr]@c; A.append(c[0])
        o=[]
        for n_,s in S: e0,e=riv(abs(y),s),riv(abs(y-q),s); k=rng.integers(0,len(e),(300,len(e))); o.append((e0.mean()-e.mean(),100*np.mean((e0-e)[k].mean(1)>0)))
        R.append((o[0][0]+o[1][0]+o[2][0],a+t,np.mean(A),min(A),max(A),o))
print([f"{n_} {riv(abs(y),s).mean():.3f} ({s.sum()})" for n_,s in S])
for q in sorted(R,key=lambda q:-q[0])[:14]: print(f"{q[1]:24s} a {q[2]:+.2f} [{q[3]:+.2f} {q[4]:+.2f}] | "+" | ".join(f"{n_} {d:+.3f} ({p:.0f})" for (n_,_),(d,p) in zip(S,q[5])))
