"""the usual flow of every stretch of a map (Lexington), all gauges and hand places in: as f3b.py, nothing hidden but in the leftovers -> use_<map>.npz (sid, K: ln cfs per km2 at 24 half-months, KT the trees alone)"""
from uf import *; import uf,sys,os
m=sys.argv[1]; G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; nG=len(G); A=pd.concat([G,S],ignore_index=True); cv=pd.read_pickle("cv.pkl"); al,p,hn=pd.read_pickle("cv_same.pkl")["par"]; print("settings (best where the river's other gauges and places are known)",al,p,hn)
x=pd.read_csv(f"ftx_{m}.csv",low_memory=False); x["km2"]=x.area.clip(lower=.03); f_=f"sc_{m}.csv"; uf.SCT=pd.concat([pd.read_csv("sc.csv")]+([pd.read_csv(f_)] if os.path.exists(f_) else [])).drop_duplicates("comid").set_index("comid")
# base flow and runoff: the spring map's files hold them for some maps only (Jackson: 3 of 23 gauges, 1 stretch in 6); StreamCat's are the same figures (at the 465 and 507 gauges with both: all the same)
for d_ in (A,x):
    for a_,b_ in (("bfi","bfiws"),("bficat","bficat"),("runoff","runoffws")): d_[a_]=pd.to_numeric(d_[a_],errors="coerce").fillna(uf.SCT[b_].reindex(d_.comid).set_axis(d_.index).where((d_.v2km2/d_.km2).between(1/3,3)))
# a stretch without a segment of its own in the national data takes the figures of the five near stretches that have one (near in miles and in size); small2.py: better so on this map
SEG=["nf7","nf8","nf9","nf10","qa_07","qa_08","qa_09","qa_10","runoff"]+[f"vic{i}" for i in range(1,13)]; from scipy.spatial import cKDTree; own=((x.v2km2/x.km2).between(.33,40)&x.nf8.notna()).values; o=np.flatnonzero((x.v2km2/x.km2).between(.5,2)&x.nf8.notna()); xm=np.c_[x.lon*np.cos(np.radians(x.lat)),x.lat]*69; tq=cKDTree(xm[o]); mis=np.flatnonzero(~own); V=x[SEG].astype(float).values; SCc=uf.SCT; SV=SCc.reindex(x.comid).astype(float).values; la_=np.log(x.km2.values); nc=[]; NV={}
dd,jj=tq.query(xm[mis],k=150); com=x.comid.values
for r,i in enumerate(mis):
    j=o[jj[r]]; j=j[np.argsort(dd[r]/3+abs(la_[j]-la_[i]))]; j=j[~pd.Series(com[j]).duplicated().values][:5]; V[i]=np.exp(np.nanmedian(np.log(np.clip(V[j],1e-4,None)),0)); nc.append(com[j[0]])
x[SEG]=V; x.loc[mis,"v2km2"]=x.km2.values[mis]; x.loc[mis,"comid"]=nc; x.loc[mis,"so"]=1; print("stretches given their near neighbours' figures",len(mis))
XA,nm=feats(A); XX,nx=feats(x); assert nm==nx; print(m,len(x),"stretches; features missing: gauges",round((XA==-99).mean(),3),"stretches",round((XX==-99).mean(),3)); q=pd.DataFrame(dict(f=nm,g=(XA==-99).mean(0),x=(XX==-99).mean(0))); print(q[(q.x-q.g).abs()>.08].round(2).to_string())
# the trees learned with figures that most of these stretches lack: they then take a branch no gauge stood on. In Central Vermont April came out a third too low that way (EPA's 17 soil and climate figures: scmap.py; found 2026-12-30)
lack=q[q.x>q.g+.5].f.tolist(); (lack and os.environ.get("LACK")!="ok") and sys.exit(f"STOP: {len(lack)} figures known at the gauges are missing on most stretches of {m}: {lack[:6]} ... load them first (scmap.py)")
la=np.log(A.km2.values.astype(float).clip(.02)); xy=np.c_[A.lon*np.cos(np.radians(A.lat)),A.lat].astype(float)*69.0; lx=np.log(x.km2.values); xx=np.c_[x.lon*np.cos(np.radians(x.lat)),x.lat].astype(float)*69.0; g=np.r_[cv["g"],cv["gh"]]; Y=U-la[:nG,None]; low=cv["low"]; ok=np.isfinite(low); w=np.clip(G.yrs.fillna(1).values/10,.3,1.); wl=np.r_[w,np.clip(S.n.values.astype(float)/8,.15,.8)*np.where(S.old.fillna(False).astype(bool),.7,1)]
# each stretch's river: the gauges' and hand places' river number where the river line is the same
pa={}; [pa.setdefault(k,r) for k,r,mm in zip(A.path,g,A["map"]) if mm==m and k==k]; gx=x.path.map(pa).fillna(-1).values if "path" in x else np.full(len(x),-1); print("stretches on a river with a gauge or a hand-measured place:",int((gx>=0).sum()))
tr=np.flatnonzero(ok); fi=pd.Series(g[tr]).map({r:i%8 for i,r in enumerate(np.random.default_rng(1).permutation(np.unique(g[tr])))}).values
def pair(t,Xe,n): b=t[t<nG]; return fit(XA[b],Y[b],w[b],n).predict(Xe),fit(XA[t],low[t],wl[t],n).predict(Xe)
R=Parallel(4)(delayed(pair)(tr[fi!=j],XA[tr[fi==j]],250) for j in range(8)); P,L=np.zeros((len(tr),24)),np.zeros(len(tr))
for j,(a,b) in enumerate(R): P[fi==j],L[fi==j]=a,b
px,l_=pair(tr,XX,500); ZH=np.array([0]*12+[.7,.8,1,1,1,1,.9,.8]+[0]*4); lev=lambda P,L:P+al*ZH*(L-P[:,12:20].min(1))[:,None]; P0,p0=lev(P,L),lev(px,l_); RQ=(.12,1.)
def cov2(xa,a,ga,xb,b,gb): return cov(xa,a,xb,b,p)+RQ[0]*(ga[:,None]==gb[None])*(ga[:,None]>=0)*np.exp(-abs(a[:,None]-b[None])/RQ[1])
bb=tr<nG; t=tr[bb]; Ci=np.linalg.solve(cov2(xy[t],la[t],g[t],xy[t],la[t],g[t])+np.diag(.06/w[t]),Y[t]-P0[bb]); r=low[tr]-P0[:,12:20].min(1); Li=np.linalg.solve(cov2(xy[tr],la[tr],g[tr],xy[tr],la[tr],g[tr])+np.diag(np.where(tr<nG,.06,hn or .25)/wl[tr]),r) if hn else None; K=np.zeros_like(p0)
for a in range(0,len(x),4000):
    s=slice(a,a+4000); K[s]=p0[s]+cov2(xx[s],lx[s],gx[s],xy[t],la[t],g[t])@Ci
    if hn: K[s]+=ZH*((cov2(xx[s],lx[s],gx[s],xy[tr],la[tr],g[tr])@Li)-(K[s][:,12:20].min(1)-p0[s][:,12:20].min(1)))[:,None]
np.savez_compressed(f"use_{m}.npz",without=int((XX[:,[nm.index(f) for f in nm if f.startswith("sc_")]]==-99).any(1).sum()),sid=x.sid.values.astype(str),km2=x.km2.values,K=K.astype("f4"),KT=p0.astype("f4"),river=gx); G2=G[G["map"]==m]; ix=pd.Series(np.arange(len(x)),index=x.sid); i=ix.reindex(G2.sid).values; k=np.isfinite(i); e=K[i[k].astype(int)]-Y[G2.index[k]]; print("at the map's own gauges (they are in it): typical times off",round(float(np.exp(np.median(abs(e)))),2)); c=K+lx[:,None]
print("late-summer usual cfs per sq mi by size:"); mi=x.km2/2.59; print(pd.DataFrame({str(b):np.exp(np.percentile(K[(mi>=b[0])&(mi<b[1])][:,12:20].min(1),[5,25,50,75,95]))*2.59 for b in ((0,.2),(.2,1),(1,5),(5,25),(25,100),(100,1e5))},index=[5,25,50,75,95]).round(3).to_string())
