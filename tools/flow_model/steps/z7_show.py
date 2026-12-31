"""the table of z6_middle.py"""
import pandas as pd,numpy as np; d=pd.read_csv("out/z6.csv",dtype={"site":str}); rng=np.random.default_rng(0); OUT=["02047500","02049500","02097314","0208521324"]      # the coastal plain's Blackwater River (two gauges) and the two in North Carolina
def row(t,q):
    if not len(q): return
    a=q["all"].mean(); w=q[q.shown>0]; k=w.mid.mean(); u=w.riv.unique(); bs=[np.concatenate([w.mid[w.riv==x].values for x in rng.choice(u,len(u))]).mean() for _ in range(2000)] if len(u)>1 else [np.nan]
    print(f"  {t:52s} {len(q):3d} gauges | all days {a:.0f} | with a middle number: {k:.0f} at {len(w)} gauges (redrawn {np.percentile(bs,10):.0f}-{np.percentile(bs,90):.0f}, 60 or more in {100*np.mean(np.array(bs)>=60):.0f} of 100), all such days in one pool {100*q.hit.sum()/max(q.shown.sum(),1):.0f} | shown on {100*(q.shown/q.days).mean():.0f} of 100 days | without the last day of October: {q.edge[q.edgen>0].mean():.0f} at {(q.edgen>0).sum()} gauges, the most from one gauge {100*q.edgen.max()/max(q.edgen.sum(),1):.0f} % | November to June: {q.rest[q.restn>0].mean():.0f} at {(q.restn>0).sum()}, shown on {100*(q.restn/q.restall).mean():.0f}")
V=["fifth","fifth, not set","sixth","dec30","improved"]
for t,s in (("(a) THE 22 UNSEEN, opened Dec 31 (all around the map)",d.grp=="u31"),("(c) the same without coastal plain and N.C.",(d.grp=="u31")&~d.site.isin(OUT)),("the 35 unseen until Dec 30",d.grp=="u30"),("of them on the map's creeks (where all four can be asked)",(d.grp=="u30")&d.site.isin(d.site[(d.v=="fifth")])),("both unseen sets together",d.grp.isin(["u30","u31"])),("OPEN, river hidden",d.grp=="open"),("open and those opened Dec 30, on the map",d.grp.isin(["open","u30"])&d.site.isin(d.site[d.v=="fifth"]))):
    print("\n"+t); q=d[s]
    for v in V: row(v,q[q.v==v])
    c=[v for v in V if (q.v==v).any()]; same=set.intersection(*[set(q.site[q.v==v]) for v in c]) if c else set()
    if len(c)>1 and any(len(q[q.v==v])!=len(same) for v in c): print("  at the same gauges:"); [row(v,q[(q.v==v)&q.site.isin(same)]) for v in c]
