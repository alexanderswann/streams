"""the shipped range on hidden rivers, map by map: share of days inside, July-October and the rest, gauges since 2010; and how wide it is"""
import os,sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *
R=json.load(open("prod/range.json")); T_=np.array(R["range"]); q=np.load("out/m3.npz"); m10=np.load("out/m10.npz"); idx=m10["idx"]; assert np.array_equal(m10["sites"],z["site"][rows]),"out/m10.npz is older than the tables: run m10_all.py"; mp=z["map"][rows][idx]; B=m10["B"].astype(float); us=onday(q["K"][rows[idx]])+la[rows[idx]][:,None]; N=B-us; sp=q["Q"][rows[idx]]; k=np.searchsorted(R["spread"],sp[:,1]-sp[:,0],"right"); s_=np.searchsorted(R["sq_mi"],z["km2"][rows[idx]]/2.59,"right"); se=SEA["Jul-Oct"].astype(int); w=np.where(N<R["water"][0],0,np.where(N>R["water"][1],2,1)); r_=T_[k[:,None],s_[:,None],se[None],w]; O=Q[idx]; I=np.where(np.isfinite(B)&np.isfinite(O),((O>=B+np.log(r_[...,0]))&(O<=B+np.log(r_[...,1])))|((O<np.log(.1))&(B<np.log(.1))),np.nan); wd=r_[...,1]/r_[...,0]; J=SEA["Jul-Oct"]; o=np.nanmean(I[:,J],1); e=np.nanmean(I[:,~J],1)
for m in sorted(set(mp)): s=mp==m; print(f"{m:14s} {s.sum():3d} gauges: inside Jul-Oct {100*np.nanmean(o[s]):.0f}, rest {100*np.nanmean(e[s]):.0f} | high/low, middle x{np.median(np.nanmedian(wd[s][:,J],1)):.1f} | gauges under half inside {int((o[s]<.5).sum())}")
WIDE={}      # a map whose real flow lies inside on under 80 of 100 days, in July-October or all year: its range drawn out (a power of both ends) until it does. A map with under 8 hidden gauges is judged with the nearest ones around it (12 in all, within 150 miles)
import csv; BX={q_["map"]:[float(q_[c]) for c in "wsen"] for q_ in csv.DictReader(open("raw/boxes.csv"))}; ok_=np.flatnonzero(opn&np.isfinite(q["K"][rows]).all(1)&(np.isfinite(Q).sum(1)>300)); have_={i:a for a,i in enumerate(idx)}
def sample(m):
    s=np.flatnonzero(mp==m)
    if len(s)>=8: return s,None
    w_,s1,e1_,n_=BX[m]; d=np.hypot(*(XY[rows[ok_]]-xy(np.clip(z["lat"][rows[ok_]],s1,n_),np.clip(z["lon"][rows[ok_]],w_,e1_))).T); d=np.where(z["map"][rows[ok_]]==m,0,d); j=ok_[np.argsort(d)][:12]; j=j[np.sort(d)[:12]<=150]; use=live&opn; N2=np.array([news(i,use) for i in j]); B2=onday(q["K"][rows[j]])+la[rows[j]][:,None]+N2; sp2=q["Q"][rows[j]]; w2=np.where(N2<R["water"][0],0,np.where(N2>R["water"][1],2,1)); r2=T_[np.searchsorted(R["spread"],sp2[:,1]-sp2[:,0],"right")[:,None],np.searchsorted(R["sq_mi"],z["km2"][rows[j]]/2.59,"right")[:,None],se[None],w2]; return s,(B2,Q[j],r2)
def ins(f,B_,O_,r2,c): a=np.log(r2)*f; return 100*np.nanmean(np.nanmean(np.where(np.isfinite(B_)&np.isfinite(O_),((O_>=B_+a[...,0])&(O_<=B_+a[...,1]))|((O_<np.log(.1))&(B_<np.log(.1))),np.nan)[:,c],1))
ALL=np.ones(len(J),bool)
for m in sorted(set(mp)):
    s,far_=sample(m); d_=far_ or (B[s],O[s],r_[s]); f=1.
    while f<4 and min(ins(f,*d_,J),ins(f,*d_,ALL))<80: f+=.05
    WIDE[m]=dict(inside=int(min(ins(1.,*d_,J),ins(1.,*d_,ALL))),wide=round(f,2),judged=len(d_[0])); 
    if f>1: print(m,"drawn out by the power",round(f,2),f"({len(d_[0])} gauges) -> inside July-October",round(ins(f,*d_,J)),"all year",round(ins(f,*d_,ALL)))
json.dump(WIDE,open("out/wide.json","w"))
print("all",round(100*np.nanmean(o)),round(100*np.nanmean(e)))
