"""the new measured places on the country's river lines (NHDPlus V2, the nearest whose drainage agrees: flowlib.match_points' rule), with the descriptions we hold of that segment's basin; natural by the learning table's own word (b4: canals, paved land, dams' storage) -> out/w6.pkl"""
import sys; sys.path[:0]=["prod","code"]; import numpy as np,pandas as pd,geopandas as gpd,train; d=pd.read_pickle("out/w5_sites.pkl"); d=d[d.is_=="new"].reset_index(drop=True); O=[]
for m,q in d.groupby("map"):
    R=f"/Users/mac/Fishing/local/test5-{m}" if m in("central_vt","jackson","lexington_va") else "/Users/mac/Fishing"; v=gpd.read_file(f"{R}/data/raw/{m}/_shared/flow/nhdplus_v2.gpkg",columns=["comid","ftype","totdasqkm","divergence"]).to_crs(5070); v=v[v.ftype.isin(["StreamRiver","ArtificialPath","Connector"])&(v.divergence!=2)].drop_duplicates("comid"); p=gpd.GeoSeries(gpd.points_from_xy(q.lon,q.lat),crs=4326).to_crs(5070); t=v.sindex; g=v.geometry.values; a=v.totdasqkm.values; c=v.comid.values; o=[]
    for x,k in zip(p,q.area_km2):
        i=t.query(x.buffer(250),predicate="intersects"); r=k/np.maximum(a[i],1e-6); i=i[(r>=.3)&(r<=1.6)]
        if not len(i): o.append((np.nan,np.nan,np.nan)); continue
        ms=abs(np.log(k/a[i])); ds=g[i].distance(x) if hasattr(g[i],"distance") else np.array([y.distance(x) for y in g[i]]); j=np.argmin(np.round(ms,1)*1000+ds); o.append((c[i[j]],a[i[j]],ds[j]))
    q=q.copy(); q[["comid","seg_km2","off_m"]]=o; L=train.held("raw/keep",m); A=train.held("raw/keep",f"area_{m}"); q["held"]=q.comid.isin(L.index); W=L.reindex(q.comid)
    for k in ("pctimp2019ws","nabd_nrmstorws","canaldensws","pctcrop2019ws"): q[k]=W[k].values if k in W else np.nan
    q["ws"]=A.wsareasqkm.reindex(q.comid).values; q["cat"]=A.catareasqkm.reindex(q.comid).values; O.append(q); print(m,len(q),"on a line",q.comid.notna().sum(),"described",q.held.sum(),end="; ",flush=True)
d=pd.concat(O,ignore_index=True); P=train.held("raw/keep","lexington_va"); print("\n",[c for c in P.columns if "stor" in c or "canal" in c or "imp" in c]); print(d[["pctimp2019ws","nabd_nrmstorws","canaldensws"]].describe().round(3).to_string()); e=abs(np.log(d.ws/d.area_km2)); print("segment's basin fits",(e<np.log(1.5)).sum(),"own land small creek",((e>=np.log(1.5))&(d.area_km2<1.5*d.cat)).sum(),"of",len(d)); d.to_pickle("out/w6.pkl")
