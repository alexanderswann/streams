"""two states of the model on the same hidden groups, judged by the same truth: gauges with their own low, and the hand places by their lows from every visit (w8), a place the less the less sure its low is. argv: folder before, folder after"""
import sys,glob; import numpy as np; A,B=sys.argv[1:3]; z=dict(np.load(B+"/out/p.npz")); a=np.load(A+"/out/p.npz"); assert (a["site"]==z["site"]).all() and (a["river"]==z["river"]).all(); n=len(z["site"])
def rd(W):
    K=[]
    for t in ("","s11","s12"):
        k=np.full((n,24),np.nan)
        for f in glob.glob(f"{W}/out/m3{t}_[0-3].npz"): q=np.load(f); k[q["i"]]=q["y"]
        K.append(k)
    return K
KA,KB=rd(A),rd(B); low=z["low"].astype(float); v=np.load("out/w8.npz"); sd={f"{s}|{m}":x for s,m,x in zip(v["site"],np.where(v["new"],"",v["map"]),v["sd"])}; g=z["gauge"]; S=np.array([0. if q else sd.get(f"{s}|{m}",.6) for s,m,q in zip(z["site"],z["map"],g)]); w0=np.where(g,1,.1/(.1+S**2)); M=z["map"].astype(str); pm=z["pmap"].astype(str) if "pmap" in z else None; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,list(z["names"]).index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); R=z["river"]; T=z["T24"]; ok=np.isfinite(low)&(M!="")&~z["closed"]&np.all([np.isfinite(k).all(1) for k in KA+KB],0); rng=np.random.default_rng(4); EA=["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]; E=np.isin(M,EA); V=np.load("prod/places.npz")["cold"] if len(np.load("prod/places.npz")["site"])==n else np.zeros(n)
ea,eb=(np.mean([np.minimum(abs(low-k[:,12:20].min(1)),1.5) for k in K],0) for K in (KA,KB)); ha,hb=(np.mean([np.minimum(abs(T-k)[:,12:20],1.5).mean(1) for k in K],0) for K in (KA,KB)); J=g&np.isfinite(T).all(1)
def row(t,s,x,y):
    if s.sum()<8: return
    u,ix=np.unique(R[s],return_inverse=True); W=w0[s]; c=np.bincount(ix,W); p,q=np.bincount(ix,W*x[s])/c,np.bincount(ix,W*y[s])/c; h=np.sqrt(np.minimum(c,1)); k=rng.integers(0,len(u),(2000,len(u))); print(f"  {t:36s} {s.sum():4d} on {len(u):4d} rivers  {np.average(p,weights=h):.3f} -> {np.average(q,weights=h):.3f}  better in {100*np.mean(((p-q)*h)[k].sum(1)>0):.0f} of 100")
PP=np.load("prod/places.npz"); PS,PQ=(PP[k] if k in PP.files and len(PP["site"])==n else np.zeros(n) for k in ("shale","spring")); va=M=="lexington_va"; li=carb>=20
print("late-summer low, gauges and hand places")
for t,s in (("Virginia",va),("Virginia under 25 sq mi",va&(mi<25)),("Virginia under 5",va&(mi<5)),("Virginia, limestone",va&li),("Virginia, limestone, no thermometer",va&li&(V==0)),("Vermont",M=="central_vt"),("Jackson",M=="jackson"),("East",E),("East under 25",E&(mi<25)),("East under 5",E&(mi<5)),("East, limestone",E&li),("East, shale over .3",E&(PS>.3)),("East, shale, under 25",E&(PS>.3)&(mi<25)),("below a spring on record",PQ>0),("... under 25",(PQ>0)&(mi<25)),("West",~E),("West under 25",~E&(mi<25))): row(t,ok&s,ea,eb)
print("gauges alone, late-summer low")
for t,s in (("Virginia",va),("Virginia under 25",va&(mi<25)),("Virginia, limestone",va&li),("East",E),("East under 25",E&(mi<25)),("West",~E),("West under 25",~E&(mi<25))): row(t,ok&g&s,ea,eb)
print("gauges, July-October half-months")
for t,s in (("Virginia",va),("East",E),("East under 25",E&(mi<25)),("West",~E)): row(t,ok&J&s,ha,hb)
for m in sorted(set(M)-{""}): row(m,ok&(M==m),ea,eb)
