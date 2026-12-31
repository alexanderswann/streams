"""worked examples for the page: 60 stretches a map on two days with real gauge values of 2024 -> parity_<map>.json {day, live, rows:[sid, cfs, low, high, how]}: the page's own sum must give the same"""
import sys,json; sys.path[:0]=["prod"]; import flowest,numpy as np,datetime as dt; dz=dict(np.load("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz")); si={s:i for i,s in enumerate(dz["site"])}; d0=dt.date(2010,10,1)
for m in sys.argv[2:]:
    f=flowest.Flow("out/today",m); r=np.random.default_rng(1); v=f.t.v.values>0; pick=np.r_[r.choice(np.flatnonzero(v),20,replace=False),r.choice(len(f.t),38,replace=False)]; sid=list(dict.fromkeys(list(f.own)[:2]+list(f.t.index[pick]))); o=[]
    for d in (dt.date(2024,5,3),dt.date(2024,8,20)):
        i=(d-d0).days; live={q:round(float(np.exp(dz["q"][i,si[q]])),2) for q in f.site if q in si and np.isfinite(dz["q"][i,si[q]])}; o.append(dict(day=str(d),live=live,rows=[[s]+[None if a[k] is None else round(a[k],4) for k in("cfs","low","high")]+[a["how"]] for s in sid for a in [f.at(s,d,live)]]))
    json.dump(o,open(f"{sys.argv[1]}/parity_{m}.json","w"),separators=(",",":")); print(m,len(sid),"stretches,",[len(x["live"]) for x in o],"live gauges")
