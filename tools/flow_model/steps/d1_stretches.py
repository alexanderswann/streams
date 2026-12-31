"""every stretch of a map described the same way as the gauges -> out/s_<map>.npz. A creek without a segment of its own in the national data takes the land of the segment it flows into (found by walking down our own network). argv: maps"""
from features import *; import sys
SM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/sm10/"
def stretches(m):
    k=pd.read_pickle(f"{SM}x_{m}.pkl").reset_index(drop=True); a=streamcat("area_"+m); a=a[~a.index.duplicated()]; km=k.area.clip(lower=.03).astype(float).values; n=len(k); dn=k.down.values.astype(int); c=k.comid.values.astype(float); hop=np.zeros(n,int); j=np.arange(n); got=np.isfinite(c); cc=np.where(got,c,np.nan)
    for _ in range(400):      # down the network to the first stretch that has a segment
        need=~np.isfinite(cc); 
        if not need.any(): break
        nx=np.where(need&(j>=0),dn[np.maximum(j,0)],-1); j=np.where(need,nx,j); ok=need&(j>=0); 
        if not ok.any(): break
        cc[ok]=c[j[ok]]; hop[ok]+=1
    left=~np.isfinite(cc)      # an outlet without one: the nearest stretch that has
    if left.any(): from scipy.spatial import cKDTree; h=np.flatnonzero(np.isfinite(c)); p=np.c_[k.lon*.72,k.lat]; cc[left]=c[h[cKDTree(p[h]).query(p[left])[1]]]
    s=streamcat(m).reindex(cc); ar=a.reindex(cc); e=abs(np.log(ar.wsareasqkm.values/km)); own=np.isfinite(c)&(e<np.log(1.5)); how=np.where(e<np.log(1.5),0,np.where(km<1.5*np.maximum(ar.catareasqkm.values,1),1,2)); how=np.where(np.isfinite(e),how,2)
    ws=s[[x for x in s if x.endswith("ws")]].rename(columns=lambda x:x[:-2]); ct=s[[x[:-2]+"cat" for x in s if x.endswith("ws")]].rename(columns=lambda x:x[:-3]); q=ws.where(pd.Series(how==0,index=ws.index),ct.where(pd.Series(how==1,index=ws.index),ws))
    X=table(km,k.lat,k.lon,q); return k,km,cc,how,X
if __name__=="__main__":
    for m in sys.argv[1:] or MAPS:
        k,km,cc,how,X=stretches(m); print(m,len(k),"stretches | whole basin, segment's own land, neither",np.bincount(how,minlength=3),"| neither, by size",pd.Series(size(km[how==2])).value_counts().to_dict(),"| missing",X.isna().mean().sort_values().tail(2).round(3).to_dict())
        np.savez_compressed(f"out/s_{m}.npz",X=X.values.astype("f4"),names=np.array(list(X.columns),"U20"),km2=km,lat=k.lat.values.astype(float),lon=k.lon.values.astype(float),sid=np.array(k.sid.astype(str).tolist(),"U40"),down=k.down.values.astype(int),comid=cc,how=how)
