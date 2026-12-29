"""the learned late-summer low on every drawn stretch of the 14 maps (g2.py's two ways averaged, all places in), and what the score would do with it: the model's yearly lows x learned / model, the share of summers with 0.1 cfs, the water term with NHD's class as its floor, as 05b_flow.py and scoring.py; terms set by a gauge, by creeks alike ("typical"), a bare channel or a trout record stay as they are -> g3_<map>.csv, g3.csv"""
from uf import *; import uf,sys
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); S["km2"]=S.ka.where(S.ka>0,S.area); S["station_nm"]=S.name; A=pd.concat([G.assign(site=G.site_no),S],ignore_index=True); XA,nm=feats(A); A["ix"]=np.arange(len(A)); keep=[i for i,c in enumerate(nm) if not("bfi" in c or c.startswith("sc_") or c in("bud","sno"))]
C=pd.read_csv("g2.csv",dtype={"site":str},low_memory=False); lk=C.ln_ka.values.astype(float); ours=C.ours.values-lk; y=np.clip(C.est.values,np.log(.01),None)-lk; X=np.c_[XA[C.ix.values][:,keep],ours]; w=np.where(C.kind.eq("gauge"),1.,np.clip(C.n.values.astype(float)/8,.15,.8)); g=C.g.values; xy=np.c_[C.lo_*np.cos(np.radians(C.la_)),C.la_].astype(float)*69.; nug=np.where(C.kind.eq("gauge"),.06,.25)/w; RES=np.clip(y-ours,-3,3); p=(.05,15,1.5,.02,150); fi=pd.Series(g).map({r:i%8 for i,r in enumerate(np.random.default_rng(5).permutation(np.unique(g)))}).values
M=[]
for T in (y,RES):
    P=np.zeros(len(C))
    for a,b in enumerate(Parallel(3)(delayed(lambda j:fit(X[fi!=j],T[fi!=j],w[fi!=j],250).predict(X[fi==j]))(j) for j in range(8))): P[fi==a]=b
    M.append((ET(400,min_samples_leaf=2,max_features=.4,n_jobs=3,random_state=1).fit(X,T,w),np.linalg.solve(cov(xy,lk,xy,lk,p)+np.diag(nug),T-P)))
NH={"perennial":1.,"intermittent":.35,"unmapped":.15,"ephemeral":.05}; cut=lambda v:np.digitize(v,[.24,.525,.8575],right=True); O=[]
for m in sorted(C["map"].unique()):
    z=np.load(f"x_{m}.npz",allow_pickle=False); x=pd.DataFrame({k[2:]:z[k] for k in z.files if k.startswith("c_")}); x["km2"]=x.area.clip(lower=.03); r=pd.DataFrame({k[2:]:z[k] for k in z.files if k.startswith("r_")}); XX,nx=feats(x); assert nx==nm; la=np.log(x.km2.values); dry=r.dry_cfs.values; has=np.isfinite(dry)&(z["cls"]!="reservoir")&(z["lake"]==0); me=np.where(dry>0,np.log(np.maximum(dry,.01)),np.log(.01))-la; XX=np.c_[XX[:,keep],me]; xx=np.c_[x.lon*np.cos(np.radians(x.lat)),x.lat].astype(float)*69.; V=[]
    for (t,a),add in zip(M,(0,me)):
        v=t.predict(XX)
        for i in range(0,len(v),4000): v[i:i+4000]+=cov(xx[i:i+4000],la[i:i+4000],xy,lk,p)@a
        V.append(v+add)
    ln=.5*(V[0]+V[1])+la; fac=np.exp(np.clip(ln-(me+la),-2.5,2.5)); Y=z["Y"].astype(float); med=np.nanmedian(Y,1); v2=x.v2km2.values; fy=r.flow_years.values; ka=r.area_full_km2.fillna(r.area_km2).values
    ra=np.where((dry>=.05)&(med>0),dry/np.where(med>0,med,1),np.minimum(ka/np.maximum(v2,.01),1.2)); q=Y*ra[:,None]; sh=lambda f:np.where(np.isfinite(med),(q*f[:,None]>=.1).mean(1),np.nan); f0=sh(np.ones(len(x))); rule=z["rule"]; wt=r.water_term.values; F=np.where(z["flow"]=="perennial",1.,np.where(z["src"]=="scaled",pd.Series(z["flow"]).map(NH).fillna(.3).values,0.)); F=np.where(rule=="NHD class",np.maximum(F,wt),F); led=has&np.isin(rule,["","nan","NHD class"])&np.isfinite(f0)&np.isfinite(wt)
    tm=lambda f:np.maximum(.05+.95*f,F); t0=tm(f0); led&=abs(t0-wt)<.1; card=np.where(np.isfinite(z["card"])&(dry>0),z["card"]/np.where(dry>0,dry,1),1.); mi=r.len_m.values/1609.344; fs=r.fish_score.values
    D=pd.DataFrame(dict(map=m,sid=z["sid"],mi=mi,sq=ka/2.59,led=led,has=has,dry=dry,learned=np.exp(ln),card=z["card"],term=wt,t0=t0,fish=fs,flow=z["flow"]))
    for n,f in (("card",card),("learned",fac)): t=np.where(led,tm(sh(f)),wt); D["t_"+n]=t; D["fs_"+n]=np.where(led&(t0>0),np.clip(fs*t/np.maximum(t0,.05),0,100),fs); D["c_"+n]=cut(t)-cut(np.where(led,t0,wt))
    D.to_csv(f"g3_{m}.csv",index=False); q_=D[D.has]; o=dict(map=m,miles=q_.mi.sum(),model_led=D.mi[D.led].sum(),fy_again_ok=100*np.mean(abs(f0-fy)[led]<.08))
    for n in ("card","learned"): d=D["fs_"+n]-D.fish; o.update({f"{n} drier":D.mi[D["c_"+n]<0].sum(),f"{n} wetter":D.mi[D["c_"+n]>0].sum(),f"{n} score -5":D.mi[d<=-5].sum(),f"{n} score +5":D.mi[d>=5].sum(),f"{n} 60+ lost":D.mi[(D.fish>=60)&(D["fs_"+n]<60)].sum(),f"{n} 60+ won":D.mi[(D.fish<60)&(D["fs_"+n]>=60)].sum()})
    k=D.led&(D.dry>=.1); o["learned/model, middle"]=round(float(np.exp(np.median(np.log(D.learned/D.dry)[k]))),2); O.append(o); print(m,"ok",flush=True)
O=pd.DataFrame(O); O.loc[len(O)]=["all"]+[O[c].sum() if c not in("fy_again_ok","learned/model, middle") else np.nan for c in O.columns[1:]]; O.to_csv("g3.csv",index=False); pd.set_option("display.width",330); print(O.round(2).to_string(index=False,float_format=lambda v:f"{v:.2f}" if v<5 else f"{v:,.0f}"))
