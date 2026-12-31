"""w19's shares as a correction of the model, learned on other rivers (ten parts, five draws). argv: maps"""
import sys; import numpy as np,pandas as pd; D=pd.concat([pd.read_pickle(f"out/w19_{m}.pkl").assign(m=m) for m in sys.argv[1:]],ignore_index=True); C=["carb","basalt","shale","silt","sand","quartzite","granite","gneiss","schist"]; D["r"]=D.m+D.river.astype(str); sq=D.km2/2.59; y=D.miss.values; w=(1/D.groupby("r").r.transform("size")**.5).values
lm=np.log(np.clip(sq,.3,300)); F={"nothing":None,"level":np.c_[np.ones(len(D))],"level+size":np.c_[np.ones(len(D)),(lm-3)/2,((lm-3)/2)**2],"shale":np.c_[np.ones(len(D)),D.shale+D.silt],"shale, small":np.c_[np.ones(len(D)),(lm-3)/2,(D.shale+D.silt),(D.shale+D.silt)*np.clip((5-lm)/3,0,1.5)],"rocks":np.c_[np.ones(len(D)),D[C].values],"rocks+size":np.c_[np.ones(len(D)),(lm-3)/2,D[C].values]}
u,ix=np.unique(D.r,return_inverse=True); rng=np.random.default_rng(0); P={k:np.zeros(len(D)) for k in F}
for s in range(5):
    fo=np.random.default_rng(s).permutation(len(u))[ix]%10
    for k,X in F.items():
        if X is None: continue
        for f in range(10):
            a,b=fo!=f,fo==f; A=X[a]*w[a,None]; R=np.eye(X.shape[1])*3; R[0,0]=.1; P[k][b]+=X[b]@np.linalg.solve(A.T@A+R,A.T@(y[a]*w[a]))/5
def riv(e,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],e[s],minlength=len(u))/np.maximum(c,1))[c>0]
B=rng.integers
for n,s in (("all",sq>0),("under 25",sq<25),("under 5",sq<5),("gauges",D.gauge.values),("shale > .3",(D.shale+D.silt).values>.3),("limestone",D.carb.values>.2),("no limestone",D.carb.values<=.2)):
    s=np.asarray(s); e0=riv(abs(y),s); o=[]
    for k in F: e=riv(abs(y-P[k]),s); j=rng.integers(0,len(e),(1000,len(e))); o.append(f"{k} {e.mean():.3f}"+("" if k=="nothing" else f" ({100*np.mean((e0-e)[j].mean(1)>0):.0f})"))
    print(f"{n:12s} {s.sum():4d} | "+" | ".join(o))
