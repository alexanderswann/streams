"""the table: days within 25 % and 50 % of the real flow, each river hidden, by creek size and by map"""
import numpy as np,pandas as pd,sys; import os; TAG="_same" if os.environ.get("SAME")=="1" else ""; z=np.load(f"news{TAG}.npz"); e=pd.read_pickle(f"est{TAG}.pkl"); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); D=z["D"]; g=G.iloc[D].reset_index(drop=True); d=pd.date_range("2010-10-01",periods=z["Q"].shape[1]); su=np.isin(d.month,[7,8,9,10]); Q=z["Q"].astype(float)
M={"today's page":z["nf"]+e["ne"],"step 1 alone":z["new"],"step 1, news as today":z["new"]+e["ne"],"steps 1+2":z["new"]+e["kz"],"steps 1+2, swing":z["new"]+e["ks"]*z["sn"],"(own usual, news as today)":z["own"]+e["ne"],"(own usual, kriged)":z["own"]+e["ks"]*z["so"]}
def right(p,t,by): a,b=np.exp(p),np.exp(t); return np.where(np.isfinite(p)&np.isfinite(t),(abs(a/b-1)<=by)|((a<.1)&(b<.1)),np.nan)
T=[]
for n,p in M.items():
    for by in (.25,.5):
        r=right(p,Q,by); T.append(pd.DataFrame(dict(m=g["map"],mi=g.km2/2.59,method=n,by=by,summer=np.nanmean(r[:,su],1),year=np.nanmean(r,1) if n!="today's page" else np.nan)))
T=pd.concat(T); _h=set(np.flatnonzero(np.isfinite(z["nf"][:,su]).any(1)&np.isfinite(Q[:,su]).any(1))); T["i"]=np.tile(np.arange(len(g)),len(M)*2); T.loc[~T.i.isin(_h),"summer"]=np.nan;      # late summer: only the gauges every method has a figure for
print("gauges with a late-summer figure in every method",len(_h)); T["size"]=pd.cut(T.mi,[0,5,25,100,1e9],labels=["<5","5-25","25-100",">100"]); T.to_csv(f"T{TAG}.csv",index=False); o=list(M)
f=lambda s,c,by:(100*T[T.by==by].pivot_table(index="method",columns=c,values=s,aggfunc="mean",observed=True)).round(0).loc[[k for k in o if k in T[T[s].notna()].method.unique()]]
print("gauges",len(g),g.groupby("map").size().to_dict()); print(T[(T.method==o[1])&(T.by==.25)].groupby("size",observed=True).size().to_dict())
for s in ("summer","year"):
    for by in (.25,.5): t=f(s,"size",by); t["all"]=(100*T[T.by==by].groupby("method")[s].mean()).round(0); print("\n",s,"days within",int(by*100),"%, mean over gauges"); print(t.to_string())
print("\nsummer, within 25 %, by map"); print(f("summer","m",.25).T.to_string()); print("\nsummer, within 50 %, by map"); print(f("summer","m",.5).T.to_string())
