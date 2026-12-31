"""daily records not yet in the tables -> their half-month middle days and monthly means by year, and their days since Oct 2010: those fetched from USGS (a7_usgs.py), and the short ones we held apart (short_daily.csv.gz of the 14 maps; records of other agencies under USGS's number) -> out/new_half.npz, out/new_days.npz. argv: held = without the fetched ones (the baseline)"""
import sys; HELD=sys.argv[1:]==["held"]; sys.path.insert(0,"code"); from common import *; import glob,datetime as dt,warnings; warnings.filterwarnings("ignore"); Y0=1890; NY=2027-Y0; g=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site"); d0=dt.date(2010,10,1); ND=(dt.date(2026,12,31)-d0).days+1; S,H,M,D,O=[],[],[],[],[]; u=np.load("out/um.npz",allow_pickle=True); has=set(u["site"][np.isfinite(u["half"]).any((1,2))].astype(str)); want=set(g.index)-has
def add(s,d,src):
    if not len(d): return                  # USGS holds no day of it (9 of the 540 asked for)
    d=d[(d.cfs>=0)&(d.date.dt.year>=Y0)].sort_values("date").drop_duplicates("date")
    if len(d)<360 or s in S: return
    y=d.date.dt.year.values-Y0; mo=d.date.dt.month.values-1; k=(y*24+mo*2+(d.date.dt.day.values>15)); t=pd.DataFrame(dict(k=k,v=d.cfs.values)).groupby("k").v.agg(["median","size"]); t=t[t["size"]>=12]; h=np.full(NY*24,np.nan,"f4"); h[t.index.values]=np.log(np.maximum(t["median"].values,.01)); t=pd.DataFrame(dict(k=y*12+mo,v=d.cfs.values)).groupby("k").v.agg(["mean","size"]); t=t[t["size"]>=27]; m=np.full(NY*12,np.nan,"f4"); m[t.index.values]=np.log(np.maximum(t["mean"].values,.01)); q=np.full(ND,np.nan,"f4"); i=np.array([(x-d0).days for x in d.date.dt.date]); v=(i>=0)&(i<ND); q[i[v]]=np.log(np.maximum(d.cfs.values[v],.01)); S.append(s); H.append(h.reshape(NY,24)); M.append(m.reshape(NY,12)); D.append(q); O.append(src)
if not HELD:
    for f in sorted(glob.glob("raw/usgs/daily/*.csv.gz")): add(os.path.basename(f)[:-7],pd.read_csv(f,parse_dates=["date"]),"fetched")
if not HELD:      # MACH (Zenodo 18686475, CC BY 4.0): USGS's daily means 1980 to 2023 of 1,014 gauges, in one file
    import zipfile,io; zf=zipfile.ZipFile("raw/bulk/mach/discharge_cfs.zip")
    for f in sorted(zf.namelist()):
        s=f[-12:-4]
        if f.endswith(".csv") and s in want and s not in S:
            q=pd.read_csv(io.BytesIO(zf.read(f)),dtype={"site_no":str},usecols=["dateTime","X_00060_00003"]); q=pd.DataFrame(dict(date=pd.to_datetime(q.dateTime.astype(str).str[:10]),cfs=pd.to_numeric(q.X_00060_00003,errors="coerce"))).dropna(); add(s,q,"mach")
for f in sorted(glob.glob("/Users/mac/Fishing/data/raw/*/_shared/flow/short_daily.csv.gz")):
    q=pd.read_csv(f,dtype={"site_no":str}); q=q[q.site_no.isin(want)]; q["date"]=pd.to_datetime(q.date,errors="coerce"); q["cfs"]=pd.to_numeric(q.cfs,errors="coerce")
    for s,v in q.dropna(subset=["date","cfs"]).groupby("site_no"): add(s,v,"short")
DAY=set(np.load("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz")["site"].astype(str))      # records we hold whole but whose days that table lacks (gauges a name had kept out: b1)
for f in sorted(glob.glob("/Users/mac/Fishing/data/raw/*/_shared/flow/daily_*.csv")):
    s=os.path.basename(f)[6:-4]
    if s in g.index and s not in DAY and s not in S: add(s,pd.read_csv(f,parse_dates=["date"]),"held")
np.savez_compressed("out/new_half.npz",site=np.array(S,"U15"),half=np.array(H),month=np.array(M),Y0=Y0,src=np.array(O)); np.savez_compressed("out/new_days.npz",site=np.array(S,"U15"),q=np.array(D).T,day0=str(d0))
o=np.load("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz"); q=np.full((ND,o["q"].shape[1]),np.nan,"f4"); q[:len(o["q"])]=o["q"]; n=np.array(D).T; new=np.array([s not in set(o["site"]) for s in S]); np.savez("out/days.npz",site=np.r_[o["site"].astype("U20"),np.array(S,"U20")[new]],q=np.c_[q,n[:,new]] if new.any() else q,last=np.r_[[np.flatnonzero(np.isfinite(q[:,i])).max(initial=-1) for i in range(q.shape[1])],[np.flatnonzero(np.isfinite(n[:,i])).max(initial=-1) for i in np.flatnonzero(new)]])
print(pd.Series(O).value_counts().to_dict(),"| natural by the table",sum(s in g.index for s in S),"| days since 2010 of",len(o["site"])+int(new.sum()),"gauges; still without a daily record",len(want-set(S)))
