"""is a longer list of gauges to learn from better? The hidden answers (three splits) of two work folders on the same open places. argv: folder A (now), folder B (with more gauges)"""
import sys,glob; import numpy as np; A,B=sys.argv[1:3]
def rd(W):
    z=dict(np.load(W+"/out/p.npz")); K=[]
    for t in ("","s11","s12"):
        k=np.full((len(z["site"]),24),np.nan)
        for f in glob.glob(f"{W}/out/m3{t}_[0-3].npz"): q=np.load(f); k[q["i"]]=q["y"]
        K.append(k)
    return z,K,{f"{a}|{bool(g)}|{m if not g else ''}":i for i,(a,g,m) in enumerate(zip(z["site"],z["gauge"],z["map"]))}
a,KA,ka=rd(A); b,KB,kb=rd(B); c=[k for k in ka if k in kb]; i,j=np.array([ka[k] for k in c]),np.array([kb[k] for k in c]); print("places",len(ka),"->",len(kb),"| gauges with days to learn from",int((a["gauge"]&np.isfinite(a["T24"]).all(1)&~a["closed"]).sum()),"->",int((b["gauge"]&np.isfinite(b["T24"]).all(1)&~b["closed"]).sum()),"| with months",int((a["gauge"]&np.isfinite(a["Y12"]).all(1)).sum()),"->",int((b["gauge"]&np.isfinite(b["Y12"]).all(1)).sum()),"| closed",int(a["closed"].sum()),"->",int(b["closed"].sum()))
low,T,mp,mi,r,g=a["low"].astype(float)[i],a["T24"][i],a["map"][i],a["km2"][i]/2.59,a["river"][i],a["gauge"][i]; carb=np.fmax(np.nan_to_num(a["X"][i][:,list(a["names"]).index("carbresid")]),100*np.nan_to_num(a["L"][i][:,list(a["lnames"]).index("carb_ws")])); KA,KB=[k[i] for k in KA],[k[j] for k in KB]; ok=np.isfinite(low)&(mp!="")&np.all([np.isfinite(k).all(1) for k in KA+KB],0)&~a["closed"][i]; hv=ok&g&np.isfinite(T).all(1)
def m(K,s,f): u,inv,n=np.unique(r[s],return_inverse=True,return_counts=True); return np.mean([np.average(f(k)[s],weights=1/n[inv]) for k in K])
lo=lambda k:np.minimum(abs(k[:,12:20].min(1)-low),1.5); ju=lambda k:np.minimum(abs(k-T),1.5)[:,12:20].mean(1); al=lambda k:np.minimum(abs(k-T),1.5).mean(1); print(f"{'':16s}places  late-summer low: all, under 25 sq mi, limestone | gauges July-October, all year")
E=["central_vt","lexington_va","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc"]
for n,s in (("all 14 maps",ok),("eight eastern",ok&np.isin(mp,E)),("western",ok&~np.isin(mp,E)),*((x,ok&(mp==x)) for x in sorted(set(mp)-{""}))):
    o=f"{n:16s}{s.sum():5d}  "
    for f,v in ((lo,s),(lo,s&(mi<25)),(lo,s&(carb>=20)),(ju,s&hv),(al,s&hv)): o+=f"  {m(KA,v,f):.3f} -> {m(KB,v,f):.3f}" if v.sum()>=5 else "        -       "
    print(o)
