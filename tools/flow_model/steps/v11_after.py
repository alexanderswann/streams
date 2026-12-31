"""before and after the temperature sign, at the places with a thermometer on their line and at the rest; three splits, rivers redrawn"""
import numpy as np; z=dict(np.load("out/p.npz")); n=len(z["site"]); V=np.load("out/cold_v.npz")["V"]; M=z["map"].astype(str); mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,list(z["names"]).index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); R=z["river"]; g=z["gauge"]
def K(d):
    o=[]
    for t in ("","s11","s12"):
        k=np.full((n,24),np.nan)
        for f in range(4): q=np.load(f"{d}/m3{t}_{f}.npz"); k[q["i"]]=q["y"]
        o.append(k)
    return o
a,b=K("out/v10/out"),K("out"); low=z["low"]; ok=np.isfinite(low)&~z["closed"]&np.isfinite(a[0][:,0])&np.isfinite(b[0][:,0]); E=lambda k:np.mean([np.minimum(abs(low-x[:,12:20].min(1)),1.5) for x in k],0); ea,eb=E(a),E(b); J=np.isfinite(z["T24"]).all(1)&g; ha,hb=(np.mean([np.minimum(abs(z["T24"]-x)[:,12:20],1.5).mean(1) for x in k],0) for k in (a,b)); wa,wb=(np.mean([np.minimum(abs(z["T24"]-x)[:,[0,1,2,3,4,5,20,21,22,23]],1.5).mean(1) for x in k],0) for k in (a,b)); Ea=np.isin(M,["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]); rng=np.random.default_rng(4)
def row(t,v,x,y):
    if v.sum()<8: return
    u,ix=np.unique(R[v],return_inverse=True); c=np.bincount(ix); p,q=np.bincount(ix,x[v])/c,np.bincount(ix,y[v])/c; k=rng.integers(0,len(u),(2000,len(u))); print(f"  {t:36s} {v.sum():4d} on {len(u):4d} rivers  {p.mean():.3f} -> {q.mean():.3f}  better in {100*np.mean((p-q)[k].mean(1)>0):.0f} of 100")
va=M=="lexington_va"; li=carb>=20; T=V!=0
for t,v in (("Virginia",va),("Virginia under 25 sq mi",va&(mi<25)),("Virginia, limestone",va&li),("Virginia, limestone, thermometer",va&li&T),("Virginia, limestone, none",va&li&~T),("Vermont",M=="central_vt"),("Vermont, limestone",(M=="central_vt")&li),("Jackson",M=="jackson"),("East",Ea),("East, limestone",Ea&li),("West",(M!="")&~Ea)): row(t,ok&v,ea,eb)
print("gauges, July-October half-months"); [row(t,ok&J&v,ha,hb) for t,v in (("Virginia",va),("Virginia, limestone",va&li),("East",Ea),("West",(M!="")&~Ea))]; print("gauges, November-March"); [row(t,ok&J&v,wa,wb) for t,v in (("Virginia, limestone",va&li),("East",Ea),("West",(M!="")&~Ea))]
