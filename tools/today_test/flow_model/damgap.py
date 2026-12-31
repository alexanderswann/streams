"""no gap in the mark "below a dam": damgap.py <map> <map's output folder> <folder with its table, changed in place>
The mark comes from the national river lines; a stretch without a line of its own there has none, and in the middle of a dam's reach the card then gave an estimate (Lamoille River below Morrisville, 0.25 mi; Indian Brook 1.6 mi, 2026-12-30), though below a dam without a live gauge the flow isn't known. Stretches of up to 3 miles in all (by length: a new build cuts the lines elsewhere) between two marked ones of the same river (each 0.8 times the next one's drainage or more) get it too; not where a natural gauge stands on it (F.csv)"""
import sys,gzip,base64,io,os,numpy as np,pandas as pd,geopandas as gpd,shapely; m,R,O=sys.argv[1:4]; p=f"{O}/{m}_flow.csv.gz.b64"; b=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(p).read()))),dtype={"g":str})
for k in ("q","m"): b[k]=b[k].astype("Int64")
r=pd.read_csv(f"{R}/stream_reaches_ranked.csv",usecols=["sid","name","len_m","area_full_km2"],low_memory=False).drop_duplicates("sid").set_index("sid").reindex(b.sid); G=gpd.read_file(f"{R}/streams_drawn.gpkg").to_crs(5070).drop_duplicates("sid").set_index("sid").geometry.reindex(b.sid).values; a=r.area_full_km2.values; w=b.w.fillna("").values.astype(object); mi=r.len_m.fillna(0).values/1609.344; E=[shapely.get_coordinates(shapely.line_merge(v)) if v is not None else np.zeros((0,2)) for v in G]; ok=np.array([len(e)>1 for e in E])
f=next((x for x in (f"{O}/../F.csv","F.csv") if os.path.exists(x)),None); F=pd.read_csv(f,dtype={"site_no":str},low_memory=False); own=b.sid.isin(F[(F["map"]==m)&(F.yrs>=3)].sid).values
A,Z=(shapely.points([e[z] if len(e) else (0,0) for e in E]) for z in (0,-1)); i,j=shapely.STRtree(A).query(Z,predicate="dwithin",distance=15); k=(i!=j)&ok[i]&ok[j]&(a[j]>=.98*a[i]); dn={}
for u,v in zip(i[k],j[k]):
    if u not in dn or a[v]<a[dn[u]]: dn[u]=v
fill=set()
for u in np.flatnonzero((w=="d")&ok):
    run=[]; v=dn.get(u); q=u
    while v is not None and w[v]=="" and not own[v] and mi[run].sum()+mi[v]<=3 and a[q]>=.8*a[v]: run.append(v); q=v; v=dn.get(v)
    if run and v is not None and w[v]=="d" and a[q]>=.8*a[v]: fill|=set(run)
L=sorted(fill); b.loc[L,"x"]=1; b.loc[L,"w"]="d"; n=r["name"].iloc[L]; free=b.g.iloc[L].isna().values
print(f"{m}: gaps in a dam's reach closed: {len(L)} stretches, {r.len_m.iloc[L].sum()/1609:.1f} mi; {int(free.sum())} without a gauge on the river, {r.len_m.iloc[L][free].sum()/1609:.1f} mi: {n[free].value_counts().to_dict()}")
e=base64.b64encode(gzip.compress(b.to_csv(index=False).encode(),9,mtime=1)).decode(); open(p,"w").write("\n".join(e[i:i+100] for i in range(0,len(e),100))+"\n")
