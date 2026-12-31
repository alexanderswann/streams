"""every description of y1_bed.py against what my low flow still misses at Virginia's places, by the card's quantity; learned on the other rivers (ten folds by river). argv: map"""
import sys; import numpy as np,pandas as pd; q=pd.read_pickle(f"out/y1_{sys.argv[1]}.pkl"); q=q[np.isfinite(q.mine)&(q.kind!="state")].reset_index(drop=True); e=np.clip((q.y-q.mine).to_numpy(float),-1.5,1.5); sq=q.sq.to_numpy(float); carb=q.carb.to_numpy(float); cold=q.cold.fillna(0).to_numpy(float); u,ix=np.unique(q.riv,return_inverse=True); w=1/np.bincount(ix)[ix]**.5; rng=np.random.default_rng(0); fo=rng.permutation(len(u))[ix]%10
def riv(v,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],v[s],minlength=len(u))/np.maximum(c,1))[c>0]
S=(("all",sq>0),("u25",sq<25),("gauges u25",q.gauge.to_numpy(bool)&(sq<25)),("limestone, no thermometer",(carb>=.2)&(cold==0)),("limestone",carb>=.2)); print({n:(f"{riv(abs(e),s).mean():.3f}",int(s.sum()),f"leans {np.exp(np.average(-e[s],weights=w[s])):.2f}") for n,s in S})
sm=np.clip(np.log(60/sq)/np.log(8),0,1); R=[]
for c in [c for c in q if c.startswith("d_") and c not in("d__comid","d_fish_score")]:
    v=pd.to_numeric(q[c],errors="coerce").to_numpy(float); ok=np.isfinite(v)
    if ok.mean()<.5 or np.nanstd(v)==0: continue
    rk=np.zeros(len(v)); rk[ok]=pd.Series(v[ok]).rank().to_numpy()/ok.sum()-.5
    for t,x in (("",np.c_[rk,ok]),(" small",np.c_[rk*sm,ok*sm]),(" limestone",np.c_[rk*np.clip(carb/.3,0,1),np.clip(carb/.3,0,1)]),(" bent",np.c_[rk,rk**2-1/12,ok])):
        x=x.astype(float); p=np.zeros(len(e))
        for f in range(10): a,b=fo!=f,fo==f; W=x[a]*w[a,None]; k=np.linalg.solve(W.T@W+np.eye(x.shape[1])*2,W.T@(e[a]*w[a])); p[b]=x[b]@k
        o=[]
        for n_,s in S: a0,a1=riv(abs(e),s),riv(abs(e-p),s); k=rng.integers(0,len(a0),(300,len(a0))); o.append((a0.mean()-a1.mean(),100*np.mean((a0-a1)[k].mean(1)>0)))
        R.append((o[0][0]+o[1][0]+o[3][0],c[2:]+t,k and 0 if False else 0,o))
print("the best by all + small + limestone without a thermometer: gain in each (of 100 redraws better)")
for r in sorted(R,key=lambda a:-a[0])[:32]: print(f"{r[0]:+.3f} {r[1]:32s}"," | ".join(f"{a:+.3f} ({b:.0f})" for a,b in r[3]))
