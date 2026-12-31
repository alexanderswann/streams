"""does trout water tell of springs where no thermometer stands? the hidden miss (ln real / est, late-summer low, mean of three splits) at places by what the map knows of trout there. All 14 maps. -> out/w1.pkl"""
import numpy as np,pandas as pd; z=dict(np.load("out/p.npz")); P=np.load("prod/places.npz"); n=len(z["site"]); KS=[]
for t in ("","s11","s12"):
    k=np.full((n,24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"]
    KS.append(k[:,12:20].min(1))
y=np.mean(KS,0); e=z["low"]-y; M=z["map"].astype(str); sid=P["sid"].astype(str); C=["trout_water","trout_found","trout_absent","trout_survey","brook_water","brook_found","state_class","dna_none","trout_none","trout_water_2024","trout_water_own_2024","crit_habitat","spp_found","trout_stocked","rock","green_dry","water_aug","lat","elev_m","canopy_pct","carb_in","shade_pct"]; o=[]
for m in sorted(set(M)-{""}):
    R=f"/Users/mac/Fishing/local/test5-{m}/output/{m}" if m in("central_vt","jackson","lexington_va") else f"/Users/mac/Fishing/output/{m}"; h=pd.read_csv(f"{R}/stream_reaches_ranked.csv",nrows=0).columns; r=pd.read_csv(f"{R}/stream_reaches_ranked.csv",usecols=["sid"]+[c for c in C if c in h],low_memory=False).drop_duplicates("sid").set_index("sid"); i=np.flatnonzero((M==m)&(sid!="")); t=r.reindex(sid[i]); t.index=i; o.append(t)
d=pd.concat(o); ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,list(z["names"]).index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); d["e"]=e[d.index]; d["y"]=y[d.index]; d["map"]=M[d.index]; d["carb"]=carb[d.index]; d["mi"]=z["km2"][d.index]/2.59; d["closed"]=z["closed"][d.index]; d["cold"]=P["cold"][d.index]; d["river"]=z["river"][d.index]; d["gauge"]=z["gauge"][d.index]; d["n"]=z["n"][d.index]; d.to_pickle("out/w1.pkl")
d=d[~d.closed&np.isfinite(d.e)]; EA=["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]; E=d["map"].isin(EA); print(len(d),{c:int(d[c].notna().sum()) for c in C if c in d})
W=lambda q:1/q.groupby("river").river.transform("size")
def row(t,q):
    if len(q)>5: print(f"  {t:46s} {len(q):4d} | real/est x{np.exp(q.e.median()):.2f} | miss {np.average(np.minimum(abs(q.e),1.5),weights=W(q)):.3f}")
for nme,v in (("East, limestone 20 %+, no thermometer",E&(d.carb>=20)&(d.cold==0)),("East, limestone, thermometer",E&(d.carb>=20)&(d.cold!=0)),("East, no limestone, under 25",E&(d.carb<20)&(d.mi<25)),("West",~E)):
    print(nme); q=d[v]; row("all",q)
    for c in ("trout_water","trout_found","trout_absent","trout_none","dna_none","trout_stocked","brook_found"):
        if c in q:
            for val,k in q.groupby(q[c].astype(str).str[:38]).size().sort_values(ascending=False).head(4).items(): row(f"{c} = {val}",q[q[c].astype(str).str[:38]==val])
