"""the usual flow of today's climate, by the tested rule (T2: a year counts half as much every 20 years): weighted middle over the years of each half-month and month; a short or old record is brought there by its neighbours' same years -> out/uw.npz (site, U12, T24). env HALFLIFE"""
import sys; sys.path.insert(0,"code"); from common import *; import warnings; from numba import njit; warnings.filterwarnings("ignore"); u=dict(np.load("out/um.npz",allow_pickle=True)); u["site"]=u["site"].astype("U15"); g=pd.read_csv("out/g.csv",dtype={"site":str}); HLF=float(os.environ.get("HALFLIFE",20)); Y0=int(u["Y0"]); la,lo=g.lat.values,g.lon.values; assert (u["site"]==g.site.values.astype("U15")).all(); END=2025
@njit(cache=True)
def wmed(V,w):      # V[place,year,part], weights by year -> weighted middle
    n,Y,P=V.shape; out=np.full((n,P),np.nan)
    for i in range(n):
        for p in range(P):
            v=V[i,:,p]; k=np.isfinite(v)&(w>0)
            if k.sum()<1: continue
            a=v[k]; b=w[k]; o=np.argsort(a); a=a[o]; b=b[o]; c=np.cumsum(b)-.5*b; h=.5*b.sum(); out[i,p]=np.interp(h,c,a)
    return out
def usual(X):
    P=X.shape[2]; yr=np.arange(X.shape[1])+Y0; w=np.where(yr<=END,.5**((END-yr)/HLF),1.); ok=np.isfinite(X); cnt=ok.sum(1).min(1); eff=(ok*w[None,:,None]).sum(1).min(1); LONG=np.flatnonzero((cnt>=25)&(eff>=8)); X=X.astype("f8"); U=wmed(X,w); E=X[LONG]-U[LONG][:,None]; out=np.full(U.shape,np.nan); out[LONG]=U[LONG]; isl=np.zeros(len(X),bool); isl[LONG]=True; B=X.copy()
    for j in np.flatnonzero(~isl&(cnt>0)):
        d=miles(la[j],lo[j],la[LONG],lo[LONG]); o=np.argsort(d)[:12]; k=np.exp(-d[o]/60)+1e-6; e=E[o]; f=np.isfinite(e); s=(f*k[:,None,None]).sum(0); b=np.where(f.sum(0)>=3,(np.where(f,e,0)*k[:,None,None]).sum(0)/np.maximum(s,1e-9),0); B[j]=X[j]-np.clip(b,-1.5,1.5)
    S=~isl&(cnt>0); out[S]=wmed(B[S],np.maximum(w,.05)); print(P,"parts; long records",len(LONG),"| brought by neighbours",int(S.sum())); return out
U12=usual(u["X"]); T24=usual(u["half"]); np.savez_compressed("out/uw.npz",site=u["site"],U12=U12.astype("f4"),T24=T24.astype("f4"))
la_=np.log(g.km2.values); t=np.load("out/t24.npz"); T=t["T"]+0; e=T24-la_[:,None]-T; k=np.isfinite(e).all(1); print("gauges with half-months",k.sum(),"| today's table against the new: middle",np.exp(np.median(e[k],0)).round(2),"spread x",np.exp(np.percentile(abs(e[k]),75)).round(2)); e=U12-u["U"]; k=np.isfinite(e).all(1); print("months: middle x",np.exp(np.median(e[k],0)).round(2),"East",np.exp(np.median(e[k&(lo>-95)],0)).round(2),"West",np.exp(np.median(e[k&(lo<-95)],0)).round(2))
