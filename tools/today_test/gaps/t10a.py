"""T10: Wyoming's hand readings of water temperature put on the map's stretches -> out/t10_read.csv (.venv python)"""
import pandas as pd, numpy as np, geopandas as gpd, glob
C="/Users/mac/Fishing/data/raw/jackson/_shared/cache/"; u=["ActivityStartDate","ActivityStartTime/Time","MonitoringLocationIdentifier","ResultMeasureValue","ResultMeasure/MeasureUnitCode"]
T=[]
for f in ("wqp_result_temp.csv","wqp_result_temp_older.csv"):
    t=pd.read_csv(C+f,usecols=u,dtype=str)[u]; t.columns=["date","time","site","v","unit"]; T.append(t)
t=pd.concat(T).drop_duplicates(); t["v"]=pd.to_numeric(t.v,errors="coerce"); t["F"]=np.where(t.unit.str.contains("F",na=False),t.v,t.v*9/5+32); t=t[(t.F>31)&(t.F<95)]
s=pd.concat([pd.read_csv(f,dtype={"MonitoringLocationIdentifier":str}) for f in glob.glob(C+"wqp_station_temp*.csv")]).drop_duplicates("MonitoringLocationIdentifier")
s=s[s.MonitoringLocationTypeName.str.contains("Stream|River",na=False)].set_index("MonitoringLocationIdentifier"); print("readings",len(t),"stations",len(s),t.date.min(),t.date.max())
P=pd.read_pickle("packs/jackson.pkl").reset_index(drop=True); import json
x=open("/Users/mac/Fishing/local/test3-jackson/output/jackson/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(x,x.index("{"))[0]; G=gpd.GeoDataFrame.from_features(D["streams"]["features"],crs=4326)[["n","a","geometry"]].to_crs(5070); G["i"]=range(len(G)); assert (G.a.values==P.a.values[:len(G)]).all()
pt=gpd.GeoDataFrame({"site":s.index,"name":s.MonitoringLocationName.values},geometry=gpd.points_from_xy(s.LongitudeMeasure,s.LatitudeMeasure),crs=4326).to_crs(5070); j=gpd.sjoin_nearest(pt,G,max_distance=110,distance_col="m").drop_duplicates("site").set_index("site")
t=t.groupby(["site","date"]).agg(F=("F","median"),time=("time","first")).reset_index().join(j[["i","n","a","name"]],on="site",how="inner"); t.to_csv("out/t10_read.csv",index=False)
print(len(t),"on",t.i.nunique(),"stretches",t.site.nunique(),"sites; since 2005:",(t.date>="2005").sum(),"; Jun-Sep",t.date.str[5:7].isin(["06","07","08","09"]).sum()); hot=t[(t.F>=77)]; print(hot.groupby("name").F.agg(["size","median"]).head(12))
