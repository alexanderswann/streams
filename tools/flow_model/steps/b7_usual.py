"""the usual flow of today's climate, one rule for every gauge, held or fetched: the middle over the years since 1996 of each half-month's middle day (and each month's mean); a record with fewer than 12 of those years, or older, is brought there by its neighbours' same years -> out/u7.npz (site, U12, T24, n24: years since 1996)"""
import sys; sys.path.insert(0,"code"); from common import *; import warnings; warnings.filterwarnings("ignore"); u=dict(np.load("out/um.npz",allow_pickle=True)); site=u["site"].astype("U15"); g=pd.read_csv("out/g.csv",dtype={"site":str}); Y0=int(u["Y0"]); la,lo=g.lat.values,g.lon.values; HF,MO=u["half"].astype("f4"),u["X"].astype("f4"); assert (site==g.site.values.astype("U15")).all()
if os.path.exists("out/new_half.npz"):
    q=np.load("out/new_half.npz"); ix={s:i for i,s in enumerate(site)}; n=0
    for j,s in enumerate(q["site"]):
        if s in ix: i=ix[s]; HF[i]=q["half"][j]; m=q["month"][j]; MO[i]=np.where(np.isfinite(m),m,MO[i]); n+=1
    print("fetched records in",n)
_p=np.load("out/p.npz"); HUSH=np.isin(site,_p["site"][_p["closed"]&_p["gauge"]].astype("U15")); _c=pd.read_csv("closed_rivers_2.csv",dtype={"site":str}); _o=_p["site"][_p["gauge"]&~_p["closed"]].astype("U15"); HUSH|=np.isin(site,[x for x in _c.site if x not in set(_o)]); print("never opened, kept apart:",HUSH.sum())
def usual(X,since=1996,need=12):
    P=X.shape[2]; R=slice(since-Y0,None); cnt=np.isfinite(X).sum(1).min(1); rec=np.isfinite(X[:,R]).sum(1).min(1); LONG=np.flatnonzero(rec>=need); A=np.nanmedian(X[LONG][:,R],1); E=X[LONG]-A[:,None]; U=np.full((len(X),P),np.nan); U[LONG]=A; isl=np.zeros(len(X),bool); isl[LONG]=True
    k_=~HUSH[LONG]; LONG,E=LONG[k_],E[k_]      # the rivers never opened help no other gauge, not even with their years
    for j in np.flatnonzero(~isl&(cnt>0)):
        d=miles(la[j],lo[j],la[LONG],lo[LONG]); o=np.argsort(d)[:12]; w=np.exp(-d[o]/60)+1e-6; e=E[o]; f=np.isfinite(e); b=np.where(f.sum(0)>=3,(np.where(f,e,0)*w[:,None,None]).sum(0)/np.maximum((f*w[:,None,None]).sum(0),1e-9),0); v=X[j]-np.clip(b,-1.5,1.5); y=np.arange(len(v))+Y0; k=np.isfinite(v).any(1); v=v if (k&(y>=since)).sum()<5 else np.where((y>=since)[:,None],v,np.nan) if np.isfinite(v[y>=since]).sum(0).min()>=5 else v; U[j]=np.nanmedian(v,0)
    print(P,"parts: long",len(LONG),"brought by neighbours",int((~isl&(cnt>0)).sum())); return U,rec
U12,_=usual(MO); T24,n24=usual(HF); _z=np.load("out/t24.npz"); T0=pd.DataFrame(_z["T"],index=_z["site"]).groupby(level=0).first().reindex([str(x) for x in site]).values;      # by gauge number: the list of gauges changes
f_=np.isfinite(T0).all(1)&~np.isfinite(T24).all(1); T24[f_]=T0[f_]+np.log(g.km2.values)[f_][:,None]-.06; print("kept from the table before",f_.sum()); np.savez_compressed("out/u7.npz",site=site,U12=U12.astype("f4"),T24=T24.astype("f4"),n24=n24)
t=T0; ln=np.log(g.km2.values)[:,None]; e=T24-ln-t; k=np.isfinite(e).all(1); L=k&(n24>=12); print("against the table in use: gauges",k.sum(),"middle x",np.exp(np.median(e[k])).round(3),"typically apart x",np.exp(np.median(abs(e[k]))).round(3),"| long ones",L.sum(),np.exp(np.median(e[L])).round(3),np.exp(np.median(abs(e[L]))).round(3))
