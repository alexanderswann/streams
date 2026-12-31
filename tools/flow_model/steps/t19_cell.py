"""likeness in warmth and rain read off the climate grid at the place itself (a pair of numbers a map cell) instead of the creek's own basin: is the news as good? own usual known, whole river hidden, all 14 maps' open gauges"""
import os,sys; sys.path[:0]=["code","prod"]; sys.argv=["x"]; import e1_daily as E; from e1_daily import *; import describe as DD; DD.PRISM="raw/prism.npz"
ppt,air=DD.prism(z["lat"][rows],z["lon"][rows]); W=air.mean(0); R_=np.log(ppt.sum(0)); W=np.where(np.isfinite(W),W,np.nanmedian(W)); R_=np.where(np.isfinite(R_),R_,np.nanmedian(R_)); L0=E.LIKE; use=live&opn; idx=np.flatnonzero(opn&(np.isfinite(Q).sum(1)>300)); mp=z["map"][rows][idx]
def run(i,l): E.LIKE=l; o=news(i,use); E.LIKE=L0; return o
for t,l in (("page's",[]),("own basin",L0),("the place",[(W,3.1),(R_,.36)]),("place, wider",[(W,4.5),(R_,.5)])):
    N=np.array(Parallel(3)(delayed(run)(i,l) for i in idx)); e=np.minimum(abs(own_[idx]+N-Q[idx]),1.5); s=f"{t:14s}"
    for c in("Apr-Jun","Jul-Oct"): v=np.nanmean(e[:,SEA[c]],1); b=100*np.nanmean(right(own_[idx]+N,Q[idx],.5)[:,SEA[c]],1); s+=f" | {c} err {np.nanmean(v):.4f} within 50 {np.nanmean(b):.1f}"+(" three maps "+" ".join(f"{np.nanmean(v[mp==m]):.3f}" for m in MAPS))
    print(s,flush=True)
