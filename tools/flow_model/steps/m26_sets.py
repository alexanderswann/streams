"""the near learner's answers, each hidden river: the middle of the like places (now) or their mean, the gauges' leftover alone or the hand places' too -> out/m20_<a>.npz. argv: worker, workers"""
import sys,time; sys.path[:0]=["prod"]; import numpy as np,flowlearn as FL,forest as FO; from forest import _share,_fall,_middle; t0=time.time(); SEED=__import__("os").environ.get("SEED","3"); P=FL.Places("prod/places.npz"); a_,b_=int(sys.argv[1]),int(sys.argv[2]); own=P.known&~P.closed; R=np.unique(P.river[own]); f=dict(zip(np.random.default_rng(int(__import__("os").environ.get("SEED",3))).permutation(R),np.arange(len(R))%10)); fold=np.array([f.get(x,-1) for x in P.river])
class Two(FO.Alike):
    def two(s,x):      # (places, answers, [middle, mean])
        x=np.ascontiguousarray(x.astype("f4")); w=np.zeros((len(x),len(s.w))); o=np.argsort(s.y,0,kind="stable"); out=np.zeros((len(x),s.y.shape[1],1),"f4")
        for feat,cut,l,r,leaf in s.t: _share(leaf,_fall(x,feat,cut,l,r),s.w,len(feat),w)
        _middle(w,s.y,o,np.array([.5]),out); return np.concatenate([out,((w@s.y)/w.sum(1)[:,None])[:,:,None]],2)
SET=__import__("os").environ["SET"]; NN=list(P.names); core=P.x[:,[NN.index(c) for c in ("la","lat","lon","precip9120","tmean9120","tmin9120","tmax9120","elev","hydrlcond","wtdep","perm","rckdep","sand","clay","om","pctimp2019")]]; oz=np.load("out/o26.npz"); on=list(oz["names"]); oo=oz["O"]; pick=lambda c:oo[:,[on.index(k) for k in c]]; VIC=["vic1","vic3","vic4","vic5","vic6","vic7","vic8","vic9","vic10","vic12"]; OWN=["el","be","bmx","bair","h12","h18","h24","h30","gr","carb","on","c5","qv","yv","y5","unc","ice","air","can","ssgw","s8","sa","tn"]; A=FL.none({"core":np.c_[core,P.four],"corevic":np.c_[core,P.four,pick(VIC)],"coreown":np.c_[core,pick(OWN)],"xvic":np.c_[P.x,P.four,pick(VIC)],"rest":np.c_[core,P.four,pick(["so","rat","pp07","pp08","pp09","bud","sno"])]}.get(SET) if SET in ("core","corevic","coreown","xvic","rest") else {"base":np.c_[P.x,P.four],"soil":np.c_[P.x,P.four,np.load("out/soil.npz")["S"]],"xown":np.c_[P.x,P.four,pick(OWN)],"xall":np.c_[P.x,P.four,pick(OWN),pick(VIC),np.load("out/soil.npz")["S"]]}[SET]); O=[]; import csv; AR=SET=="base"; BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}; MAP=P.map
def pair(u,x): v=u[P.full[u]]; return Two().fit(A[v],P.t24[v],P.w[v]).two(x),Two().fit(A[u],P.low[u],P.w[u]).two(x)[:,0]
lev=lambda p,l:p+FL.LATE*(l-p[:,FL.SUMMER].min(1))[:,None]
for k in range(a_,10,b_):
    out=P.closed|(fold==k); te=np.flatnonzero(own&(fold==k)); tr=np.flatnonzero(P.known&~out); q=P.full[tr]; a,b=pair(tr,A[te]); part=FL.parts(P.river,tr,5); p,l=np.zeros((len(tr),24,2)),np.zeros((len(tr),2))
    for j in range(5): s=part==j; p[s],l[s]=pair(tr[~s],A[tr[s]])
    res=np.zeros((len(te),24,2,3)); t=tr[q]; h=tr[~q]
    for v in range(2):
        A0,L0=lev(a[:,:,v],b[:,v]),lev(p[:,:,v],l[:,v]); e=FL.leftover(P.xy[t],P.size[t],P.t24[t]-L0[q],P.w[t],P.xy[te],P.size[te]); rr=P.low[tr]-L0[:,FL.SUMMER].min(1); eh=FL.leftover(P.xy[tr],P.size[tr],rr[:,None],P.w[tr]*np.where(q,1,.24),P.xy[te],P.size[te])[:,0]; g_=A0+e; res[:,:,v,0]=A0; res[:,:,v,1]=g_; res[:,:,v,2]=g_+FL.LATE*(eh-(g_[:,FL.SUMMER].min(1)-A0[:,FL.SUMMER].min(1)))[:,None]
    M=MAP[te]; ar=np.full((len(te),24),np.nan)
    for m in BX:
        s=M==m
        if s.any() and AR: b2=FL.around(P,P.x[te[s]],BX[m],out); ar[s]=b2 if b2 is not None else np.nan
    O.append((te,res,ar)); print(k,round(time.time()-t0),flush=True)
np.savez_compressed(f"out/m26{SET}s{SEED}_{a_}.npz",i=np.concatenate([o[0] for o in O]),y=np.concatenate([o[1] for o in O]),around=np.concatenate([o[2] for o in O]))
