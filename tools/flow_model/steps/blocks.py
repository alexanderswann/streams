"""where a place's water comes from: 24 points drawn from its basin by our own network (by the land each stretch adds) -> out/b_<map>.npz for the places in the box (rows of p.npz) ; for the covariance of basins, not of outlets"""
from common import *; import sys
SM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/sm10/"; K=24
def sampler(m):
    k=pd.read_pickle(f"{SM}x_{m}.pkl").reset_index(drop=True); a=k.area.clip(lower=.03).astype(float).values; dn=k.down.values.astype(int); n=len(k); loc=a.copy(); j=dn>=0; np.subtract.at(loc,dn[j],a[j]); loc=np.clip(loc,.01,None); up=[[] for _ in range(n)]; [up[dn[i]].append(i) for i in np.flatnonzero(j)]
    # reservoirs drawn on the way down: each stretch keeps K points of its basin, a point's chance its land
    rng=np.random.default_rng(0); W=loc.copy(); S=np.repeat(np.arange(n)[:,None],K,1); deg=np.bincount(dn[j],minlength=n); st=list(np.flatnonzero(deg==0))
    while st:
        i=st.pop(); d=dn[i]
        if d>=0:
            W[d]+=W[i]; take=rng.random(K)<W[i]/W[d]; S[d]=np.where(take,S[i],S[d]); deg[d]-=1
            if deg[d]==0: st.append(d)
    return k,S,np.c_[k.lat.values,k.lon.values].astype(float)
if __name__=="__main__":
    z=np.load("out/p.npz"); F=pd.read_csv(FM+"F.csv",dtype={"site_no":str},low_memory=False); H=pd.read_csv(FM+"hand.csv",dtype={"site":str},low_memory=False); sid=dict(zip(F["map"]+":"+F.site_no,F.sid))|dict(zip(H["map"]+":"+H.site,H.sid))
    for m in MAPS:
        k,S,ll=sampler(m); ix=pd.Series(np.arange(len(k)),index=k.sid); ix=ix[~ix.index.duplicated()]; rows=np.flatnonzero((z["d_"+m]<=0)&(z["map"]==m)); s=np.array([ix.get(sid.get(m+":"+z["site"][i],""),-1) for i in rows]); ok=s>=0; rows,s=rows[ok],s[ok]; np.savez_compressed(f"out/b_{m}.npz",rows=rows,stretch=s,lat=ll[S[s],0],lon=ll[S[s],1]); print(m,len(rows),"places on a stretch")
