"""the weights of the live gauges, chosen on every open gauge of the 14 maps' regions (each river hidden), step by step: which likenesses, how wide, how far; then told apart at the three maps, and chosen without them"""
import sys; sys.path.insert(0,"code"); import e6_like as E6; from e6_like import *
G=np.flatnonzero(opn&(np.isfinite(Q).sum(1)>300)); nd=np.array([(use&(r[rows]!=r[rows[i]])&(np.hypot(*(XY[rows]-XY[rows[i]]).T)<=100)).sum() for i in G]); G=G[nd>=3]; bx=np.min([z["d_"+m][rows[G]] for m in MAPS],0)<=100; print(len(G),"gauges,",bx.sum(),"near the three maps")
sd={k:float(np.std(v[G])) for k,v in F.items()}
def score(c):
    c=dict(c); like={k:v for k,v in c.items() if k in F}; kw={k:v for k,v in c.items() if k not in F}; N=np.array([nw(i,like,**kw) for i in G]); a=np.minimum(abs(N-Z3[G]),1.5); g_=lambda s:np.nanmean(a[:,s],1); return .5*g_(J)+.25*g_(A)+.25*g_(~J&~A),g_(J)
def show_(t,s): e,j=s; print(f"{t:60s} far from the maps {np.nanmean(e[~bx]):.4f}  near {np.nanmean(e[bx]):.4f} | Jul-Oct {np.nanmean(j[~bx]):.4f} {np.nanmean(j[bx]):.4f}",flush=True)
cur={}; s0=score({}); show_("page",s0); best=np.nanmean(s0[0][~bx])
with Parallel(4) as par:
    for it in range(9):
        T_=[]
        for k in F:
            if k in("lat","lon") or "usual" in k: continue
            for w in (1,2,4): 
                c={**cur,k:w*sd[k]}; T_.append(c)
            if k in cur: T_.append({a:b for a,b in cur.items() if a!=k})
        for k,vs in dict(L=(30.,60.,120.,240.),S=(4.,8.,14.,30.),nug=(.04,.08,.15,.3),reach=(100,150),mx=(25,40)).items():
            for v in vs: T_.append({**cur,k:v})
        R_=par(delayed(score)(c) for c in T_); v=[np.nanmean(q[0][~bx]) for q in R_]; b=int(np.argmin(v))
        if v[b]>best*.997: break
        best=v[b]; cur=T_[b]; show_(" ".join(f"{k}={x:.3g}" for k,x in cur.items()),R_[b]); 
        if time.time()-t0>95: break
print({k:float(x) for k,x in cur.items()},round(time.time()-t0),"s")
