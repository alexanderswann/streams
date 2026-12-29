"""flow model, step 1a: the gauges (natural ones on a drawn stretch), their half-month flows (mean of ln cfs) for every year -> G.csv, hm.npy (gauge, year 1890-2026, half-month), day.npz (daily ln cfs 2011-2025)"""
import os,numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore"); S="../sm10/"; R="/Users/mac/Fishing/data/raw/"
BAD=r"\bDIV\b|DIVERS|\bPH\b|\bPP\b|POWER|TUNNEL|CANAL|\bCN\b|DITCH|WEIR|\bDAM\b|RESERVOIR,|AFTERBAY|FOREBAY|PIPE|FLUME|TAILRACE|SUPPLEMENTAL|COND|INFIL|\bONLY\b|JACKSON LK|OUTFLOW|OUTLET|SEWAGE|HATCHERY"
A=pd.read_csv(S+"ag.csv",dtype={"site_no":str}); X=pd.read_csv(S+"X.csv",low_memory=False); a=pd.read_csv(S+"Gx.csv",dtype={"site_no":str})[["map","site_no","station_nm","sid"]]; b=pd.read_csv(S+"Go2.csv",dtype={"site_no":str})[["map","site_no","station_nm","sid"]]; G=pd.concat([a,b]).drop_duplicates("site_no"); G=G[~G.station_nm.str.contains(BAD,case=False)]
man=set()
for m in G["map"].unique(): o=pd.read_csv(f"../sp/g_{m}.csv",dtype={"site_no":str}); man|=set(o[(o.man==True)|(o.bel==True)|(o.dam_days>=10)].site_no)
G=G[~G.site_no.isin(man|{"11354500","14158740","13047500"})]; G=G.merge(X.drop(columns=["down","name","region"],errors="ignore"),on=["map","sid"]).merge(A.drop_duplicates("site_no")[["site_no","km2","yrs","y0","y1","q7"]].rename(columns={"km2":"gkm2"}),on="site_no",how="left"); G=G[~G.below.astype(bool)&~G.below_div.fillna(False).astype(bool)] if G.below_div.dtype!=object else G[~G.below.astype(bool)&G.below_div.isna()]
o=pd.read_csv(S+"drainage_off.csv",dtype={"site":str}); off=set(o[o.e>np.log(1.5)].site); print("left out, their reach's drainage is over 1.5 times off (drainage-off.csv):",int(G.site_no.isin(off).sum()),"of",len(off)); G=G[~G.site_no.isin(off)]
# Reclamation's natural inflow of Jackson Lake (its outflow with the dam taken out): a natural gauge of 807 sq mi. Its other river series are USGS's own gauges; Whychus Creek near Sisters is measured below its canals
j=X[X.sid=="jackson_lake:s2390"].drop(columns=["down","name","region"],errors="ignore").assign(site_no="JCKQU",station_nm="JACKSON LAKE NATURAL INFLOW",gkm2=2090.1,yrs=15,y0=2011,y1=2026,q7=np.nan); G=pd.concat([G,j],ignore_index=True)
G["km2"]=G.gkm2.where(G.gkm2>0,G.area); G=G.reset_index(drop=True); D=pd.date_range("2010-10-01","2025-12-15"); Y0=1890; H=np.full((len(G),2027-Y0,24),np.nan,"f4"); Q={}; sh={}
for i,r in enumerate(G.itertuples()):
    f=f"{R}{r.map}/_shared/flow/daily_{r.site_no}.csv"
    if r.site_no=="JCKQU": d=pd.read_csv("hyd/hydromet_daily.csv.gz",parse_dates=["date"]); d=d[(d.station=="jck")&(d.param=="qu")].rename(columns={"value":"cfs"})[["date","cfs"]].sort_values("date"); d["cfs"]=d.cfs.rolling(5,center=True,min_periods=3).mean()
    elif os.path.exists(f): d=pd.read_csv(f,parse_dates=["date"])
    else:
        if r.map not in sh: sh[r.map]=pd.read_csv(f"{R}{r.map}/_shared/flow/short_daily.csv.gz",dtype={"site_no":str},parse_dates=["date"])
        d=sh[r.map]; d=d[d.site_no==r.site_no]
    d=d[d.cfs>=0].drop_duplicates("date"); 
    if not len(d): continue
    v=np.log(d.cfs.clip(lower=.01).values); h=(d.date.dt.month.values-1)*2+(d.date.dt.day.values>15); g=pd.DataFrame(dict(y=d.date.dt.year.values-Y0,h=h,v=v)).groupby(["y","h"]).v.agg(["mean","size"]); g=g[g["size"]>=10]; y,h=g.index.get_level_values(0).values,g.index.get_level_values(1).values; k=y>=0; H[i,y[k],h[k]]=g["mean"].values[k]
    s=pd.Series(v,index=d.date.values).reindex(D)
    if s.notna().sum()>=360: Q[r.site_no]=s.values.astype("f4")
ok=np.isfinite(H).sum((1,2))>=20; G=G[ok].reset_index(drop=True); np.save("hm.npy",H[ok]); G.to_csv("G.csv",index=False); np.savez_compressed("day.npz",q=np.array([Q[k] for k in G.site_no if k in Q]).T,site=np.array([k for k in G.site_no if k in Q],dtype="U20")); print(len(G),"natural gauges; daily since 2010-10:",sum(k in Q for k in G.site_no)); print(G.groupby("map").agg(n=("site_no","size"),old=("y1",lambda v:(v<1950).sum()),now=("y1",lambda v:(v>=2024).sum()),u5=("km2",lambda v:(v<12.95).sum()),u25=("km2",lambda v:(v<64.7).sum())).to_string()); print("reach's drainage off by over 1.3:",int((abs(np.log(G.area/G.km2))>np.log(1.3)).sum()))
