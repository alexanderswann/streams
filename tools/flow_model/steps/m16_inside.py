"""the shipped range on hidden rivers, map by map: share of days inside, July-October and the rest, gauges since 2010; and how wide it is"""
import os,sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *
R=json.load(open("prod/range.json")); T_=np.array(R["range"]); q=np.load("out/m3.npz"); m10=np.load("out/m10.npz"); idx=m10["idx"]; mp=z["map"][rows][idx]; B=m10["B"].astype(float); us=onday(q["K"][rows[idx]])+la[rows[idx]][:,None]; N=B-us; sp=q["Q"][rows[idx]]; k=np.searchsorted(R["spread"],sp[:,1]-sp[:,0],"right"); s_=np.searchsorted(R["sq_mi"],z["km2"][rows[idx]]/2.59,"right"); se=SEA["Jul-Oct"].astype(int); w=np.where(N<R["water"][0],0,np.where(N>R["water"][1],2,1)); r_=T_[k[:,None],s_[:,None],se[None],w]; O=Q[idx]; I=np.where(np.isfinite(B)&np.isfinite(O),((O>=B+np.log(r_[...,0]))&(O<=B+np.log(r_[...,1])))|((O<np.log(.1))&(B<np.log(.1))),np.nan); wd=r_[...,1]/r_[...,0]; J=SEA["Jul-Oct"]; o=np.nanmean(I[:,J],1); e=np.nanmean(I[:,~J],1)
for m in sorted(set(mp)): s=mp==m; print(f"{m:14s} {s.sum():3d} gauges: inside Jul-Oct {100*np.nanmean(o[s]):.0f}, rest {100*np.nanmean(e[s]):.0f} | high/low, middle x{np.median(np.nanmedian(wd[s][:,J],1)):.1f} | gauges under half inside {int((o[s]<.5).sum())}")
WIDE={}      # a map with 8 hidden gauges or more whose real flow lies inside on under 80 of 100 July-October days: its range drawn out (a power of both ends) until it does
def ins(f,s): a=np.log(r_[s])*f; return 100*np.nanmean(np.nanmean(np.where(np.isfinite(B[s])&np.isfinite(O[s]),((O[s]>=B[s]+a[...,0])&(O[s]<=B[s]+a[...,1]))|((O[s]<np.log(.1))&(B[s]<np.log(.1))),np.nan)[:,J],1))
for m in sorted(set(mp)):
    s=np.flatnonzero(mp==m); f=1.
    while len(s)>=8 and f<4 and ins(f,s)<80: f+=.05
    WIDE[m]=dict(inside=int(ins(1.,s)),wide=round(f,2)); 
    if f>1: print(m,"drawn out by the power",round(f,2),"-> inside",round(ins(f,s)))
json.dump(WIDE,open("out/wide.json","w"))
print("all",round(100*np.nanmean(o)),round(100*np.nanmean(e)))
