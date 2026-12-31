"""side arms that an earlier build of the map knew stay side arms: sidekeep.py <folder of the old map> <its side_<map>.csv> <new map's output folder> <new side_<map>.csv, added to in place>
sideof.py finds many an arm by the river's name; a build that no longer gives the arm that name (05_score.py's name_by) would let it speak as a tiny creek of its own, though how much of the river runs there isn't known. The same place: the arm's middle within 30 m, its own drainage within 1.5 times (or under half a sq mi both), under a fifth of the river's, not in a lake. And it takes the river's water: its head lies within 100 m of a stretch that drains five times as much and 10 sq mi or more, or its card's own late-summer flow is the river's (over RUNOFF cfs a sq mi). (On Vermont's new map 51 of 53 arms that only the old one named begin 360 to 11,000 ft away from any river: brooks of the flood plain with water of their own)"""
import sys,numpy as np,pandas as pd,geopandas as gpd,shapely; old,so,new,sn=sys.argv[1:5]
rd=lambda f,c:pd.read_csv(f"{f}/stream_reaches_ranked.csv",usecols=["sid","name","len_m","area_full_km2"]+c,low_memory=False).drop_duplicates("sid").set_index("sid"); a,b=rd(old,[]),rd(new,["in_lake","low_cfs"]); RUNOFF=20; g=lambda f,r:gpd.read_file(f"{f}/streams_drawn.gpkg").to_crs(5070).drop_duplicates("sid").set_index("sid").geometry.reindex(r.index).values
S,N=pd.read_csv(so,low_memory=False).drop_duplicates("sid").set_index("sid"),pd.read_csv(sn,low_memory=False); s=[k for k in S.index if k in a.index]; A,B=g(old,a.loc[s]),g(new,b); i,j=shapely.STRtree(B).query(shapely.line_interpolate_point(A,.5,normalized=True),predicate="dwithin",distance=30)
x,y=a.loc[s].area_full_km2.values[i],b.area_full_km2.values[j]; riv=S.river_km2.reindex(s).values[i]; k=((abs(np.log(np.maximum(x,.01)/np.maximum(y,.01)))<np.log(1.5))|((x<1.3)&(y<1.3)))&~(5*y>riv)&~b.in_lake.fillna(False).astype(bool).values[j]; have=set(N.sid); L={}; ab=b.area_full_km2.values; bg=np.flatnonzero(ab>=25.9); T=shapely.STRtree(B[bg]); own=0
def river(v):      # takes the river's water?
    if b.low_cfs.iloc[v]>RUNOFF*max(ab[v]/2.59,.05): return True
    c=shapely.get_coordinates(shapely.line_merge(B[v])); q=bg[T.query(shapely.Point(c[0]),predicate="dwithin",distance=100)] if len(c) else []; return any(ab[k]>=5*ab[v] and k!=v for k in q)
for u,v in zip(i[k],j[k]):
    t=b.index[v]
    if t in have: continue
    if not river(v): own+=1; continue
    L[t]=dict(sid=t,name=S["name"].get(s[u]),river_km2=S.river_km2.get(s[u]),arm=True)
print("arms of the old map",len(s),"| with the same place in the new one",len(set(i[k])),"| known there already",len({s[u] for u,v in zip(i[k],j[k]) if b.index[v] in have}),"| now a creek with its own water",own,"| kept",len(L),"stretches,",round(b.len_m.reindex(list(L)).sum()/1609,1),"mi:",pd.Series([str(v["name"]) for v in L.values()]).value_counts().head(8).to_dict()); pd.concat([N,pd.DataFrame(list(L.values()))],ignore_index=True).to_csv(sn,index=False)
