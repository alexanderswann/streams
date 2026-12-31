"""how well does one visit (or three, or six) tell a creek's usual late-summer low? At gauges with 8 years and more of days since Oct 2010 (their own low known), each river hidden, days drawn by lot. A: as handflow.places() reads a visit (July-October; the gauges within 60 miles, by distance alone, each against its own usual low). B: the day's news as the flow model has it (distance, size, warmth, rain; kriging) and the season's step taken from the hidden estimate's own shape. By month of the visit"""
import sys,datetime as dt; WEST=sys.argv[1:]==["west"]; sys.path[:0]=["prod"]; import numpy as np,flowlearn as FL; P=FL.Places("prod/places.npz"); D=np.load("out/days.npz"); si={s:i for i,s in enumerate(D["site"].astype(str))}; Q=D["q"]; ND=len(Q); d0=dt.date(2010,10,1); days=[d0+dt.timedelta(i) for i in range(ND)]; mo=np.array([d.month for d in days]); hx=np.array([(d.month-1)*2+(d.day-8)/15 for d in days]); hi=np.floor(hx).astype(int); hf=hx-hi; onday=lambda U:U[...,hi%24]*(1-hf)+U[...,(hi+1)%24]*hf
nm=list(P.names); warm,rain=P.x[:,nm.index("tmean9120")].astype(float),P.x[:,nm.index("precip9120")].astype(float); g=np.flatnonzero(P.full&~P.closed&(P.years>=5)&np.array([str(s) in si for s in P.site])&np.isfinite(warm)&np.isfinite(rain)); E_=["feather_yuba","jackson","la","or_cascades","s_sierra","shasta_lassen"] if WEST else ["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]; col=np.array([si[str(s)] for s in P.site[g]]); have=np.isfinite(Q[:,col]).sum(0); g,col=g[have>=365*3],col[have>=365*3]; U=P.t24[g]+P.size[g][:,None]; Z=Q[:,col].T-onday(U.astype(float)); low=P.low[g]+P.size[g]; X=P.xy[g]; L=np.log(P.km2[g]); w_,r_=warm[g],rain[g]
K=np.full((P.n,24),np.nan)
for f in range(4): q=np.load(f"out/m3_{f}.npz"); K[q["i"]]=q["y"]
K=K[g]; t=np.flatnonzero(np.isin(P.map[g],E_)&np.isfinite(K).all(1)); print(len(g),"gauges with days,",len(t),"to test on the eastern maps"); rng=np.random.default_rng(3); rows=[]
for a in t:
    mi=np.hypot(*(X-X[a]).T); k=np.flatnonzero((P.river[g]!=P.river[g[a]])&(mi<=150)); k=k[np.argsort(mi[k])][:30]; pick=rng.choice(np.flatnonzero(np.isfinite(Q[:,col[a]])&(Q[:,col[a]]>np.log(.02))),60,replace=False)
    near=np.flatnonzero((P.river[g]!=P.river[g[a]])&(mi<=60)&(low>np.log(.05)))
    C=lambda i,j:np.exp(-np.hypot(X[i][:,None,0]-X[j][None,:,0],X[i][:,None,1]-X[j][None,:,1])/60-abs(L[i][:,None]-L[j][None])/(6*np.log(10))-abs(w_[i][:,None]-w_[j][None])/3.1-abs(r_[i][:,None]-r_[j][None])/.36); CC=C(k,k)+4+.08*np.eye(len(k)); c0=C(np.array([a]),k)[0]+4; shape=onday(K[a].astype(float))-K[a,12:20].min()
    for d in pick:
        q=Q[d,col[a]]; z=Z[k,d]; m=np.isfinite(z); n_=c0[m]@np.linalg.solve(CC[np.ix_(m,m)],z[m]) if m.sum()>3 else np.nan
        zz=Q[d,col[near]]-low[near]; mm=np.isfinite(zz); wt=np.exp(-mi[near][mm]/24.85); A=(zz[mm]*wt).sum()/wt.sum() if mm.sum()>=2 else np.nan
        rows.append((a,mo[d],q-low[a]-A,q-low[a]-n_-shape[d],n_,A,P.km2[g[a]]/2.59,P.rock[g[a]]))
r=np.array(rows,float); np.save("out/w4w.npy" if WEST else "out/w4.npy",r); rb=lambda x:np.nanmean(np.minimum(abs(x),1.5))
print("month  visits   A (as now)  B (flow model)   | B's lean   | mean miss of the low told by ONE visit, ln")
for m in range(1,13): v=(r[:,1]==m); print(f"{m:3d} {v.sum():7d}     {rb(r[v,2]):.3f}      {rb(r[v,3]):.3f}       {np.nanmedian(r[v,3]):+.2f}")
s=np.isin(r[:,1],[7,8,9,10])
for n,v in (("Jul-Oct",s),("Jul-Oct, A's own bound (|A| < 1)",s&(abs(r[:,5])<1)),("Jul-Oct, under 25 sq mi",s&(r[:,6]<25)),("Jul-Oct, limestone",s&(r[:,7]>=.2)),("Nov-Jun",~s)): print(f"{n:34s} {v.sum():6d}  A {rb(r[v,2]):.3f}  B {rb(r[v,3]):.3f}")
