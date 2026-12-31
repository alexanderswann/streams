"""EPA StreamCat for a list of COMIDs, one request at a time, resumable -> raw/sc/<list>_<n>.pkl. a2_streamcat.py gauges | <map> ..."""
import net,sys,os,time,pandas as pd,numpy as np
SURF="alkintruvol alluvcoast carbresid coastcrs colluvsed eolcrs eolfine extruvol glaclakecrs glaclakefine glactilclay glactilcrs glactilloam hydric noncarbresid sallake silicic water".split()
N=["precip9120","tmean9120","tmin9120","tmax9120","precip_minus_evt","elev","slope","wetindex","clay","sand","om","perm","rckdep","wtdep","hydrlcond","compstrgth","cao","sio2","al2o3","k2o"]+["pct"+s for s in SURF]+["pct%s2019"%s for s in "ow ice conif decid mxfst shrb grs hbwet wdwet crop hay urbop imp".replace("imp","").split()]+["pctimp2019","nabd_nrmstor","canaldens","bfi","runoff"]
os.makedirs("raw/sc",exist_ok=True)
def ids(what):
    if what=="gauges":
        g=pd.read_csv("raw/gauges.csv",dtype={"site":str}); g=g[(g.months>=36)&(g.comid>0)&~g.state.isin(["AK","HI","PR","VI","GU"])]; return sorted(set(g.comid.astype(int)))
    return sorted(set(pd.read_csv(f"/Users/mac/Fishing/data/raw/{what}/_shared/flow/nhdplus_v2_paths.csv").comid.astype(int)))
for what in sys.argv[1:]:
    AREA=what.endswith(":area"); what=what.split(":")[0]; I=ids(what); aoi="ws" if what=="gauges" else "cat,ws"; n=250; B=[I[i:i+n] for i in range(0,len(I),n)]; print(what,len(I),"ids",len(B),"requests",flush=True); bad=0
    for k,b in enumerate(B):
        f=f"raw/sc/{'area_' if AREA else ''}{what}_{k:04d}.pkl"
        if os.path.exists(f): continue
        t=time.time()
        try: r=net.netfetch.fetch("POST","https://api.epa.gov/StreamCat/streams/metrics",headers=net.UA,data=dict(name="elev" if AREA else ",".join(N),**({"showareasqkm":"true"} if AREA else {}),areaOfInterest=aoi,comid=",".join(map(str,b))),timeout=120,tries=2); j=r.json(); d=pd.DataFrame(j.get("items") or j); d.to_pickle(f); bad=0
        except Exception as e:
            print(k,str(e)[:200],flush=True); bad+=1
            if bad>=3: sys.exit("stopped: the service does not answer")
            time.sleep(20); continue
        if k%10==0: print(what,k,d.shape,round(time.time()-t,1),"s",flush=True)
        time.sleep(.7)
print("done")
