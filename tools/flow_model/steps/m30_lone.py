"""old against new where the published flow estimates can't have learned the answer: places measured by hand on rivers without any gauge (USGS's list, closed gauges too), and gauges by the year they began"""
import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
old=load(["old"])["old"]; B=[]
for s in ("3","11"):
    y=np.full((n,24),np.nan)
    for f_ in glob.glob(f"out/m26bases{s}_[0-3].npz"): q=np.load(f_); v=q["y"][:,:,0,1]; a=q["around"]; y[q["i"]]=np.where(np.isfinite(a),(2*v+a)/3,v)
    B.append(y)
base=np.mean(B,0); mi=z["km2"]/2.59; lone=~g&~np.isin(r,np.unique(r[g])); b=op&np.isfinite(low)&np.isfinite(old).all(1)&np.isfinite(base).all(1)&(z["map"]!=""); mp=z["map"]; y0=z["y0"]
def wt(s): u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); return 1/c[i]
lo=lambda P:P[:,12:20].min(1); mm=lambda P,s:np.average(np.minimum(abs(lo(P)-low)[s],1.5),weights=wt(s))
def line(t,s): print(f"{t:46s} {s.sum():4d} places {len(np.unique(r[s])):4d} rivers | old {mm(old,s):.3f} new {mm(base,s):.3f} both {mm((old+base)/2,s):.3f}") if s.sum()>=5 else None
line("by hand, no gauge on the river",b&lone); line("  under 25 sq mi",b&lone&(mi<25)); line("  under 5 sq mi",b&lone&(mi<5)); line("by hand, a gauge on the river",b&~g&~lone); line("gauges begun before 1995",b&g&(y0<1995)); line("gauges begun 2008 and later",b&g&(y0>=2008))
for m in ("central_vt","lexington_va","jackson","smokies","central_pa","se_pa","n_georgia","w_nc","ne_ct","or_cascades"): line(m+": by hand, no gauge on the river",b&lone&(mp==m))
print("\nnew less old, mean miss (minus: new better), rivers drawn again 10-90 %, and how often the new one is worse by over .03")
f=lambda c:X[:,nm.index(c)]; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(f("carbresid")),100*np.nan_to_num(L[:,ln.index("carb_ws")])); rn=np.random.default_rng(0)
def diff(t,s,A=None):
    A=base if A is None else A
    if s.sum()<5: return
    d=(np.minimum(abs(lo(A)-low),1.5)-np.minimum(abs(lo(old)-low),1.5))[s]; u,c=np.unique(r[s],return_inverse=True); v=np.bincount(c,d)/np.bincount(c); q=v[rn.integers(0,len(v),(4000,len(v)))].mean(1); print(f"{t:34s} {s.sum():4d} places {len(u):4d} rivers {v.mean():+.3f} [{np.percentile(q,10):+.3f} {np.percentile(q,90):+.3f}] worse by .03 in {100*(q>.03).mean():.0f} of 100")
nog=g&(y0<1995)
for m in ("central_vt","lexington_va","jackson","smokies","central_pa","se_pa","n_georgia","w_nc","ne_ct","or_cascades","feather_yuba","s_sierra","shasta_lassen","la"):
    s=b&(mp==m); diff(m+" <25 sq mi",s&(mi<25)); diff(m+" limestone",s&(carb>=20))
s=b&(mp=="smokies")&(mi<25); i=np.flatnonzero(s); w=np.minimum(abs(lo(base)-low),1.5)-np.minimum(abs(lo(old)-low),1.5)
for k in i[np.argsort(-w[i])][:9]: print("  ",str(z["name"][k])[:40],round(mi[k],1),"real",round(float(np.exp(low[k])*z["km2"][k]),2),"old",round(float(np.exp(lo(old)[k])*z["km2"][k]),2),"new",round(float(np.exp(lo(base)[k])*z["km2"][k]),2),"visits",z["n"][k],"limestone",round(carb[k]))
