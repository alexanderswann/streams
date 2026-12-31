"""which answer: middle, mean or between; the gauges' leftover alone or the hand places' too; with the country around. Averages over the random splits; rivers weigh alike. 'old' (RESULTS-11) beside it"""
import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
PL=np.load("prod/places.npz"); assert len(PL["site"])==n and (PL["site"]==z["site"].astype(PL["site"].dtype)).all(); old=load(["old"])["old"]; seeds=sorted({f.split("m20s")[1].split("_")[0] for f in glob.glob("out/m20s*_0.npz")}); print("splits",seeds)
Y={}
for s in seeds:
    y,a=np.full((n,24,2,3),np.nan),np.full((n,24),np.nan)
    for f_ in glob.glob(f"out/m20s{s}_[0-3].npz"): q=np.load(f_); y[q["i"]]=q["y"]; a[q["i"]]=q["around"]
    Y[s]=(y,a)
def bl(x,a,w=1/3): return np.where(np.isfinite(a),(1-w)*x+w*a,x)
V={"now: middle, gauges' leftover":lambda y,a:bl(y[:,:,0,1],a),"mean, gauges' leftover":lambda y,a:bl(y[:,:,1,1],a),"half middle half mean":lambda y,a:bl((y[:,:,0,1]+y[:,:,1,1])/2,a),"middle, hand too":lambda y,a:bl(y[:,:,0,2],a),"mean, hand too":lambda y,a:bl(y[:,:,1,2],a),"half half, hand too":lambda y,a:bl((y[:,:,0,2]+y[:,:,1,2])/2,a),"now + old":lambda y,a:(bl(y[:,:,0,1],a)+old)/2,"half half + old":lambda y,a:(bl((y[:,:,0,1]+y[:,:,1,1])/2,a)+old)/2,"old":lambda y,a:old}
f=lambda c:X[:,nm.index(c)]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(f("carbresid"),100*np.nan_to_num(L[:,ln.index("carb_ws")])); mp=z["map"]; b=op&np.isfinite(low)&(mp!="")&np.isfinite(old).all(1)
for s in seeds: b&=np.isfinite(Y[s][0][:,:,0,1]).all(1)
def wt(s): u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); return 1/c[i]
GR={"gauges Jul-Oct":None,"gauges Apr-Jun":None,"gauges Nov-Mar":None,"low all":b,"low <25":b&(mi<25),"low <5":b&(mi<5),"low limestone":b&(carb>=20)}; EAST=["central_vt","lexington_va","jackson","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc","or_cascades"]
def sc(P,m,g_):
    if g_.startswith("gauges"): s=b&have&(mp==m); c={"gauges Jul-Oct":slice(12,20),"gauges Apr-Jun":slice(6,12),"gauges Nov-Mar":[0,1,2,3,4,5,20,21,22,23]}[g_]; return np.average(np.minimum(abs(P-T)[s][:,c],1.5).mean(1),weights=wt(s))
    s=GR[g_]&(mp==m); return np.average(np.minimum(abs(P[:,12:20].min(1)-low)[s],1.5),weights=wt(s)) if s.sum()>=5 else np.nan
R_={t:np.array([[[sc(v(*Y[s]),m,g_) for g_ in GR] for m in EAST] for s in seeds]) for t,v in V.items()}
print("mean of 10 maps (without California):",list(GR))
for t in V: print(f"{t:32s}",np.nanmean(np.nanmean(R_[t],0),0).round(3))
for k,m in enumerate(EAST[:3]+["smokies","central_pa","ne_ct","n_georgia"]):
    k=EAST.index(m); print(m)
    for t in V: print(f"   {t:32s}",np.nanmean(R_[t],0)[k].round(3),"| splits, Jul-Oct",R_[t][:,k,0].round(3))
