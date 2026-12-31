"""which descriptions: the forests of m26_sets.py on hidden rivers (two splits), alone, blended with the country around, and with a second forest beside; per map and group. The old model beside them. New tables (MACH in)"""
import os,sys,glob; sys.path.insert(0,"code"); A_=sys.argv[1:]; sys.argv=["x"]; from h1 import *
old=load(["old"])["old"]; seeds=["3","11"]; Y={}
for t in ("base","soil","xown","xall","coreown"):
    for s in seeds:
        fs=glob.glob(f"out/m24s{s}_[0-3].npz" if t=="soil" else f"out/m26{t}s{s}_[0-3].npz")
        if len(fs)<4: continue
        y,a=np.full((n,24,2,3),np.nan),np.full((n,24),np.nan)
        for f_ in fs: q=np.load(f_); y[q["i"]]=q["y"]; a[q["i"]]=q["around"]
        Y[t,s]=(y,a)
T_=[t for t in ("base","soil","xown","xall","coreown") if all((t,s) in Y for s in seeds)]; print("have",T_)
def bl(x,a,w=1/3): return np.where(np.isfinite(a),(1-w)*x+w*a,x)
g1=lambda t,s:Y[t,s][0][:,:,0,1]; ar=lambda s:Y["base",s][1]; V={"old":lambda s:old,"base":lambda s:bl(g1("base",s),ar(s))}
for t in T_[1:]: V[t]=lambda s,t=t:bl(g1(t,s),ar(s)); V["base & "+t]=lambda s,t=t:bl((g1("base",s)+g1(t,s))/2,ar(s))
V["base + old"]=lambda s:(bl(g1("base",s),ar(s))+old)/2
if "xown" in T_: V["xown + old"]=lambda s:(bl(g1("xown",s),ar(s))+old)/2
if "coreown" in T_: V["2 base 1 coreown"]=lambda s:bl((2*g1("base",s)+g1("coreown",s))/3,ar(s))
f=lambda c:X[:,nm.index(c)]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(f("carbresid"),100*np.nan_to_num(L[:,ln.index("carb_ws")])); mp=z["map"]; b=op&np.isfinite(low)&(mp!="")&np.isfinite(old).all(1)
for s in seeds: b&=np.isfinite(g1("base",s)).all(1)
def wt(s): u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); return 1/c[i]
GR={"gauges Jul-Oct":None,"gauges Apr-Jun":None,"gauges Nov-Mar":None,"low all":b,"low <25":b&(mi<25),"low <5":b&(mi<5),"low limestone":b&(carb>=20)}; EAST=["central_vt","lexington_va","jackson","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]
def sc(P,m,g_):
    if g_.startswith("gauges"): s=b&have&(mp==m); c={"gauges Jul-Oct":slice(12,20),"gauges Apr-Jun":slice(6,12),"gauges Nov-Mar":[0,1,2,3,4,5,20,21,22,23]}[g_]; return np.average(np.minimum(abs(P-T)[s][:,c],1.5).mean(1),weights=wt(s))
    s=GR[g_]&(mp==m); return np.average(np.minimum(abs(P[:,12:20].min(1)-low)[s],1.5),weights=wt(s)) if s.sum()>=5 else np.nan
R_={t:np.array([[[sc(v(s),m,g_) for g_ in GR] for m in EAST] for s in seeds]) for t,v in V.items()}
print("places a map",{m:(int((b&have&(mp==m)).sum()),int((GR["low <25"]&(mp==m)).sum()),int((GR["low limestone"]&(mp==m)).sum())) for m in EAST}); print(list(GR))
for t in V: print(f"{t:20s} 10 maps",np.nanmean(np.nanmean(R_[t],0)[:10],0).round(3)," California",np.nanmean(np.nanmean(R_[t],0)[10:],0).round(3))
for m in (A_ or EAST[:3]):
    k=EAST.index(m); print(m)
    for t in V: print(f"   {t:20s}",np.nanmean(R_[t],0)[k].round(3))
