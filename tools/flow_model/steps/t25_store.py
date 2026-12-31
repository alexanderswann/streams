"""gauges below 10 days of storage or more (StreamCat's normal storage over the runoff; not GAGES-II reference): do they harm as live gauges? The day's news at the other hidden gauges with and without them, own usual known"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import pandas as pd
g_=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site").reindex(z["site"][rows]); st=((g_.stor_days>=10)&(g_.g2!="Ref")).values; mp=z["map"][rows]; G=np.flatnonzero(opn&(mp!="")&(np.isfinite(Q).sum(1)>300)); u=live&opn; print("live",u.sum(),"below storage",(u&st).sum(),"| hidden gauges",len(G),"of them below storage",st[G].sum())
W=Parallel(3); A=np.array(W(delayed(news)(i,u) for i in G)); B=np.array(W(delayed(news)(i,u&~st) for i in G)); J=SEA["Jul-Oct"]
def sh(P,s,c): e=np.nanmean(np.nanmean(np.minimum(abs(P[s]-Z[G[s]]),1.5)[:,c],1)); return f"{e:.3f} {100*np.nanmean(np.nanmean(right(P[s],Z[G[s]],.5)[:,c],1)):.0f}"
ALL=np.ones(len(J),bool)
for m in ["all"]+sorted(set(mp[G])):
    s=~st[G]&((mp[G]==m)|(m=="all")); t=st[G]&((mp[G]==m)|(m=="all")); print(f"{m:13s} natural {s.sum():3d}: Jul-Oct {sh(A,s,J)} -> {sh(B,s,J)} | all year {sh(A,s,ALL)} -> {sh(B,s,ALL)}"+(f" || below storage {t.sum()}: Jul-Oct {sh(B,t,J)}" if t.sum() else ""))
