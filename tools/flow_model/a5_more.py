"""StreamCat for the maps' own gauges and hand-measured places that EPA's gauge list doesn't have"""
import net,sys,pandas as pd,glob,time; sys.argv=["x"]; exec(open("code/a2_streamcat.py").read().split("def ids")[0]); FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"
have=set(pd.concat([pd.read_pickle(f)[["comid"]] for f in glob.glob("raw/sc/gauges_0*.pkl")]).comid); I=set()
for f in ("F.csv","hand.csv"): I|=set(pd.read_csv(FM+f,low_memory=False).comid.dropna().astype(int))
I=sorted(I-have); print(len(I)); 
for k in range(0,len(I),250):
    for a in ("","area_"):
        f=f"raw/sc/{a}gauges_9{k//250:03d}.pkl"
        if os.path.exists(f): continue
        r=net.netfetch.fetch("POST","https://api.epa.gov/StreamCat/streams/metrics",headers=net.UA,data=dict(name="elev" if a else ",".join(N),**({"showareasqkm":"true"} if a else {}),areaOfInterest="cat,ws",comid=",".join(map(str,I[k:k+250]))),timeout=120,tries=2); d=pd.DataFrame(r.json()["items"]); d.to_pickle(f); print(f,d.shape,flush=True); time.sleep(.7)
