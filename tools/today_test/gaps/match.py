"""the stretches of a new map against the old one's, by place (never by number): points along each new stretch, the nearest old one within 25 m of about its drainage. match.py <map> <old root> <new root>
-> out/match_<map>.pkl: a row a new stretch: old (row, -1 none), share (of its points), mi, n, a, fs, fx of both"""
import sys, json, gc, numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import shape
m,ra,rb=sys.argv[1:4]
def load(r):
    s=open(f"{r}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; del s; F=D["streams"]["features"]+D["streams_lake"]["features"]
    g=gpd.GeoDataFrame([{k:f["properties"].get(k) for k in ("n","a","fs","ss","fx","fl","q","dq","g","k")} for f in F],geometry=[shape(f["geometry"]) for f in F],crs=4326).to_crs(5070); g["lake"]=[0]*len(D["streams"]["features"])+[1]*len(D["streams_lake"]["features"]); del D,F; gc.collect(); return g
a,b=load(ra),load(rb); b["mi"]=b.length/1609.344; a["mi"]=a.length/1609.344
pt=shapely.line_interpolate_point(np.repeat(b.geometry.values,5),np.tile([.1,.3,.5,.7,.9],len(b)),normalized=True); q=gpd.GeoDataFrame({"i":np.repeat(np.arange(len(b)),5)},geometry=pt,crs=5070)
j=gpd.sjoin(q.set_geometry(q.buffer(25)),a[["a","lake","geometry"]]); j["d"]=shapely.distance(q.geometry.values[j.index],a.geometry.values[j.index_right]); r=np.abs(np.log(j.a.clip(lower=.05)/b.a.values[j.i].clip(.05))); j=j[r<np.log(1.35)].sort_values("d"); j=j[~j.index.duplicated()]
c=j.groupby(["i","index_right"]).size().reset_index(name="k").sort_values("k",ascending=False).drop_duplicates("i").set_index("i")
b["old"]=c.index_right.reindex(range(len(b))).fillna(-1).astype(int).values; b["share"]=(c.k.reindex(range(len(b))).fillna(0)/5).values
for k in ("n","a","fs","ss","fx","fl","g","lake","q"): b[k+"0"]=np.where(b.old>=0,a[k].values[b.old],None)
b.drop(columns="geometry").to_pickle(f"out/match_{m}.pkl"); live=b[b.lake==0]
print("old",len(a),round(a.mi[a.lake==0].sum(),1),"mi; new",len(b),round(live.mi.sum(),1),"mi; matched",round(live.mi[live.old>=0].sum(),1),"mi, whole",round(live.mi[live.share>=.8].sum(),1)); print("new water without an old place",live[live.old<0].sort_values("mi",ascending=False)[["n","a","fs","mi"]].head(5).round(2).to_string())
u=set(b.old); o=a[(a.lake==0)&~a.index.isin(u)]; print("old stretches nothing new names",len(o),round(o.mi.sum(),1),"mi")
