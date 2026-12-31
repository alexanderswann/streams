"""read stations/<map>.json.gz: value or missing (M, S, and A = a total over several days), T = a trace = 0"""
import json,gzip,collections,datetime as dt,re,os,numpy as np
H=os.path.dirname(os.path.abspath(__file__))+"/"; D0=dt.date(2026,4,1)
def num(x): return 0. if x=="T" else float(x) if re.fullmatch(r"-?\d+(\.\d+)?",x) else np.nan
def load(m):
    o=[]
    for s in json.load(gzip.open(H+f"stations/{m}.json.gz")):
        v=[x[0] for x in s["data"]]; g=np.array([num(x[0]) for x in v]); h=collections.Counter(x[1] for x,q in zip(v,g) if q==q and x[1]>=0).most_common(1)
        if not h or np.isfinite(g).sum()<150: continue
        # (the hour each day's reading was taken; a day read at another hour than usual counts as missing)
        g[[x[1]!=h[0][0] for x in v]]=np.nan; o.append(dict(lat=s["meta"]["ll"][1],lon=s["meta"]["ll"][0],elev=s["meta"].get("elev"),h=h[0][0],r=g,t=np.array([num(x[1]) for x in s["data"]]),mx=np.array([num(x[2]) for x in s["data"]])))
    return o
