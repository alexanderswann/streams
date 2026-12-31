"""the usual flow of each half-month against the model of RESULTS-11, at the same open gauges in each map's box, whole river hidden. argv: maps"""
import sys,time; sys.path.insert(0,"code"); from models import *; t0=time.time(); z=np.load("out/t.npz"); T4=np.load("out/t24.npz"); nm=list(z["names"]); X=np.nan_to_num(z["X"],nan=-99); la=np.log(z["km2"]); Y=z["U"]-la[:,None]; T=T4["T"]; r=z["river"]; XY=xy(z["lat"],z["lon"]); mi=z["km2"]/2.59; desc=np.isfinite(z["X"][:,nm.index("elev")]); ok=np.isfinite(Y).all(1)&~z["closed"]&desc&z["nat"]; w=np.clip(z["years"]/10,.3,1)*np.where(z["sure"],1,.33); keep=[i for i,n in enumerate(nm) if n not in("bfi","runoff")]
H=np.arange(24); hx=(H-.5)/2; a0=np.floor(hx).astype(int); fr=hx-a0; up=lambda P:P[:,a0%12]*(1-fr)+P[:,(a0+1)%12]*fr; have=np.isfinite(T).all(1)&ok; SEAS={"Jan-Mar":H<6,"Apr-Jun":(H>=6)&(H<12),"Jul-Oct":(H>=12)&(H<20),"Nov-Dec":H>=20}; RNG=np.random.default_rng(5)
def usual(tr,te,xy_=XY,X_=X,nb=True,sill=.05,mi_=30):
    """tr: gauges to learn from; te: rows to say; both hidden from each other by river -> ln cfs per km2, 12 months"""
    P=et(X[tr][:,keep],Y[tr],w[tr],X_[te][:,keep],n=250); fr={x:i%4 for i,x in enumerate(np.random.default_rng(9).permutation(np.unique(r[tr])))}; fi=np.array([fr[x] for x in r[tr]]); inn=np.zeros((len(tr),12))
    for j in range(4): inn[fi==j]=et(X[tr[fi!=j]][:,keep],Y[tr[fi!=j]],w[tr[fi!=j]],X[tr[fi==j]][:,keep],n=100)
    return P,P+krige(XY[tr],la[tr],Y[tr]-inn,w[tr],xy_[te],la[te],sill=sill,mi=mi_),inn
def split(tr,U,te,P): f=lambda q:np.c_[X[:,keep],q,q-q.mean(1)[:,None]]; A=np.c_[X[tr][:,keep],U[tr],U[tr]-U[tr].mean(1)[:,None]]; B=np.c_[X[te][:,keep],P,P-P.mean(1)[:,None]]; return up(P)+et(A,(T-up(U))[tr],w[tr],B,n=200,leaf=4)
if __name__=="__main__":
    for m in sys.argv[1:]:
        d=z["d_"+m]; te=have&(d==0)&np.isfinite(T4["old"]).all(1); R=np.unique(r[te]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%8)); fold=np.array([f.get(x,-1) for x in r]); out={k:np.full(T.shape,np.nan) for k in("trees","trees+neighbours")}; near=ok&(d<=150)
        for k in range(8):
            e=np.flatnonzero(te&(fold==k)); tr=np.flatnonzero(near&(fold!=k)); t2=np.flatnonzero(have&(fold!=k)); 
            if not len(e): continue
            p,q,_=usual(tr,e); out["trees"][e]=split(t2,Y,e,p); out["trees+neighbours"][e]=split(t2,Y,e,q)
        out["with RESULTS-11, half"]=.5*out["trees+neighbours"]+.5*T4["old"]; print(m,"open gauges in the box",te.sum(),"on",len(R),"rivers; under 15 sq mi",(te&(mi<15)).sum(),f"{time.time()-t0:.0f}s"); base=None
        for name,O in [("RESULTS-11",T4["old"])]+list(out.items()):
            e=np.minimum(abs(O-T),1.5); s=f"  {name:22s}"
            for n2,b in (("all",te),("<15",te&(mi<15))): s+=f"| {n2} "+" ".join(f"{k} {e[b][:,v].mean():.3f}(x{np.exp(np.median(abs(O-T)[b][:,v])):.2f})" for k,v in SEAS.items())+f" year {e[b].mean():.3f} "
            g=e[:,SEAS["Jul-Oct"]].mean(1); base=g if base is None else base; D=np.array([(g-base)[te&(r==x)].sum() for x in R]); N=np.array([(te&(r==x)).sum() for x in R]); i=RNG.integers(0,len(R),(2000,len(R))); s+=f"| better in {100*np.mean(D[i].sum(1)/N[i].sum(1)<0):.0f} of 100 redraws"
            print(s,flush=True)
        np.savez_compressed(f"out/t5_{m}.npz",te=te,fold=fold,**{k.replace("+","_").replace(" ","_"):v for k,v in out.items()})
