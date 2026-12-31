"""does x3_score.py, by the build's own code, give the build's own scores and cards? argv: map"""
import sys,numpy as np,pandas as pd; m=sys.argv[1]; r=pd.read_csv(f"/Users/mac/Fishing/local/test5-{m}/output/{m}/stream_reaches_ranked.csv",low_memory=False).drop_duplicates("sid").set_index("sid"); a=pd.read_pickle(f"out/x3_own_{m}.pkl").drop_duplicates("sid").set_index("sid"); k=r.index.intersection(a.index)
for c in ("fish_score","low_cfs"):
    x,y=pd.to_numeric(a[c]).reindex(k),pd.to_numeric(r[c]).reindex(k); d=(x-y).abs(); print(m,c,"in both",len(k),"of",len(r),len(a),"| equal to 0.05:",int((d<=.0501).sum()),"| both empty",int((x.isna()&y.isna()).sum()),"| one empty",int((x.isna()^y.isna()).sum()),"| off by over 0.5:",int((d>.5).sum()),"| most",round(float(d.max()),2))
