"""The late-summer flow the cards of a map show at every measured place, its whole river hidden from the correction and from the learned trees (handflow.gate_learned()'s "river"): newcard_<map>.csv.
Run in a build folder with the map: AREA=<map> python newcard.py <map> <out folder>"""
import sys,os,numpy as np,pandas as pd,geopandas as gpd; m,out=sys.argv[1:3]; sys.path.insert(0,"scripts")
import handflow as H,learnedlow as L; from config import CRS
import pyogrio,glob
flow,made=f"data/raw/{m}/_shared/flow",f"output/{m}"
s=gpd.read_file(f"{made}/streams_drawn.gpkg",columns=["sid"]).to_crs(CRS).drop_duplicates("sid"); s=s.merge(pd.read_csv(f"{made}/stream_reaches_ranked.csv",low_memory=False).drop_duplicates("sid"),on="sid").reset_index(drop=True)
box=[pd.read_csv(f,low_memory=False) for f in glob.glob(f"{made}/*/flow_streams.csv")]+[pyogrio.read_dataframe(f,read_geometry=False) for f in glob.glob(f"{made}/*/streams_scored.gpkg")]
for c in ("comid","flow_src","water_class","below_dam","below_div","area_km2"):
    if c not in s: s[c]=pd.concat([z[["sid",c]] for z in box if c in z]).drop_duplicates("sid").set_index("sid")[c].reindex(s.sid).to_numpy()
if "flow_from" not in s: s["flow_from"]=None
# as handflow.on_cards()
v2=gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(CRS); path=pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
names=np.array([H.creek(n) for n in s["name"]],object); km2=s.area_full_km2.fillna(s.area_km2).to_numpy(float); mean=pd.to_numeric(s.q_ann_cfs).to_numpy(float)
p=H.places(flow,v2,CRS,H.states(names,s.geometry.values,km2,mean,CRS)); r=H.features(s,path,p[p.kind.eq("gauge")]).assign(lake=False); more=H.published(flow,p,CRS)
if len(more): p=pd.concat([p[~p.site.isin(more.site)],more],ignore_index=True)
q=H.on_reaches(p,r,s.geometry.values); r["open"],r["springs"]=r.free,H.springs(s); r["free"]&=~H.spring_fed(r,q); q=H.learned(s,r,q,flow); now=q[q.use&~q.aside].reset_index(drop=True); g=H.gate(now)
print(m,"places",len(now),now.kind.value_counts().to_dict(),"| the map uses: trend",g["trend"],"line",g["line"],"learned",g["learned"])
for t in g["table"]: print("  ",t)
c=H.hidden(now,"path",trend=True,line=False,keep=H.standing(now)) if g["trend"] else np.zeros(len(now)); c=np.clip(c,-H.MOST,H.MOST); now["c_old"]=H.hidden(now,"path"); now["c"]=H.with_learned(now,c) if g["learned"] else c
own=dict(zip(L.load()["place"].astype(str),L.load()["place_hidden"].astype(float))); any_={k.split(":",1)[1]:v for k,v in own.items()}; now["never_seen"]=[f"{m}:{x}" in own or str(x) in any_ for x in now.site]      # (a value from trees that never saw its river)
f=H.correct(r,q,g); shown=f.low.to_numpy(float); now["shown"]=shown[now.row.to_numpy(int)] if "row" in now else np.nan
now[["site","name","kind","sid","ka","est","ours","c_old","c","learned","never_seen","shown","n"]].to_csv(f"{out}/newcard_{m}.csv",index=False)
e=lambda v:"x%.2f (%.2f)"%(np.exp(np.median(abs(v))),np.exp(np.median(v))); k=now.kind.eq("gauge")
for nm,z in (("all places",now),("gauges",now[k]),("others",now[~k])): print(f"  {nm} {len(z)}: river hidden, ours",e(z.ours-z.est),"| corrected",e(z.ours+z.c_old-z.est),"| with the learned, as the card",e(z.ours+z.c-z.est))
