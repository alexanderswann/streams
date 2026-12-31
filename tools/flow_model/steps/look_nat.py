import sys; sys.path.insert(0,"code"); from common import *; import glob,re,zipfile
src=open("code/b1_gauges.py").read(); BAD=re.search(r'BAD=r"(.*?)"\n',src).group(1)
g=pd.read_csv("raw/gauges.csv",dtype={"site":str}).drop_duplicates("site").set_index("site"); s=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob("raw/sc/gauges_*.pkl"))]).drop_duplicates("comid").set_index("comid"); F=pd.read_csv(FM+"F.csv",dtype={"site_no":str},low_memory=False); held=set()
for m in os.listdir(RAW):
    d=f"{RAW}{m}/_shared/flow"; held|={f[6:-4] for f in os.listdir(d) if f.startswith("daily_")} if os.path.isdir(d) and not m.startswith("_") else set()
M={i[-12:-4] for i in zipfile.ZipFile("raw/bulk/mach/discharge_cfs.zip").namelist() if i.endswith(".csv")}
def say(k):
    r=g.loc[k]; q=s.loc[r.comid] if r.comid in s.index else None; sd=q.nabd_nrmstorws/(max(q.runoffws,5)*1000)*365 if q is not None else np.nan; print(k,r["name"],"| sq mi",round(r.km2/2.59,1) if r.km2==r.km2 else None,"months",r.months,r.y0,r.y1,"g2",r.g2,"| storage days",round(float(sd),1),"canal",None if q is None else round(float(q.canaldensws),4),"bad name",bool(re.search(BAD,str(r["name"]).upper())),"| held",k in held,"vetted",k in set(F.site_no),"MACH",k in M)
for k in ("13016305","13023000","13027500","13046995","13047500","04285500"): say(k)
G=pd.read_csv("out/g.csv",dtype={"site":str}); P=np.load("prod/places.npz"); fu=set(P["site"][P["gauge"]&np.isfinite(P["t24"]).all(1)]); v=G[G.vet&(G.stor_days>=10)&(G.g2!="Ref")&G.site.isin(fu)].copy(); v["map"]=v.site.map(F.drop_duplicates("site_no").set_index("site_no")["map"]); print("\nvetted by our maps, not reference, 10 days of storage or more above:",len(v),"of",int((G.vet&G.site.isin(fu)).sum())); print(v.groupby("map").size().to_dict()); print(v[["site","name","stor_days","map"]].sort_values("stor_days",ascending=False).head(40).to_string())
