"""what we hold of every drawn reach, for the flow model -> ft_<map>.pkl (all reaches): the spring map's columns, natural flows Jul-Oct, NHDPlus's flow before its gauge adjustment, the Forest Service's VIC months, the basin's height and air above the reach, PRISM's summer rain; nothing here was fitted to a gauge of ours but the natural-flows model itself"""
import sys,glob,os,numpy as np,pandas as pd,pyogrio,warnings; warnings.filterwarnings("ignore"); R="/Users/mac/Fishing/data/raw/"
def prism(lat,lon):
    import rasterio; O={}
    for mo in ("07","08","09"):
        with rasterio.open(f"zip://{R}_national/prism_ppt_{mo}_us.zip!prism_ppt_us_30s_2020{mo}_avg_30y.tif") as f: v=np.array([x[0] for x in f.sample(zip(lon,lat))],float); O[f"pp{mo}"]=np.where(v>-1,v,np.nan)
    return O
def run(m,X):
    x=X[X["map"]==m].reset_index(drop=True); k=pd.read_pickle(f"../sm10/x_{m}.pkl").reset_index(drop=True); assert len(k)>=len(x); n=len(k); down=k.down.values.astype(int); a=k.area.fillna(.05).values.astype(float); loc=a.copy(); j=down>=0; np.subtract.at(loc,down[j],a[j]); loc=np.clip(loc,.01,None); el=k.elev_m.fillna(k.elev_m.median()).values; ai=k.air_aug.fillna(k.air_aug.median()).values if "air_aug" in k else np.zeros(n)
    dg=np.bincount(down[j],minlength=n); s=list(np.flatnonzero(dg==0)); W=loc.copy(); E=loc*el; A=loc*ai; mx=el.copy(); hi={t:loc*(el>t) for t in (1200,1800,2400,3000)}
    while s:
        i=s.pop(); d=down[i]
        if d>=0:
            W[d]+=W[i]; E[d]+=E[i]; A[d]+=A[i]; mx[d]=max(mx[d],mx[i])
            for t in hi: hi[t][d]+=hi[t][i]
            dg[d]-=1
            if dg[d]==0: s.append(d)
    b=pd.DataFrame(dict(sid=k.sid,be=E/W,bair=A/W,bmx=mx,**{f"h{t}":v/W for t,v in hi.items()})).drop_duplicates("sid").set_index("sid"); 
    for c in b: x[c]=b[c].reindex(x.sid).values
    v=pyogrio.read_dataframe(f"{R}{m}/_shared/flow/nhdplus_v2.gpkg",read_geometry=False).drop_duplicates("comid").set_index("comid"); c=x.comid; da=v.totdasqkm.reindex(c).values.astype(float); x["v2km2"]=da
    nf=pd.read_csv(f"{R}{m}/_shared/flow/natural_flows.csv"); nf=nf[(nf.variable=="estimated")&(nf.statistic=="mean")].groupby(["comid","month"]).value.median().unstack()
    for mo in (7,8,9,10): x[f"nf{mo}"]=nf[mo].reindex(c).values/np.maximum(da,.01); x[f"qa_{mo:02d}"]=pd.to_numeric(v[f"qa_{mo:02d}"],errors="coerce").reindex(c).values/np.maximum(da,.01)
    x["so"]=pd.to_numeric(v.streamorde,errors="coerce").reindex(c).values
    f=f"{R}{m}/_shared/flow/stats/streamcat.csv.gz"; x["runoff"]=pd.read_csv(f).drop_duplicates("comid").set_index("comid").runoffws.reindex(c).values if os.path.exists(f) else np.nan
    f=f"{R}{m}/_shared/flow/stats/usfs_vic.csv.gz"; M="jan feb mar apr may jun jul aug sep oct nov dec".split(); w=pd.read_csv(f).drop_duplicates("comid").set_index("comid") if os.path.exists(f) else None
    for i,mo in enumerate(M): x[f"vic{i+1}"]=(w[f"m{mo}_hist"].reindex(c).values/np.maximum(w.totdasqkm.reindex(c).values,.01)) if w is not None else np.nan
    for q,z in prism(x.lat.values,x.lon.values).items(): x[q]=z
    x.to_pickle(f"ft_{m}.pkl"); print(m,len(x),"natural flows",round(x.nf8.notna().mean(),2),"vic",round(x.vic1.notna().mean(),2),flush=True)
if __name__=="__main__":
    X=pd.read_csv("../sm10/X.csv",low_memory=False)
    for m in sys.argv[1:] or X["map"].unique(): run(m,X)
