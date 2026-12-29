"""the first table the overview asked for: by map and by creek size, days within 25 % and 50 %, every method on the same gauges and days (Oct 2019 - Sep 2024) -> regional-flow/table-by-map-and-size.csv"""
import numpy as np,pandas as pd,sys; O=[]
for TAG,test in (("","river hidden"),("_same","only the gauge hidden")):
    z=np.load(f"news{TAG}.npz"); e=pd.read_pickle(f"est{TAG}.pkl"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); g=G.iloc[z["D"]].reset_index(drop=True); R=np.load(f"rainadd{TAG}.npz"); w=slice(int(R["t0"]),int(R["t1"])); d=pd.date_range("2010-10-01",periods=z["Q"].shape[1])[w]; Q,new,nf,sn=[z[k][:,w].astype(float) for k in ("Q","new","nf","sn")]; P=np.load(f"page{TAG}.npz")["page"]; ks=e["ks"][:,w]
    M={"today's page":nf+P,"1: usual flow alone":new,"1 with today's page's news":new+P,"1+2":new+ks*sn,"1+2+3 (rain)":new+(ks+R["add"])*sn}; ok=np.isfinite(Q)&np.isfinite(M["1+2+3 (rain)"]); su=np.isin(d.month,[7,8,9,10])&ok&np.isfinite(M["today's page"]); mi=g.km2/2.59; cl=np.asarray(pd.cut(mi,[0,5,25,100,1e9],labels=["under 5","5-25","25-100","over 100"])); V={}
    for me,p in M.items():
        a,b=np.exp(p),np.exp(Q); 
        for by in (.25,.5):
            r=(abs(a/b-1)<=by)|((a<.1)&(b<.1)); f=lambda k:np.where(k.sum(1)>=60,(r&k).sum(1)/np.maximum(k.sum(1),1),np.nan); V[me,by]=(100*f(su),100*f(ok) if me!="today's page" else np.full(len(g),np.nan))
    for m in ["all maps","East","West"]+sorted(g["map"].unique()):
        W=g["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values; mk=np.ones(len(g),bool) if m=="all maps" else ~W if m=="East" else W if m=="West" else (g["map"]==m).values
        for s in ("all","under 5","5-25","25-100","over 100"):
            k=mk&((cl==s) if s!="all" else True)&np.isfinite(V["today's page",.25][0]); 
            if k.sum():
                for (me,by),(a,b) in V.items(): O.append((test,m,s,int(k.sum()),me,int(by*100),round(a[k].mean(),1),round(b[k].mean(),1) if np.isfinite(b[k]).any() else np.nan))
T=pd.DataFrame(O,columns="test map sq_mi gauges method within_pct july_october_days_pct all_year_days_pct".split()); T.to_csv(sys.argv[1]+"/table-by-map-and-size.csv",index=False)
q=T[T.test=="river hidden"]
for m in ("all maps","East","West"):
    x=q[(q["map"]==m)].assign(v=lambda t:t.july_october_days_pct.round().astype(int)); print(m); print(x.pivot_table(index="method",columns=["within_pct","sq_mi"],values="v",sort=False).astype(int).to_string()); print(x.drop_duplicates("sq_mi")[["sq_mi","gauges"]].T.to_string())
x=q[(q.sq_mi=="all")&(q.within_pct==25)]; print(x.pivot_table(index=["map","gauges"],columns="method",values="july_october_days_pct",sort=False).round(0).astype(int).to_string())
