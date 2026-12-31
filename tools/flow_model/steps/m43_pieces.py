"""the near learner taken apart, each river hidden: its answer without the neighbours' correction, and what it leaves over at the places it learned from (theirs hidden too), so that ways of carrying the leftover over can be tried without growing anything -> out/m43<SET>s<SEED>_<a>.npz. SET base: the national descriptions; own: with our maps' rock, springs, basin heights beside them. argv: worker, workers"""
import sys,time,os; sys.path[:0]=["prod6"]; import numpy as np,flowlearn as FL,csv; from forest import Alike; t0=time.time(); SEED=int(os.environ["SEED"]); SET=os.environ["SET"]; P=FL.Places("prod/places.npz"); p6=np.load("out/p.npz"); assert (p6["site"].astype(str)==P.site.astype(str)).all(); a_,b_=int(sys.argv[1]),int(sys.argv[2]); own=P.known&~P.closed; R=np.unique(P.river[own]); f=dict(zip(np.random.default_rng(SEED).permutation(R),np.arange(len(R))%10)); fold=np.array([f.get(x,-1) for x in P.river]); BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}
ln=[str(x) for x in p6["lnames"]]; OWN=[c for c in ln if c not in("elev_m","gradient_pct","strahler","canopy_pct")]; OWN={"lite":["carb_ws","air_aug"],"spr":["carb_ws","on_carb","carb5","s8","s_all","tn_all"]}.get(SET,OWN); A=FL.none(np.c_[P.x,P.four] if SET=="base" else np.c_[P.x,P.four,p6["L"][:,[ln.index(c) for c in OWN]]]); O=[]
def pair(u,x): v=u[P.full[u]]; return Alike().fit(A[v],P.t24[v],P.w[v]).middle(x)[:,:,0],Alike().fit(A[u],P.low[u],P.w[u]).middle(x)[:,0,0]
lev=lambda p,l:p+FL.LATE*(l-p[:,FL.SUMMER].min(1))[:,None]
for k in range(a_,10,b_):
    out=P.closed|(fold==k); te=np.flatnonzero(own&(fold==k)); tr=np.flatnonzero(P.known&~out); a,b=pair(tr,A[te]); part=FL.parts(P.river,tr,5); p,l=np.zeros((len(tr),24)),np.zeros(len(tr))
    for j in range(5): s=part==j; p[s],l[s]=pair(tr[~s],A[tr[s]])
    ar=np.full((len(te),24),np.nan)
    if SET=="base":
        for m in BX:
            s=P.map[te]==m
            if s.any(): b2=FL.around(P,P.x[te[s]],BX[m],out); ar[s]=b2 if b2 is not None else np.nan
    O.append(dict(te=te,A0=lev(a,b).astype("f4"),tr=tr,L0=lev(p,l).astype("f4"),ar=ar.astype("f4"))); print(k,round(time.time()-t0),flush=True)
np.savez_compressed(f"out/m43{SET}s{SEED}_{a_}.npz",**{f"{c}{i}":v for i,o in enumerate(O) for c,v in o.items()},n=len(O))
