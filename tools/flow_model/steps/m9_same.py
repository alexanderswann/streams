"""the shipped function against the wide test's sums: hidden gauges, a day each two weeks of 2020-2024's July-October; the river's own gauges not heard; the map filled without the river"""
import sys,json; sys.path[:0]=["code","/Users/mac/Fishing/.claude/worktrees/flow-model-c4524d/scripts"]; import flowest,numpy as np,datetime as dt,time; m=sys.argv[1]; f=flowest.Flow("out/today",m); dz=dict(np.load("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz")); si={s:i for i,s in enumerate(dz["site"])}; z=np.load("prod/places.npz"); riv=dict(zip(z["site"],z["river"])); d0=dt.date(2010,10,1); t0=time.time(); R=[]; own=[(sid,f.site[k]) for sid,k in f.own.items() if f.site[k] in si]
days=[dt.date(y,mo,d) for y in range(2020,2025) for mo in (7,8,9,10) for d in (5,20)]
for sid,s in own:
    hide=[q for q in f.site if riv.get(q)==riv[s]]; ok=[]
    for d in days:
        i=(d-d0).days; live={q:float(np.exp(dz["q"][i,si[q]])) for q in f.site if q in si and np.isfinite(dz["q"][i,si[q]])}
        if s not in live: continue
        v=f.at(sid,d,live,hide); real=live[s]; ok.append((abs(v["cfs"]/real-1)<=.5 or (v["cfs"]<.1 and real<.1),v["low"]<=real<=v["high"],v["how"]=="estimated"))
    if ok: R.append(np.mean(ok,0))
R=np.array(R); print(m,len(R),"gauges: the usual known, news from others: within 50 %",round(100*R[:,0].mean()),"inside the range",round(100*R[:,1].mean()),"estimated",R[:,2].mean(),round(time.time()-t0),"s")
