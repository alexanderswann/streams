"""the usual flow (24 half-months) of hidden rivers by several learners, all with the same rivers hidden (10 parts, closed rivers out) -> out/h1.npz: one table a learner. argv: learners to grow (others are kept)"""
import sys,time; sys.path.insert(0,"code"); from models import *; from sklearn.ensemble import HistGradientBoostingRegressor as HB; from joblib import Parallel,delayed; t0=time.time(); z=dict(np.load("out/p.npz")); O=dict(np.load("out/o.npz")); nm=list(z["names"]); on=list(O["names"]); X,L=z["X"],z["L"]; na=lambda A:np.nan_to_num(A,nan=-99); la=np.log(z["km2"]); r=z["river"]; XY=xy(z["lat"],z["lon"]); T=z["T24"]; low=z["low"].astype(float); Y12=z["Y12"]; g=z["gauge"];
if __import__("os").environ.get("UW"):      # today's usual with fading years (b5_fade.py)
    q_=np.load("out/uw.npz"); ix_={s:i for i,s in enumerate(q_["site"])}; j_=np.array([ix_.get(s,-1) if k else -1 for s,k in zip(z["site"],g)]); v_=j_>=0; T=T.copy(); Y12=Y12.copy(); n_=q_["T24"][j_]-la[:,None]; b_=v_&np.isfinite(n_).all(1)&np.isfinite(T).all(1); T[b_]=n_[b_]; m_=q_["U12"][j_]-la[:,None]; b2=v_&np.isfinite(m_).all(1); Y12[b2]=m_[b2]; low=low.copy(); low[b_]=T[b_][:,12:20].min(1)
op=~z["closed"]; import importlib.util as _u; _s=_u.spec_from_file_location("closed","prod/closed.py"); closed=_u.module_from_spec(_s); _s.loader.exec_module(closed); closed.guard("the open places of the hidden tests",z["site"][op]); sure=z["sure"]; n=len(la); own=op&(np.isfinite(low))      # places with a daily record or a measured low
have=op&g&np.isfinite(T).all(1); wy=np.clip(np.nan_to_num(z["years"])/10,.3,1); wl=np.where(g,wy,np.clip(z["n"]/8,.15,.8)*np.where(z["old"]==1,.7,1)); rh_=dict(zip(*np.unique(r[~g],return_counts=True))); wl=np.where(g,wl,wl/np.array([rh_.get(x,1) for x in r]));      # places by hand: a river counts once (t8_w.py)
R=np.unique(r[own]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%10)); fold=np.array([f.get(x,-1) for x in r]); ZH=np.array([0]*12+[.7,.8,1,1,1,1,.9,.8]+[0]*4)
H=np.arange(24); hx=(H-.5)/2; a0=np.floor(hx).astype(int); fr=hx-a0; up=lambda P:P[:,a0%12]*(1-fr)+P[:,(a0+1)%12]*fr
def torows(A):      # a table grown on the rows of p_v4 (before the short records came in), brought to today's rows
    if len(A)==len(z["site"]): return A
    o_=np.load("out/p_v4.npz"); key=lambda q:[f"{a}|{b if not c else ''}|{c}" for a,b,c in zip(q["site"],q["map"],q["gauge"])]; at={k:i for i,k in enumerate(key(o_))}; j=np.array([at.get(k,-1) for k in key(z)]); return np.where(j.reshape(-1,*[1]*(A.ndim-1))>=0,A[j],np.nan)
O={k_:torows(v_) if k_=="O" else v_ for k_,v_ in dict(O).items()}
oc=[i for i,c in enumerate(on) if c[:2] not in("nf","qa") and "bfi" not in c and "runoff" not in c]; SETS={"X":na(X),"XL":na(np.c_[X,L]),"O":na(O["O"][:,oc]),"XLO":na(np.c_[X,L,O["O"][:,[i for i in oc if not on[i].startswith("sc_") and on[i] not in("la","lat","lon")]]])}
lnl=list(z["lnames"]); PLACE=["elev_m","gradient_pct","strahler","canopy_pct"]; SETS["XP"]=na(np.c_[X,L[:,[lnl.index(x) for x in PLACE]]])      # what every map has of its stretches: height, slope, order, shade (t11_drop.py: our rock, springs and basin heights add nothing on top)
def grp(tr,k,s): fr_={x:i%k for i,x in enumerate(np.random.default_rng(s).permutation(np.unique(r[tr])))}; return np.array([fr_[x] for x in r[tr]])
def E1(A,Y,w,B,n=200,**k):      # the middle of the places the forest holds alike (forest.py; t10_median.py: a mean of logs is dragged down by the few creeks that sink)
    from forest_sk import Alike; p=Alike(n,k.get("leaf",2),k.get("mf",.4)).fit(A,Y,w).share(B); return p[:,0] if Y.ndim==1 else p
def local(k,F,grow=E1,nb=True,al=1.,sill=.05,mi=15,hn=.25,**kw):      # the 24 half-months at our maps' gauges, the late-summer level learned with the places measured by hand
    tr=np.flatnonzero(own&(fold!=k)); te=np.flatnonzero(own&(fold==k)); b=have[tr]; t=tr[b]; fi=grp(tr,5,k); P,l=np.zeros((len(tr),24)),np.zeros(len(tr))
    def pair(u,e,n): v=u[have[u]]; return grow(F[v],T[v],wy[v],F[e],n=n,**kw),grow(F[u],low[u],wl[u],F[e],n=n,**kw)
    a,c=pair(tr,te,200); lev=lambda P,l:P+al*ZH*(l-P[:,12:20].min(1))[:,None]
    if not nb: return te,lev(a,c)
    for j in range(5): P[fi==j],l[fi==j]=pair(tr[fi!=j],tr[fi==j],80)
    P0,p0=lev(P,l),lev(a,c); q=p0+krige(XY[t],la[t],T[t]-P0[b],wy[t],XY[te],la[te],sill=sill,mi=mi)
    if nb=="g": return te,q      # the leftover of the gauges alone
    rr=low[tr]-P0[:,12:20].min(1); e=krige(XY[tr],la[tr],rr,wl[tr]*np.where(g[tr],1,.06/hn),XY[te],la[te],sill=sill,mi=mi); return te,q+ZH*(e-(q[:,12:20].min(1)-p0[:,12:20].min(1)))[:,None]
def around(k,reach=150,m=None,nb=True):      # the country's gauges around the map: usual monthly flow, then the middle day of each half-month
    d=z["d_"+m]; te=np.flatnonzero(own&(fold==k)&(d<=0)); 
    if not len(te): return te,np.zeros((0,24))
    F=SETS["X"]; ok=op&g&np.isfinite(Y12).all(1)&(fold!=k)&np.isfinite(X[:,nm.index("elev")]); tr=np.flatnonzero(ok&(d<=reach)); w=wy*np.where(sure,1,.33); fi=grp(tr,4,k); inn=np.zeros((len(tr),12)); p=E1(F[tr],Y12[tr],w[tr],F[te])
    for j in range(4): inn[fi==j]=E1(F[tr[fi!=j]],Y12[tr[fi!=j]],w[tr[fi!=j]],F[tr[fi==j]],n=80)
    if nb: p=p+krige(XY[tr],la[tr],Y12[tr]-inn,w[tr],XY[te],la[te],sill=.05,mi=30)
    t=np.flatnonzero(have&(fold!=k)); A=lambda i,q:np.c_[F[i],q,q-q.mean(1)[:,None]]; return te,up(p)+E1(A(t,Y12[t]),(T-up(Y12))[t],wy[t],A(te,p),leaf=4)
def boost(A,Y,w,B,n=200):
    one=lambda y:HB(max_iter=150,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=8,l2_regularization=5,max_features=.3,random_state=0).fit(A,y,w).predict(B)
    if Y.ndim==1: return one(Y)
    mu=Y.mean(0); u,s,V=np.linalg.svd(Y-mu,full_matrices=False); V=V[:4]; S=(Y-mu)@V.T; return np.c_[[one(S[:,j]) for j in range(4)]].T@V+mu
MAPS=["central_vt","jackson","lexington_va"]
JOBS={"old_t":lambda k:local(k,SETS["O"],nb=False),"xl_t":lambda k:local(k,SETS["XL"],nb=False),"p_g":lambda k:local(k,SETS["XP"],nb="g"),"p_t":lambda k:local(k,SETS["XP"],nb=False),"xl_g":lambda k:local(k,SETS["XL"],nb="g"),"x_g":lambda k:local(k,SETS["X"],nb="g"),"xl_g2":lambda k:local(k,SETS["XL"],nb="g",sill=.02,mi=15),"x_t":lambda k:local(k,SETS["X"],nb=False),"xlo_t":lambda k:local(k,SETS["XLO"],nb=False),"boost_t":lambda k:local(k,SETS["XLO"],grow=boost,nb=False),"old":lambda k:local(k,SETS["O"]),"xl":lambda k:local(k,SETS["XL"]),"xlo":lambda k:local(k,SETS["XLO"]),"x":lambda k:local(k,SETS["X"]),"boost":lambda k:local(k,SETS["XLO"],grow=boost),**{"around_"+m:(lambda k,m=m:around(k,m=m)) for m in MAPS},**{"aroundt_"+m:(lambda k,m=m:around(k,m=m,nb=False)) for m in MAPS}}
def load(names):
    P={t:np.load(f"out/h1_{t}.npz")["P"] for t in names if t not in("around","around_t")}
    if "around_t" in names: P["around_t"]=np.nanmean([np.load(f"out/h1_aroundt_{m}.npz")["P"] for m in MAPS],0)
    if "around" in names: P["around"]=np.nanmean([np.load(f"out/h1_around_{m}.npz")["P"] for m in MAPS],0)
    P={t:torows(v) for t,v in P.items()}
    if "old" in P and "closed0" in z:      # the rivers opened on Dec 30: the old model's answer grown without any closed river (out/old_closed.npz)
        c_=np.load("out/old_closed.npz"); at_={f"{a}|{bool(b)}|{m if not b else ''}":k for a,b,m,k in zip(c_["site"],c_["gauge"],c_["map"],c_["K"])}; P["old"]=P["old"].copy()
        for i in np.flatnonzero(z["closed0"]&~z["closed"]): P["old"][i]=at_.get(f"{z['site'][i]}|{bool(z['gauge'][i])}|{z['map'][i] if not z['gauge'][i] else ''}",np.full(24,np.nan))
    return P
def final(): P=load(["xl_g","x_g","around_t"]); return np.nanmean([P["xl_g"],P["x_g"],P["around_t"]],0)      # the chosen blend: near places with and without our maps' own descriptions (the gauges' leftover spread), and the country within 150 miles
def show(P,names):
    b0=None; RN=np.random.default_rng(1)
    for m in MAPS:
        box=(z["d_"+m]<=0)&op; print(m); b0=None
        for t in names:
            p=P[t]; v=box&np.isfinite(p).all(1)&np.isfinite(low); gg=v&have; e=np.minimum(abs(p-T),1.5); l=abs(p[:,12:20].min(1)-low); sm=z["km2"]/2.59<15; s=f"  {t:22s} gauges {gg.sum()}: Jul-Oct {e[gg][:,12:20].mean():.3f} x{np.exp(np.median(abs(p-T)[gg][:,12:20])):.2f} Apr-Jun {e[gg][:,6:12].mean():.3f} year {e[gg].mean():.3f} (<15: {e[gg&sm][:,12:20].mean():.3f}) | low by hand {(v&~g).sum()}: {np.minimum(l,1.5)[v&~g].mean():.3f} x{np.exp(np.median(l[v&~g])):.2f} (<15: {np.minimum(l,1.5)[v&~g&sm].mean():.3f})"; q=np.where(gg,e[:,12:20].mean(1),np.nan)
            if b0 is None: b0=q
            else: Rr=np.unique(r[gg]); D=np.array([np.nansum((q-b0)[gg&(r==x)]) for x in Rr]); N=np.array([(gg&(r==x)).sum() for x in Rr]); i=RN.integers(0,len(Rr),(1000,len(Rr))); s+=f" | better in {100*np.mean(D[i].sum(1)<0):.0f}"
            print(s)
if __name__=="__main__":
    import os; P={}
    for t in sys.argv[1:]:
        P[t]=np.full((n,24),np.nan)
        for te,v in Parallel(4)(delayed(JOBS[t])(k) for k in range(10)): P[t][te]=v
        np.savez_compressed(f"out/h1_{t}.npz",P=P[t]); print(t,f"{time.time()-t0:.0f}s",flush=True)
