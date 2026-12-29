"""step 3: does the rain and snowmelt that fell here, against what fell at the gauges that give the news, tell more? Only the five years with rain at the gauges; what it is worth learned on other rivers -> printed"""
from uf import *; import os,glob; TAG="_same" if os.environ.get("SAME")=="1" else ""; z=dict(np.load(f"news{TAG}.npz")); e=pd.read_pickle(f"est{TAG}.pkl"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); D=z["D"]; g=G.iloc[D].reset_index(drop=True); cv=pd.read_pickle(f"cv{TAG}.pkl"); riv=cv["g"][D]; d=pd.date_range("2010-10-01",periods=z["Q"].shape[1]); t0=int(np.flatnonzero(d=="2019-10-01")[0]); t1=int(np.flatnonzero(d=="2024-09-30")[0])+1; dd=d[t0:t1]
has=np.array([os.path.exists(f"rain/{s}.csv") for s in g.site_no]); I=np.flatnonzero(has); print("gauges with rain",len(I)); T=t1-t0; L=np.zeros((len(I),T)); 
for a,i in enumerate(I):
    r=pd.read_csv(f"rain/{g.site_no[i]}.csv",parse_dates=["date"]).drop_duplicates("date").set_index("date").reindex(dd); p=pd.to_numeric(r["in"],errors="coerce").fillna(0).clip(lower=0).values*25.4; f=pd.to_numeric(r.f,errors="coerce").replace(-999,np.nan).interpolate().bfill().values; c=(f-32)/1.8-.0065*(g.be[i]-g.elev_m[i]); sw=0.
    for t in range(T):
        sn=p[t]*np.clip((1.5-c[t])/3,0,1); m=min(sw,max(c[t],0)*3.5) ; sw+=sn-m; L[a,t]=p[t]-sn+m      # water that reaches the ground: rain and melt, mm
def ema(x,k): o=np.zeros_like(x); s=np.zeros(len(x)); q=1-1/k; 
def ema(x,k):
    o=np.zeros_like(x); s=x[:,:60].mean(1)
    for t in range(x.shape[1]): s=s*(1-1/k)+x[:,t]/k; o[:,t]=s
    return o
KS=(1,3,10,30); hx=np.asarray((dd.month-1)*2+(dd.day>15)); W=[]
for k in KS:
    v=np.log(.3+(ema(L,k) if k>1 else L)); c=np.array([np.nanmean(v[:,np.isin(hx,[(h-2)%24,(h-1)%24,h,(h+1)%24,(h+2)%24])],1) for h in range(24)]).T; W.append(v-c[:,hx])      # against the same time of other years
xy=np.c_[g.lon*np.cos(np.radians(g.lat)),g.lat].astype(float)[I]*69; dist=np.hypot(xy[:,None,0]-xy[None,:,0],xy[:,None,1]-xy[None,:,1]); la=np.log(g.km2.values[I]); da=abs(la[:,None]-la[None]); r=riv[I]; Q=z["Q"].astype(float)[I][:,t0:t1]; own=z["own"][I][:,t0:t1]; sn=z["sn"][I][:,t0:t1].astype(float); so=z["so"][I][:,t0:t1]; ks=e["ks"][I][:,t0:t1].astype(float); Z=(Q-own)/so; par=e["par"]; diff=[]
for a in range(len(I)):      # the gauges' own rain, blended with the weights of the news (all reporting)
    c=np.exp(-dist[a]/par[0]-da[a]/par[2]); c[r==r[a]]=-1; c[a]=-1; k=np.argsort(-c)[:40]; k=k[c[k]>1e-6]; C=np.exp(-dist[np.ix_(k,k)]/par[0]-da[np.ix_(k,k)]/par[2])+par[1]*np.eye(len(k)); A=np.block([[C,np.ones((len(k),1))],[np.ones((1,len(k))),np.zeros((1,1))]]); w=np.linalg.solve(A,np.r_[c[k],1])[:-1]; diff.append([W[q][a]-w@W[q][k] for q in range(len(KS))])
X=np.array(diff).transpose(0,2,1); er=np.clip(Z-ks,-2.5,2.5); cold=(np.cos(2*np.pi*(dd.dayofyear.values-15)/365)); steep=np.log(g.km2.values[I])-5
def fx(a): b=X[a]; return np.c_[b,b*cold[:,None],b*steep[a],b*sn[a][:,None]]
rs=pd.Series(r).map({q:k%10 for k,q in enumerate(np.random.default_rng(2).permutation(np.unique(r)))}).values; add=np.zeros_like(er); FX=[fx(a) for a in range(len(I))]; sd=np.std(np.concatenate(FX),0); B=[]
for f in range(10):
    P=np.zeros((FX[0].shape[1],)*2); q=np.zeros(FX[0].shape[1])
    for a in np.flatnonzero(rs!=f): m=np.isfinite(er[a]); x=FX[a][m]/sd; P+=x.T@x/m.sum() if m.sum() else 0; q+=x.T@er[a][m]/m.sum() if m.sum() else 0
    b=np.linalg.solve(P+.5*np.eye(len(q)),q); B.append(b)
    for a in np.flatnonzero(rs==f): add[a]=FX[a]/sd@b
np.savez_compressed(f"rainadd{TAG}.npz",I=I,add=add.astype("f4"),t0=t0,t1=t1); print("weights (1, 3, 10, 30 days):",np.round(np.mean(B,0)[:4],2)); su=np.isin(dd.month,[7,8,9,10]); mi=g.km2.values[I]/2.59; cl=np.asarray(pd.cut(mi,[0,5,25,100,1e9],labels=["<5","5-25","25-100",">100"])); new=z["new"][I][:,t0:t1].astype(float)
def right(p,by): a,b=np.exp(p),np.exp(Q); return np.where(np.isfinite(p)&np.isfinite(Q),(abs(a/b-1)<=by)|((a<.1)&(b<.1)),np.nan)
rows={}
for nm,u,s in (("our usual",new,sn),("(own usual)",own,so)):
    for t,k in (("1+2",ks),("1+2+3",ks+add)):
        for by in (.25,.5): v=right(u+k*s,by); rows[(nm,t,by)]={**{f"summer {c}":100*np.nanmean(np.nanmean(v[cl==c][:,su],1)) for c in ["<5","5-25","25-100",">100"]},"summer all":100*np.nanmean(np.nanmean(v[:,su],1)),"year all":100*np.nanmean(np.nanmean(v,1))}
print(pd.DataFrame(rows).T.round(1).to_string()); wet=X[:,:,1]>.8; print("days when it rained here and not at the gauges' (top tenth):"); hi=np.quantile(X[:,:,1],.9)
for nm,k in (("wetter here",X[:,:,1]>=hi),("drier here",X[:,:,1]<=np.quantile(X[:,:,1],.1)),("alike",abs(X[:,:,1])<.3)): print(nm,"left over before",round(float(np.nanmean(abs(er[k]))),3),"after",round(float(np.nanmean(abs((er-add)[k]))),3),"lean",round(float(np.nanmean(er[k])),2),"->",round(float(np.nanmean((er-add)[k])),2))
