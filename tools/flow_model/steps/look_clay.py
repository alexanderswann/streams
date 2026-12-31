import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
def get(p):
    y=np.full((n,24),np.nan)
    for f_ in glob.glob(p): q=np.load(f_); y[q["i"]]=q["y"][:,:,0,1]
    return y
old=load(["old"])["old"]; W={"old":old,"before desc":get("out/before_desc/m26bases3_[0-3].npz"),"new":get("out/m26bases3_[0-3].npz"),"+soils":get("out/m24s3_[0-3].npz"),"+soils split 11":get("out/m24s11_[0-3].npz"),"new split 11":get("out/before_desc/m26bases11_[0-3].npz")}; so=np.load("out/soil.npz"); S=so["S"]; sn=list(so["names"]); cl=S[:,sn.index("claysoil_up")]; f=lambda c:X[:,nm.index(c)]; km=z["km2"]
i=np.flatnonzero((z["map"]=="central_vt")&op&np.isfinite(low)&((cl>.3)|(f("clay")>=30))); print("name, sq mi, clay soil above, real |",list(W))
for k in i[np.argsort(-cl[i])]: print(f"{str(z['name'][k])[:36]:36s} {km[k]/2.59:6.1f} {cl[k]:.2f} {np.exp(low[k])*km[k]:6.2f} | "+" ".join(f"{np.exp(P[k,12:20].min())*km[k]:6.2f}" for P in W.values()))
for t,P in W.items(): print(f"{t:18s} mean miss {np.nanmean(np.minimum(abs(P[i][:,12:20].min(1)-low[i]),1.5)):.3f}")
