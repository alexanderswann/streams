"""what live gauges outside the map's box add to the news: donors in the box only, or within 150 miles too. The creek's usual by m3 (hidden)"""
import os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; K=np.load("out/m3.npz")["K"]; use=live&opn; u=lambda P,idx:onday(P[rows[idx]])+la[rows[idx]][:,None]
for m in MAPS:
    inb=z["d_"+m][rows]<=0; idx=np.flatnonzero(inb&opn&np.isfinite(K[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); near=lambda R_:np.hypot(*np.maximum(0,0)) if False else (z["d_"+m][rows]<=R_); print(m,len(idx),"gauges; live donors in the box",(use&inb).sum(),"within 50 mi",(use&near(50)).sum(),"150 mi",(use&near(150)).sum())
    for t,d in (("in the box",use&inb),("and 50 miles",use&near(50)),("and 150 miles",use&near(150))):
        N=np.array(Parallel(4)(delayed(news)(i,d) for i in idx)); s=f"  {t:14s}"
        for nm_,P in (("estimate",K),("own usual",T)):
            a,b=(right(u(P,idx)+N,Q[idx],x) for x in(.25,.5)); s+=f" | {nm_}: "+" ".join(f"{c} {100*np.nanmean(np.nanmean(a[:,SEA[c]],1)):.0f}/{100*np.nanmean(np.nanmean(b[:,SEA[c]],1)):.0f}" for c in("Apr-Jun","Jul-Oct"))
        print(s)
