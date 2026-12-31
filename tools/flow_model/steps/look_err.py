"""what the day's error is made of when the creek's own usual is known: how long it lasts, on which water"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *
e1=np.load("out/e1.npz"); idx=e1["idx"]; N=e1["N"]; err=own_[idx]+N-Q[idx]; su=SEA["Jul-Oct"]
for m in MAPS:
    s=z["d_"+m][rows[idx]]<=0; e=err[s]; zz=Z[idx][s]; a=lambda n:np.nanmedian([np.corrcoef(*(lambda x,y:(x[np.isfinite(x)&np.isfinite(y)],y[np.isfinite(x)&np.isfinite(y)]))(v[:-n],v[n:]))[0,1] for v in np.where(su,e,np.nan)]); print(m,"Jul-Oct: the error is like itself after 1, 3, 7, 14, 30 days:",[round(a(n),2) for n in(1,3,7,14,30)])
    q=np.where(su,zz,np.nan); lo,hi=np.nanpercentile(q,[25,75],axis=1)
    for t,k in (("low water",q<lo[:,None]),("middle",(q>=lo[:,None])&(q<=hi[:,None])),("high",q>hi[:,None])): x=np.where(k,e,np.nan); print(f"   {t:10s} typical x{np.exp(np.nanmedian(abs(x))):.2f} lean x{np.exp(np.nanmedian(x)):.2f} within 50 % {100*np.nanmean(abs(np.expm1(x[np.isfinite(x)]))<=.5):.0f}")
    ym=np.array([d.year for d in days]); yr=np.array([[np.nanmedian(np.where(su&(ym==y),v,np.nan)) for y in range(2011,2026)] for v in e]); print("   spread of the error between summers",round(float(np.nanmedian(np.nanstd(yr,1))),2),"| of all summer days",round(float(np.nanmedian(np.nanstd(np.where(su,e,np.nan),1))),2),"| a gauge's middle error (its usual is that of other years)",round(float(np.nanmedian(abs(np.nanmedian(np.where(su,e,np.nan),1)))),2))
