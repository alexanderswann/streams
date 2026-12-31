"""T2 and T4: which years say best what a gauge's middle flow will be in the next ten: windows and fading weights, and the middle of dry and wet years evened out. Gauges with 50 years to 2025; the last ten hidden (and, to see it twice, the ten before those)"""
import sys; sys.path.insert(0,"code"); from common import *; import warnings; warnings.filterwarnings("ignore"); u=np.load("out/um.npz"); X=u["X"]; Y0=1890; z=np.load("out/t.npz"); cl=z["closed"]; yr=np.arange(Y0,2027); mi=z["km2"]/2.59
def wmed(v,w):      # weighted middle over years, by month
    out=np.full(v.shape[1],np.nan)
    for m in range(v.shape[1]):
        k=np.isfinite(v[:,m])&(w>0); 
        if k.sum()<5: continue
        a,b=v[k,m],w[k]; o=np.argsort(a); c=np.cumsum(b[o])-.5*b[o]; out[m]=np.interp(.5*b.sum(),c,a[o])
    return out
for end in (2015,2005):
    fut=(yr>end)&(yr<=end+10); past=yr<=end; G=np.flatnonzero((np.isfinite(X[:,fut]).sum(1)>=8).all(1)&(np.isfinite(X[:,past&(yr>end-50)]).sum(1)>=45).all(1)&~cl); print(f"\nthe ten years after {end}: {len(G)} gauges, East {int((z['lon'][G]>-95).sum())}")
    W={f"last {n} years":((yr>end-n)&past).astype(float) for n in(5,10,15,20,30,50,100)}|{f"half as much every {h} years":past*.5**((end-yr)/h) for h in(5,10,20,40)}
    for t,w in W.items():
        e=np.array([wmed(X[i],w)-np.nanmedian(X[i][fut],0) for i in G]); f=lambda e:f"{np.nanmean(np.minimum(abs(e),1.5)):.3f} (lean x{np.exp(np.nanmedian(e)):.2f})"; E=z["lon"][G]>-95; print(f"  {t:28s} Jul-Oct {f(e[:,6:10])}  Apr-Jun {f(e[:,3:6])}  year {f(e)} | East Jul-Oct {f(e[E][:,6:10])} West {f(e[~E][:,6:10])}")
