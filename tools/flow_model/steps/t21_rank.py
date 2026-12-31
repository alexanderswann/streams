"""the day moved by its rank (how high it stands in each gauge's own days of that season, read off the creek's own estimated spread) against moved by the ratio to the usual; gauges weighed by likeness, or by how alike their days run (learned: likeness that best says the correlation of two gauges' days). Hidden rivers; own usual known, so that only the day's part is judged"""
import os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; import e1_daily as E; from e1_daily import *; from forest_sk import Alike
d_=dict(np.load("out/days_held.npz")) if os.path.exists("out/days_held.npz") else None
use=live&opn; box=(z["map"][rows]!=""); G=np.flatnonzero(opn&box&(np.isfinite(Q).sum(1)>1000)); print(len(G),"gauges")
# spread of the days about the usual, by half-month (smooth), and the rank as a normal mark
S=np.full((len(rows),24),np.nan); hh=(np.round(hx).astype(int))%24
for h in range(24):
    k=np.isin(hh,[(h-1)%24,h,(h+1)%24]); v=Z[:,k]; q=np.nanpercentile(v,[16,84],axis=1); S[:,h]=np.where(np.isfinite(v).sum(1)>100,(q[1]-q[0])/2,np.nan)
S=np.maximum(S,.08); sd=onday(np.log(S)); ZN=np.clip(Z/np.exp(sd),-4,4); ok=np.isfinite(S).all(1); use2=use&ok; G=G[ok[G]]
F=SETS["XP"][rows]; lnS=np.log(S); est=np.full_like(lnS,np.nan); R_=np.unique(r[rows]); fo=dict(zip(np.random.default_rng(1).permutation(R_),np.arange(len(R_))%8)); fo=np.array([fo[x] for x in r[rows]])
def g1(k): tr=np.flatnonzero(ok&opn&(fo!=k)); te=np.flatnonzero(fo==k); return te,Alike(120,3,.4).fit(F[tr],lnS[tr],np.ones(len(tr))).share(F[te])
for te,v in Parallel(3)(delayed(g1)(k) for k in range(8)): est[te]=v
print("spread estimated: typically off x",np.exp(np.nanmedian(abs(est-lnS)[opn&ok])).round(2))
W=Parallel(3); N1=np.array(W(delayed(news)(i,use2) for i in G)); N2=np.array(W(delayed(news)(i,use2,V=ZN) for i in G)); own_sd,est_sd=np.exp(sd[G]),np.exp(onday(est)[G]); mp=z["map"][rows][G]
C={"ratio (now)":N1,"rank, creek's spread known":N2*own_sd,"rank, spread estimated":N2*est_sd,"half ratio half rank est.":(N1+N2*est_sd)/2,"ratio x estimated spread / neighbours'":None}; C.pop("ratio x estimated spread / neighbours'")
def show(P,s,c): e=np.minimum(abs(P[s]-Z[G[s]]),1.5)[:,SEA[c]]; w=[100*np.nanmean(np.nanmean(right(P[s],Z[G[s]],b)[:,SEA[c]],1)) for b in(.25,.5)]; return f"{np.nanmean(np.nanmean(e,1)):.4f} {w[0]:.1f}/{w[1]:.1f}"
east=~np.isin(mp,["jackson","la","s_sierra","feather_yuba","shasta_lassen","or_cascades"])
for t,P in C.items(): print(f"{t:28s}"+" | ".join(f"{a} {show(P,s,'Jul-Oct')} AJ {show(P,s,'Apr-Jun')}" for a,s in (("east",east),("west",~east),("Vermont",mp=="central_vt"),("Lexington",mp=="lexington_va"))))
np.savez_compressed("out/t21.npz",est=est,S=S)
