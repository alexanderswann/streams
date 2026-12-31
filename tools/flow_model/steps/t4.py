"""T1 again and which gauges count as natural: tested only on sure ones (vetted or USGS's reference gauges), open rivers within 60 miles. argv: map"""
import sys,time; sys.path.insert(0,"code"); from models import *; t0=time.time(); z=np.load("out/t.npz"); m=sys.argv[1]; nm=list(z["names"]); X=np.nan_to_num(z["X"],nan=-99); la=np.log(z["km2"]); Y=z["U"]-la[:,None]; d=z["d_"+m]; w=np.clip(z["years"]/10,.3,1); r=z["river"]; XY=xy(z["lat"],z["lon"]); mi=z["km2"]/2.59; ok=np.isfinite(Y).all(1)&~z["closed"]&np.isfinite(z["X"][:,nm.index("elev")]); te=ok&z["sure"]&(d<=60)&(z["years"]>=3)
R=np.unique(r[te]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%5)); fold=np.array([f.get(x,-1) for x in r]); keep=[i for i,n in enumerate(nm) if n not in("bfi","runoff")]; su=[6,7,8,9]
def run(tr,nb=False,wt=w,cols=keep,n=150):
    P=np.full(Y.shape,np.nan)
    for k in range(5):
        a=np.flatnonzero(tr&(fold!=k)); e=np.flatnonzero(te&(fold==k)); P[e]=et(X[a][:,cols],Y[a],wt[a],X[e][:,cols],n=n)
        if nb:
            near=a[d[a]<=150]; fr={x:i%4 for i,x in enumerate(np.random.default_rng(9).permutation(np.unique(r[a])))}; fi=np.array([fr[x] for x in r]) if False else np.array([fr.get(x,-1) for x in r]); inn=np.zeros(Y.shape)
            for j in range(4): b=a[fi[a]!=j]; c=near[fi[near]==j]; inn[c]=et(X[b][:,cols],Y[b],wt[b],X[c][:,cols],n=80)
            P[e]+=krige(XY[near],la[near],Y[near]-inn[near],w[near],XY[e],la[e])
    return P
def say(t,P,n):
    s=f"{m:12s} {t:26s} n={n:5d}"
    for nme,b in (("60 mi",te),("box",te&(d==0)),("<15",te&(mi<15))): c=np.minimum(abs(P-Y),1.5)[b]; s+=f" | {nme} {b.sum():3d}: Jul-Oct {c[:,su].mean():.3f} x{np.exp(np.median(abs(P-Y)[b][:,su])):.2f} Apr-Jun {c[:,3:6].mean():.3f} year {c.mean():.3f}"
    print(s,f"{time.time()-t0:.0f}s",flush=True)
if __name__=="__main__":
    for t,v in (("sure",z["sure"]),("stricter natural",z["nat"]),("all natural",z["nat"]|True)):
        for L in (60,150,300,600): a=ok&v&(d<=L); say(f"{t}, {L} mi",run(a),a.sum())
    a=ok&z["nat"]&(d<=300); say("natural 300 + neighbours",run(a,True),a.sum()); a=ok&z["nat"]&(d<=300); say("same, sure ones count 3x",run(a,True,w*np.where(z["sure"],1,.33)),a.sum())
