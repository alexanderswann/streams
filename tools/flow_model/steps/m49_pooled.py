"""Virginia's limestone (and creeks under 25 sq mi), open rivers (hidden, mean of three splits, out/m3*.npz) and the closed ones opened on Dec 30 (out/m45.npz, learned from the open ones alone) in one pool, a river's share at a time: which mix of the new and the old usual flow is best"""
import sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
old=load(["old"])["old"]; ln=list(z["lnames"]); carb=np.clip(np.fmax(np.nan_to_num(X[:,nm.index("carbresid")])/100,np.nan_to_num(L[:,ln.index("carb_ws")])),0,1); mi=z["km2"]/2.59; mp=z["map"]; KS=[]
for t in ("","s11","s12"):
    K=np.full((n,24),np.nan)
    for f in glob.glob(f"out/m3{t}_[0-3].npz"): q=np.load(f); K[q["i"]]=q["y"]
    KS.append(K)
c=np.load("out/m45.npz"); te=c["te"]; O=np.full((n,24),np.nan); O[te]=c["old_model"]; N=np.full((n,24),np.nan); N[te]=c["base_repaired"]; lo=lambda P:P[:,12:20].min(1)
for m,nm_ in (("lexington_va","Virginia"),("central_vt","Vermont")):
    for t,s in (("limestone",carb>=.2),("under 25 sq mi",mi<25),("all",mi>0)):
        a=op&(mp==m)&s&np.isfinite(low)&np.isfinite(old).all(1)&np.all([np.isfinite(K).all(1) for K in KS],0); b=np.zeros(n,bool); b[te]=True; b&=(mp==m)&s&np.isfinite(low)&np.isfinite(O).all(1); u=np.r_[r[a],r[b]]; w=1/np.unique(u,return_inverse=True,return_counts=True)[2][np.unique(u,return_inverse=True)[1]]; print(f"{nm_}, {t}: {a.sum()} open places on {len(np.unique(r[a]))} rivers, {b.sum()} opened on {len(np.unique(r[b]))}")
        for g,h in (("old",1.),("half",.5),("a third old",1/3),("new",0.)):
            e=np.mean([np.minimum(abs(lo((1-h)*K+h*old)-low),1.5)[a] for K in KS],0); f=np.minimum(abs(lo((1-h)*N+h*O)-low),1.5)[b]; print(f"   {g:12s} open {np.average(e,weights=w[:a.sum()]):.3f}  opened {np.average(f,weights=w[a.sum():]):.3f}  together {np.average(np.r_[e,f],weights=w):.3f}")
