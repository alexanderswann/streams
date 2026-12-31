"""the late-summer low of a creek nobody has measured: what helps. Hidden rivers, the maps' open places (gauges and measured by hand). argv: map"""
import sys,time; sys.path.insert(0,"code"); from models import *; t0=time.time(); z=np.load("out/p.npz"); m=sys.argv[1]; nm=list(z["names"]); X=np.nan_to_num(z["X"],nan=-99); L=np.nan_to_num(z["L"],nan=-99); la=np.log(z["km2"]); r=z["river"]; XY=xy(z["lat"],z["lon"]); mi=z["km2"]/2.59; d=z["d_"+m]; g=z["gauge"]; low=z["low"]; Y12=z["Y12"]; op=~z["closed"]; box=d==0
# every gauge's late-summer low as learned from the months where there are no daily records: the lowest month's mean, brought to the lowest half-month's middle day at the gauges that have both
both=g&op&np.isfinite(low); y=Y12[:,6:10].min(1); te=op&box&np.isfinite(low); R=np.unique(r[te]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%8)); fold=np.array([f.get(x,-1) for x in r]); wt=np.where(g,np.clip(np.nan_to_num(z["years"])/10,.3,1)*np.where(z["sure"],1,.33),np.clip(z["n"]/8,.15,.8)*np.where(z["old"]==1,.7,1)); near=d<=150
def lows(tr):      # the monthly lows as daily lows: learned at gauges with both, in the training part only
    b=tr[both[tr]]; q=np.where(np.isfinite(low),low,np.nan); need=tr[~np.isfinite(low[tr])&np.isfinite(y[tr])]; A=np.c_[X,Y12-np.nanmean(Y12,1)[:,None],y]; q[need]=y[need]+et(np.nan_to_num(A[b]),(low-y)[b],wt[b],np.nan_to_num(A[need]),n=100,leaf=4); return q
def inner(F,tr,q,n=80):
    fr={x:i%4 for i,x in enumerate(np.random.default_rng(9).permutation(np.unique(r[tr])))}; fi=np.array([fr[x] for x in r[tr]]); o=np.zeros(len(tr))
    for j in range(4): o[fi==j]=et(F[tr[fi!=j]],q[tr[fi!=j]],wt[tr[fi!=j]],F[tr[fi==j]],n=n)
    return o
XL=np.c_[X,L]; P={}
def put(n,e,v): P.setdefault(n,np.full(len(la),np.nan))[e]=v
for k in range(8):
    e=np.flatnonzero(te&(fold==k)); 
    if not len(e): continue
    base=op&(fold!=k); a=np.flatnonzero(base&near&g); q=lows(np.flatnonzero(base&(near|both)&g)); put("gauges around",e,et(X[a],q[a],wt[a],X[e],n=200)); h=np.flatnonzero(base&near&(g|np.isfinite(low))); q=np.where(np.isfinite(low),low,q)
    p=et(X[h],q[h],wt[h],X[e],n=200); put("+ places by hand",e,p); i=inner(X,h,q); put("+ hand + neighbours",e,p+krige(XY[h],la[h],q[h]-i,wt[h],XY[e],la[e],nug=.1,sill=.08,mi=15))
    loc=np.flatnonzero(base&np.isfinite(low)); 
    p2=et(XL[loc],low[loc],wt[loc],XL[e],n=200); put("14 maps, all descriptions",e,p2); i2=inner(XL,loc,low); q2=p2+krige(XY[loc],la[loc],low[loc]-i2,wt[loc],XY[e],la[e],nug=.1,sill=.08,mi=15); put("14 maps + neighbours",e,q2); put("mean of the two with neighbours",e,.5*q2+.5*P["+ hand + neighbours"][e])
old=np.where(g,z["old11"][:,12:20].min(1),np.nan); RN=np.random.default_rng(1); b0=None
print(m,"open places in the box",te.sum(),"gauges",(te&g).sum(),"by hand",(te&~g).sum())
for n,p in list(P.items())+[("RESULTS-11 (gauges only)",old)]:
    e=np.minimum(abs(p-low),1.5); s=f"  {n:32s}"
    for n2,b in (("gauges",te&g),("by hand",te&~g),("all <5",te&(mi<5)),("5-15",te&(mi>=5)&(mi<15)),(">=15",te&(mi>=15))): v=b&np.isfinite(p); s+=f" | {n2} {v.sum()}: {e[v].mean():.3f} x{np.exp(np.median(abs(p-low)[v])):.2f}" if v.sum() else ""
    print(s)
print(round(time.time()-t0),"s"); np.savez_compressed(f"out/c2_{m}.npz",te=te,fold=fold,**{f"p{i}":p for i,p in enumerate(P.values())})
