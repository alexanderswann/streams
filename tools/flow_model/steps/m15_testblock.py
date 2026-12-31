"""tests.json for train.py: each map's hidden-gauge test, read by the page's cfs_ok. The blind test counts where it has 8 gauges or more; else the open rivers' and the blind one's gauges together. Never the better of the two.
within50 is rounded down. argv: none (reads out/m10.npz, out/blind.npz)"""
import os,sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *
m10=np.load("out/m10.npz"); idx=m10["idx"]; mp=z["map"][rows][idx]; J=SEA["Jul-Oct"]; mi=z["km2"][rows[idx]]/2.59; B=m10["B"].astype(float); a=lambda by:np.nanmean(right(B,Q[idx],by)[:,J],1); w50,w25=a(.5),a(.25); bl=dict(np.load("out/blind.npz")) if os.path.exists("out/blind.npz") else {}; T_={}
for m in sorted(set(mp)):
    s=mp==m; o=w50[s]; g_=int(s.sum()); b=bl.get(m+"_w50"); q=b if b is not None and len(b)>=8 else np.r_[o,b] if b is not None else o; T_[m]=dict(gauges=len(q),within50=int(np.floor(100*np.nanmean(q))),open=dict(gauges=g_,within50=int(np.floor(100*np.nanmean(o))),within25=int(np.floor(100*np.nanmean(w25[s])))),blind=None if b is None else dict(gauges=len(b),within50=int(np.floor(100*np.nanmean(b)))),small=dict(gauges=int((s&(mi<15)).sum()),within50=int(np.floor(100*np.nanmean(w50[s&(mi<15)]))) if (s&(mi<15)).any() else None)); print(m,T_[m],"-> a figure in cfs" if len(q)>=8 and T_[m]["within50"]>=60 else "-> a range alone")
json.dump(T_,open("out/tests.json","w"),indent=1)
