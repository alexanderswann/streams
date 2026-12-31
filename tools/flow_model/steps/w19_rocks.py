"""do the rock formations under a creek and all that flows into it (state geological maps, by the length of the drawn creeks on each) explain what the model still misses at hidden rivers? argv: map build. -> out/w19_<map>.pkl (place, miss, shares)"""
import sys,time; sys.path[:0]=["prod","code"]; import numpy as np,pandas as pd,geopandas as gpd,shapely,stretches as S; t0=time.time(); m,built=sys.argv[1:3]; s=S.table(built); n=len(s); g=gpd.read_file(f"{built}/bedrock.gpkg"); print(m,n,"stretches",len(g),"units",round(time.time()-t0),"s",flush=True)
W=[("carb","limestone|dolo|marble|carbonate"),("basalt","basalt|greenstone|mafic|gabbro|diabase|amphibol|volcan"),("shale","shale|mudstone|claystone|slate|black"),("silt","siltstone"),("sand","sandstone|arenite|wacke|conglom"),("quartzite","quartzite|quartz"),("granite","granit|granod|tonalit|charnock|plut|diorit|monzon|syenit|pegmat|anorth"),("gneiss","gneiss|granul|mylon|catacl"),("schist","schist|phyll|mica"),("loose","sand,|gravel|alluv|clay|till|unconsol|terrace|colluv|loess")]
r=g.rocks.fillna("").str.lower()+" "+g.unit.fillna("").str.lower().where(g.rocks.fillna("").eq(""),""); M=np.zeros((len(g),len(W)))
import re
for i,x in enumerate(r):
    parts=[p.strip() for p in re.split("[,;]",x) if p.strip()][:3]
    for k,p in enumerate(parts):
        for j,(w,pat) in enumerate(W):
            if re.search(pat,p): M[i,j]+=(1,.5,.3)[k]; break
M/=np.maximum(M.sum(1,keepdims=True),1e-9); T=shapely.STRtree(g.geometry.values); A=np.zeros((n,len(W))); fr=(.1,.3,.5,.7,.9)
for f in fr: p=shapely.line_interpolate_point(np.asarray(list(s.line),object),f,normalized=True); a,b=T.query(p,predicate="within"); u,ix=np.unique(a,return_index=True); A[u]+=M[b[ix]]/len(fr)
L=shapely.length(np.asarray(list(s.line),object)); C=A*L[:,None]; down=s.down.values; o=np.argsort(s.km2.values,kind="stable"); 
for i in o:
    if down[i]>=0: C[down[i]]+=C[i]
V=C/np.maximum(C.sum(1,keepdims=True),1e-12); z=np.load("out/v14/out/p.npz"); K=np.full((3,len(z["site"])),np.nan)
for t,q0 in enumerate(("","s11","s12")):
    for f in range(4): q=np.load(f"out/v14/out/m3{q0}_{f}.npz"); K[t,q["i"]]=q["y"][:,12:20].min(1)
i=np.flatnonzero((z["map"]==m)&~z["closed"]&np.isfinite(K).all(0)&np.isfinite(z["low"])); at=S.standing(s,s.line.values,z["lat"][i],z["lon"][i],z["km2"][i],np.full(len(i),"")); j=pd.Series(np.arange(n),index=s.sid).reindex(at).values; ok=np.isfinite(j); i,j=i[ok],j[ok].astype(int); d=pd.DataFrame(V[j],columns=[w for w,_ in W]); d["i"]=i; d["site"]=z["site"][i]; d["river"]=z["river"][i]; d["miss"]=np.clip(z["low"][i]-K[:,i].mean(0),-1.5,1.5); d["low"]=z["low"][i]; d["km2"]=z["km2"][i]; d["lat"],d["lon"]=z["lat"][i],z["lon"][i]; d["gauge"]=z["gauge"][i]; d.to_pickle(f"out/w19_{m}.pkl"); print(len(d),"places",round(time.time()-t0),"s")
w=1/d.groupby("river").river.transform("size").values**.5
for c,_ in W:
    hi=d[c]>.5; q=d[c].values; print(f"  {c:10s} mean share {q.mean():.2f} | over half: {hi.sum():4d} places, low there {np.exp(np.average(d.low[hi],weights=w[hi]))*2.59 if hi.any() else 0:.3f} cfs/sq mi, model's miss {np.average(d.miss[hi],weights=w[hi]) if hi.any() else 0:+.2f} | corr of miss {np.corrcoef(q,d.miss)[0,1] if q.std()>0 else 0:+.2f}")
