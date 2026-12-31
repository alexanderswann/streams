"""second stage: from the usual monthly flow to the middle of the days in each half-month, learned at the gauges with daily records; against the model of RESULTS-11 at the same hidden gauges. argv: maps"""
import sys,time; sys.path.insert(0,"code"); from models import *; t0=time.time()
z=np.load("out/t.npz"); T4=np.load("out/t24.npz"); nm=list(z["names"]); X=np.nan_to_num(z["X"],nan=-99); la=np.log(z["km2"]); Y=z["U"]-la[:,None]; T=T4["T"]; r=z["river"]; w=np.clip(z["years"]/10,.3,1); mi=z["km2"]/2.59; keep=[i for i,n in enumerate(nm) if n not in("bfi","runoff")]; XY=xy(z["lat"],z["lon"]); H=np.arange(24); hx=(H-.5)/2; a0=np.floor(hx).astype(int); fr=hx-a0; up=lambda P:P[:,a0%12]*(1-fr)+P[:,(a0+1)%12]*fr
have=np.isfinite(T).all(1)&np.isfinite(Y).all(1)&~z["closed"]
def split(P,U,tr,te):      # what the half-month's middle day lies under or over the month's mean; seen: the monthly pattern itself
    f=lambda q:np.c_[X[:,keep],q,q-q.mean(1)[:,None]]; return up(P[te])+et(f(U)[tr],(T-up(U))[tr],w[tr],f(P)[te],n=200,leaf=4)
SEAS={"Jan-Mar":H<6,"Apr-Jun":(H>=6)&(H<12),"Jul-Oct":(H>=12)&(H<20),"Nov-Dec":H>=20}
for m in sys.argv[1:]:
    q=np.load(f"out/t2_{m}.npz"); fold=q["fold"]; box=have&(z["d_"+m]==0); out={}
    for name in("trees","trees_neighbours","mix"):
        P=q[name]; O=np.full(T.shape,np.nan)
        for k in range(5):
            te=np.flatnonzero(box&(fold==k))
            if not len(te): continue
            hid=set(r[te]); tr=np.flatnonzero(have&~np.isin(r,list(hid))&(fold!=k)); O[te]=split(P,Y,tr,te)
        out[name]=O
    old=T4["old"]; te=box&np.isfinite(out["mix"]).all(1)&np.isfinite(old).all(1); print(m,"open gauges in the box",te.sum(),"under 15 sq mi",(te&(mi<15)).sum())
    for name,O in [("RESULTS-11",old)]+list(out.items()):
        e=abs(O-T); s=f"  {name:17s}"
        for n2,b in (("all",te),("<15",te&(mi<15)),(">=15",te&(mi>=15))): s+=f" | {n2} "+" ".join(f"{k} {np.minimum(e[b][:,v],1.5).mean():.3f}(x{np.exp(np.median(e[b][:,v])):.2f})" for k,v in SEAS.items())
        print(s)
    np.savez_compressed(f"out/t3_{m}.npz",te=te,**out)
print(round(time.time()-t0),"s")
