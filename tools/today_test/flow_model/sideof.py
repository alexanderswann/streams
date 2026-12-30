"""a map's side arms -> side_<map>.csv, for lexflow2.py and pack4.py: python sideof.py <map's output folder> <out.csv> (the project's python). The side channels (05_score.py's side_of) and second outlets of lakes (side_lake), and the arms it doesn't mark: a
reach with the river's name that drains under a fifth of it (ARM) though both its ends lie within 300 m of the river itself, 700 m where the river drains 20 times as much (a head of the river touches it at one end only), beside rivers of RIVER sq mi or more (the smallest that is ever big water on Lexington's map: smaller creeks' heads lie as near). river_km2: what the river drains, with the water that comes in from outside the map's building area"""
import glob,sys,numpy as np,pandas as pd,pyogrio,shapely
ARM,NEAR,RIVER,FAR=5,300,26.7,(20,700); L=[]
for f in sorted(glob.glob(f"{sys.argv[1]}/*/streams_scored.gpkg")):
    L.append(pyogrio.read_dataframe(f,columns=[c for c in ("sid","name","side_of","side_lake","river_km2","area_km2") if c in pyogrio.read_info(f)["fields"]]).to_crs(5070))
s=pd.concat(L,ignore_index=True).drop_duplicates("sid").reset_index(drop=True); full=pd.read_csv(f"{sys.argv[1]}/stream_reaches_ranked.csv",usecols=["sid","area_full_km2"]).drop_duplicates("sid").set_index("sid").area_full_km2.reindex(s.sid).values; a=np.where(full>0,full,s.area_km2).astype(float); k=(s.side_of.notna()|(s.side_lake.notna() if "side_lake" in s else False)).values; print(len(s),"reaches,",int(k.sum()),"side channels or second outlets"); s["arm"]=False
nm=s["name"].fillna("").values; G=np.array([shapely.line_merge(v) for v in s.geometry.values],object); no=np.flatnonzero((nm=="")&(a>=RIVER*2.59))      # (a river's pieces without a name count too)
for n,i in s[~k&s["name"].notna()].groupby("name").groups.items():
    i=np.array(i); top=a[i].max()
    if top<RIVER*2.59: continue
    for j in i[a[i]*ARM<=top]:
        b=np.r_[i,no]; b=b[a[b]>=max(ARM*a[j],RIVER*2.59)]; c=shapely.get_coordinates(G[j])
        if not len(b) or not len(c): continue
        d=[np.where(shapely.distance(shapely.Point(e),G[b])<=np.where(a[b]>=FAR[0]*a[j],FAR[1],NEAR),1,0) for e in (c[0],c[-1])]
        if d[0].any() and d[1].any(): s.loc[j,"arm"]=True; s.loc[j,"river_km2"]=float(a[b[np.argmax(d[1]*a[b])]])
q=s[k|s.arm]; print("arms found by their shape:",int(s.arm.sum()),"mi",round(s.geometry.length[s.arm].sum()/1609,1)); t=pd.DataFrame(dict(sid=s.sid,name=s['name'],mi=s.geometry.length/1609,sq=a/2.59,river=s.river_km2/2.59)); print(t[s.arm].groupby("name").agg(n=("sid","size"),mi=("mi","sum"),sq=("sq","max"),river=("river","max")).sort_values("river",ascending=False).round(1).head(40).to_string()); q.drop(columns="geometry").to_csv(sys.argv[2],index=False)
