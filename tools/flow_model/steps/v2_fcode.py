"""does the topographic maps' own mark (NHDPlus V2 FCODE: 46006 year-round, 46003 intermittent, 46007 after rain only, 558 through a lake or river) explain what the model misses at hidden rivers? all 14 maps"""
import numpy as np,pandas as pd,pyogrio,os; z=dict(np.load("out/p.npz")); n=len(z["site"]); FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; KS=[]
for t in ("","s11","s12"):
    k=np.full((n,24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"]
    KS.append(k[:,12:20].min(1))
y=np.mean(KS,0); e=z["low"]-y; g=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site").comid; h=pd.read_csv(FM+"hand.csv",dtype={"site":str},low_memory=False).drop_duplicates("site").set_index("site").comid; S=z["site"].astype(str); com=pd.Series(S).map(h).fillna(pd.Series(S).map(g)).values; mi=z["km2"]/2.59; M=z["map"].astype(str); fc=np.full(n,np.nan); ar=np.full(n,np.nan)
for m in sorted(set(M)-{""}):
    R=f"/Users/mac/Fishing/local/test5-{m}" if m in("central_vt","jackson","lexington_va") else "/Users/mac/Fishing"; d=pyogrio.read_dataframe(f"{R}/data/raw/{m}/_shared/flow/nhdplus_v2.gpkg",columns=["comid","fcode","totdasqkm"],read_geometry=False).drop_duplicates("comid").set_index("comid"); i=np.flatnonzero(M==m); fc[i]=d.fcode.reindex(com[i]).values; ar[i]=d.totdasqkm.reindex(com[i]).values
np.savez_compressed("out/fcode.npz",fc=fc,ar=ar,com=com.astype(float)); ok=np.isfinite(e)&~z["closed"]&np.isfinite(fc)&(abs(np.log(ar/z["km2"]))<np.log(1.5)); W=lambda v:1/np.unique(z["river"][v],return_counts=True)[1][np.unique(z["river"][v],return_inverse=True)[1]]; E_=["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]
for t,r in (("East",np.isin(M,E_)),("Virginia",M=="lexington_va"),("West",(M!="")&~np.isin(M,E_))):
    for s,v in (("under 5 sq mi",mi<5),("5-25",(mi>=5)&(mi<25)),("over 25",mi>=25)):
        o=[]
        for name,c in (("year-round",fc==46006),("intermittent",np.isin(fc,(46003,46007))),("other",~np.isin(fc,(46003,46006,46007)))):
            w=ok&r&v&c
            if w.sum()>3: o.append(f"{name} {w.sum()}: real/est x{np.exp(np.median(e[w])):.2f}, miss {np.average(np.minimum(abs(e[w]),1.5),weights=W(w)):.3f}")
        print(f"{t:9s}{s:14s}"+" | ".join(o))
