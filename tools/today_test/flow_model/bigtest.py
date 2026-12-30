import numpy as np,pandas as pd,sys,json
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); K=np.load("cvk.npz")["K"]; gg=pd.read_pickle("cv.pkl")["g"]
for m in sys.argv[1:]:
    i=np.flatnonzero((G["map"]==m).values&np.isfinite(U).all(1)&np.isfinite(K).all(1)); sq=G.km2.values[i]/2.59; e=np.exp(K[i]+np.log(G.km2.values[i])[:,None]); r=np.exp(U[i]); line=(30*sq**.37)[:,None]; big=r>=line; q=e/line
    print(f"\n{m}: {len(i)} gauges ({len(set(gg[i]))} rivers), {int(big.any(1).sum())} of them over the line at some time of year; the smallest over it: {sorted(sq[big.any(1)].round(0))[:4]} sq mi")
    for lo,hi,t in ((1,1e9,"estimate over the line"),(.85,1,"0.85 to 1 of it"),(.7,.85,"0.7 to 0.85"),(.5,.7,"0.5 to 0.7"),(0,.5,"under half")):
        k=(q>=lo)&(q<hi); print(f"   {t}: {int(k.sum())} half-months at {int(k.any(1).sum())} gauges, really over it in {100*big[k].mean() if k.any() else float('nan'):.0f} of 100")
    print(f"   of the {int(big.sum())} half-months really over the line the estimate is over it in {100*(q[big]>=1).mean():.0f} of 100, at 0.85 and more in {100*(q[big]>=.85).mean():.0f}; gauges big at some time but never flagged: {int((big.any(1)&~(q>=.85).any(1)).sum())}")
    P=np.round(np.arange(.85,.24,-.05),2); f=[100*(q[big]>=v).mean() for v in P]; n=next(v for v,z in zip(P,f) if z>=95); k=q>=1
    B=dict(gauges=int(len(i)),right=int(round(100*big[k].mean())),found=int(f[list(P).index(n)]),near=float(n),days="24 half-months, each river hidden"); json.dump(B,open(f"big_{m}.json","w")); print("  ",B,"| said may be, and really over:",int(round(100*big[(q>=n)&(q<1)].mean())),"of 100")
