"""gauges on one river, two and two: do they stand high on the same days? python pairs.py <map> <gauges_daily.csv.gz> <own.json> <ftx_<map>.csv> <<map>_flow.json>
Below dams the page lets the live gauge on the same river stand for the stretch (todaylive.river_gauges). Tested where two gauges with 1,000 days and more since 1995 stand on one river, the lower one draining at most 1.6 times as much: on
the days one is over HIGH times its usual for the date, how often is the other over 1.5 times. Under SAME in 100 the river's gauges aren't one another's word: every gauge on that river (its name, within 40 miles) only warns.
Written into the flow's about file: river = {warn: [gauges], pairs: [[upper, lower, river, days, times apart on a usual day, high together in 100]]}."""
import json,sys,numpy as np,pandas as pd
m,daily,own,ftx,about=sys.argv[1:6]; HIGH,SAME=2.5,90
x=pd.read_csv(ftx,usecols=["sid","name","dn","area","len_m","lat","lon"],low_memory=False); x["name"]=x.name.fillna("")
g=pd.read_csv(daily,dtype={"site_no":str}); g["date"]=pd.to_datetime(g.date); W=g.pivot_table(index="date",columns="site_no",values="cfs"); W=W[W.index>="1995"]
ix=pd.Series(range(len(x)),index=x.sid); dn=[ix.get(v,-1) if isinstance(v,str) else -1 for v in x.dn]; by={}
for sid,k,_ in json.load(open(own)):
    if sid in ix: by.setdefault(k,[]).append(ix[sid])
at={i:k for k,q in by.items() for i in q}; O=[]
def off(k):
    s=np.log10(W[k].clip(lower=.01)); u=s.groupby(s.index.dayofyear).median().rolling(31,center=True,min_periods=1).median(); return s-u.reindex(s.index.dayofyear).values
for k,q in by.items():
    i=max(q,key=lambda j:x.area[j]); a0,j,n=x.area[i],dn[i],0
    while j>=0 and n<3000:
        n+=1
        if j in at and at[j]!=k:
            l=at[j]
            if k in W and l in W and x.area[j]/a0<=1.6:
                d=pd.concat([off(k),off(l)],axis=1).dropna(); d.columns=["a","b"]; hi=d[d.a>np.log10(HIGH)]
                if len(d)>1000 and len(hi)>30: O.append([k,l,x["name"][i],len(d),round(float(10**(d.a-d.b).abs().median()),2),round(100*float((hi.b>np.log10(1.5)).mean()))])
            break
        j=dn[j]
where=lambda k:(x.lat[by[k][0]],x.lon[by[k][0]]); far=lambda a,b:69*np.hypot(a[0]-b[0],(a[1]-b[1])*np.cos(np.radians(a[0])))
bad=[o for o in O if o[5]<SAME]; warn=sorted({k for o in bad for k in by if x["name"][by[k][0]]==o[2] and o[2] and far(where(k),where(o[0]))<=40}|{k for o in bad for k in o[:2]})
J=json.load(open(about)); J["river"]=dict(warn=warn,pairs=O); json.dump(J,open(about,"w"),separators=(",",":")); print(len(O),"pairs,",len(bad),"apart; only warn:",warn)
for o in O: print(*o)
