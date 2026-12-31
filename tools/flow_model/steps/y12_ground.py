"""signs of the ground nobody used yet, from the drawn network and NHD's points and lines, at Virginia's places: how high the creek lies over the lowest water within 1, 3 and 6 miles (perched creeks sink on limestone, low ones gain); NHD's year-round share of the channels above it, channel miles a square mile, springs and sinks NHD maps in the basin above and within a mile -> out/y12.csv"""
import sys,os; sys.path[:0]=["prod"]; import numpy as np,pandas as pd,geopandas as gpd,shapely,pyogrio,stretches as ST; from scipy.spatial import cKDTree; m="lexington_va"; B=f"/Users/mac/Fishing/local/test5-{m}/output/{m}"; s=ST.table(B); r=pd.read_csv(f"{B}/stream_reaches_ranked.csv",usecols=["sid","elev_low_m","elev_m","len_m"],low_memory=False).drop_duplicates("sid").set_index("sid").reindex(s.sid)
km2=s.km2.to_numpy(float); line=s.line.to_numpy(object); down=s.down.to_numpy(int); mid=shapely.line_interpolate_point(line,.5,normalized=True); la,lo=shapely.get_y(mid),shapely.get_x(mid); xy=np.c_[lo*111.2*np.cos(np.radians(38)),la*111.2]; el=np.where(np.isfinite(r.elev_low_m),r.elev_low_m,r.elev_m).astype(float); t=cKDTree(xy); D={}
ok=np.isfinite(el); to=cKDTree(xy[ok]); eo=el[ok]
for mi in (1,3,6): D[f"over{mi}"]=np.array([el[i]-(eo[k].min() if len(k) else np.nan) for i,k in enumerate(to.query_ball_point(xy,mi*1.609))])
L=r.len_m.to_numpy(float)/1609.344; box=(lo.min(),la.min(),lo.max(),la.max()); order=np.argsort(km2,kind="stable")
def upsum(v):
    v=np.nan_to_num(v.astype(float)).copy(); left=np.bincount(down[down>=0],minlength=len(v)); todo=list(np.flatnonzero(left==0))
    while todo:
        i=todo.pop(); k=down[i]
        if k<0: continue
        v[k]+=v[i]; left[k]-=1
        if left[k]==0: todo.append(k)
    return v
sqm=km2/2.59; D["channel_mi_sq_mi"]=upsum(L)/sqm
F=[f"/Users/mac/Fishing/data/raw/_national/NHD_H_{h}_HU4_GPKG.gpkg" for h in ("0207","0208","0301","0505","0502")]; P=[];Q=[]
for f in F:
    if not os.path.exists(f): print("not here",f); continue
    a=pyogrio.read_dataframe(f,layer="NHDFlowline",columns=["fcode"],bbox=box); c=[x for x in a.columns if x.lower()=="fcode"][0]; a=a[a[c].isin([46006,46003,46000,46007])]; P.append(pd.DataFrame(dict(x=shapely.get_x(shapely.get_point(shapely.force_2d(shapely.get_geometry(a.geometry.values,0)),0)),y=shapely.get_y(shapely.get_point(shapely.get_geometry(a.geometry.values,0),0)),year=(a[c]==46006).to_numpy(float),mi=a.to_crs(5070).length.to_numpy()/1609.344)))
    b=pyogrio.read_dataframe(f,layer="NHDPoint",columns=["fcode","ftype"],bbox=box); c=[x for x in b.columns if x.lower()=="ftype"][0]; b=b[b[c].isin([458,450])]; Q.append(pd.DataFrame(dict(x=b.geometry.x,y=b.geometry.y,spring=(b[c]==458).to_numpy(float)))); print(os.path.basename(f),len(a),"lines",len(b),"springs and sinks",flush=True)
P,Q=pd.concat(P),pd.concat(Q); near=lambda d:t.query(np.c_[d.x*111.2*np.cos(np.radians(38)),d.y*111.2]); k,j=near(P); g=k<1.6; yr=np.bincount(j[g],P.mi[g]*P.year[g],minlength=len(km2)); al=np.bincount(j[g],P.mi[g],minlength=len(km2)); D["nhd_year_round_share"]=upsum(yr)/np.maximum(upsum(al),.05); D["nhd_mi_sq_mi"]=upsum(al)/sqm; D["nhd_year_round_mi_sq_mi"]=upsum(yr)/sqm
k,j=near(Q); g=k<1.6; sp=Q.spring.to_numpy()>0
for n_,v in (("springs",sp),("sinks",~sp)): D[f"nhd_{n_}_sq_mi"]=upsum(np.bincount(j[g&v],minlength=len(km2)))/sqm; tt=cKDTree(np.c_[Q.x[v]*111.2*np.cos(np.radians(38)),Q.y[v]*111.2]); D[f"nhd_{n_}_near"]=np.array([len(a) for a in tt.query_ball_point(xy,1.6)],float)
pd.DataFrame(dict(sid=s.sid,**D)).to_csv("out/y12.csv",index=False); print(pd.DataFrame(D).describe().round(2).T.to_string())
