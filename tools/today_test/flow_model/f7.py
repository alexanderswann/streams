"""step 4: how sure. The low and the high end of the real flow over the estimate (8 days in 10 inside), learned on other rivers from what is known beforehand: size, usual flow, swing, how well the gauges around tell it, how far the nearest is, season, the news itself -> rng.pkl; checked on hidden rivers"""
from uf import *; import os; from sklearn.ensemble import HistGradientBoostingRegressor as HB
TAG="_same" if os.environ.get("SAME")=="1" else ""; z=dict(np.load(f"news{TAG}.npz")); e=pd.read_pickle(f"est{TAG}.pkl"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); D=z["D"]; g=G.iloc[D].reset_index(drop=True); cv=pd.read_pickle(f"cv{TAG}.pkl"); riv=cv["g"][D]; d=pd.date_range("2010-10-01",periods=z["Q"].shape[1]); Q=z["Q"].astype(float); ks,kv,sn=e["ks"].astype(float),e["kv"].astype(float),z["sn"].astype(float); est=z["new"]+ks*sn; err=np.log(np.maximum(np.exp(Q),.05))-np.log(np.maximum(np.exp(est),.05))
xy=np.c_[g.lon*np.cos(np.radians(g.lat)),g.lat].astype(float)*69; dist=np.hypot(xy[:,None,0]-xy[None,:,0],xy[:,None,1]-xy[None,:,1]); dist[riv[:,None]==riv[None]]=999; dn=dist.min(1); d5=np.sort(dist,1)[:,4]; W=g["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values; n,T=Q.shape; doy=d.dayofyear.values
def F(i,t): return np.c_[np.log(g.km2.values[i]),z["new"][i,t],z["new"][i,t]-np.log(g.km2.values[i]),sn[i,t],kv[i,t],dn[i],d5[i],np.cos(2*np.pi*doy[t]/365),np.sin(2*np.pi*doy[t]/365),ks[i,t],abs(ks[i,t]),W[i],g.elev_m.values[i],np.log(g.precip.values[i]) if "precip" in g else 0*i,g.carb_ws.fillna(0).values[i],g.volk.values[i]]
rng=np.random.default_rng(5); rs=pd.Series(riv).map({r:k%10 for k,r in enumerate(rng.permutation(np.unique(riv)))}).values; LO=np.full(Q.shape,np.nan,"f4"); HI=LO.copy()
def samp(I,m):
    i=np.repeat(I,m); t=rng.integers(0,T,len(i)); k=np.isfinite(err[i,t]); return i[k],t[k]
def one(f):
    tr=np.flatnonzero(rs!=f); r2=pd.Series(riv[tr]).map({r:k%5 for k,r in enumerate(np.unique(riv[tr]))}).values; a,c=tr[r2!=0],tr[r2==0]; i,t=samp(a,300); X=F(i,t); M=[HB(loss="quantile",quantile=q,max_iter=150,max_leaf_nodes=12,min_samples_leaf=300,learning_rate=.06,l2_regularization=5).fit(X,err[i,t]) for q in (.1,.5,.9)]
    j,s=samp(c,200); Z=F(j,s); lo,md,hi=[m.predict(Z) for m in M]; q=np.maximum((lo-err[j,s])/np.maximum(md-lo,.05),(err[j,s]-hi)/np.maximum(hi-md,.05)); k={v:float(np.quantile(q[W[j]==v],.8)) for v in (False,True)}      # apart for the dry West and the East: stretched or drawn in on rivers it did not learn from
    o=[]
    for i_ in np.flatnonzero(rs==f): t_=np.arange(T); P=F(np.full(T,i_),t_); lo,md,hi=[m.predict(P) for m in M]; o.append((i_,lo-k[W[i_]]*np.maximum(md-lo,.05),hi+k[W[i_]]*np.maximum(hi-md,.05)))
    return o,k
R=Parallel(4)(delayed(one)(f) for f in range(10)); print("stretch",[tuple(round(v,2) for v in k.values()) for _,k in R])
for o,_ in R:
    for i,a,b in o: LO[i],HI[i]=a,b
pd.to_pickle(dict(lo=LO,hi=HI),f"rng{TAG}.pkl"); ok=np.isfinite(err)&np.isfinite(LO); ins=np.where(ok,(err>=LO)&(err<=HI),np.nan); wd=HI-LO; cl=pd.cut(g.km2/2.59,[0,5,25,100,1e9],labels=["<5","5-25","25-100",">100"]); su=np.isin(d.month,[7,8,9,10]); C=lambda k,s=slice(None):round(100*float(np.nanmean(np.nanmean(ins[k][:,s],1))))
w=lambda k,s=slice(None):f"x{np.exp(np.nanmedian(LO[k][:,s])):.2f}-{np.exp(np.nanmedian(HI[k][:,s])):.2f}"
print("all year",C(slice(None)),"late summer",C(slice(None),su)); print(pd.DataFrame({c:dict(gauges=int((cl==c).sum()),inside=C((cl==c).values),inside_summer=C((cl==c).values,su),range=w((cl==c).values),range_summer=w((cl==c).values,su)) for c in cl.cat.categories}).to_string())
print(pd.DataFrame({m:dict(gauges=int((g["map"]==m).sum()),inside=C((g["map"]==m).values),inside_summer=C((g["map"]==m).values,su),range_summer=w((g["map"]==m).values,su)) for m in g["map"].unique()}).T.to_string()); dq=pd.cut(dn,[0,8,15,30,999]); print(pd.DataFrame({str(c):dict(gauges=int((dq==c).sum()),inside=C(np.asarray(dq==c)),range=w(np.asarray(dq==c))) for c in dq.categories}).to_string()); mo=d.month.values; print("by month",{m:round(100*float(np.nanmean(ins[:,mo==m]))) for m in range(1,13)})
