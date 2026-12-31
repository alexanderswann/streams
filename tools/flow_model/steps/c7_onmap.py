"""the country's gauges that lie on a creek one of our maps draws, but were on no list of the map's own (MACH's, the short records, those fetched from USGS): each is tied to the stretch it stands on, by place and drainage, and takes that stretch's description, so that the stretch shows the measured flow and the map's test has one gauge more -> out/p.npz changed in place, out/onmap.npz (what was found, kept: a map's table is read again only where gauges are new)"""
import sys,os,csv,time; sys.path[:0]=["prod"]; import numpy as np,describe,flowlearn as FL,stretches as S,train; describe.PRISM="raw/prism.npz"; t0=time.time(); z=dict(np.load("out/p.npz")); n=len(z["site"]); names,ln=list(z["names"]),list(z["lnames"]); site=z["site"].astype(str); B={q["map"]:tuple(float(q[k]) for k in "wsen") for q in csv.DictReader(open("raw/boxes.csv"))}
F="out/onmap.npz"; K=dict(np.load(F)) if os.path.exists(F) else dict(key=np.zeros(0,"U60"),sid=np.zeros(0,"U40"),X=np.zeros((0,len(names)),"f4"),four=np.zeros((0,4),"f4"),how=np.zeros(0,int),carb=np.zeros(0)); assert K["X"].shape[1]==len(names); known={k:i for i,k in enumerate(K["key"])}
free=z["gauge"]&(z["map"]==""); add={k:[] for k in K}; done={}
for m,(w,s_,e,no) in B.items():
    i=np.flatnonzero(free&(z["lon"]>=w)&(z["lon"]<=e)&(z["lat"]>=s_)&(z["lat"]<=no)&(np.isfinite(z["T24"]).all(1)|np.isfinite(z["Y12"]).all(1))); new=[a for a in i if f"{site[a]}|{m}" not in known]
    if new:
        T=m in("central_vt","lexington_va","jackson"); s=S.table(f"/Users/mac/Fishing/local/test5-{m}/output/{m}" if T else f"/Users/mac/Fishing/output/{m}"); X,four,how=S.described(s,train.held("raw/keep",m),train.held("raw/keep",f"area_{m}")); assert list(X.columns)==names; now=S.standing(s,s.line.values,z["lat"][new],z["lon"][new],z["km2"][new],[""]*len(new)); at={k:j for j,k in enumerate(s.sid)}; carb=s.carb_ws.values.astype(float) if "carb_ws" in s else np.full(len(s),np.nan)
        for a,q in zip(new,now):
            j=at.get(q,-1); V=X.values[j].astype("f4").copy() if j>=0 else np.full(len(names),np.nan,"f4"); V[0]=np.log(z["km2"][a]); [add[k].append(v) for k,v in dict(key=f"{site[a]}|{m}",sid=str(q),X=V,four=np.asarray(four[j],"f4") if j>=0 else np.full(4,np.nan,"f4"),how=int(how[j]) if j>=0 else 2,carb=carb[j] if j>=0 else np.nan).items()]
        print(m,"looked up",len(new),"on a stretch",int((now!="").sum()),f"({time.time()-t0:.0f} s)",flush=True)
if add["key"]: K={k:np.concatenate([K[k],np.array(v,dtype=K[k].dtype if k not in("X","four") else "f4")]) for k,v in add.items()}; np.savez_compressed(F,**K); known={k:i for i,k in enumerate(K["key"])}
M=z["map"].astype("U15"); c=dict()
for m,(w,s_,e,no) in B.items():
    for a in np.flatnonzero(free&(M=="")):
        j=known.get(f"{site[a]}|{m}",-1)
        if j>=0 and K["sid"][j]: M[a]=m; z["X"][a]=K["X"][j]; z["how"][a]=K["how"][j]; z["L"][a,[ln.index(k) for k in("elev_m","gradient_pct","strahler","canopy_pct")]]=K["four"][j]; z["L"][a,ln.index("carb_ws")]=K["carb"][j]; c[m]=c.get(m,0)+1
z["map"]=M; np.savez_compressed("out/p.npz",**z); print("tied to a stretch:",sum(c.values()),c)
