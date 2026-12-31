"""visits far over what the model expects that day: a second hill near 28 or 35 times would be a wrong unit"""
import pickle,numpy as np,pandas as pd; O=pickle.load(open("out/w8v.pkl","rb")); L=[]
for o in O:
    m=np.asarray(o["y"],float)[12:20].min()+np.log(o["km2"])
    for q,x,N,d in zip(o["q"],o["x"],o["N"],o["day"]): L.append((o["site"],o["name"],o["map"],o["km2"]/2.59,q-m-x,q,x,N,d))
d=pd.DataFrame(L,columns="site name map sq r q x N day".split()); d["year"]=(pd.Timestamp("1950-01-01")+pd.to_timedelta(d.day,"D")).dt.year; d=d[np.isfinite(d.r)]
h=np.histogram(d.r,np.arange(-4,6.1,.5)); print("ln(found / expected that day):"," ".join(f"{a:.1f}:{b}" for a,b in zip(h[1],h[0])))
b=d[(d.r>2.6)&(d.q>0)]; g=b.groupby(["map",(b.year//10*10)]).size().unstack(fill_value=0); print(g.to_string()); s=b.groupby(["site","name","map"]).agg(n=("r","size"),mid=("r","median"),y0=("year","min"),y1=("year","max"),sq=("sq","first")).reset_index(); al=d.groupby("site").size(); s["of"]=al.reindex(s.site).values; s=s.sort_values("n",ascending=False); print(len(s),"places"); print(s[(s.n>=2)].head(40).to_string())
