"""one term for shale (and siltstone), the more the smaller the creek: miss = -a * share * g(size), no other level; a learned on other rivers, or on the other maps"""
import sys; import numpy as np,pandas as pd; MS="central_pa central_vt lexington_va n_georgia ne_ct se_pa smokies w_nc".split(); D=pd.concat([pd.read_pickle(f"out/w19_{m}.pkl").assign(m=m) for m in MS],ignore_index=True); D["r"]=D.m+D.river.astype(str); sq=(D.km2/2.59).values; y=D.miss.values; sh=(D.shale+D.silt).values; w=(1/D.groupby("r").r.transform("size")**.5).values; u,ix=np.unique(D.r,return_inverse=True); rng=np.random.default_rng(0); g_=D.gauge.values
print("shale over .3, miss by size: "+" | ".join(f"{a}-{b} sq mi: hand {np.mean(y[v&~g_]):+.2f} ({(v&~g_).sum()}) gauges {np.mean(y[v&g_]) if (v&g_).any() else 0:+.2f} ({(v&g_).sum()})" for a,b in ((0,5),(5,15),(15,40),(40,150),(150,3000)) for v in [(sh>.3)&(sq>=a)&(sq<b)])); print("shale under .1:          "+" | ".join(f"{a}-{b} sq mi: hand {np.mean(y[v&~g_]):+.2f} ({(v&~g_).sum()}) gauges {np.mean(y[v&g_]) if (v&g_).any() else 0:+.2f} ({(v&g_).sum()})" for a,b in ((0,5),(5,15),(15,40),(40,150),(150,3000)) for v in [(sh<.1)&(sq>=a)&(sq<b)]))
S={"flat":np.ones(len(D)),"to 25":np.clip(np.log(25/sq)/np.log(5),0,1),"to 60":np.clip(np.log(60/sq)/np.log(8),0,1),"to 150":np.clip(np.log(150/sq)/np.log(10),0,1)}
def riv(e,s): c=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],e[s],minlength=len(u))/np.maximum(c,1))[c>0]
fit=lambda x,t:(w[t]**2*x[t]*y[t]).sum()/((w[t]**2*x[t]**2).sum()+1)
P={}
for k,g in S.items():
    x=sh*g; p=np.zeros(len(D))
    for s in range(5):
        fo=np.random.default_rng(s).permutation(len(u))[ix]%10
        for f in range(10): p[fo==f]+=x[fo==f]*fit(x,fo!=f)/5
    P[k]=p; q=np.zeros(len(D)); A=[]
    for m in MS: t=(D.m!=m).values; a=fit(x,t); q[~t]=x[~t]*a; A.append(f"{a:+.2f}")
    P[k+", other maps"]=q; print(k,"a =",round(fit(x,np.ones(len(D),bool)),2),"learned without each map:",A)
va=(D.m=="lexington_va").values
for n,s in (("all",sq>0),("under 25",sq<25),("under 5",sq<5),("gauges",g_),("gauges, shale",g_&(sh>.3)),("shale > .3",sh>.3),("VA",va),("VA under 25",va&(sq<25)),("VA shale",va&(sh>.3)),("PA shale",(D.m=="central_pa").values&(sh>.3)),("GA shale",(D.m=="n_georgia").values&(sh>.3)),("SE PA shale",(D.m=="se_pa").values&(sh>.3))):
    s=np.asarray(s); e0=riv(abs(y),s); o=[]
    for k in P: e=riv(abs(y-P[k]),s); j=rng.integers(0,len(e),(1000,len(e))); o.append(f"{k} {e.mean():.3f} ({100*np.mean((e0-e)[j].mean(1)>0):.0f})")
    print(f"{n:14s} {s.sum():4d} | now {e0.mean():.3f} | "+" | ".join(o))
