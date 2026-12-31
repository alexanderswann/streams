"""the same table for all 14 maps, open rivers hidden: July-October days within 25/50 %, before and after, by size; how many gauges"""
import os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import e1_daily as E; K=np.load("out/m3.npz")["K"]; mp=z["map"][rows]; old=load(["old"])["old"]; idx=np.flatnonzero((z["map"][rows]!="")&opn&np.isfinite(K[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); use=live&opn; N=np.array(Parallel(4)(delayed(news)(i,use) for i in idx)); L0=E.LIKE
def page(i): E.LIKE=[]; o=news(i,use,reach=100); E.LIKE=L0; return o
N0=np.array([page(i) for i in idx]); u=lambda P:onday(P[rows[idx]])+la[rows[idx]][:,None]; A,B,C=u(old)+N0,u(K)+N,u(T)+N; J=SEA["Jul-Oct"]; mi=z["km2"][rows[idx]]/2.59; sh=lambda F,s,by,c=J:100*np.nanmean(np.nanmean(right(F[s],Q[idx[s]],by)[:,c],1)) if len(s) else np.nan
print("map | gauges (live donors) | Jul-Oct before, after, own usual | <15, 15-100, >100 after (gauges) | Jan-Mar Apr-Jun Nov-Dec after")
for m in sorted(set(mp)):
    s=np.flatnonzero((mp[idx]==m)); print(f"{m:13s} {len(s):3d} ({(use&(mp==m)).sum()}) | {sh(A,s,.25):.0f}/{sh(A,s,.5):.0f}  {sh(B,s,.25):.0f}/{sh(B,s,.5):.0f}  {sh(C,s,.25):.0f}/{sh(C,s,.5):.0f} | "+"  ".join(f"{sh(B,s[(mi[s]>=a)&(mi[s]<b)],.25):.0f}/{sh(B,s[(mi[s]>=a)&(mi[s]<b)],.5):.0f} ({((mi[s]>=a)&(mi[s]<b)).sum()})" for a,b in ((0,15),(15,100),(100,1e9)))+" | "+"  ".join(f"{sh(B,s,.25,SEA[c]):.0f}/{sh(B,s,.5,SEA[c]):.0f}" for c in("Jan-Mar","Apr-Jun","Nov-Dec")))
np.savez_compressed("out/m10.npz",sites=z["site"][rows],idx=idx,B=B.astype("f4"),A=A.astype("f4"),C=C.astype("f4"))
