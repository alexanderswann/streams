"""EPA StreamCat for the gauges' and hand places' segments (about 2,000), through the project's own fetcher, 250 a request, a pause between: rain, air, soil, rock, height of the watershed -> sc.csv"""
import sys,os,time; HERE=os.getcwd()+"/"; W="/Users/mac/Fishing/.claude/worktrees/live-score-30104f/scripts"; os.chdir(W); os.environ.setdefault("AREA","lexington_va"); sys.path.insert(0,W); sys.dont_write_bytecode=True; import netfetch,pandas as pd,numpy as np
N="precip9120,tmean9120,tmin9120,tmax9120,elev,hydrlcond,wtdep,perm,rckdep,sand,clay,runoff,bfi,pctimp2019,slope,om"
ids=sorted(set(int(c) for f in ("F.csv","hand.csv") for c in pd.read_csv(HERE+f,low_memory=False).comid.dropna())); OUT="sc.csv"
if len(sys.argv)>1: OUT=f"sc_{sys.argv[1]}.csv"; ids=sorted(set(pd.read_csv(f"/Users/mac/Fishing/data/raw/{sys.argv[1]}/_shared/flow/nhdplus_v2_paths.csv").comid)&set(pd.read_csv(HERE+f"comids_{sys.argv[1]}.csv").comid))
O=[]
for i in range(0,len(ids),250):
    j=netfetch.fetch("GET","https://api.epa.gov/StreamCat/streams/metrics",params=dict(name=N,areaOfInterest="ws",comid=",".join(map(str,ids[i:i+250]))),tries=2,timeout=120).json(); O+=j.get("items") or []; time.sleep(1)
d=pd.DataFrame(O); print(len(ids),"asked",len(d),"got",list(d.columns)); d.to_csv(HERE+OUT,index=False); print(d.describe().loc[["min","50%","max"]].T.round(2).to_string())
