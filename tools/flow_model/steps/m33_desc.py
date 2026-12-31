"""the 11 other maps' places described by their own stretch: before (out/before_desc) and after (out/m26bases3), split 3, new learner with the country around"""
import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
def get(d):
    y=np.full((n,24),np.nan)
    for f_ in glob.glob(f"{d}/m26bases3_[0-3].npz"): q=np.load(f_); v=q["y"][:,:,0,1]; a=q["around"]; y[q["i"]]=np.where(np.isfinite(a),(2*v+a)/3,v)
    return y
A,B=get("out/before_desc"),get("out"); old=load(["old"])["old"]; mi=z["km2"]/2.59; mp=z["map"]; b=op&np.isfinite(low)&np.isfinite(A).all(1)&np.isfinite(B).all(1)&np.isfinite(old).all(1); lo=lambda P:P[:,12:20].min(1)
def wt(s): u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); return 1/c[i]
mm=lambda P,s:np.average(np.minimum(abs(lo(P)-low)[s],1.5),weights=wt(s)); gg=lambda P,s:np.average(np.minimum(abs(P-T)[s][:,12:20],1.5).mean(1),weights=wt(s))
print("low flow under 25 sq mi: old, before, after | gauges Jul-Oct: old, before, after")
for m in ("smokies","se_pa","ne_ct","n_georgia","central_pa","w_nc","or_cascades","shasta_lassen","feather_yuba","s_sierra","la","central_vt","lexington_va","jackson"):
    s=b&(mp==m)&(mi<25); t=b&have&(mp==m); print(f"{m:14s} {s.sum():3d}: "+" ".join(f"{mm(P,s):.3f}" for P in (old,A,B))+f" | {t.sum():3d}: "+" ".join(f"{gg(P,t):.3f}" for P in (old,A,B)))
