"""canals that bring water into a stretch which goes by a gauge standing above their mouth: canals.py <map> <root>  (NHD canals and ditches, 336: their downstream end within 40 m of a stretch with a gauge, the gauge farther up the same creek)"""
import sys, json, glob, numpy as np, geopandas as gpd, pandas as pd, shapely
from shapely.geometry import shape, Point
m,root=sys.argv[1:3]; s=open(f"{root}/output/{m}/map3d_data.js").read(); F=json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]; L={r[0]:r for r in json.load(open(f"packs/{m}_lbl.json"))["gauge_list"]}
I=[i for i,f in enumerate(F) if f["properties"].get("g")]; S=gpd.GeoDataFrame({"i":I,"g":[F[i]["properties"]["g"] for i in I],"n":[F[i]["properties"].get("n") for i in I],"a":[F[i]["properties"]["a"] for i in I]},geometry=[shape(F[i]["geometry"]) for i in I],crs=4326).to_crs(5070)
C=[]
for p in sorted(glob.glob(f"/Users/mac/Fishing/data/raw/{m}/*/nhd_flowlines.gpkg")):
    d=gpd.read_file(p); d=d[d.ftype.astype(str).isin(["336","CanalDitch"])]; C.append(d[["gnis_name","geometry"]].to_crs(5070))
C=pd.concat(C,ignore_index=True).drop_duplicates(subset="geometry"); lin=[g.geoms[0] if g.geom_type.startswith("Multi") else g for g in C.geometry]; E=gpd.GeoDataFrame({"c":C.gnis_name.values},geometry=[Point(g.coords[-1]) for g in lin],crs=5070); a={tuple(np.round(g.coords[0][:2],0)) for g in lin}; E=E[[tuple(np.round(l.coords[-1][:2],0)) not in a for l in lin]]
j=gpd.sjoin(E.set_geometry(E.buffer(40)),S); print(m,"canals",len(C),"| ends on a stretch with a gauge:",len(j))
for _,r in j.iterrows():
    st=S.geometry[r.index_right]; st=shapely.line_merge(st); e=E.geometry[r.name]; q=L.get(r.g); 
    if q is None: continue
    gp=gpd.GeoSeries([Point(q[3],q[2])],crs=4326).to_crs(5070)[0]; x,y=(shapely.line_locate_point(st,p,normalized=True) for p in (gp,e)); w=gpd.GeoSeries([e],crs=5070).to_crs(4326)[0]
    print(f"  {r.n} stretch {r.i}, {st.length/1609:.1f} mi, gauge {r.g} {q[1][:46]}: gauge at {x:.2f} of it ({gp.distance(st)/1609:.2f} mi off), canal ends at {y:.2f}", "BELOW THE GAUGE" if y>x+.02 else "above", f"({w.y:.4f},{w.x:.4f})")
