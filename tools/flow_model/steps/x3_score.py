"""the cards' low flow and the fish score as 06_map.py works them out (its lines up to score(), the same calls in the same order), by the code of a tree, on a finished build: read only.
AREA=<map> [FLOW_MODEL_KEEP=raw/keep] python code/x3_score.py <tree: its scripts> <project of the build> <out.pkl>"""
import sys,os,glob,time; t0=time.time(); tree,P,out=sys.argv[1:4]; A=os.environ["AREA"]; sys.dont_write_bytecode=True; sys.path.insert(0,f"{tree}/scripts"); import numpy as np,pandas as pd,geopandas as gpd,config,resource
raw,der,made=f"{P}/data/raw/{A}",f"{P}/data/derived/{A}",f"{P}/output/{A}"; config.RAW_ROOT,config.SHARED,config.DERIVED_ROOT,config.SHARED_DERIVED,config.MAP_OUT=raw,f"{raw}/_shared",der,f"{der}/_shared",made; SHARED=config.SHARED
_csv=pd.DataFrame.to_csv
def no(*a,**k): raise SystemExit(f"a step wants to write {a[1:2]}: not in a finished build")
for c,n in ((pd.DataFrame,"to_csv"),(gpd.GeoDataFrame,"to_file"),(pd.DataFrame,"to_parquet")): setattr(c,n,no)
from scoring import attach,attach_barriers,score; import soils,bedrock,channels,chemistry,handflow,streamspecs,cardflow
done=[r for r in config.REGIONS if os.path.exists(f"{made}/{r}/streams_scored.gpkg")]; dirs=[f"{made}/{r}" for r in done]; s_ll=gpd.GeoDataFrame(pd.concat([gpd.read_file(f"{d}/streams_scored.gpkg") for d in dirs],ignore_index=True),crs=4326)
src=open(f"{tree}/scripts/06_map.py").read(); g=dict(os=os,pd=pd,gpd=gpd,np=np); a=src.index("def left_out(d_):"); b=src.index("def net_rows(d_):"); exec(src[a:b],g); left=g["left_out"]
_lo=[left(d) for d in dirs if os.path.exists(f"{d}/buried_reaches.gpkg")]; _read=attach_barriers(chemistry.attach(channels.attach(soils.attach(bedrock.attach(attach(s_ll.drop(columns="fish_score"),"sid",dirs,"streams"),dirs),dirs),dirs),dirs),dirs)
mean=lambda t:streamspecs.mean_flow(t["comid"].to_numpy() if "comid" in t else np.full(len(t),np.nan),t.area_full_km2.fillna(t.area_km2).to_numpy(float),streamspecs.nhdplus_flows(f"{SHARED}/flow"))
_read["low_cfs"]=pd.to_numeric(_read.dry_cfs,errors="coerce") if "dry_cfs" in _read else np.nan
h=handflow.on_cards(_read.assign(q_ann_cfs=mean(_read)),f"{SHARED}/flow"); _read["low_cfs"]=pd.to_numeric(h.low_cfs,errors="coerce"); s=score(_read,left_out=pd.concat(_lo,ignore_index=True) if _lo else None); s["score_low"]=_read.set_index("sid").low_cfs.reindex(s.sid).to_numpy()
# the cards' own call, further down in 06_map.py
s["q_ann_cfs"]=mean(s); site={}
for d in dirs:
    t=pd.read_csv(f"{d}/flow_streams.csv",usecols=lambda c:c in("sid","gauge_site"),dtype={"gauge_site":str}); site.update(zip(t.sid,t.gauge_site)) if "gauge_site" in t else None
s=handflow.on_cards(cardflow.on_cards(s,site,made,config.has("tnc_flows")),f"{SHARED}/flow"); pd.DataFrame(s.drop(columns="geometry")).to_pickle(out); print(A,tree,len(s),"rows",round(time.time()-t0),"s",round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**30,1),"GB")
