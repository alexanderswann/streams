"""the second look by the build's own forest (prod/forest.py, the middle of like places): which words, how many places to a leaf, on the lean or beside it. Chosen on the maps other than Virginia; rivers hidden, ten folds, two draws"""
import numpy as np,pandas as pd,sys; sys.path[:0]=["prod"]; src=open("code/y5_lean.py").read().split('if __name__')[0]; src=src.replace("G=[(D,S,C,n0) for D in (40,80,200) for S in (.7,1.5,5) for C in (.2,.6,5) for n0 in (1,3,8)]","G=[(80,5,5,1)]"); exec(src); from forest import Alike; from concurrent.futures import ThreadPoolExecutor
p0=R[(80,5,5,1)]; z=np.load("out/p.npz"); i=q.i.to_numpy(int); Lw=np.nan_to_num(z["L"][i].astype(float),nan=-99); ln=[str(a) for a in z["lnames"]]; few=np.nan_to_num(np.c_[q.mine,p0,L,c,q.cold,q.shale,q.spring,q.lat,q.lon].astype(float)); place=few[:,:-2]; ours=np.c_[few,Lw]; four=np.c_[few,Lw[:,[ln.index(a) for a in ("elev_m","gradient_pct","strahler","canopy_pct")]]]
va=M=="lexington_va"; sq=q.sq.to_numpy(float); g=q.g.to_numpy(bool); nt=(c>=.2)&(q.cold.to_numpy(float)==0); EA=q.lon.to_numpy(float)>-100; y0=np.clip((q.y-q.mine).to_numpy(float),-1.5,1.5); y1=np.clip(y0-p0,-1.2,1.2)
def fit(Z,y,sel,leaf,share,add):
    out=np.zeros(n)
    for draw in (5,6):
        fo=np.random.default_rng(draw).permutation(len(u))[ix]%10; one=lambda f:(np.flatnonzero((fo==f)&sel),Alike(200,leaf,share,seed=f+1).fit(Z[(fo!=f)&sel],y[(fo!=f)&sel],w[(fo!=f)&sel]).middle(Z[(fo==f)&sel])[:,0,0])
        for b,v in map(one,range(10)): out[b]+=v/2
    return out+(p0 if add else 0)
T={"none":0*e,"lean":p0}; nop=np.delete(few,1,1); nocold=np.delete(few,4,1); west=~EA
for nme,Z in (("few",few),("few, no lean",nop)):
    for leaf in (2,3,5,8):
        for sh in (.3,.6): T[f"{nme} {leaf} {sh}"]=np.where(EA,fit(Z,y0,EA,leaf,sh,False),0)+np.where(west,fit(Z,y0,west,leaf,sh,False),0)
T["few 5 .4, all maps together"]=fit(few,y0,EA|west,5,.4,False)
f=lambda p,s:riv(np.minimum(abs(e-p),1.5),s).mean(); oe=[m for m in ms if m!="lexington_va" and EA[M==m].all()]; ow=[m for m in ms if not EA[M==m].any()]
rows=sorted(((np.mean([f(v,M==m)/f(0*e,M==m) for m in oe]),k) for k,v in T.items()))
for a,k in rows: v=T[k]; print(f"{a:.4f} {k:28s} others {f(v,EA&~va):.3f} | Virginia {f(v,va):.3f} | <25 {f(v,va&(sq<25)):.3f} | its gauges {f(v,va&g&(sq<25)):.3f} | limestone, no thermometer {f(v,va&nt):.3f} | East <25 {f(v,EA&(sq<25)):.3f} | West {np.mean([f(v,M==m)/f(0*e,M==m) for m in ow]):.3f} {f(v,west):.3f}")
np.savez("out/y9.npz",**{k.replace(" ","_"):v for k,v in T.items()})
