"""what a gauge says of its own river up and down: the leftover of one gauge against the leftover of the next on the same water, by the ratio of their drainages. All natural gauges of the country (usual monthly flow; estimate with the whole river hidden)"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; from forest_sk import Alike
i=np.flatnonzero(op&g&np.isfinite(Y12).all(1)&np.isfinite(X[:,nm.index("elev")])); F=SETS["X"]; R0=np.unique(r[i]); f_=dict(zip(np.random.default_rng(5).permutation(R0),np.arange(len(R0))%8)); fo=np.array([f_[x] for x in r[i]])
def one(k): tr,te=i[fo!=k],i[fo==k]; return np.flatnonzero(fo==k),Alike(120,2,.4).fit(F[tr],Y12[tr],wy[tr]).share(F[te])
P=np.zeros((len(i),12))
for te,v in Parallel(4)(delayed(one)(k) for k in range(8)): P[te]=v
e=Y12[i]-P; path=np.load("raw/path.npy",allow_pickle=True) if False else None
A,B=[],[]
for x in np.unique(r[i]):
    q=np.flatnonzero(r[i]==x)
    if 1<len(q)<=40:
        for a in q:
            for b in q:
                if a!=b and np.hypot(*(XY[i[a]]-XY[i[b]]))<80: A.append(a); B.append(b)
A,B=np.array(A),np.array(B); rt=abs(la[i[A]]-la[i[B]]); d=np.hypot(*(XY[i[A]]-XY[i[B]]).T); s=slice(6,10); ea,eb=e[A][:,s].mean(1),e[B][:,s].mean(1); sa,sb=e[A][:,3:6].mean(1),e[B][:,3:6].mean(1); print(len(i),"gauges,",len(A),"pairs on one river; error alone Jul-Oct",np.minimum(abs(ea),1.5).mean().round(3))
for lo,hi in ((0,.1),(.1,.25),(.25,.5),(.5,1),(1,1.5),(1.5,2.5),(2.5,4),(4,8)):
    k=(rt>=lo)&(rt<hi); 
    if k.sum()<20: continue
    f=lambda x,y:np.clip((np.clip(x,-1.5,1.5)*np.clip(y,-1.5,1.5)).sum()/(np.clip(x,-1.5,1.5)**2).sum(),-1,2); c=f(ea[k],eb[k]); c2=f(sa[k],sb[k]); m=lambda x:np.minimum(abs(x),1.5).mean(); print(f"drainage x{np.exp(lo):.2f}-{np.exp(hi):.2f}: {k.sum():5d} pairs, middle distance {np.median(d[k]):.0f} mi | share carried Jul-Oct {c:.2f} Apr-Jun {c2:.2f} | off alone {m(eb[k]):.3f} with it {m(eb[k]-c*np.clip(ea[k],-1.5,1.5)):.3f}")
