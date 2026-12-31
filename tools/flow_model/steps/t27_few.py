"""all year, all 14 maps: the share of the usual from the nearest 1, 2 or 3 live gauges alone (a day when USGS is half down, or winter): how far the range has to be drawn out so that 80 of 100 days lie inside"""
import sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; from e1_daily import _f
R=json.load(open("out/ratio.json")); TB=np.log(np.array(R["range"])); mp=z["map"][rows]; f1,f2=[v[rows]/w for v,w in ((_f("tmean9120"),3.1),(_f("precip9120"),.36))]; u=np.flatnonzero(live&opn); G=np.flatnonzero(opn&(mp!="")&(np.isfinite(Q).sum(1)>600)); rg_=np.random.default_rng(0); T_=np.sort(rg_.choice(4700,900,replace=False)); mi=z["km2"][rows]/2.59; J=SEA["Jul-Oct"][T_].astype(int); print(len(G),"hidden gauges,",len(T_),"days")
def cov(a,b): d=np.hypot(XY[rows[a]][:,None,0]-XY[rows[b]][None,:,0],XY[rows[a]][:,None,1]-XY[rows[b]][None,:,1]); return np.exp(-d/60-abs(la[rows[a]][:,None]-la[rows[b]][None])/13.8-abs(f1[a][:,None]-f1[b][None])-abs(f2[a][:,None]-f2[b][None]))+4
def one(i,K_):
    d=np.hypot(*(XY[rows[u]]-XY[rows[i]]).T); k=u[(r[rows[u]]!=r[rows[i]])&(d<=60)]; k=k[np.argsort(np.hypot(*(XY[rows[k]]-XY[rows[i]]).T))]; out=np.full(len(T_),np.nan)
    if not len(k): return out
    ok=np.isfinite(Z[k][:,T_]); ok&=np.cumsum(ok,0)<=K_; key=np.packbits(ok,axis=0).T; q_,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(q_)):
        t=np.flatnonzero(inv==q); j=np.flatnonzero(ok[:,t[0]])
        if len(j)==K_: out[t]=np.linalg.solve(cov(k[j],k[j])+.08*np.eye(K_),cov(np.array([i]),k[j])[0])@Z[k[j]][:,T_[t]]
    return out
s_=np.searchsorted(R["sq_mi"],mi[G],"right"); O={}
for K_ in (1,2,3):
    E=np.array(Parallel(3)(delayed(one)(i,K_) for i in G)); e=Z[G][:,T_]-E; ok=np.isfinite(e); wt=np.where(E<-.25,0,np.where(E>.25,2,1)); rg=TB[s_[:,None],J[None],wt,1]
    for t_,c in (("rest of the year",J==0),("July-October",J==1)):
        ins=lambda f,v:100*np.nanmean([np.mean(((e[a]>=f*rg[a,:,0])&(e[a]<=f*rg[a,:,1]))[ok[a]&c]) for a in np.flatnonzero(v) if (ok[a]&c).sum()>=20]); al=np.array([(ok[a]&c).sum()>=20 for a in range(len(G))]); calm=al&~np.isin(mp[G],["la","s_sierra"]); f=1.
        while f<5 and ins(f,calm)<80: f+=.05
        O[K_,t_]=round(f,2); us=np.nanmean([np.minimum(abs(Z[G[a]][T_]),1.5)[ok[a]&c].mean() for a in np.flatnonzero(calm)]); ms=np.nanmean([np.minimum(abs(e[a]),1.5)[ok[a]&c].mean() for a in np.flatnonzero(calm)]); print(f"{K_} live, {t_}: {calm.sum()} gauges, miss {ms:.3f} (usual alone {us:.3f}), inside the range as shipped {ins(1.,calm):.0f}; drawn out by the power {f:.2f} -> 80 | "+" ".join(f"{m} {ins(1.,al&(mp[G]==m)):.0f}" for m in sorted(set(mp[G])) if (al&(mp[G]==m)).sum()>=3))
json.dump({f"{k[0]} {k[1]}":v for k,v in O.items()},open("out/few.json","w")); print(O)
