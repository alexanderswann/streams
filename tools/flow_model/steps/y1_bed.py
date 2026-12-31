"""the test bed for one more try on Virginia's small creeks and its limestone, by the CARD'S quantity: every measured place of the map (hfg: the repaired rule), what the cards' reading says there (est), my low flow with its whole river hidden (in the card's quantity), and every description the built map has of its stretch, with those of tables nobody used yet (EPA's / USGS's chance of dry days, USGS's regional equations, the water model of NOAA, the forest service's) -> out/y1_<map>.pkl. AREA=<map>"""
import sys,os; A=os.environ["AREA"]; os.environ["HF"]="hfg"; exec(open("code/h3_lib.py").read()); import glob
P=f"/Users/mac/Fishing/local/test5-{A}"; F=f"{P}/data/raw/{A}/_shared"; sys.path[:0]=["wt-state/audit/scripts"]; import state_flows as SF,flow_models as FM; from config import CRS as crs
s=SF.reaches(P,A,crs); q=pd.read_pickle(f"out/hfg_{A}.pkl"); q["site"]=q.site.astype(str); q=q[~q.site.isin(shut)&q.use&~q.aside].reset_index(drop=True); i=np.array([pos.get((A,x),-1) for x in q.site]); q=q[i>=0].reset_index(drop=True); i=i[i>=0]
AC=np.where(z["lon"]>-100,np.log(1.16),0.); q["mine"]=np.mean([k[i] for k in KS],0)+AC[i]; q["y"]=q.est-q.ln_ka; q["riv"]=[f"{a}" for a in groups(q.assign(riv=z["river"][i]))]; q["i"]=i; q["gauge"]=z["gauge"][i]; q["sq"]=np.exp(q.ln_ka)/2.59; q["cold"]=np.load("out/cold.npz")["V"][i] if len(np.load("out/cold.npz")["V"])==len(z["site"]) else np.nan
r=s.iloc[q.row.to_numpy(int)].reset_index(drop=True); D={c:pd.to_numeric(r[c],errors="coerce").to_numpy(float) for c in r.columns if c not in("geometry","sid") and pd.api.types.is_numeric_dtype(r[c])}
for c in ("water_class","flow_src","huc","trout_class"):
    if c in r: 
        for v in r[c].dropna().astype(str).value_counts().index[:5]: D[f"{c}={v}"]=(r[c].astype(str)==v).to_numpy(float)
com=pd.to_numeric(r.comid,errors="coerce"); g=lambda t:com.map(t).to_numpy(float)
for f in sorted(glob.glob(f"{F}/flow/permanence_prob_*")):
    t=pd.read_csv(f); c=os.path.basename(f).split("_")[-1][:3].strip("."); k=g(t.groupby("comid").prob.mean()); D[f"dry_{c}"]=np.where(np.isfinite(D.get(f"dry_{c}",np.full(len(r),np.nan))),D.get(f"dry_{c}",0),np.log(np.clip(k,1e-4,1)))
for n_,f in (("baseflow","baseflow.csv"),("wetness","wetness.csv")):
    t=pd.read_csv(f"{F}/{f}"); 
    for c in t.columns[1:]: 
        if pd.api.types.is_numeric_dtype(t[c]): D[f"{n_}_{c}"]=g(t.groupby("comid")[c].mean())
t=pd.read_csv(f"{F}/flow/natural_flows.csv"); ka=np.exp(q.ln_ka).to_numpy()
if len(t): 
    w=t[t.month.isin([7,8,9,10])]; 
    for st in w.statistic.unique()[:6]:
        for vv in w.variable.unique()[:4]:
            u=w[(w.statistic==st)&(w.variable==vv)].groupby(["comid","month"]).value.median().groupby("comid").min()
            if len(u): D[f"nat_{st}_{vv}"]=np.log(np.maximum(g(u),.001))
v2=pd.DataFrame(gpd.read_file(f"{F}/flow/nhdplus_v2.gpkg",ignore_geometry=True)) if "gpd" in globals() else None
print(A,len(q),"places |",len(D),"descriptions | models folder:",os.listdir(f"{F}/models") if os.path.isdir(f"{F}/models") else "-"); D=pd.DataFrame(D); D["_comid"]=com; pd.concat([q.drop(columns=[c for c in ("geometry",) if c in q]),D.add_prefix("d_")],axis=1).to_pickle(f"out/y1_{A}.pkl"); print([c for c in D][:400])
