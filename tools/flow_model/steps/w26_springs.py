"""springs with a flow on record (spring_flows.csv.gz) and the mapped springs and sinks, carried down the drawn creeks, at the measured places -> out/w26_<map>.pkl"""
import sys,glob,json; sys.path[:0]=["prod","code"]; import numpy as np,pandas as pd,geopandas as gpd,shapely,stretches as S
m=sys.argv[1]; B=f"/Users/mac/Fishing/local/test5-{m}/output/{m}" if m in("central_vt","lexington_va","jackson") else f"/Users/mac/Fishing/output/{m}"; s=S.table(B); n=len(s); down=s.down.values; k=np.array([.72,1]); L=[shapely.transform(p,lambda c:c*k) for p in s.line]; T=shapely.STRtree(L); order=np.argsort(s.km2.values,kind="stable")
def carry(lon,lat,v,far):      # at the drawn creek nearest within `far` miles, and all the way down
    p=shapely.points(np.c_[np.asarray(lon)*.72,lat]); a,b=T.query_nearest(p,max_distance=far/69,all_matches=False); o=np.zeros(n); np.add.at(o,b,np.asarray(v,float)[a])
    for i in order:
        if down[i]>=0: o[down[i]]+=o[i]
    return o,len(a)
t=pd.read_csv("hf0/data/spring_flows.csv.gz"); w,so,e,no=s.lon.min(),s.lat.min(),s.lon.max(),s.lat.max(); t=t[t.lon.between(w-.05,e+.05)&t.lat.between(so-.05,no+.05)&(t.cfs>0)]; q,nq=carry(t.lon.values,t.lat.values,t.cfs.values,1.) if len(t) else (np.zeros(n),0); out=dict(qs=q); f=glob.glob(f"/Users/mac/Fishing/data/raw/{m}/_shared/store/US-942249d3*"); c=""
if f:
    g=gpd.read_file(f[0]); g=g[g.geometry.notna()]; g=g.to_crs(4326) if g.crs else g; col=[x for x in g.columns if x.lower() in("featuretype","featuretypelabel","ftype","fcode","featuretype_label")]; c=str({x:g[x].astype(str).value_counts().head(5).to_dict() for x in col})[:300]; P=shapely.get_coordinates(shapely.centroid(g.geometry.values)); lab=g[col[-1]].astype(str).str.lower() if col else pd.Series(["?"]*len(g))
    for nme,pat in (("spr","spring|^4$|458"),("sink","sink|rise|^3$|450")): h=lab.str.contains(pat).values; out[nme]=carry(P[h,0],P[h,1],np.ones(h.sum()),.5)[0] if h.any() else np.zeros(n)
z=np.load("out/v15/out/p.npz"); i=np.flatnonzero((z["map"]==m)); at=S.standing(s,s.line.values,z["lat"][i],z["lon"][i],z["km2"][i],np.full(len(i),"")); j=pd.Series(np.arange(n),index=s.sid).reindex(at).values; ok=np.isfinite(j); i,j=i[ok],j[ok].astype(int); pd.DataFrame(dict(site=z["site"][i],i=i,**{a:b[j] for a,b in out.items()})).to_pickle(f"out/w26_{m}.pkl"); print(m,"springs with a flow",len(t),"placed",nq,"| places with one above them",int((q[j]>0).sum()),"|",c)
