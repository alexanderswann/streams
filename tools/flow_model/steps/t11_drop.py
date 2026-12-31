"""which of our maps' own descriptions carry the near learner: groups left out one at a time (trees only)"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
ln=list(z["lnames"]); Gd={"rock":["carb_ws","on_carb","carb5","qvol","yvol","yv5","unc","ice"],"springs":["s8","s_all","tn_all","ssgw"],"heights":["be","bair","bmx","h1200","h1800","h2400","h3000","air_aug"],"place":["elev_m","gradient_pct","strahler","canopy_pct"]}
S={"all":SETS["XL"],"none":SETS["X"]}
for t,c in Gd.items(): S["without "+t]=na(np.c_[X,L[:,[i for i,x in enumerate(ln) if x not in c]]]); S["only "+t]=na(np.c_[X,L[:,[ln.index(x) for x in c]]])
R_=Parallel(4)(delayed(local)(k,F,E1,False) for F in S.values() for k in range(10)); cnt=dict(zip(*np.unique(r[own],return_counts=True))); b3=np.min([z["d_"+m] for m in MAPS],0)<=0
for a,t in enumerate(S):
    P=np.full((n,24),np.nan); 
    for te,v in R_[a*10:(a+1)*10]: P[te]=v
    e=np.minimum(abs(P-T),1.5)[:,12:20].mean(1); l=np.minimum(abs(P[:,12:20].min(1)-low),1.5); f=lambda q,v:np.average(q[v],weights=[1/cnt[x] for x in r[v]]); hv=own&have; print(f"{t:18s} gauges Jul-Oct far {f(e,hv&~b3):.3f} "+" ".join(f"{m[:4]} {f(e,hv&(z['d_'+m]<=0)):.3f}" for m in MAPS)+f" | low by hand far {f(l,own&~g&~b3):.3f} "+" ".join(f"{m[:4]} {f(l,own&~g&(z['d_'+m]<=0)):.3f}" for m in MAPS))
