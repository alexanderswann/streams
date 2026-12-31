import pandas as pd, numpy as np, glob
E=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob("out/t6b_*.pkl"))]); cold=["jackson","central_vt","ne_ct","or_cascades","feather_yuba","shasta_lassen","s_sierra"]; H,l=np.log10(2.5),np.log10(1.5)
def show(x,t):
    n=x.groupby("s").r.size(); x=x[x.s.isin(n[n>=30].index)]; G=x.groupby(["map","s"])[["d1","d2","du"]].mean(); W=x[x.away].groupby(["map","s"])[["d1","d2","du"]].mean(); hi=x[x.r>H]
    print(f"{t:15} gauges {len(G):3} | usual {G.du.mean():5.1f}",*[f"| {k} gauge{'s' if k>1 else ''}: {G[c].mean():5.1f} ({100*(1-G[c].mean()/G.du.mean()):3.0f} % less), away {W[c].mean():5.1f} v {W.du.mean():5.1f}, better at {100*(G[c]<G.du).mean():3.0f}" for k,c in ((1,"d1"),(2,"d2"))],f"| high {len(hi)}: seen over 1.5x by one {100*(hi.e1>l).mean() if len(hi) else 0:.0f}, two {100*(hi.e2>l).mean() if len(hi) else 0:.0f}; false {100*((x.e2>H)&(x.r<l)).sum()/max((x.e2>H).sum(),1):.0f} of 100")
show(E,"all"); show(E[E["map"].isin(cold)],"cold ones")
for m in E["map"].unique(): show(E[E["map"]==m],m)
