"""T16b (closed gauges too): below 10 to 30 days of storage, on all maps held: each gauge hidden with its whole river (NHD's main path), estimated from the gauges under 30 days the page's way (krige() in map_today.js), 200 days since 2020.
t16.py <map>... -> out/t16_<map>.pkl (one row a gauge and day), out/t16g_<map>.csv (the gauges, their storage, dams above by purpose)"""
import sys, numpy as np, pandas as pd, geopandas as gpd, os
sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/scripts"); import todaylive as tl
tl.MIN_DAYS=1500; P=tl.PAR; I50=tl.PC.index(50); rng=np.random.default_rng(17)
def miles(a,b,c,d): return np.hypot((a-c)*69.0,(b-d)*69.0*np.cos(np.radians((a+c)/2)))
L=lambda t,v: np.interp(v,[a for a,_ in t],[b for _,b in t])
for m in sys.argv[1:]:
    F=f"/Users/mac/Fishing/data/raw/{m}/_shared/flow"; O=f"/Users/mac/Fishing/output/{m}/context/nid_dams.gpkg"
    held,v=tl.held_back(F,O,f"/Users/mac/Fishing/data/derived/{m}/_shared/lakes.gpkg"); v=v.reset_index(drop=True); at={h:i for i,h in enumerate(v.hydroseq)}
    dn=np.array([at.get(h,-1) for h in v.dnhydroseq]); A=v.totdasqkm.values; best=np.full(len(v),-1)          # the main path: at each junction the bigger line goes on
    for i in np.argsort(A):
        if dn[i]>=0: best[dn[i]]=i
    riv=np.full(len(v),-1)
    for i in np.argsort(v.hydroseq.values): riv[i]=riv[dn[i]] if dn[i]>=0 and best[dn[i]]==i else i
    d_=gpd.read_file(O).to_crs(5070); d_["st"]=pd.to_numeric(d_.NORMAL_STORAGE,errors="coerce").fillna(0); pj=gpd.sjoin(gpd.GeoDataFrame(d_[["st","PURPOSES","NAME"]],geometry=d_.buffer(250),crs=5070),gpd.GeoDataFrame({"k":np.arange(len(v)),"t":A},geometry=v.geometry,crs=5070)).sort_values("t").groupby(level=0).tail(1)
    big={}
    s=gpd.read_file(f"{F}/gauge_sites.gpkg").drop_duplicates("site_no"); ll=s.geometry; s["y"],s["x"]=ll.y,ll.x; s=s.to_crs(5070); s["km2"]=pd.to_numeric(s.drain_area_va,errors="coerce")*2.589988
    j=gpd.sjoin(gpd.GeoDataFrame(s[["site_no","station_nm","km2","y","x"]],geometry=s.buffer(600),crs=5070),gpd.GeoDataFrame({"k":np.arange(len(v)),"tot":A,"days":v.days.values},geometry=v.geometry,crs=5070)); j["o"]=np.abs(np.log(j.tot.clip(lower=.05)/j.km2.clip(lower=.05))); j=j[j.o<.5].sort_values("o").drop_duplicates("site_no").set_index("site_no")
    q=pd.read_csv(f"{F}/gauges_daily.csv.gz",dtype={"site_no":str}); q=q[q.site_no.isin(j.index)&q.cfs.notna()&(q.cfs>=0)]; live=q[q.date>="1991-01-01"].groupby("site_no").size(); q=q[q.site_no.isin(live[live>=1500].index)]
    U=tl.usual_flow(q,set(q.site_no)); S=[g for g in j.index if g in U]; j=j.loc[S]
    # the dams above each gauge: the storage of each, walked down
    for t,r in pj.iterrows():
        k=int(r.k); n=0
        while k>=0 and n<20000:
            big.setdefault(k,[]).append((r.st,str(r.PURPOSES),str(r.NAME))); k=dn[k]; n+=1
    def top(k): z=sorted(big.get(int(k),[]),key=lambda t:-t[0]); return (z[0][2],z[0][1],round(z[0][0]/max(sum(t[0] for t in z),1),2),len(z)) if z else ("","",0,0)
    j[["dam","purpose","part","dams"]]=[top(k) for k in j.k]; j["riv"]=riv[j.k.values]; j["a"]=np.log10(j.km2); j["sq"]=j.km2*.386102
    w=q[q.date>="1991-01-01"].pivot_table(index="date",columns="site_no",values="cfs").reindex(columns=S); days=sorted(rng.choice(len(w),min(600,len(w)),replace=False)); Y,X_,AA=j.y.values,j.x.values,j.a.values; D=miles(Y[:,None],X_[:,None],Y[None],X_[None]); C=np.exp(-D/P["gp"][0])*np.exp(-np.abs(AA[:,None]-AA[None])/P["gp"][1])+P["gp"][3]; np.fill_diagonal(C,1+P["gp"][3]+P["gp"][2]); C0=np.exp(-D/P["gp"][0])*np.exp(-np.abs(AA[:,None]-AA[None])/P["gp"][1])+P["gp"][3]
    yr=np.array([U[g][0] for g in S]); u50=np.array([U[g][1][:,I50] for g in S]); rr=j.riv.values; free=j.days.values<30; R=[]
    for t in days:
        dt=pd.Timestamp(w.index[t]); h=(2*(dt.month-1)+(dt.day-8)/15)%24; i=int(np.floor(h)); f=h-i; us=u50[:,i%24]*(1-f)+u50[:,(i+1)%24]*f; c=w.iloc[t].values; r=np.log10(np.clip(c,.01,None))-us; ok=np.isfinite(r)
        for g in np.where(ok)[0]:
            b=np.where(ok&free&(rr!=rr[g])&(np.arange(len(S))!=g))[0]
            if len(b)<3 or np.sort(D[g,b])[2]>P["reach"]: continue
            R.append((m,S[g],str(dt.date()),r[g],float(C0[g,b]@np.linalg.solve(C[np.ix_(b,b)],r[b])),us[g]-yr[g]))
    e=pd.DataFrame(R,columns="map s day r er ly".split())
    def mark(r): return 100*L(P["low"],10**(r+np.maximum(e.ly,0)/2*(r<0)))*np.minimum(L(P["high"],10**r),L(P["big"],10**(r+e.ly)))
    k=mark(e.r); e["em"]=np.abs(mark(e.er)-k); e["um"]=np.abs(mark(e.r*0)-k); e.to_pickle(f"out/t16b_{m}.pkl"); j.drop(columns="geometry").to_csv(f"out/t16bg_{m}.csv"); print(m,"gauges",len(S),"| with 10-30 days",int(((j.days>=10)&(j.days<30)).sum()),"| rows",len(e),flush=True)
