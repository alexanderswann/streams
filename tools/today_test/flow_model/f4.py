"""step 2: the news of the live gauges, day by day since October 2010, each river hidden with all its gauges: the page's way (gauges within 30 mi, near ones more), and all gauges of all maps together, kriged. -> day table T.csv
estimate = usual flow of the date (a: natural-flows model as today; b: step 1's; own: the gauge's own) x news"""
from uf import *; import itertools,sys
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); cv=pd.read_pickle("cv.pkl"); g=cv["g"]; P=np.load("day.npz"); d=pd.date_range("2010-10-01",periods=P["q"].shape[0]); ix=pd.Series(np.arange(len(G)),index=G.site_no); D=ix[P["site"]].values; Q=P["q"].T.astype(float); la=np.log(G.km2.values); xy=np.c_[G.lon*np.cos(np.radians(G.lat)),G.lat].astype(float)*69.0
hx=(d.month-1)*2+(d.day-8)/15.; i0=np.floor(hx).astype(int); fr=(hx-i0).values; day=lambda A:A[:,i0%24]*(1-fr)+A[:,(i0+1)%24]*fr
import os; SAME=os.environ.get("SAME")=="1"; cv=pd.read_pickle("cv_same.pkl") if SAME else cv; TAG="_same" if SAME else ""
WEST=G["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values; K=cv["K"].copy(); ZH=np.array([0]*11+[.5]+[1]*8+[.5]+[0]*3); okv=(G.v2km2/G.km2).between(.5,2).values
for h in range(11,21):      # in the West the average with the natural-flows model in late summer: at gauges it can't have learned from (ended before 1980) it is as good as ours or better
    n_=np.log(G[f"nf{min(max((h//2)+1,7),10)}"].clip(lower=1e-4)).values; k=WEST&okv&np.isfinite(n_); K[k,h]=K[k,h]+.5*ZH[h]*(n_[k]-.14-K[k,h])
cv["K"]=K; np.save(f"K_used{TAG}.npy",K); own=day(U[D]); new=day((cv["K"]+la[:,None])[D]); Z=Q-own; SU=np.isin(d.month,[7,8,9,10])
B=np.full((len(G),24),np.nan); mo=(np.arange(24)//2)+1; okv=(G.v2km2/G.km2).between(.5,2).values
for h in range(12,20): B[:,h]=np.where(okv,np.log(G[f"nf{mo[h]}"].clip(lower=1e-4))+la,np.nan)
B[:,11],B[:,20]=B[:,12],B[:,19]; nf=day(B[D])
# swing: how far a gauge's flow goes from its usual, by season (ln), learned the same way (river hidden): spring creeks swing less
sd=np.full((len(D),24),np.nan); hh=np.asarray((d.month-1)*2+(d.day>15))
for h in range(24): k=np.isin(hh,[(h-1)%24,h,(h+1)%24]); z=Z[:,k]; sd[:,h]=np.where(np.isfinite(z).sum(1)>30,np.nanpercentile(z,84,axis=1)-np.nanpercentile(z,16,axis=1),np.nan)/2
ls=np.log(np.clip(sd,.08,3)); ls=np.where(np.isfinite(ls),ls,np.nanmean(ls,1)[:,None]); ls=np.where(np.isfinite(ls),ls,np.nanmedian(ls,0)); X,nm=feats(G.iloc[D]); X=np.c_[X,(cv["K"][D]-cv["K"][D].mean(1)[:,None])[:,::3],cv["K"][D].mean(1)]; f10=cv["f10"][D]; LS=np.zeros_like(ls)
for f in range(10): t=f10!=f; LS[~t]=ET(400,min_samples_leaf=2,max_features=.4,n_jobs=4,random_state=1).fit(X[t],ls[t]).predict(X[~t])
print("swing, typical factor off, river hidden:",round(float(np.exp(np.median(abs(LS-ls)))),2),"(one number for all:",round(float(np.exp(np.median(abs(ls-np.median(ls,0))))),2),")"); so,sn=np.exp(day(ls)),np.exp(day(LS))
xd,ld,gd=xy[D],la[D],g[D]; dist=np.hypot(xd[:,None,0]-xd[None,:,0],xd[:,None,1]-xd[None,:,1]); da=abs(ld[:,None]-ld[None]); np.savez_compressed(f"news{TAG}.npz",Z=Z.astype("f4"),so=so.astype("f4"),sn=sn.astype("f4"),own=own.astype("f4"),new=new.astype("f4"),nf=nf.astype("f4"),Q=Q.astype("f4"),D=D)
def krige(i,V,g_,o=None,M=40):
    """day by day estimate of V[i] from the M most telling gauges elsewhere, with those that reported"""
    L,n,S=g_[:3]; r=g_[3] if len(g_)>3 else 0; same=gd[:,None]==gd[None]; kf=lambda a,b:(1-r)*np.exp(-dist[np.ix_(a,b)]/L-da[np.ix_(a,b)]/S)+r*same[np.ix_(a,b)]*np.exp(-da[np.ix_(a,b)]/1.); c=kf([i],np.arange(len(gd)))[0]; c[i]=-1; c[gd==gd[i]]=c[gd==gd[i]] if SAME else -1; c[i]=-1; k=np.argsort(-c)[:M]; k=k[c[k]>1e-6]; C=kf(k,k)+n*np.eye(len(k)); W=V[k]; m=np.isfinite(W); out=np.full(W.shape[1],np.nan); var=out.copy(); key=np.packbits(m,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for a in range(len(u)):
        t=np.flatnonzero(inv==a); j=np.flatnonzero(m[:,t[0]]); 
        if len(j)<1: continue
        A=np.block([[C[np.ix_(j,j)],np.ones((len(j),1))],[np.ones((1,len(j))),np.zeros((1,1))]]); w=np.linalg.solve(A,np.r_[c[k[j]],1]); out[t]=w[:-1]@W[np.ix_(j,t)]; var[t]=1+n-w@np.r_[c[k[j]],1]
    return out,var
def near(i,V):
    oth=(np.arange(len(gd))!=i) if SAME else (gd!=gd[i]); k=np.flatnonzero(oth&(dist[i]<=30)); k=k if len(k) else np.array([np.argmin(np.where(oth,dist[i],1e9))]); w=1/np.maximum(dist[i,k],2)**2; m=np.isfinite(V[k]); s=(w[:,None]*m).sum(0); return np.where(s>0,(w[:,None]*np.where(m,V[k],0)).sum(0)/np.where(s>0,s,1),np.nan)
if __name__=="__main__":
    # a gauge whose usual flow of the date is next to nothing (under 0.2 cfs) gives no news: 0.01 cfs more or less would count as a flood or a drought; and no single gauge's news counts for more than 2.5 swings
    use=own>np.log(.2); Zn=np.where(use,np.clip(Z/so,-2.5,2.5),np.nan); Zr=np.where(use,np.clip(Z,-2.5*so,2.5*so),np.nan)
    n=len(D); GR=[(L,n_,S,r) for L in (40,80,160,320) for n_ in (.05,.15,.4) for S in (3,8,1e9) for r in ((0,.2,.5) if SAME else (0,))]; sub=np.random.default_rng(0).permutation(np.arange(0,Z.shape[1]))[:400]; sub.sort()
    def tryg(gr): return gr,np.nanmean([np.nanmean(np.minimum(abs(krige(i,Zn[:,sub],gr)[0]-Zn[i,sub]),2)) for i in range(0,n,2)])
    E=sorted(Parallel(4)(delayed(tryg)(gr) for gr in GR),key=lambda t:t[1]); print("best settings (miles, own noise, size):",E[:3]); par=E[0][0]
    k1=Parallel(4)(delayed(krige)(i,Zr,par) for i in range(n)); k2=Parallel(4)(delayed(krige)(i,Zn,par) for i in range(n)); ne=np.array([near(i,Zr) for i in range(n)]); kz=np.array([a for a,_ in k1]); ks=np.array([a for a,_ in k2]); kv=np.array([b for _,b in k2])
    pd.to_pickle(dict(ne=ne.astype("f4"),kz=kz.astype("f4"),ks=ks.astype("f4"),kv=kv.astype("f4"),par=par),f"est{TAG}.pkl")
