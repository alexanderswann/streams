"""the day's news with the gauges that came with MACH counted as live, against without them; the same hidden gauges and days (to 2023), own usual known"""
import sys,time; sys.path.insert(0,"code"); sys.argv=["x"]; import e1_daily as E; from e1_daily import *
dl=dict(zip(dz["site"],dz["last"])); a=np.array([dl.get(z["site"][i],0)>=5357 for i in rows]); print("rows",len(rows),"live before",(a&opn).sum(),"now",(live&opn).sum()); t0=time.time()
Z[:,4840:]=np.nan; bx=np.array([[np.hypot(*(XY[i]-xy(np.clip(z["lat"][i],b[1],b[3]),np.clip(z["lon"][i],b[0],b[2]))).ravel()) for b in E_B] for i in rows]) if False else None
G=np.flatnonzero(opn&((z["map"][rows]!="")|(np.min([z["d_"+m] for m in MAPS],0)[rows]<=100))&(np.isfinite(Z).sum(1)>1000)); G=G[a[G]|(np.arange(len(G))%2==0)]; mp=z["map"][rows][G]; print(len(G),"hidden gauges")
W=Parallel(3); N1=np.array(W(delayed(news)(i,a&opn) for i in G)); N2=np.array(W(delayed(news)(i,live&opn) for i in G)); print(round(time.time()-t0),"s")
def show(P,s,c,al): e=np.where(al,np.minimum(abs(P[s]-Z[G[s]]),1.5),np.nan)[:,SEA[c]]; w=[100*np.nanmean(np.nanmean(np.where(al,right(P[s],Z[G[s]],b),np.nan)[:,SEA[c]],1)) for b in(.25,.5)]; return f"{np.nanmean(np.nanmean(e,1)):.3f} {w[0]:.0f}/{w[1]:.0f}"
D={m:z["d_"+m][rows[G]]<=60 for m in MAPS}
for t,s in [("all",np.ones(len(G),bool))]+[(m+" and 60 miles around",D[m]) for m in MAPS]+[(m,mp==m) for m in sorted(set(mp)) if m]:
    if s.sum()<3: continue
    al=np.isfinite(N1[s])&np.isfinite(N2[s]); both=np.isfinite(Z[G[s]]); print(f"{t:34s} {s.sum():3d} | Jul-Oct {show(N1,s,'Jul-Oct',al)} -> {show(N2,s,'Jul-Oct',al)} | Apr-Jun {show(N1,s,'Apr-Jun',al)} -> {show(N2,s,'Apr-Jun',al)} | days with an answer {100*(np.isfinite(N1[s])&both).sum()/both.sum():.0f} -> {100*(np.isfinite(N2[s])&both).sum()/both.sum():.0f}")
