"""the natural gauges of the country (closed ones too): EPA's monthly flows and the 896 vetted ones of our 14 maps -> out/g.csv; and the closed rivers of the three maps, drawn by lot -> closed_rivers.csv"""
from common import *; import glob,sys
BAD=r"\bDIV\b|DIVERS|\bPH\b|\bPP\b|POWER|TUNNEL|CANAL|\bCN\b|DITCH|WEIR|\bDAM\b|RESERVOIR|AFTERBAY|FOREBAY|PIPE|FLUME|TAILRACE|SUPPLEMENTAL|COND\b|INFIL|\bONLY\b|OUTFLOW|OUTLET|SEWAGE|HATCHERY|LATERAL|\bLAT\b|DRAIN\b|WASTE|SPILL|INTAKE|BYPASS|AQUEDUCT|PUMP|SLOUGH|\bSPRINGS? (?:AT|NEAR|NR|IN)\b|ACEQUIA|FEEDER|HEADGATE|RETURN FLOW|SEEPAGE"
g=pd.read_csv("raw/gauges.csv",dtype={"site":str}); s=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob("raw/sc/gauges_*.pkl"))]).drop_duplicates("comid").set_index("comid"); g=g[(g.months>=36)&g.comid.isin(s.index)].copy(); print("gauges with 36 whole months and a segment",len(g))
sd=(s.nabd_nrmstorws/(s.runoffws.clip(lower=5)*1000)*365).reindex(g.comid).values; g["stor_days"]=sd; g["canal"]=s.canaldensws.reindex(g.comid).values; g["imp"]=s.pctimp2019ws.reindex(g.comid).values
UP=g.name.str.upper().str.replace(r"\b(?:AB|ABV|ABOVE|AT HEAD OF|UPSTREAM (?:OF|FROM))\b.*$","",regex=True)      # "above the reservoir" is the natural part of the river: only what stands before it counts
was_=g.name.str.upper().str.contains(BAD,regex=True); g["nat"]=~UP.str.contains(BAD,regex=True)&(((g.g2=="Ref")&(sd<30))|((sd<10)&(g.canal<.05)))&(g.km2.fillna(0)>0)
F=pd.read_csv(FM+"F.csv",dtype={"site_no":str},low_memory=False); held=set(); 
for m in os.listdir(RAW):
    d=f"{RAW}{m}/_shared/flow"; held|={f[6:-4] for f in os.listdir(d) if f.startswith("daily_")} if os.path.isdir(d) and not m.startswith("_") else set()
NAMED=set(g.site[was_]); g.loc[was_&(g.g2=="Non-ref"),"nat"]=False      # USGS itself holds it for altered (the Snake above Palisades lies below Jackson Lake, a dam StreamCat's storage misses)
x=g.site.isin(held)&~g.site.isin(F.site_no)&~(was_&g.nat);      # (the maps' own list dropped the same names)
print("natural for a name that says above:",int((was_&g.nat&~x).sum())); print("natural by the map's own records",len(F),"| held by us but found not natural there",int(x.sum()),"of which the general rule called natural",int((x&g.nat).sum())); g.loc[x,"nat"]=False; v=g.site.isin(F.site_no); print("vetted natural here: the general rule agrees on",int((v&g.nat).sum()),"of",int(v.sum())); g.loc[v,"nat"]=True
f=F[~F.site_no.isin(g.site)]; f=pd.DataFrame(dict(site=f.site_no,name=f.station_nm,km2=f.km2,lat=f.lat,lon=f.lon,comid=f.comid,months=0,y0=f.y0,y1=f.y1,nat=True)); g=pd.concat([g,f],ignore_index=True); g["vet"]=g.site.isin(F.site_no); g.loc[g.vet,"km2"]=F.drop_duplicates("site_no").set_index("site_no").km2.reindex(g.site[g.vet]).values
KEPT=set(pd.read_csv("out/v6/g.csv",dtype={"site":str}).site); g=g[g.nat&(g.site.isin(KEPT)|g.site.isin(NAMED))].drop_duplicates("site").reset_index(drop=True);      # the gauges tested so far and those a name had kept out; the 620 more with whole months whose descriptions came later were tried on Dec 31, 2026 (m54_more.py): no gain, 0.592 to 0.591 over the 14 maps
M=F.drop_duplicates("site_no").set_index("site_no"); path=(M["map"].astype(str)+M.path.astype(str)).where(M.path.notna()).reindex(g.site).values; g["river"]=rivers(g.name,g.lat,g.lon,path,g.comid.where(g.comid>0).values)
B=bounds(); 
for m in B.index: g["d_"+m]=to_box(g.lat.values,g.lon.values,B.loc[m]).round(1)
g["size"]=size(g.km2); print(len(g),"natural gauges on",g.river.nunique(),"rivers")
for m in MAPS: print(m,"in the box",int((g["d_"+m]==0).sum()),*[f"| within {r} mi {int((g['d_'+m]<=r).sum())}" for r in (30,60,100,200)])
g.to_csv("out/g.csv",index=False)
