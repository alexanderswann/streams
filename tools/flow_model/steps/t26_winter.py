"""December to March: only the gauges that aren't iced in half the years speak (the maps' own calendars). The day's share of the usual at each hidden gauge (whole river out) from the nearest 1, 2, 3 open ones and from all; the miss, and how often it lies inside the shipped range of the share (as if the third gauge were 25-50 miles off)"""
import sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; from e1_daily import _f
R=json.load(open("out/ratio.json")); TB=np.log(np.array(R["range"])); ICE={}
for m in MAPS:
    for q in json.load(open(f"/Users/mac/Fishing/local/work.noindex/live-score-gaps/packs/{m}_lbl.json"))["cal"]["gauges"]:
        if q[5]: ICE[q[4]]=np.array(q[5])
sid=z["site"][rows].astype(str); ice=np.array([ICE.get(s,np.full(24,np.nan)) for s in sid]); hh=np.round(hx).astype(int)%24; W=np.isin(mo,[12,1,2,3]); f1,f2=[v[rows]/w for v,w in ((_f("tmean9120"),3.1),(_f("precip9120"),.36))]
def cov(a,b): d=np.hypot(XY[rows[a]][:,None,0]-XY[rows[b]][None,:,0],XY[rows[a]][:,None,1]-XY[rows[b]][None,:,1]); return np.exp(-d/60-abs(la[rows[a]][:,None]-la[rows[b]][None])/13.8-abs(f1[a][:,None]-f1[b][None])-abs(f2[a][:,None]-f2[b][None]))+4,d
def one(i,K_,reach):
    out=np.full(ND,np.nan); use=np.flatnonzero(live&opn&(r[rows]!=r[rows[i]])&np.isfinite(ice[:,0])&(np.hypot(*(XY[rows]-XY[rows[i]]).T)<=reach)); near=np.full(ND,np.nan)
    if not len(use): return out,near
    use=use[np.argsort(np.hypot(*(XY[rows[use]]-XY[rows[i]]).T))]; dd=np.hypot(*(XY[rows[use]]-XY[rows[i]]).T); ok=np.isfinite(Z[use])&(ice[use][:,hh]<.5); ok&=np.cumsum(ok,0)<=K_; key=np.packbits(ok,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        t=np.flatnonzero((inv==q)&W); 
        if not len(t): continue
        j=np.flatnonzero(ok[:,t[0]]); 
        if len(j)<min(K_,3) : continue
        C=cov(use[j],use[j])[0]+.08*np.eye(len(j)); c=cov(np.array([i]),use[j])[0][0]; out[t]=np.linalg.solve(C,c)@Z[np.ix_(use[j],t)]; near[t]=dd[j[0]]
    return out,near
mi=z["km2"][rows]/2.59
for m in ("jackson","central_vt"):
    G=np.flatnonzero(opn&(z["d_"+m][rows]<=0)&(np.isfinite(Q[:,W]).sum(1)>300)); no=np.array([(live&opn&(z["d_"+m][rows]<=0)&(ice[:,h]<.5)).sum() for h in (22,23,0,1,2,3,4,5)]); print(f"\n{m}: {len(G)} hidden gauges; open gauges a half-month from late November: {no.tolist()}")
    base=np.nanmean([np.nanmean(np.minimum(abs(Z[g_][W]),1.5)) for g_ in G]); print(f"  the usual for the date alone: miss {base:.3f}, within 25 % {100*np.nanmean([np.nanmean((abs(np.exp(-Z[g_][W])-1)<=.25)[np.isfinite(Z[g_][W])]) for g_ in G]):.0f}")
    for K_ in (1,2,3,99):
        E=np.full((len(G),ND),np.nan); D_=E.copy()
        for a,g_ in enumerate(G): E[a],D_[a]=one(g_,K_,60)
        e=Z[G]-E; ok=np.isfinite(e); 
        if not ok.any(): print("  ",K_,"none"); continue
        for t_,lim in (("60 mi",60),("30 mi",30)):
            v=ok&(D_<=lim); g2=[a for a in range(len(G)) if v[a].sum()>=30]
            if not g2: continue
            wt=np.where(E<-.25,0,np.where(E>.25,2,1)); s_=np.searchsorted(R["sq_mi"],mi[G],"right"); rg=TB[s_[:,None],0,wt,1]; ins=(e>=rg[...,0])&(e<=rg[...,1]); usual=np.mean([np.minimum(abs(Z[G[a]][v[a]]),1.5).mean() for a in g2]); miss=np.mean([np.minimum(abs(e[a][v[a]]),1.5).mean() for a in g2]); w25=100*np.mean([(abs(np.exp(-e[a][v[a]])-1)<=.25).mean() for a in g2]); i80=100*np.mean([ins[a][v[a]].mean() for a in g2]); q=np.quantile(np.concatenate([np.random.default_rng(0).choice(e[a][v[a]],300) for a in g2]),[.1,.9]); print(f"  {'all' if K_==99 else K_} open, nearest within {t_}: {len(g2)} gauges, miss {miss:.3f} (usual alone {usual:.3f}), within 25 % {w25:.0f}, inside the range {i80:.0f}, 8 days in 10 between x{np.exp(q[0]):.2f} and x{np.exp(q[1]):.2f}")
    # the same, only in half-months in which the hidden gauge itself is open
    for K_ in (1,2,3):
        P=[]; 
        for g_ in G:
            if not np.isfinite(ice[g_][0]): continue
            E1,D1=one(g_,K_,60); v=np.isfinite(Z[g_]-E1)&(ice[g_][hh]<.5)
            if v.sum()<30: continue
            e1=(Z[g_]-E1)[v]; wt=np.where(E1[v]<-.25,0,np.where(E1[v]>.25,2,1)); rg=TB[np.searchsorted(R["sq_mi"],mi[g_],"right"),0,wt,1]; P.append((np.minimum(abs(e1),1.5).mean(),np.minimum(abs(Z[g_][v]),1.5).mean(),100*((e1>=rg[:,0])&(e1<=rg[:,1])).mean()))
        if P: print(f"  hidden gauge open too, {K_} open: {len(P)} gauges, miss {np.mean([p[0] for p in P]):.3f} (usual alone {np.mean([p[1] for p in P]):.3f}), inside {np.mean([p[2] for p in P]):.0f}")
