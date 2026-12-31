"""T12: a dam without a stated storage: k x height x the area of the lake it makes. k from the other maps' dams"""
import geopandas as gpd, pandas as pd, numpy as np
A=[]
for m in ("lexington_va","jackson","central_vt"):
    R=f"root_{m}"; d=gpd.read_file(f"{R}/output/{m}/context/nid_dams.gpkg").to_crs(5070); d["st"]=pd.to_numeric(d.NORMAL_STORAGE,errors="coerce"); d["h"]=pd.to_numeric(d.NID_HEIGHT,errors="coerce")
    L=gpd.read_file(f"{R}/data/derived/{m}/_shared/lakes.gpkg").to_crs(5070); L["ac"]=L.area/4046.86; j=gpd.sjoin(gpd.GeoDataFrame(d[["st"]],geometry=d.buffer(250),crs=5070),L[["ac","geometry"]]).sort_values("ac").groupby(level=0).tail(1)
    d["ac"]=j.ac; v=gpd.read_file(f"{R}/data/raw/{m}/_shared/flow/nhdplus_v2.gpkg",columns=["comid","totdasqkm","qe_ma"]).to_crs(5070).drop_duplicates("comid"); q=gpd.sjoin(gpd.GeoDataFrame(d[["st"]],geometry=d.buffer(250),crs=5070),v[["totdasqkm","qe_ma","geometry"]]).sort_values("totdasqkm").groupby(level=0).tail(1); d["qe"]=q.qe_ma; d["sq"]=q.totdasqkm*.386; d["m"]=m; A.append(pd.DataFrame(d.drop(columns="geometry")))
D=pd.concat(A,ignore_index=True); known=D.st>0; f=known&(D.ac>0)&(D.h>0); D["raw"]=D.h*D.ac
print("dams with stated storage",known.sum(),"with a lake at them",f.sum(),"| without storage",(~known).sum(),"with a lake",((~known)&(D.ac>0)).sum())
D["est"]=np.nan
for m in D.m.unique():
    t=f&(D.m!=m); t=t if t.sum()>=20 else f&(D.m!="x"); k=float(np.median(D.st[t]/D.raw[t])); print(m,"k from others",round(k,3),"n",t.sum()); D.loc[D.m.eq(m),"est"]=k*D.raw
r=D.est[f]/D.st[f]; print("within factor 2:",round(100*((r<=2)&(r>=.5)).mean(),1),"of 100; middle",round(r.median(),2),"10-90 %",r.quantile([.1,.9]).round(2).tolist())
dy=lambda s:s/(D.qe.clip(lower=.05)*1.983471)
for lim in (30,10):
    g=known&D.qe.notna(); a=dy(D.st)[g]>=lim; b=dy(D.est.where(D.ac>0,0))[g]>=lim; print(f"holds {lim} days or more: the same {100*(a==b).mean():.1f} of 100 ({g.sum()} dams; stated yes {a.sum()}, of them found {(a&b).sum()}; wrongly yes {(b&~a).sum()})"); g2=g&(D.sq>=5); print("   on rivers of 5 sq mi and more:",round(100*(a==b)[g2[g]].mean(),1),"n",g2.sum(),"stated yes",a[g2[g]].sum(),"found",(a&b)[g2[g]].sum())
u=D[~known].copy(); u["days"]=dy(D.est)[~known]; print(u.groupby("m").agg(n=("NAME","size"),lake=("ac","count"),d30=("days",lambda x:(x>=30).sum()),d10=("days",lambda x:(x>=10).sum()))); print(u.sort_values("est",ascending=False)[["m","NAME","h","ac","est","sq","qe","days"]].head(14).round(1).to_string()); D.to_pickle("out/t12.pkl")
