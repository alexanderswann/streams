"""my low flow brought to the card's reading by what it misses at the other rivers' places around: a weighted middle by distance, size and limestone, drawn to nothing. Settings chosen on the other maps. (Its misses are cut at 1.5 before the correction and not after: they flatter the rule a little, the same for every setting; the true figures are y20_card_model.py's)"""
import numpy as np,pandas as pd,itertools; q=pd.read_csv("out/y4.csv",dtype={"site":str},low_memory=False); n=len(q); e=np.clip((q.y-q.mine).to_numpy(float),-1.5,1.5); L=np.log(q.sq.to_numpy(float)); u,ix=np.unique(q.riv,return_inverse=True); w=1/np.bincount(ix)[ix]**.5; x=np.c_[(q.lon+80)*69*np.cos(np.radians(q.lat)),(q.lat-38)*69].astype(float); 
d=np.hypot(x[:,None,0]-x[None,:,0],x[:,None,1]-x[None,:,1]); same=ix[:,None]==ix[None]; dL=abs(L[:,None]-L[None]); c=q.carb.to_numpy(float); dc=abs(c[:,None]-c[None]); od=np.argsort(e); es=e[od]; M=q.m.to_numpy(); ms=np.unique(M); rng=np.random.default_rng(0)
def corr(D,S,C,n0):
    W=np.exp(-d/D-dL/S-dc/C)*w[None]*~same; W=W[:,od]; W=np.c_[W]; T=W.sum(1); # the middle with n0 places' weight at nothing
    z0=np.searchsorted(es,0); cs=np.cumsum(W,1); cs[:,z0:]+=n0; half=(T+n0)/2; k=(cs<half[:,None]).sum(1); k=np.minimum(k,n-1); r=es[k]; low=np.where(z0>0,cs[:,z0-1],0) if z0>0 else 0; at0=(low<half)&(low+n0>=half); return np.where(at0,0,r)
def riv(v,s): k=np.bincount(ix[s],minlength=len(u)); return (np.bincount(ix[s],v[s],minlength=len(u))/np.maximum(k,1))[k>0]
G=[(D,S,C,n0) for D in (40,80,200) for S in (.7,1.5,5) for C in (.2,.6,5) for n0 in (1,3,8)]; R={g:corr(*g) for g in G}
score=lambda p,s:riv(np.minimum(abs(e-p),1.5),s).mean(); best={}
for m in ms: o=M!=m; tab={g:np.mean([score(R[g],M==k)/score(0*e,M==k) for k in ms if k!=m]) for g in G}; best[m]=min(tab,key=tab.get)
p=np.zeros(n)
for m in ms: p[M==m]=R[best[m]][M==m]
va=M=="lexington_va"; EA=np.isin(M,["lexington_va","central_vt","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc"]); nt=(c>=.2)&(q.cold.to_numpy(float)==0); g=q.g.to_numpy(bool); sq=q.sq.to_numpy(float)
def show(t,s,p=p):
    if s.sum()<4: return
    a,b=riv(np.minimum(abs(e),1.5),s),riv(np.minimum(abs(e-p),1.5),s); k=rng.integers(0,len(a),(1000,len(a))); print(f"  {t:34s} {int(s.sum()):5d} | {a.mean():.3f} -> {b.mean():.3f} | better in {100*np.mean((a-b)[k].mean(1)>0):.0f} of 100 | leans x{np.exp(np.average(-e[s],weights=w[s])):.2f} -> x{np.exp(np.average((p-e)[s],weights=w[s])):.2f}")
if __name__=="__main__":
    print("chosen for Virginia on the other maps (miles, size, limestone, held back):",best["lexington_va"]); 
    for t,s in (("all maps",M==M),("East",EA),("West",~EA),("Virginia",va),("Virginia under 25",va&(sq<25)),("Virginia gauges",va&g),("Virginia gauges under 25",va&g&(sq<25)),("Virginia limestone, no thermometer",va&nt),("Virginia limestone",va&(c>=.2))): show(t,s)
    for m in ms: show(m,M==m)
    own=min(G,key=lambda g_:score(R[g_],va)); print("best for Virginia itself (not a fair test):",own); show("Virginia",va,R[own]); show("Virginia under 25",va&(sq<25),R[own]); show("Virginia gauges under 25",va&g&(sq<25),R[own]); show("limestone, no thermometer",va&nt,R[own])
