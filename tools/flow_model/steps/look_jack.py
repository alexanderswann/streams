import os,sys,glob; sys.path.insert(0,"code"); M=sys.argv[1]; sys.argv=["x"]; from h1 import *
old=load(["old"])["old"]; y,a=np.full((n,24),np.nan),np.full((n,24),np.nan)
for s in ("3",):
    for f_ in glob.glob(f"out/m26bases{s}_[0-3].npz"): q=np.load(f_); y[q["i"]]=q["y"][:,:,0,1]; a[q["i"]]=q["around"]
f=lambda c:X[:,nm.index(c)]; ln=list(z["lnames"]); carb=np.fmax(f("carbresid"),100*np.nan_to_num(L[:,ln.index("carb_ws")])); mi=z["km2"]/2.59; b=np.flatnonzero(op&np.isfinite(low)&(z["map"]==M)&np.isfinite(old).all(1)&np.isfinite(y).all(1)&((mi<25)|(carb>=20))); km=z["km2"]
sm=lambda P,i:np.exp(P[i,12:20].min())*km[i]
print("name | sq mi | elev ft | limestone | visits | real low cfs | old near around | per sq mi real")
for i in b[np.argsort(mi[b])]: print(f"{str(z['name'][i])[:38]:38s} {'g' if g[i] else 'h'} {mi[i]:6.1f} {f('elev')[i]*3.28:6.0f} {carb[i]:4.0f} {z['n'][i]:3.0f} | {np.exp(low[i])*km[i]:7.2f} | {sm(old,i):7.2f} {sm(y,i):7.2f} {sm(a,i):7.2f} | {np.exp(low[i])*2.59:.2f}")
