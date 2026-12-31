"""day by day on hidden rivers: usual flow (several) x the news of the gauges that still report, blended as the page does; days within 25 and 50 % by season and size. Open gauges in the three boxes, October 2010 - December 2025"""
import sys; sys.path.insert(0,"code"); A_=sys.argv; sys.argv=["x"]; from h1 import *; import datetime as dt,csv; from numpy.linalg import solve
dz=dict(np.load("out/days.npz")); site={s:i for i,s in enumerate(dz["site"])}; import os
DQ=dz["q"]; day0=dt.date(2010,10,1)
if os.environ.get("WIN"): i0=(dt.date(2019,10,1)-day0).days; DQ=DQ[i0:(dt.date(2024,9,30)-day0).days+1]; day0=dt.date(2019,10,1)      # the five years with rain
ND=DQ.shape[0]; days=[day0+dt.timedelta(i) for i in range(ND)]; mo=np.array([d.month for d in days]); hx=np.array([(d.month-1)*2+(d.day-8)/15 for d in days]); hi=np.floor(hx).astype(int); hf=hx-hi; onday=lambda U:U[...,hi%24]*(1-hf)+U[...,(hi+1)%24]*hf
last={s:2025 if v>=5357 or 4800<=v<=4850 else 0 for s,v in zip(dz["site"],dz["last"])}
rows=np.array([i for i in np.flatnonzero(g) if z["site"][i] in site and np.isfinite(T[i]).all()]); Q=np.array([DQ[:,site[z["site"][i]]] for i in rows]).astype("f8"); own_=onday(T[rows])+la[rows][:,None]; Z=Q-own_; live=np.array([last.get(z["site"][i],0)>=2025 for i in rows]); opn=op[rows]
BX14=[[float(q_[c_]) for c_ in "wsen"] for q_ in csv.DictReader(open("raw/boxes.csv"))]; NEAR14=np.min([np.hypot(*(XY[rows]-np.c_[tuple(xy(np.clip(z["lat"][rows],b_[1],b_[3]),np.clip(z["lon"][rows],b_[0],b_[2])).T)]).T) for b_ in BX14],0)      # miles to the nearest of the 14 maps: what is told of the maps isn't learned in deserts far away
SEA={"Jan-Mar":np.isin(mo,[1,2,3]),"Apr-Jun":np.isin(mo,[4,5,6]),"Jul-Oct":np.isin(mo,[7,8,9,10]),"Nov-Dec":np.isin(mo,[11,12])}
_f=lambda c:np.where(np.isfinite(X[:,nm.index(c)]),X[:,nm.index(c)],np.nanmedian(X[:,nm.index(c)])).astype(float); LIKE=[] if os.environ.get("PAGEK") else [(_f("tmean9120")[rows],3.1),(_f("precip9120")[rows],.36)]; REACH=100 if os.environ.get("PAGEK") else 150      # likeness of basins in yearly warmth (C) and rain (ln): e7_tune.py
def news(i,use,L=60.,S=6*np.log(10),nug=.08,M=4.,reach=REACH,V=Z):
    """the day's news at rows[i] from the gauges in use: simple kriging with a mean, as the page's"""
    d=np.hypot(*(XY[rows]-XY[rows[i]]).T); k=np.flatnonzero(use&(r[rows]!=r[rows[i]])&(d<=reach)); k=k[np.argsort(d[k])][:25]; a=rows[k]; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1]); D=D/L+abs(la[a][:,None]-la[a][None])/S+sum(abs(v[k][:,None]-v[k][None])/w for v,w in LIKE); d0=d[k]/L+abs(la[a]-la[rows[i]])/S+sum(abs(v[k]-v[i])/w for v,w in LIKE); C=np.exp(-D)+M+nug*np.eye(len(k)); c0=np.exp(-d0)+M; v=np.where(V[k]>-20,V[k],np.nan); m=np.isfinite(v); out=np.full(ND,np.nan); key=np.packbits(m,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        t=np.flatnonzero(inv==q); j=np.flatnonzero(m[:,t[0]])
        if len(j)>=2: out[t]=solve(C[np.ix_(j,j)],c0[j])@v[np.ix_(j,t)]
    return out
def right(p,t,by): a,b=np.exp(p),np.exp(t); return np.where(np.isfinite(p)&np.isfinite(t),(abs(a/b-1)<=by)|((a<.1)&(b<.1)),np.nan)
SZ=np.array(["<15","15-100",">100"])[np.digitize(z["km2"]/2.59,[15,100])]
def table(E,Q,idx,names):
    for m in MAPS:
        s=z["d_"+m][rows[idx]]<=0; print(f"{m}: {s.sum()} open gauges ("+", ".join(f"{(SZ[rows[idx]][s]==c).sum()} {c}" for c in("<15","15-100",">100"))+"), days within 25 % / 50 %")
        for n in names:
            a,b=right(E[n],Q[idx],.25),right(E[n],Q[idx],.5); t=f"  {n:24s}"
            for c in("Jan-Mar","Apr-Jun","Jul-Oct","Nov-Dec"): t+=f" {c} {100*np.nanmean(np.nanmean(a[s][:,SEA[c]],1)):.0f}/{100*np.nanmean(np.nanmean(b[s][:,SEA[c]],1)):.0f}"
            t+=" | Jul-Oct by size"
            for c in("<15","15-100",">100"): v=s&(SZ[rows[idx]]==c); t+=f" {c} {100*np.nanmean(np.nanmean(a[v][:,SEA['Jul-Oct']],1)):.0f}/{100*np.nanmean(np.nanmean(b[v][:,SEA['Jul-Oct']],1)):.0f}" if v.any() else f" {c} -"
            print(t)
if __name__=="__main__":
    P=load(["old"]); P["blend"]=final(); P["own usual"]=T; box=np.min([z["d_"+m] for m in MAPS],0)[rows]<=0; idx=np.flatnonzero(box&opn&np.isfinite(P["blend"][rows]).all(1)&(np.isfinite(Q).sum(1)>300)); use=live&opn; t0=time.time(); N=np.array([news(i,use) for i in idx]); E={n:onday(P[n][rows[idx]])+la[rows[idx]][:,None]+N for n in("old","blend","own usual")}; print(len(idx),"gauges",round(time.time()-t0),"s; live donors",use.sum()); table(E,Q,idx,list(E)); np.savez_compressed("out/e1.npz",idx=idx,rows=rows,N=N)
