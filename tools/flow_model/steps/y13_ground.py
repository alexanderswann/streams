"""what is left after the lean at Virginia's places against every description of the stretch, and USGS's regional low-flow equations (few numbers fitted to hundreds of stations: a hidden gauge hardly shows in them); ten folds of rivers"""
import sys; exec(open("code/y5_lean.py").read().split('if __name__')[0].replace("G=[(D,S,C,n0) for D in (40,80,200) for S in (.7,1.5,5) for C in (.2,.6,5) for n0 in (1,3,8)]","G=[(80,5,5,1)]")); p0=R[(80,5,5,1)]; q["p0"]=p0
b=pd.read_pickle("out/y1_lexington_va.pkl"); b["site"]=b.site.astype(str); sys.path[:0]=["wt-state/audit/scripts","wt-state/scripts"]; import os; os.environ.setdefault("AREA","lexington_va"); import flow_models as FM,handflow as H
d=pd.read_csv("/Users/mac/Fishing/data/raw/lexington_va/_shared/models/nss_estimates.csv.gz",usecols=["comid","state","stat","value","region"],low_memory=False); d=d[d.stat.isin(list(H.STATS))]; print("equations' figures by state:",d.groupby(["state","stat"]).size().to_dict()); low=FM.nss_low(d,H.STATS); b["d_nss"]=np.log(np.maximum(b.d__comid.map(low).to_numpy(float),.001))
a=q[q.m=="lexington_va"].merge(b[["site"]+[c for c in b if c.startswith("d_")]].drop_duplicates("site"),on="site",how="left"); v2=pd.read_csv if False else None
e=np.clip((a.y-a.mine).to_numpy(float),-1.5,1.5)-a.p0.to_numpy(float); sq=a.sq.to_numpy(float); c=a.carb.to_numpy(float); cold=a.cold.to_numpy(float); g=a.g.to_numpy(bool); u,ix=np.unique(a.riv,return_inverse=True); w=1/np.bincount(ix)[ix]**.5; fo=rng.permutation(len(u))[ix]%10
import geopandas as gpd; v2=pd.DataFrame(gpd.read_file("/Users/mac/Fishing/local/test5-lexington_va/data/raw/lexington_va/_shared/flow/nhdplus_v2.gpkg",ignore_geometry=True)).drop_duplicates("comid").set_index("comid").totdasqkm; G_=pd.read_csv("out/y12.csv").set_index("sid"); os.environ["AREA"]="lexington_va"; import state_flows as SF; from config import CRS as crs; ss=SF.reaches("/Users/mac/Fishing/local/test5-lexington_va","lexington_va",crs).sid.to_numpy(); sid=dict(zip(b.site,ss[b.row.to_numpy(int)])); gg=G_.reindex([sid.get(t) for t in a.site])
for k in gg: a["d_g_"+k]=gg[k].to_numpy(float)
a["d_g_over6_lime"]=a.d_g_over6*np.clip(a.carb/.3,0,1); a["d_nss_yield"]=a.d_nss-np.log(a.d__comid.map(v2).to_numpy(float)); a["d_nss_less_mine"]=a.d_nss_yield-a.mine-a.p0
S=(("all",sq>0),("u25",sq<25),("gauges u25",g&(sq<25)),("limestone, no thermometer",(c>=.2)&(cold==0)),("limestone",c>=.2)); f=lambda p,s:riv(np.minimum(abs(e-p),1.5),s).mean(); print({n:round(f(0,s),3) for n,s in S}); ok=np.isfinite(a.d_nss_less_mine.to_numpy(float)); print("equations at",int(ok.sum()),"places; alone, miss:",round(riv(np.minimum(abs((a.y-a.d_nss_yield).to_numpy(float)),1.5),ok).mean(),3),"mine there",round(f(0,ok),3))
sm=np.clip(np.log(60/sq)/np.log(8),0,1); o=[]
for k in [k for k in a if k.startswith(("d_g_","d_nss_l","d_wetness")) and k not in("d__comid","d_fish_score","d_low_cfs","d_low_cfs_dry","d_q_ann_cfs","d_comid","d_water_by_gauge")]:
    x0=pd.to_numeric(a[k],errors="coerce").to_numpy(float); h=np.isfinite(x0)
    if h.mean()<.5 or np.nanstd(x0)==0: continue
    rk=np.zeros(len(x0)); rk[h]=pd.Series(x0[h]).rank().to_numpy()/h.sum()-.5
    for t,x in (("",np.c_[rk,h]),(" small",np.c_[rk*sm,h*sm]),(" limestone",np.c_[rk*np.clip(c/.3,0,1),np.clip(c/.3,0,1)]))+((("itself",np.c_[np.clip(np.nan_to_num(x0),-1.5,1.5)]),("itself, small",np.c_[np.clip(np.nan_to_num(x0),-1.5,1.5)*sm])) if k=="d_nss_less_mine" else ()):
        x=x.astype(float); p=np.zeros(len(e))
        for j in range(10): A,B=fo!=j,fo==j; W=x[A]*w[A,None]; co=np.linalg.solve(W.T@W+np.eye(x.shape[1])*2,W.T@(e[A]*w[A])); p[B]=x[B]@co
        r=[]
        for n_,s in S: a0,a1=riv(np.minimum(abs(e),1.5),s),riv(np.minimum(abs(e-p),1.5),s); kk=rng.integers(0,len(a0),(300,len(a0))); r.append((a0.mean()-a1.mean(),100*np.mean((a0-a1)[kk].mean(1)>0)))
        o.append((r[0][0]+r[1][0]+r[3][0],k[2:]+" "+t,r))
print(len(o),"tries; the best:")
for r in sorted(o,key=lambda t:-t[0])[:40]: print(f"{r[0]:+.3f} {r[1]:34s}"," | ".join(f"{A:+.3f} ({B:.0f})" for A,B in r[2]))
