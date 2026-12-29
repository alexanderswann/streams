"""daily rain and air at the test gauges (PRISM's 4 km grid through ACIS, keyless), October 2019 to September 2024: one small request a gauge, a pause between -> rain/<site>.csv"""
import sys,os,json,time; HERE=os.getcwd()+"/"; W="/Users/mac/Fishing/.claude/worktrees/live-score-30104f/scripts"; os.chdir(W); os.environ.setdefault("AREA","lexington_va"); sys.path.insert(0,W); sys.dont_write_bytecode=True; import netfetch,numpy as np,pandas as pd
os.makedirs(HERE+"rain",exist_ok=True); z=np.load(HERE+"day.npz"); G=pd.read_csv(HERE+"F.csv",dtype={"site_no":str},low_memory=False).set_index("site_no"); bad=0
for s in z["site"]:
    f=f"{HERE}rain/{s}.csv"
    if os.path.exists(f): continue
    p=dict(loc=f"{G.lon[s]:.3f},{G.lat[s]:.3f}",sdate="2019-10-01",edate="2024-09-30",grid="21",elems="pcpn,avgt")
    try: j=netfetch.fetch("GET","https://data.rcc-acis.org/GridData",params=dict(params=json.dumps(p)),timeout=90,tries=2).json(); d=pd.DataFrame(j["data"],columns=["date","in","f"]); d.to_csv(f,index=False); bad=0
    except Exception as e:
        print(s,str(e)[:90],flush=True); bad+=1
        if bad>=4: sys.exit("stopped: the service does not answer")
    time.sleep(1.5)
print("done",len(os.listdir(HERE+"rain")))
