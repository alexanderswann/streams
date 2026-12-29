"""step 1b: each gauge's usual flow (24 half-months) in today's climate: x[gauge, year, half-month] = a[gauge, half-month] + b[region, year, half-month], medians; today = the years from 1996 on -> usual.npy; features of its reach (nothing fitted to the gauge itself: NHDPlus's flow before its gauge adjustment) -> F.csv"""
import numpy as np,pandas as pd,geopandas as gpd,pyogrio,warnings; warnings.filterwarnings("ignore"); R="/Users/mac/Fishing/data/raw/"
G=pd.read_csv("G.csv",dtype={"site_no":str},low_memory=False); H=np.load("hm.npy"); Y0=1890; REG=dict(central_vt="ne",ne_ct="ne",central_pa="ma",se_pa="ma",lexington_va="va",smokies="s",n_georgia="s",w_nc="s",or_cascades="or",shasta_lassen="nc",feather_yuba="nc",s_sierra="ss",la="la",jackson="jk"); G["reg"]=G["map"].map(REG)
med=lambda v,ax: np.nanmedian(v,axis=ax); U=np.full((len(G),24),np.nan); B={}
sm=lambda A: np.nanmean([np.roll(A,k,axis=-1) for k in(-1,0,1)],axis=0)
for r in G.reg.unique():
    i=np.flatnonzero(G.reg==r); x=H[i]; a=med(x,1); a=np.where(np.isfinite(a),a,np.nanmean(a,1)[:,None])
    for _ in range(12):
        e=x-a[:,None]; n=np.isfinite(e).sum(0); b=np.where(n>=3,med(e,0),np.nan); a=np.where(np.isfinite(med(x-np.nan_to_num(b)[None],1)),med(x-np.nan_to_num(b)[None],1),a); 
    b=np.where(np.isfinite(b),b,np.nan); rec=np.nanmedian(b[1996-Y0:2026-Y0],0); B[r]=b; U[i]=sm(a+np.nan_to_num(rec)); own=x[:,1996-Y0:2026-Y0]; ny=np.isfinite(own).sum(1); o=sm(np.where(ny>=10,med(own,1),a+np.nan_to_num(rec))); U[i]=np.where((ny>=10).all(1)[:,None],o,U[i])
np.save("usual.npy",U); pd.to_pickle(B,"yearfx.pkl")
# how good is a short record's usual, brought to today: 3 and 5 random years of gauges with 25+ years since 1996
rng=np.random.default_rng(1); T=[]
for g in np.flatnonzero((np.isfinite(H[:,1996-Y0:2026-Y0]).sum(1)>=22).all(1)):
    b=B[G.reg[g]]; full=np.nanmedian(H[g,1996-Y0:2026-Y0],0); ys=np.flatnonzero(np.isfinite(H[g]).all(1)); rec=np.nanmedian(b[1996-Y0:2026-Y0],0)
    for k in (1,3,5):
        t=rng.choice(ys[ys+Y0<1996] if (ys+Y0<1996).sum()>=k else ys,k,replace=False); raw=np.nanmedian(H[g,t],0); adj=np.nanmedian(H[g,t]-np.nan_to_num(b[t]),0)+np.nan_to_num(rec); T.append((k,np.median(abs(raw-full)),np.median(abs(adj-full))))
t=pd.DataFrame(T,columns=["years","raw","adjusted"]); print("a short record's usual against the gauge's own since 1996, typical factor:",np.exp(t.groupby("years").median()).round(2).to_string())
O=[]
for m in G["map"].unique():
    n=pd.read_csv(f"{R}{m}/_shared/flow/natural_flows.csv"); n=n[(n.variable=="estimated")&(n.statistic=="mean")]; n=n.groupby(["comid","month"]).value.median().unstack(); n.columns=[f"nf{c}" for c in n.columns]; v=pyogrio.read_dataframe(f"{R}{m}/_shared/flow/nhdplus_v2.gpkg",read_geometry=False).drop_duplicates("comid").set_index("comid"); g=G[G["map"]==m]; c=g.comid; z=pd.DataFrame(index=g.index); da=v.totdasqkm.reindex(c).values.astype(float); z["v2km2"]=da
    for k in n.columns: z[k]=n[k].reindex(c).values/np.maximum(da,.01)
    for k in ("qa_07","qa_08","qa_09","qa_10","qe_ma"): z[k]=pd.to_numeric(v[k],errors="coerce").reindex(c).values/np.maximum(da,.01) if k in v else np.nan
    z["so"]=pd.to_numeric(v.streamorde,errors="coerce").reindex(c).values
    try: s=pd.read_csv(f"{R}{m}/_shared/flow/stats/streamcat.csv.gz").drop_duplicates("comid").set_index("comid"); z["runoff"]=s.runoffws.reindex(c).values
    except FileNotFoundError: z["runoff"]=np.nan
    O.append(z)
F=pd.concat(O).reindex(G.index); G=pd.concat([G,F],axis=1); G.to_csv("F.csv",index=False); print("with natural flows",G.nf8.notna().sum(),"of",len(G),"| NHDPlus drainage off by 1.3+:",int((abs(np.log(G.v2km2/G.km2))>np.log(1.3)).sum())); mid=lambda h:U[:,h]
for mo in (7,8,9,10): e=np.log(G[f"nf{mo}"]*G.km2)-U[:,(mo-1)*2:(mo-1)*2+2].mean(1); e=e[(G.v2km2/G.km2).between(.7,1.4)]; print("natural-flows month",mo,"typical factor off",round(float(np.exp(e.abs().median())),2),"lean",round(float(np.exp(e.median())),2),len(e.dropna()))
