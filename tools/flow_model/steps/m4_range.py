"""how far off a day's figure may be: from every open gauge (river hidden) and the days somebody came by and measured. The miss grows with the like places' own disagreement, falls with size; low water and high water apart -> out/m4.json: range[class of sureness][size][season][water][low, high] and the edges of the classes"""
import os,sys,json; os.environ["WIN"]=os.environ.get("WIN",""); sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import pandas as pd
m3=np.load("out/m3.npz"); K,QQ=m3["K"],m3["Q"]; sp=QQ[:,1]-QQ[:,0]; use=live&opn; G=np.flatnonzero(opn&np.isfinite(K[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); rg=np.random.default_rng(0); O=[]
N=np.array(Parallel(4)(delayed(news)(i,use) for i in G)); print(len(G),"gauges")
for a,i in enumerate(G):
    e=Q[i]-(onday(K[rows[i]][None])[0]+la[rows[i]]+N[a]); t=np.flatnonzero(np.isfinite(e)); t=rg.choice(t,min(700,len(t)),replace=False); O.append(pd.DataFrame(dict(i=rows[i],riv=r[rows[i]],mi=z["km2"][rows[i]]/2.59,sp=sp[rows[i]],mo=mo[t],nw=N[a][t],e=e[t],src="gauge")))
v=pd.read_csv("out/e8_all.csv") if os.path.exists("out/e8_all.csv") else None
if v is not None: O.append(pd.DataFrame(dict(i=v.i,riv=v.riv,mi=v.mi2,sp=sp[v.i],mo=v.mo,nw=v.nw,e=v.o-v.new,src="visit")))
D=pd.concat(O,ignore_index=True).dropna(); D["map"]=z["map"][D.i]; D["sea"]=D.mo.map({**{m:0 for m in(1,2,3)},**{m:1 for m in(4,5,6)},**{m:2 for m in(7,8,9,10)},**{m:3 for m in(11,12)}}); D["w"]=1/D.groupby("i").e.transform("size"); D.to_pickle("out/m4_days.pkl"); print(D.groupby(["src"]).i.nunique().to_dict())
