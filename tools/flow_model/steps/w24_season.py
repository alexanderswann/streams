"""the shale term through the year, at the gauges of the eastern maps (rivers hidden; v14 state)"""
import numpy as np,pandas as pd; MS="central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc".split(); D=pd.concat([pd.read_pickle(f"out/w19_{m}.pkl").assign(m=m) for m in MS],ignore_index=True); z=np.load("out/v14/out/p.npz"); K=np.full((3,len(z["site"]),24),np.nan)
for t,q0 in enumerate(("","s11","s12")):
    for f in range(4): q=np.load(f"out/v14/out/m3{q0}_{f}.npz"); K[t,q["i"]]=q["y"]
K=K.mean(0); D=D[D.gauge&np.isfinite(z["T24"][D.i]).all(1)]; i=D.i.values; e=np.clip(z["T24"][i]-K[i],-1.5,1.5); sq=(D.km2/2.59).values; x=((D.shale+D.silt)*np.clip(np.log(60/sq)/np.log(8),0,1)).values; u,ix=np.unique(D.m+D.river.astype(str),return_inverse=True); w=1/np.bincount(ix)[ix]; print(len(D),"gauges, with x over .1:",int((x>.1).sum())); rng=np.random.default_rng(0)
g=np.clip(np.log(60/sq)/np.log(8),0,1); X=np.c_[x,np.ones(len(x)),g]; a=[]
for h in range(24):
    A=np.linalg.solve((X*w[:,None]).T@X+np.diag([.1,.1,.1]),(X*w[:,None]).T@e[:,h]); B=[]
    for _ in range(200): j=rng.integers(0,len(u),len(u)); c=np.bincount(j,minlength=len(u))[ix]*w; B.append(np.linalg.solve((X*c[:,None]).T@X+np.diag([.1]*3),(X*c[:,None]).T@e[:,h])[0])
    a.append((A[0],np.std(B),A[1],A[2]))
print("half-month: shale (+-) | level, small"); print(" ".join(f"{h//2+1}{'ab'[h%2]}:{v[0]:+.2f}({v[1]:.2f})" for h,v in enumerate(a)))
