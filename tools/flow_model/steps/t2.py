"""learners for the usual monthly flow, on open rivers; and against the model of RESULTS-11 on its own half-month figures. argv: map [reach in miles]"""
import sys,time; sys.path.insert(0,"code"); from models import *; t0=time.time()
z=np.load("out/t.npz"); T4=np.load("out/t24.npz"); m=sys.argv[1]; L=float(sys.argv[2]) if len(sys.argv)>2 else 200; nm=list(z["names"]); Xr=z["X"]; X=np.nan_to_num(Xr,nan=-99); la=np.log(z["km2"]); Y=z["U"]-la[:,None]; d=z["d_"+m]; ok=np.isfinite(Y).all(1)&~z["closed"]&(d<=L); w=np.clip(z["years"]/10,.3,1); r=z["river"]; XY=xy(z["lat"],z["lon"]); mi=z["km2"]/2.59
te=ok&(d<=60)&(z["years"]>=5); R=np.unique(r[ok]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%5)); fold=np.array([f.get(x,-1) for x in r]); keep=[i for i,n in enumerate(nm) if n not in("bfi","runoff")]
G=[nm.index(n) for n in "la lat lon precip9120 tmean9120 elev wetindex clay sand om perm rckdep wtdep hydrlcond compstrgth cao sio2 carbresid colluvsed glaclakecrs glaclakefine glactilloam glactilcrs hydric pctow2019 pcthbwet2019 pctwdwet2019 pctcrop2019 pctimp2019 forest conif swe4 psum wbyr wb8 t7".split()]; med=np.nanmedian(Xr[ok],0); Xf=np.where(np.isfinite(Xr),Xr,med)
lc=[nm.index(n) for n in "carbresid colluvsed glaclakecrs glaclakefine glactilloam glactilcrs hydric pctow2019 pcthbwet2019 pctwdwet2019 pctcrop2019 pctimp2019".split()]; Xf[:,lc]=np.log1p(Xf[:,lc])
P={k:np.full(Y.shape,np.nan) for k in("trees","trees+neighbours","gp","mix")}
for k in range(5):
    a=np.flatnonzero(ok&(fold!=k)); e=np.flatnonzero(ok&(fold==k)); p=et(X[a][:,keep],Y[a],w[a],X[e][:,keep]); P["trees"][e]=p
    inn=np.zeros((len(a),12)); fr={x:i%5 for i,x in enumerate(np.random.default_rng(9).permutation(np.unique(r[a])))}; fi=np.array([fr[x] for x in r[a]])
    for j in range(5): inn[fi==j]=et(X[a[fi!=j]][:,keep],Y[a[fi!=j]],w[a[fi!=j]],X[a[fi==j]][:,keep],n=120)
    P["trees+neighbours"][e]=p+krige(XY[a],la[a],Y[a]-inn,w[a],XY[e],la[e]); gp=GP().fit(Xf[a][:,G],XY[a],Y[a],w[a]); P["gp"][e]=gp.predict(Xf[e][:,G],XY[e]); P["mix"][e]=.5*P["trees+neighbours"][e]+.5*P["gp"][e]
    if k==0: o=np.argsort(-gp.t[5:])[:8]; print("space",np.exp(gp.t[:5]).round(3),"most telling",[nm[G[i]] for i in o])
su=[6,7,8,9]
for t,q in P.items():
    s=f"{m:13s}{t:18s}"
    for nme,b in (("60 mi",te),("box",te&(d==0)),("small",te&(mi<15))): e=abs(q-Y)[b]; c=np.minimum(e,1.5); s+=f" | {nme} {b.sum()} Jul-Oct {c[:,su].mean():.3f} x{np.exp(np.median(e[:,su])):.2f} year {c.mean():.3f}"
    print(s)
np.savez_compressed(f"out/t2_{m}.npz",fold=fold,te=te,**{k.replace("+","_"):v for k,v in P.items()}); print(round(time.time()-t0),"s")
