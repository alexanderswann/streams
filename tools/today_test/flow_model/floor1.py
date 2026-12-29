"""what the measured springs above a stretch give at their least: springs visited on NV or more dated days, their least visit (least) and their late-summer visits' lower quarter (low_cfs), summed down the drawn creeks -> fl_<map>.csv (sid, f3, f5: sum of the least of springs with 3+ / 5+ visits; l3: of their late-summer low; ns; mi: miles from the nearest of them; q3: the medians)"""
import sys,numpy as np,pandas as pd,geopandas as gpd,shapely,warnings; warnings.filterwarnings("ignore"); S=pd.read_csv("springs_all.csv",low_memory=False)
for a in sys.argv[1:]:
    x=pd.read_pickle(f"x_{a}.pkl").reset_index(drop=True); st=gpd.read_file(f"/Users/mac/Fishing/output/{a}/streams_drawn.gpkg")[["sid","geometry"]].to_crs(5070).drop_duplicates("sid").set_index("sid").geometry.reindex(x.sid).values; ok=np.flatnonzero(~shapely.is_missing(st)); n=len(x); down=x.down.values.astype(int).copy(); L=x.len_m.values/1609.344; A_=np.nan_to_num(x.area.values)
    E=ok[down[ok]<0]; i_,j_=shapely.STRtree(st[ok]).query(st[E],predicate="dwithin",distance=250); j_=ok[j_]; e_=E[i_]; k_=A_[j_]>1.05*A_[e_]; z_=pd.DataFrame(dict(e=e_[k_],j=j_[k_],d=shapely.distance(st[e_[k_]],st[j_[k_]]))).sort_values("d").drop_duplicates("e"); down[z_.e.values]=z_.j.values
    w=S[(S["map"]==a)&(S.n>=3)&S.y0.notna()&(S.least>=0)].reset_index(drop=True); p=shapely.points(w.x5,w.y5); i,d=shapely.STRtree(st[ok]).query_nearest(p,max_distance=500,return_distance=True,all_matches=False); w["r"]=-1; w.loc[i[0],"r"]=ok[i[1]]; w["off"]=np.nan; w.loc[i[0],"off"]=d; k=w[w.r>=0]
    indeg=np.bincount(down[down>=0],minlength=n); order=[]; s=[i for i in range(n) if indeg[i]==0]
    while s:
        z=s.pop(); order.append(z); j=down[z]
        if j>=0:
            indeg[j]-=1
            if indeg[j]==0: s.append(j)
    def acc(v,m=k):
        f=np.zeros(n); np.add.at(f,m.r.values,np.nan_to_num(v)); 
        for z in order:
            if down[z]>=0: f[down[z]]+=f[z]
        return f
    big=np.zeros(n); mi=np.full(n,np.inf); mi[k.r.values]=0
    for z in order:
        if down[z]>=0: mi[down[z]]=min(mi[down[z]],mi[z]+(L[z]+L[down[z]])/2)
    k5=k[k.n>=5]; o=pd.DataFrame(dict(sid=x.sid,area=x.area,f3=acc(k.least.values),f5=acc(k5.least.values,k5),l3=acc(k.low_cfs.fillna(k.least).values),q3=acc(k.flow_cfs.values),ns=acc(np.ones(len(k))),mi=mi)); o.to_csv(f"fl_{a}.csv",index=False); print(a,"springs with 3+ dated visits",len(w),"on a creek",len(k),"| 5+",len(k5),"| visits, median",k.n.median(),"| years",k.y0.min(),k.y1.max(),"| least over median flow",round(float((k.least/k.flow_cfs.clip(lower=.01)).median()),2),"| stretches below one with 1 cfs+",int((o.f3>=1).sum()),flush=True)
