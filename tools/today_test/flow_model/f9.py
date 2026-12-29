"""the overview's table (2026-12-29): each river hidden, how far off is (a) today's page (natural-flows usual x its own blend of the map's gauges, todaylive PAR gp), (b) the new model, (c) with rain and melt, on days of low,
normal and high water (the gauge's own standing for the date: lowest quarter, middle half, highest quarter), creeks under 20 sq mi apart. The same days for all three: July-October (the page has no usual flow for other months), October 2019 - September 2024 (the rain)"""
import numpy as np,pandas as pd,os; TAG="_same" if os.environ.get("SAME")=="1" else ""; z=np.load(f"news{TAG}.npz"); e=pd.read_pickle(f"est{TAG}.pkl"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); D=z["D"]; g=G.iloc[D].reset_index(drop=True); cv=pd.read_pickle(f"cv{TAG}.pkl"); riv=cv["g"][D]; R=np.load(f"rainadd{TAG}.npz"); t0,t1=int(R["t0"]),int(R["t1"]); I=R["I"]
d=pd.date_range("2010-10-01",periods=z["Q"].shape[1]); Q,own,so,new,nf,sn=[z[k].astype(float) for k in ("Q","own","so","new","nf","sn")]; Z=Q-own; n=len(D); GP=(60.0,6.0*np.log(10),0.08,4.0); REACH=float(os.environ.get("REACH","60"))
xy=np.c_[g.lon*np.cos(np.radians(g.lat)),g.lat].astype(float)*69.0; la=np.log(g.km2.values); dist=np.hypot(xy[:,None,0]-xy[None,:,0],xy[:,None,1]-xy[None,:,1]); da=abs(la[:,None]-la[None]); C=np.exp(-dist/GP[0])*np.exp(-da/GP[1])+GP[3]; long=np.isfinite(Q).sum(1)>=3000; M=g["map"].values
w=slice(t0,t1); dd=d[w]; page=np.zeros((n,t1-t0)); lone=np.zeros(n,bool)
for i in range(n):      # simple kriging with a mean, as map_today.js krige() and near(): only this map's gauges, none of the river's
    k=np.flatnonzero((M==M[i])&long&(np.arange(n)!=i)&((riv!=riv[i])|(TAG=="_same"))); V=Z[k][:,w]; m=np.isfinite(V)
    if len(k)<3 or np.sort(dist[i,k])[2]>REACH: lone[i]=True; continue
    key=np.packbits(m,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for a in range(len(u)):
        t=np.flatnonzero(inv==a); j=np.flatnonzero(m[:,t[0]])
        if len(j)<3: continue
        kk=k[j]; W=np.linalg.solve(C[np.ix_(kk,kk)]+GP[2]*np.eye(len(j)),C[i,kk]); page[i,t]=W@V[np.ix_(j,t)]
print("gauges",n,"too few of the map's gauges in reach (the page then says as usual)",int(lone.sum()),pd.Series(M[lone]).value_counts().to_dict())
add=np.full((n,t1-t0),np.nan); add[I]=R["add"]; E={"page":(nf[:,w]+page),"model":new[:,w]+e["ks"][:,w]*sn[:,w],"rain":new[:,w]+(e["ks"][:,w]+add)*sn[:,w],"usual+page":new[:,w]+page}; T_=Q[:,w]; np.savez_compressed(f"page{TAG}.npz",page=page.astype("f4"),lone=lone); zz=Z[:,w]
hx=np.asarray((dd.month-1)*2+(dd.day>15)); hall=np.asarray((d.month-1)*2+(d.day>15)); cl=np.full(zz.shape,-1)
for h in range(24):     # the gauge's own quarters for the time of year, all its days since 2010
    k=np.isin(hall,[(h-1)%24,h,(h+1)%24]); lo,hi=np.nanpercentile(Q[:,k]-own[:,k],[25,75],axis=1); s=hx==h; v=zz[:,s]; cl[:,s]=np.where(np.isfinite(v),np.where(v<lo[:,None],0,np.where(v>hi[:,None],2,1)),-1)
su=np.isin(dd.month,[7,8,9,10]); ok=np.isfinite(T_)&np.isfinite(E["rain"]); sm=ok&su&np.isfinite(E["page"]); mi=g.km2.values/2.59; r=[]
def add_rows(season,mask,meths):
    for c,cn in ((0,"low"),(1,"normal"),(2,"high"),(None,"all")):
        for me in meths:
            for i in range(n):
                k=mask[i]&((cl[i]==c) if c is not None else True)
                if k.sum()>=20:
                    er=E[me][i,k]-T_[i,k]; a,b=np.exp(E[me][i,k]),np.exp(T_[i,k]); dry=(a<.1)&(b<.1); er=np.where(dry,0,er); r.append((season,M[i],mi[i],riv[i],g.site_no[i],cn,me,np.median(abs(er)),np.median(er),((abs(a/b-1)<=.25)|dry).mean(),((abs(a/b-1)<=.5)|dry).mean()))
E["ratio page"]=page+own[:,w]; E["ratio model"]=e["ks"][:,w]*sn[:,w]+own[:,w]; E["ratio rain"]=(e["ks"][:,w]+add)*sn[:,w]+own[:,w]; E["as usual"]=own[:,w]+0*T_      # the ratio to the usual alone (what the page shows and scores): the gauge's own usual in all, so only the news counts
add_rows("Jul-Oct ratio",ok&su,["as usual","ratio page","ratio model","ratio rain"]); add_rows("year ratio",ok,["as usual","ratio page","ratio model","ratio rain"])
add_rows("Jul-Oct",sm,["page","usual+page","model","rain"]); add_rows("year",ok,["usual+page","model","rain"])
r=pd.DataFrame(r,columns="season map sq_mi river site water method off lean in25 in50".split()); r.to_csv(f"byclass{TAG}.csv",index=False); r["size"]=np.where(r.sq_mi<20,"under 20","20 and over"); W=["low","normal","high","all"]; ME=["page","usual+page","model","rain"]
def tab(q,by,v): t=q.pivot_table(index=by,columns=["water","method"],values=v,aggfunc=(lambda x:np.exp(np.median(x))) if v=="off" else (lambda x:100*np.mean(x)),observed=True); return t.reindex(columns=[(a,b) for a in W for b in ME if (a,b) in t.columns]).round(2 if v=="off" else 0)
s=r[r.season=="Jul-Oct"]; print("gauges in the late-summer table",s.site.nunique(),"rivers",s.river.nunique())
for v,t in (("off","typical times off (the middle gauge)"),("in25","% of days within 25 %"),("in50","% of days within 50 %")):
    print("\nJuly-October,",t); print(pd.concat([tab(s.assign(k="all"),["k"],v),tab(s,["size"],v)]).to_string())
    for q in ("under 20","20 and over"): print(f"-- {q} sq mi, by map"); x=tab(s[s["size"]==q],["map"],v); x.insert(0,"gauges",s[s["size"]==q].groupby("map").site.nunique()); print(x.to_string())
y=r[r.season=="year"]; print("\nall year, times off"); print(pd.concat([tab(y.assign(k="all"),["k"],"off"),tab(y,["size"],"off")]).to_string()); print("all year, % within 25"); print(pd.concat([tab(y.assign(k="all"),["k"],"in25"),tab(y,["size"],"in25")]).to_string())
rng=np.random.default_rng(1)        # sure? rivers drawn again and again
for a,b in (("page","model"),("usual+page","model"),("model","rain")):
    for wa in W:
        p=s[s.water==wa].pivot_table(index=["river","site"],columns="method",values="in25"); q=(p[b]-p[a]).groupby("river").agg(["sum","size"]).values; x=[(lambda t:t[:,0].sum()/t[:,1].sum())(q[rng.integers(0,len(q),len(q))]) for _ in range(2000)]; print(f"{a} -> {b}, {wa}: days within 25 % {100*q[:,0].sum()/q[:,1].sum():+.1f} points (19 of 20: {100*np.percentile(x,2.5):+.1f} to {100*np.percentile(x,97.5):+.1f})")

ME=["as usual","ratio page","ratio model","ratio rain"]
for se in ("Jul-Oct ratio","year ratio"):
    q=r[r.season==se]
    for v in ("off","in25"): print("\n",se,"times off" if v=="off" else "% within 25 %",q.site.nunique()); print(pd.concat([tab(q.assign(k="all"),["k"],v),tab(q,["size"],v)]+([tab(q,["map"],v)] if se[0]=="J" else [])).to_string())
    for wa in W:
        p=q[q.water==wa].pivot_table(index=["river","site"],columns="method",values="in25"); k=(p["ratio model"]-p["ratio page"]).groupby("river").agg(["sum","size"]).values; x=[(lambda t:t[:,0].sum()/t[:,1].sum())(k[rng.integers(0,len(k),len(k))]) for _ in range(1000)]; print(wa,f"ratio, page -> model {100*k[:,0].sum()/k[:,1].sum():+.1f} (19 of 20: {100*np.percentile(x,2.5):+.1f} to {100*np.percentile(x,97.5):+.1f})")
