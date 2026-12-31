"""is the natural-flows model (and NHDPlus's flows) a help or a leak? The trees of RESULTS-11 with and without them: at gauges it may have learned from, at gauges begun after 2012, and at hand-measured places without a gauge on the river. All 14 maps, closed rivers out."""
import os,sys,time,numpy as np,pandas as pd,csv; HERE=os.getcwd(); sys.path.insert(0,HERE+"/code"); FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"; os.chdir(FM); sys.path.insert(0,FM); import uf; from uf import rivers,feats; os.chdir(HERE); from models import et; t0=time.time()
G=pd.read_csv(FM+"F.csv",dtype={"site_no":str},low_memory=False); U=np.load(FM+"usual.npy"); S=pd.read_csv(FM+"hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; nG=len(G); A=pd.concat([G,S],ignore_index=True); cv=pd.read_pickle(FM+"cv.pkl"); g=np.r_[cv["g"],cv["gh"]]; la=np.log(A.km2.values.astype(float).clip(.02)); os.chdir(FM); X,nm=feats(A); os.chdir(HERE)
closed=set(pd.read_csv("closed_rivers.csv",dtype={"site":str}).site); bad=set(g[:nG][G.site_no.isin(closed).values]); op=~np.isin(g,list(bad)); Y=np.full((len(A),24),np.nan); Y[:nG]=U-la[:nG,None]; low=np.r_[Y[:nG,12:20].min(1),S.est.values.astype(float)-la[nG:]]; w=np.clip(G.yrs.fillna(1).values/10,.3,1.); wl=np.r_[w,np.clip(S.n.values.astype(float)/8,.15,.8)*np.where(S.old.fillna(False).astype(bool),.7,1)]; isg=np.arange(len(A))<nG; ok=np.isfinite(low)&op
R=np.unique(g[ok]); fo=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%8)); fold=np.array([fo.get(x,-1) for x in g]); mi=np.exp(la)/2.59; gr=set(g[:nG]); lone=~isg&~np.isin(g,list(gr)); new=isg&np.r_[(G.y0>=2012).values,np.zeros(len(S),bool)]; oldg=isg&np.r_[(G.y0<2005).values,np.zeros(len(S),bool)]
SET={"all it had":nm,"without natural flows":[n for n in nm if not n.startswith("nf")],"without nf, NHDPlus qa":[n for n in nm if n[:2] not in("nf","qa")],"without nf, qa, bfi, runoff":[n for n in nm if n[:2] not in("nf","qa") and "bfi" not in n and "runoff" not in n]}
print(len(nm),"descriptions; gauges",(ok&isg).sum(),"begun since 2012",(ok&new).sum(),"hand-measured places without a gauge on the river",(ok&lone).sum())
for t,c in SET.items():
    ci=[nm.index(n) for n in c]; P=np.full(len(A),np.nan)
    for k in range(8): tr=np.flatnonzero(ok&(fold!=k)); e=np.flatnonzero(ok&(fold==k)); P[e]=et(X[tr][:,ci],low[tr],wl[tr],X[e][:,ci],n=120)
    s=f"{t:28s} {len(ci):3d}"
    for n2,b in (("gauges before 2005",oldg),("gauges since 2012",new),("places by hand",lone),("by hand <5 sq mi",lone&(mi<5))): e=abs(P-low)[ok&b]; s+=f" | {n2} {len(e)}: {np.minimum(e,1.5).mean():.3f} x{np.exp(np.median(e)):.2f}"
    print(s,f"{time.time()-t0:.0f}s",flush=True)
nf=np.log(A[["nf7","nf8","nf9","nf10"]].min(axis=1).clip(lower=1e-4)).values; v=(A.v2km2/A.km2).between(.7,1.4).values&np.isfinite(nf); s="natural flows itself (lowest month's mean, its lean taken out)"
for n2,b in (("gauges before 2005",oldg),("gauges since 2012",new),("places by hand",lone)): e=(nf-low)[ok&b&v]; e=e-np.median((nf-low)[ok&v]); s+=f" | {n2} {len(e)}: {np.minimum(abs(e),1.5).mean():.3f} x{np.exp(np.median(abs(e))):.2f}"
print(s)
