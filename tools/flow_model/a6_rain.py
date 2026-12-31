"""daily rain (in) and mean air (F) at each test gauge's basin (PRISM 4 km through ACIS, keyless), July 2009 - December 2025, one small request a gauge -> raw/rain/<site>.csv.gz"""
import net,os,sys,json,time,numpy as np,pandas as pd
os.makedirs("raw/rain",exist_ok=True); z=np.load("out/p.npz"); dz=np.load("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz"); la,lo=z["lat"].copy(),z["lon"].copy()
for m in ("central_vt","jackson","lexington_va"): b=np.load(f"out/b_{m}.npz"); la[b["rows"]]=b["lat"].mean(1); lo[b["rows"]]=b["lon"].mean(1)
ix={s:i for i,s in enumerate(z["site"]) if z["gauge"][i]}; near=np.min([z["d_"+m] for m in ("central_vt","jackson","lexington_va")],0); S=sorted([s for s in dz["site"] if s in ix],key=lambda s:near[ix[s]]); bad=0; print(len(S),flush=True)
for n,s in enumerate(S):
    f=f"raw/rain/{s}.csv.gz"
    if os.path.exists(f): continue
    p=dict(loc=f"{lo[ix[s]]:.3f},{la[ix[s]]:.3f}",sdate="2009-07-01",edate="2025-12-31",grid="21",elems="pcpn,avgt")
    try: d=pd.DataFrame(net.get("https://data.rcc-acis.org/GridData",params=dict(params=json.dumps(p)),timeout=90).json()["data"],columns=["date","in","f"]); d.to_csv(f,index=False); bad=0
    except Exception as e:
        print(s,str(e)[:120],flush=True); bad+=1
        if bad>=4: sys.exit("stopped: the service does not answer")
        time.sleep(10)
    if n%20==0: print(n,flush=True)
    time.sleep(1)
print("done")
