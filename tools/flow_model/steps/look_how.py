import sys; sys.path.insert(0,"code"); from features import *
z=dict(np.load("out/p.npz")); g=z["gauge"]; op=~z["closed"]; how=z["how"]; own=np.isfinite(z["low"])
a=pd.concat([pd.read_pickle(f) for f in glob.glob("raw/sc/area_*.pkl")]).drop_duplicates("comid").set_index("comid"); G=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site"); H=pd.read_csv(FM+"hand.csv",dtype={"site":str},low_memory=False).drop_duplicates("site").set_index("site")
com=np.array([G.comid.get(s,np.nan) if q else H.comid.get(s,np.nan) for s,q in zip(z["site"],g)]); ar=a.reindex(com); e=np.log(ar.wsareasqkm.values/z["km2"])
for t,v in (("gauges",g&own),("gauges without our record",g&~own),("hand",~g)): v=v&(how==2); print(t,v.sum(),"no size",np.isnan(e[v]).sum(),"segment bigger",(e[v]>0).sum(),"smaller",(e[v]<0).sum())
at={}
for m in MAPS:
    b=np.load(f"out/b_{m}.npz"); 
    for i,j in zip(b["rows"],b["stretch"]): at[i]=(m,j)
for m in MAPS:
    v=op&(z["d_"+m]<=0)&own; k=[i in at for i in np.flatnonzero(v)]; print(m,"open places in the box",v.sum(),"with a stretch",sum(k),"| wrong segment",(v&(how==2)).sum(),"gauges",(v&(how==2)&g).sum())
    s=dict(np.load(f"out/s_{m}.npz")); 
    for i in np.flatnonzero(v&(how==2)&g): print("  ",z["site"][i],z["name"][i],round(z["km2"][i]/2.59,1),"segment",round(ar.wsareasqkm.values[i]/2.59,1),"own land",round(ar.catareasqkm.values[i]/2.59,1),"stretch",round(s["km2"][at[i][1]]/2.59,1) if i in at else None)
    print("   ","sizes on the map over sizes of the place:",np.round(np.percentile([s["km2"][at[i][1]]/z["km2"][i] for i in np.flatnonzero(v) if i in at],[2,10,50,90,98]),2))
i=list(z["site"]).index("13047800"); print(z["name"][i],z["lat"][i],z["lon"][i],z["km2"][i],how[i],com[i],ar.iloc[i].to_dict())
