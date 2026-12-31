"""step 1c, second round: trees on all we hold of the reach (basin height, snow heights, VIC months, summer rain), the late-summer level learned from the gauges and 1,150 hand-measured places together, the neighbours' leftover kriged (gauges for the whole year, hand places for late summer). Each river hidden with its gauges and its hand places -> cv.pkl"""
from uf import *; import itertools,sys
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; nG=len(G); A=pd.concat([G,S],ignore_index=True); g=rivers(A); la=np.log(A.km2.values.astype(float).clip(.02)); X,nm=feats(A); BL=[i for i,n in enumerate(nm) if n.startswith("sc_") or n in ("bud","sno")]; X[np.ix_((A["map"]==sys.argv[1]).values,BL)]=-99; print("blanked",len(BL),"figures at",int((A["map"]==sys.argv[1]).sum()),"places of",sys.argv[1]); xy=np.c_[A.lon*np.cos(np.radians(A.lat)),A.lat].astype(float)*69.0
Y=U-la[:nG,None]; low=np.r_[Y[:,12:20].min(1),S.est.values.astype(float)-la[nG:]]; w=np.clip(G.yrs.fillna(1).values/10,.3,1.); wl=np.r_[w,np.clip(S.n.values.astype(float)/8,.15,.8)*np.where(S.old.fillna(False).astype(bool),.7,1)]; ok_=np.isfinite(low); print(nG,"gauges,",len(S),"hand places,",len(set(g)),"rivers")
import os; SAME=os.environ.get("SAME")=="1"; gr=g.copy(); g=np.arange(len(A)) if SAME else g
f10=pd.Series(g).map({r:i%10 for i,r in enumerate(np.random.default_rng(3).permutation(np.unique(g)))}).values; gi=np.arange(len(A))<nG
def outer(f):
    tr=np.flatnonzero((f10!=f)&ok_); te=np.flatnonzero(f10==f); fi=pd.Series(g[tr]).map({r:i%6 for i,r in enumerate(np.random.default_rng(f).permutation(np.unique(g[tr])))}).values; P=np.zeros((len(tr),24)); L=np.zeros(len(tr))
    def pair(t,e,n): b=t[t<nG]; return fit(X[b],Y[b],w[b],n).predict(X[e]),fit(X[t],low[t],wl[t],n).predict(X[e])
    for j in range(6): P[fi==j],L[fi==j]=pair(tr[fi!=j],tr[fi==j],200)
    p,l=pair(tr,te,400); return f,te,p,l,tr,P,L
R=Parallel(4)(delayed(outer)(f) for f in range(10)); ZH=np.array([0]*12+[.7,.8,1,1,1,1,.9,.8]+[0]*4)
RQ=(0.,1.) if not SAME else (.12,1.)
def cov2(a,b,p,q=None):      # with SAME the same river counts more, the nearer in size the more
    q=q or RQ; C=cov(xy[a],la[a],xy[b],la[b],p); return C+q[0]*(gr[a][:,None]==gr[b][None])*np.exp(-abs(la[a][:,None]-la[b][None])/q[1])
def level(P,L,al): return P+al*ZH*(L-P[:,12:20].min(1))[:,None]      # the late-summer level pulled to the one learned with the hand places
def krig(al,p,nug,hn=None,ph=None):
    K=np.zeros((len(A),24))
    for f,te,p_,l_,tr,P,L in R:
        P0,p0=level(P,L,al),level(p_,l_,al); b=tr<nG; t=tr[b]; C=cov2(t,t,p)+np.diag(nug/w[t]); K[te]=p0+cov2(te,t,p)@np.linalg.solve(C,Y[t]-P0[b])
        if hn is not None:      # late summer: gauges and hand places together, on the level
            r=low[tr]-P0[:,12:20].min(1); C=cov2(tr,tr,ph)+np.diag(np.where(tr<nG,nug,hn)/wl[tr]); e=cov2(te,tr,ph)@np.linalg.solve(C,r); q=p0+cov2(te,t,p)@np.linalg.solve(cov2(t,t,p)+np.diag(nug/w[t]),Y[t]-P0[b]); d=e-(q[:,12:20].min(1)-p0[:,12:20].min(1)); K[te]=q+ZH*d[:,None]
    return K
Yg=lambda K:np.minimum(abs(K[:nG]-Y),1.5); su=slice(12,20); res=[]
for al in (0,.5,1.):
    for p in itertools.product([.05,.1],[15,40],[1.5],[.02,.06],[150]):
        for hn in (None,.1,.25): K=krig(al,p,.06,hn,(p[0],p[1],p[2],p[3],p[4])); res.append((Yg(K)[:,su].mean(),Yg(K).mean(),np.minimum(abs(K[nG:,su].min(1)-low[nG:]),1.5).mean(),al,p,hn))
if SAME:
    for q in ((.05,1.),(.12,1.),(.25,1.),(.12,.5),(.25,.5)): RQ=q; K=krig(1.,(.05,15,1.5,.02,150),.06,.25,(.05,15,1.5,.02,150)); print("river term",q,round(float(Yg(K)[:,su].mean()),4),round(float(Yg(K).mean()),4))
    RQ=(.12,1.)
res.sort(key=lambda t:t[0]+.5*t[1]+.3*t[2]); [print([round(float(v),4) for v in r[:3]],r[3:]) for r in res[:5]]; print("no hand places:",[round(float(v),4) for v in min((r for r in res if r[3]==0 and r[5] is None),key=lambda t:t[0])[:3]]); _,_,_,al,p,hn=res[0]; K=krig(al,p,.06,hn,p); T=krig(0,(1e-9,1,1,1e-9,1),1.)
pd.to_pickle(dict(T=T[:nG],K=K[:nG],Kh=K[nG:],Y=Y,low=low,f10=f10[:nG],f10h=f10[nG:],g=gr[:nG],gh=gr[nG:],par=(al,p,hn)),f"cv_blank_{sys.argv[1]}.pkl")
mi=np.exp(la)/2.59; cl=np.asarray(pd.cut(mi,[0,5,25,100,1e9],labels=["<5","5-25","25-100",">100"])); f=lambda e:f"x{np.exp(np.median(e)):.2f}"; mo=(np.arange(24)//2)+1; B=np.full_like(Y,np.nan)
for h in range(12,20): B[:,h]=np.log(G[f"nf{mo[h]}"].clip(lower=1e-4))
ok=np.isfinite(B[:,12])&(G.v2km2/G.km2).between(.7,1.4).values; NH=np.log(S[["nf7","nf8","nf9","nf10"]].min(axis=1).clip(lower=1e-4)).values; oh=np.isfinite(NH)&(S.v2km2/S.km2).between(.7,1.4).values
print("gauges, July-October, river hidden:"); print(pd.DataFrame({c:dict(n=int((ok&(cl[:nG]==c)).sum()),natural_flows=f(abs(B-Y)[ok&(cl[:nG]==c)][:,su]),trees=f(abs(T[:nG]-Y)[ok&(cl[:nG]==c)][:,su]),all=f(abs(K[:nG]-Y)[ok&(cl[:nG]==c)][:,su]),all_year=f(abs(K[:nG]-Y)[cl[:nG]==c])) for c in ["<5","5-25","25-100",">100"]}).to_string())
print("hand-measured places, late-summer low, river hidden:"); hl=abs(K[nG:,su].min(1)-low[nG:]); tl=abs(T[nG:,su].min(1)-low[nG:]); print(pd.DataFrame({c:dict(n=int((oh&(cl[nG:]==c)).sum()),natural_flows=f(abs(NH-low[nG:])[oh&(cl[nG:]==c)]),trees=f(tl[oh&(cl[nG:]==c)]),all=f(hl[oh&(cl[nG:]==c)])) for c in ["<5","5-25","25-100",">100"]}).to_string())
print(pd.DataFrame({m:dict(n=int((ok&(G["map"]==m)).sum()),natural_flows=f(abs(B-Y)[ok&(G["map"]==m)][:,su]),trees=f(abs(T[:nG]-Y)[ok&(G["map"]==m)][:,su]),all=f(abs(K[:nG]-Y)[ok&(G["map"]==m)][:,su]),year=f(abs(K[:nG]-Y)[G["map"]==m])) for m in G["map"].unique()}).T.to_string())
