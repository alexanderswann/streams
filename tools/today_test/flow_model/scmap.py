"""EPA StreamCat for the segments of a map's stretches (old and new map together): soil, rock, rain, air, of the watershed and of the local catchment. One request at a time, 2 s between, one try each: a "busy" or a refusal ends it -> sc_<map>.csv.  scvt.py <map> <ranked csv or ftx csv> ..."""
import sys,os,time; HERE=os.getcwd()+"/"; m,files=sys.argv[1],[os.path.abspath(f) for f in sys.argv[2:]]; P="/Users/mac/Fishing/.claude/worktrees/live-score-30104f/scripts"; os.chdir(P); os.environ["AREA"]=m; sys.path.insert(0,P); sys.dont_write_bytecode=True; import netfetch,pandas as pd,numpy as np
N="precip9120,tmean9120,tmin9120,tmax9120,elev,hydrlcond,wtdep,perm,rckdep,sand,clay,runoff,bfi,pctimp2019,slope,om"; ids=set()
for f in files: c=pd.to_numeric(pd.read_csv(f,usecols=lambda k:k=="comid",low_memory=False).comid,errors="coerce").dropna(); print(f[-70:],"segments",c.nunique()); ids|=set(c.astype(int))
ids=sorted(i for i in ids if i>0); print("asked for",len(ids),"in",-(-len(ids)//250),"requests",flush=True); O=[]
if "dry" in os.environ.get("MODE",""): sys.exit()
for i in range(0,len(ids),250):
    j=netfetch.fetch("GET","https://api.epa.gov/StreamCat/streams/metrics",params=dict(name=N,areaOfInterest="cat,ws",comid=",".join(map(str,ids[i:i+250]))),tries=1,timeout=120).json(); O+=j.get("items") or []; time.sleep(2)
d=pd.DataFrame(O); d.columns=[c.lower() for c in d]; print("got",len(d),list(d.columns)); d.to_csv(HERE+f"sc_{m}.csv",index=False); print(d[[c for c in ("clayws","claycat","sandws","precip9120ws","tmean9120ws") if c in d]].describe().loc[["count","min","50%","max"]].T.round(2).to_string())
