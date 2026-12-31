"""the drawn miles with 10 to 30 days of storage above, by drainage and by the share of the drainage that lies behind dams (dams that hold 3 days of their own river or more); adds that share to T16's gauges"""
import sys, numpy as np, pandas as pd, geopandas as gpd, json, glob
sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/scripts"); import todaylive as tl
def net(m,O=None):
    F=f"/Users/mac/Fishing/data/raw/{m}/_shared/flow"; O=O or f"/Users/mac/Fishing/output/{m}/context/nid_dams.gpkg"; LK=f"/Users/mac/Fishing/data/derived/{m}/_shared/lakes.gpkg"
    held,v=tl.held_back(F,O,LK); v=v.reset_index(drop=True); at={h:i for i,h in enumerate(v.hydroseq)}; dn=np.array([at.get(h,-1) for h in v.dnhydroseq]); A=v.totdasqkm.values; q=v.qe_ma.clip(lower=.05).values*1.983471
    # each line's own storage: what it has more than its inflows
    inn=np.zeros(len(v)); ac=v.days.values*q
    np.add.at(inn,dn[dn>=0],ac[dn>=0]); own=ac-inn; dam=own/q>=3
    c=np.zeros(len(v)); order=np.argsort(-v.hydroseq.values); s=np.zeros(len(v))
    for i in order:
        c[i]=A[i] if dam[i] else min(s[i],A[i])
        if dn[i]>=0: s[dn[i]]+=c[i]
    v["share"]=c/np.maximum(A,.01); return v
if __name__=="__main__":
    S=[]
    for f in sorted(glob.glob("out/t16g_*.csv")):
        m=f.split("t16g_")[1][:-4]; v=net(m); g=pd.read_csv(f,dtype={"site_no":str}); g["share"]=v.share.values[g.k]; g["map"]=m; S.append(g[["map","site_no","share"]]); 
        if m in ("lexington_va","central_vt","jackson"):
            s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]; mi=np.array(json.load(open(f"out/mi_{m}.json")))[:len(D)]
            def mid(f_): c=f_["geometry"]["coordinates"]; c=c if f_["geometry"]["type"]=="LineString" else max(c,key=len); return c[len(c)//2][:2]
            p=gpd.GeoDataFrame({"km2":[max(f_["properties"].get("a") or .05,.05) for f_ in D],"fs":[f_["properties"].get("fs") or 0 for f_ in D],"n":[f_["properties"].get("n") or "" for f_ in D],"mi":mi},geometry=gpd.points_from_xy(*zip(*[mid(f_) for f_ in D])),crs=4326).to_crs(5070); w=v[v.days>=3]
            j=gpd.sjoin(gpd.GeoDataFrame(p[["km2"]],geometry=p.buffer(120),crs=5070),w[["totdasqkm","days","share","geometry"]]); j=j[np.abs(np.log(j.totdasqkm.clip(lower=.05)/j.km2))<.5].sort_values("days").groupby(level=0).tail(1); p[["days","share"]]=j[["days","share"]].reindex(p.index); p["sq"]=p.km2*.386102; p.drop(columns="geometry").to_pickle(f"out/t17_{m}.pkl")
            x=p[(p.days>=10)&(p.days<30)].assign(size=lambda d:pd.cut(d.sq,[0,5,25,95,1e9],labels=["under 5","5-25","25-95","over 95"]),sh=lambda d:pd.cut(d.share,[-1,.25,.5,.75,1.1],labels=["to 25 %","25-50","50-75","over 75"])); print(m,"miles 10-30 days",round(x.mi.sum()),"| creeks of 60 and more",round(x[x.fs>=60].mi.sum())); print(x.pivot_table(index="size",columns="sh",values="mi",aggfunc="sum",margins=True,observed=True).round(0).to_string())
    pd.concat(S).to_csv("out/t17_share.csv",index=False)
