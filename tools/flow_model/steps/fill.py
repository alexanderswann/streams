"""the usual flow of every stretch of a map, and the same function with rivers hidden. fill(m, hide) -> ln cfs a km2 at 24 half-months for each stretch, learned without the places in hide; then along the water: a stretch carries at least its largest inflow.
argv: map -> out/f_<map>.npz: K (nothing of the open rivers hidden) and H (each place of the box read from the map filled without its river)"""
import sys; sys.path.insert(0,"code"); A3=sys.argv[1:]; sys.argv=["x"]; from h1 import *; import pickle
JOBS_=int(__import__("os").environ.get("CORES","4"))
def stretch_table(m):
    s=dict(np.load(f"out/s_{m}.npz")); l=dict(np.load(f"out/l_{m}.npz")); assert list(s["names"])==nm and list(l["names"])==list(z["lnames"]) and (s["sid"]==l["sid"]).all(); return s,l["L"]
def grow(F,rows,y,w,B,n,leaf=2):
    from sklearn.ensemble import ExtraTreesRegressor as ET; return ET(n,min_samples_leaf=leaf,max_features=.4,n_jobs=JOBS_,random_state=1).fit(F[rows],y[rows],w[rows]).predict(B)
def local_at(F,FB,tr,xb,lb,n=200,sill=.05,mi=15,hn=.25):
    t=tr[have[tr]]; fi=grp(tr,5,1); b=have[tr]; P,l=np.zeros((len(tr),24)),np.zeros(len(tr)); lev=lambda P,l:P+ZH*(l-P[:,12:20].min(1))[:,None]; pair=lambda u,B,n:(grow(F,u[have[u]],T,wy,B,n),grow(F,u,low,wl,B,n)); a,c=pair(tr,FB,n)
    for j in range(5): P[fi==j],l[fi==j]=pair(tr[fi!=j],F[tr[fi==j]],80)
    P0,p0=lev(P,l),lev(a,c); q=p0+krige(XY[t],la[t],T[t]-P0[b],wy[t],xb,lb,sill=sill,mi=mi); e=krige(XY[tr],la[tr],low[tr]-P0[:,12:20].min(1),wl[tr]*np.where(g[tr],1,.06/hn),xb,lb,sill=sill,mi=mi); return q+ZH*(e-(q[:,12:20].min(1)-p0[:,12:20].min(1)))[:,None]
def around_at(FB,m,keepout,xb,lb,reach=150):
    F=SETS["X"]; d=z["d_"+m]; ok=op&g&np.isfinite(Y12).all(1)&~keepout&np.isfinite(X[:,nm.index("elev")]); tr=np.flatnonzero(ok&(d<=reach)); w=wy*np.where(sure,1,.33); fi=grp(tr,4,1); inn=np.zeros((len(tr),12)); p=grow(F,tr,Y12,w,FB,200)
    for j in range(4): inn[fi==j]=grow(F,tr[fi!=j],Y12,w,F[tr[fi==j]],80)
    p=p+krige(XY[tr],la[tr],Y12[tr]-inn,w[tr],xb,lb,sill=.05,mi=30); t=np.flatnonzero(have&~keepout); A=np.c_[F[t],Y12[t],Y12[t]-Y12[t].mean(1)[:,None]]; from sklearn.ensemble import ExtraTreesRegressor as ET; return up(p)+ET(200,min_samples_leaf=4,max_features=.4,n_jobs=JOBS_,random_state=1).fit(A,(T-up(Y12))[t],wy[t]).predict(np.c_[FB,p,p-p.mean(1)[:,None]])
def usual_at(m,XB,LB,lat,lon,km2,keepout):
    """XB, LB: the descriptions of any stretches; keepout: the places not to learn from"""
    tr=np.flatnonzero(own&~keepout); lb=np.log(km2); xb=xy(lat,lon); A=local_at(SETS["XL"],na(np.c_[XB,LB]),tr,xb,lb); B=local_at(SETS["X"],na(XB),tr,xb,lb); C=around_at(na(XB),m,keepout,xb,lb); return (A+B+C)/3
def downstream(Y,km2,down,fixed=None):
    """a stretch carries at least its largest inflow (ln cfs a km2 in and out)"""
    Q=Y+np.log(km2)[:,None]; o=np.argsort(km2,kind="stable"); n=len(km2); deg=np.bincount(down[down>=0],minlength=n); st=list(np.flatnonzero(deg==0)); Q=Q.copy(); moved=0
    while st:
        i=st.pop(); k=down[i]
        if k>=0:
            if km2[i]<=1.02*km2[k] and (fixed is None or not fixed[k]): moved+=int((Q[i]>Q[k]+.1).any()); Q[k]=np.maximum(Q[k],Q[i])
            deg[k]-=1
            if deg[k]==0: st.append(k)
    return Q-np.log(km2)[:,None],moved
if __name__=="__main__":
    for m in A3:
        t0=time.time(); s,LB=stretch_table(m); XB=s["X"]; K=usual_at(m,XB,LB,s["lat"],s["lon"],s["km2"],np.zeros(n,bool)); K2,mv=downstream(K,s["km2"],s["down"]); print(m,len(K),"stretches filled",round(time.time()-t0),"s; lifted by their inflow over 10 %",mv,flush=True)
        b=np.load(f"out/b_{m}.npz"); i,at=b["rows"],b["stretch"]; k=op[i]&own[i]; i,at=i[k],at[k]; H1=np.full((len(la),24),np.nan)
        for f_ in range(10):
            j=fold[i]==f_
            if j.any(): H1[i[j]]=usual_at(m,XB[at[j]],LB[at[j]],s["lat"][at[j]],s["lon"][at[j]],s["km2"][at[j]],fold==f_)
        np.savez_compressed(f"out/f_{m}.npz",K=K2.astype("f4"),H=H1,at=at,rows=i); print("hidden",round(time.time()-t0),"s"); P=load(["xl","x","around"]); show({"table of gauges":(P["xl"]+P["x"]+P["around"])/3,"read off the map":H1},["table of gauges","read off the map"]) if m==A3[-1] else None
        mi=s["km2"]/2.59; print("late-summer usual cfs a sq mi, 5 25 50 75 95 of 100:"); 
        for lo,hi in ((0,.25),(.25,1),(1,5),(5,15),(15,100),(100,1e9)): v=(mi>=lo)&(mi<hi); print(f"   {lo}-{hi}: {np.round(np.exp(np.percentile(K2[v][:,12:20].min(1),[5,25,50,75,95]))*2.59,3)}")
