"""new, old and between: by map and by kind of creek; mean miss of the late-summer low and July-October at gauges (rivers weigh alike: a river's places share one voice)"""
import os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
K=np.load("out/m3.npz")["K"]; names=["old","x_t","x_g","xl_g","xlo","p_g"]; P=load(names); P["new"]=K; P["new+old"]=(K+P["old"])/2; P["2new+old"]=(2*K+P["old"])/3; P["new+xlo"]=(K+P["xlo"])/2; P["new+xl_g"]=(K+P["xl_g"])/2
f=lambda c:X[:,nm.index(c)]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(f("carbresid"),100*np.nan_to_num(L[:,ln.index("carb_ws")])); mp=z["map"]; b=op&np.isfinite(low)&(mp!=""); order=["old","new","new+old","2new+old","xlo","new+xlo","xl_g","new+xl_g"]
for t in order: b&=np.isfinite(P[t]).all(1)
def w_(s): u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); return 1/c[i]
def sc(p,s): e=(p[:,12:20].min(1)-low)[s]; w=w_(s); return np.average(np.minimum(abs(e),1.5),weights=w),100*np.average(abs(np.exp(e)-1)<=.5,weights=w)
print("mean miss / within 50:",order)
G={"all":b,"<25":b&(mi<25),"<5":b&(mi<5),"limestone":b&(carb>=20),"limestone <25":b&(carb>=20)&(mi<25)}
tot={g_:[] for g_ in G}
for m in ["central_vt","lexington_va","jackson","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc","or_cascades","feather_yuba","s_sierra","la","shasta_lassen"]:
    for g_,s0 in G.items():
        s=s0&(mp==m)
        if s.sum()<5: continue
        q=[sc(P[t],s) for t in order]; tot[g_].append([x[0] for x in q]); print(f"{m:13s} {g_:14s} {s.sum():4d} | "+" ".join(f"{a:.3f}/{c:.0f}" for a,c in q))
for g_ in G: print("mean of maps",g_,len(tot[g_]),np.mean(tot[g_],0).round(3))
v=b&have; print("gauges Jul-Oct:",{t:round(float(np.average(np.minimum(abs(P[t]-T)[v][:,12:20],1.5).mean(1),weights=w_(v))),3) for t in order})
for m in MAPS: v=b&have&(mp==m); print(m,v.sum(),{t:round(float(np.minimum(abs(P[t]-T)[v][:,12:20],1.5).mean()),3) for t in order},"Apr-Jun",{t:round(float(np.minimum(abs(P[t]-T)[v][:,6:12],1.5).mean()),3) for t in order})
