"""the news from a gauge on the creek's own river: should it weigh more than distance, size and likeness say? Only the gauge itself hidden (its usual by m5_gauge), the river's other gauges heard; extra likeness A x exp(-ratio of drainages/B) on one river"""
import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *
GK=np.full((n,24),np.nan)
for f_ in glob.glob("out/m5g_[0-3].npz"): q=np.load(f_); GK[q["i"]]=q["y"]
use=live&opn; rr=r[rows]; idx=np.array([i for i in np.flatnonzero(opn&np.isfinite(GK[rows]).all(1)&(np.isfinite(Q).sum(1)>300)) if (use&(rr==rr[i])).sum()>(1 if use[i] else 0)]); print(len(idx),"gauges with a live one on their river; ratio of drainages to the nearest in size, quarters",end=" "); rt=np.array([min(abs(la[rows[j]]-la[rows[i]]) for j in np.flatnonzero(use&(rr==rr[i])) if j!=i) for i in idx]); print(np.exp(np.percentile(rt,[25,50,75])).round(2))
def nw(i,A,B,own=True,only=False,L=60.,S=6*np.log(10),nug=.08,M=4.,reach=150):
    d=np.hypot(*(XY[rows]-XY[rows[i]]).T); k=np.flatnonzero(use&(np.arange(len(rows))!=i)&((rr!=rr[i])|own)&(d<=reach)); k=k[np.argsort(d[k])][:25]; a=rows[k]; same=lambda x,y,p,q:A*((x==y)&((x==rr[i])|(not only)))*np.exp(-abs(p-q)/B)
    D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1])/L+abs(la[a][:,None]-la[a][None])/S+sum(abs(v[k][:,None]-v[k][None])/w for v,w in LIKE); d0=d[k]/L+abs(la[a]-la[rows[i]])/S+sum(abs(v[k]-v[i])/w for v,w in LIKE); C=np.exp(-D)+M+nug*np.eye(len(k))+same(rr[k][:,None],rr[k][None],la[a][:,None],la[a][None]); c0=np.exp(-d0)+M+same(rr[k],rr[i],la[a],la[rows[i]]); v=np.where(Z[k]>-20,Z[k],np.nan); m=np.isfinite(v); out=np.full(ND,np.nan); key=np.packbits(m,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        t=np.flatnonzero(inv==q); j=np.flatnonzero(m[:,t[0]])
        if len(j)>=2: out[t]=solve(C[np.ix_(j,j)],c0[j])@v[np.ix_(j,t)]
    return out
J=SEA["Jul-Oct"]; er=lambda N,U,s,c:np.nanmean(np.nanmean(np.minimum(abs(U[s]+N[s]-Q[idx[s]]),1.5)[:,c],1)); sh=lambda N,U,s,by,c:100*np.nanmean(np.nanmean(right(U[s]+N[s],Q[idx[s]],by)[:,c],1)); UE,UT=onday(GK[rows[idx]])+la[rows[idx]][:,None],own_[idx]; W=Parallel(3)
for t,a in (("A not heard +.25 3",(.25,3,False)),("B heard +.25 3",(.25,3)),("A not heard +.5 3",(.5,3,False)),("B heard +.5 3",(.5,3)),("B own river only +1 3",(1,3,True,True)),("B own river only +.5 3",(.5,3,True,True))):
    N=np.array(W(delayed(nw)(i,*a) for i in idx)); print(f"{t:26s}"+" | ".join(f"{lab}: usual known err {er(N,UT,s,J):.3f} {sh(N,UT,s,.25,J):.0f}/{sh(N,UT,s,.5,J):.0f}, estimated {sh(N,UE,s,.25,J):.0f}/{sh(N,UE,s,.5,J):.0f} Apr-Jun {sh(N,UT,s,.25,SEA['Apr-Jun']):.0f}/{sh(N,UT,s,.5,SEA['Apr-Jun']):.0f}" for lab,s in (("size within x2",np.flatnonzero(rt<=np.log(2))),("farther",np.flatnonzero(rt>np.log(2)))) if len(s)),flush=True)
