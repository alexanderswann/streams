"""which stretch has a gauge on its own river: python rivergauge.py <map> <today_data.js> <ranked csv> <out.csv>. From each stretch that reads a live gauge (the page's own: map3d's "g") down the river and up its biggest arm while the drainage
stays within 1.5 times of the gauge's; the nearest by miles of water. For the words on big water: they are said surer there, and below dams, where the page holds no estimate, the usual flow is that gauge's by the square mile. Side channels take none.
store: 1 where a lake or pond that holds real water lies between the two (what the dams above hold, in days of the usual flow x the drainage, over STORE times apart, or one has over 10 days and the other none; 0 on a river over 300 sq mi is only the drawn network's cut): there the gauge says nothing of today"""
STORE=1.3
import numpy as np,pandas as pd,json,sys,heapq; m,js,ranked,out=sys.argv[1:5]; F=1.5
own=json.load(open(js)); x=pd.read_csv(f"ftx_{m}.csv",usecols=["sid","name","dn","area","len_m","lat","lon","dam_days"],low_memory=False); r=pd.read_csv(ranked,usecols=["sid","area_full_km2"]).drop_duplicates("sid").set_index("sid").area_full_km2.reindex(x.sid).values; a=np.where(r>0,r,x.area.values); n=len(x); ix=pd.Series(np.arange(n),index=x.sid)
dn=np.array([ix.get(s,-1) if isinstance(s,str) and s else -1 for s in x.dn]); side=x.sid.isin(pd.read_csv(f"side_{m}.csv").sid).values; main=np.full(n,-1)
for i in np.argsort(a): 
    if dn[i]>=0 and not side[i]: main[dn[i]]=i      # the biggest arm that comes in
G={s:(g,k) for s,g,k in own}; best={}; h=[]
for s,(g,k) in G.items():
    i=ix.get(s,-1)
    if i>=0 and not side[i] and 1/F<=a[i]/k<=F: heapq.heappush(h,(0.,int(i),g,k))
while h:
    d,i,g,k=heapq.heappop(h)
    if i in best: continue
    best[i]=(g,d,k)
    for j in (dn[i],main[i]):
        if j>=0 and j not in best and not side[j] and 1/F<=a[j]/k<=F and (j==dn[i] and main[j]==i or j==main[i]): heapq.heappush(h,(d+(x.len_m[i]+x.len_m[j])/3218,int(j),g,k))
# the drawn network is cut where two of the map's building areas meet: a river of over 300 sq mi goes on there by its name (no two rivers of one name are that big on one map), at the drained size nearest, up to 2.5 times apart (over 1.5 times
# the page asks for twice the line: todaylive.big_water)
nm=x.name.fillna("").values; by={}
for i,(g,d,k) in best.items():
    if nm[i] and a[i]>777: by.setdefault(nm[i],{})[g]=k
at=x.set_index(np.arange(n)); own_=x.sid.map(lambda s:s in G).values; add=0
for i in np.flatnonzero((a>777)&~side):
    c=[(abs(np.log(a[i]/k)),g,k) for g,k in by.get(nm[i],{}).items() if .4<=a[i]/k<=2.5] if i not in best and nm[i] else []
    if c: _,g,k=min(c); j=min((q for q,(g_,_,_) in best.items() if g_==g),key=lambda q:abs(np.log(a[q]/k))); best[i]=(g,69*np.hypot(at.lat[i]-at.lat[j],(at.lon[i]-at.lon[j])*np.cos(np.radians(at.lat[i]))),k); add+=1
print("joined by the river's name:",add)
dd=x.dam_days.values.astype(float); V={}
for s,(g,k) in G.items():
    i=ix.get(s,-1)
    if i>=0 and not side[i]: V.setdefault(g,[]).append((dd[i],dd[i]*a[i]))
V={g:np.median(np.array(v),axis=0) for g,v in V.items()}
def store(i,g):
    p,q=(dd[i],dd[i]*a[i]),V.get(g,(np.nan,np.nan))
    if not (np.isfinite(p[0]) and np.isfinite(q[0])): return 1
    if min(p[0],q[0])<=0: return int(max(p[0],q[0])>10 and a[i]<=777)
    return int(max(p[0],q[0])>10 and not 1/STORE<=p[1]/q[1]<=STORE)
o=pd.DataFrame([(x.sid[i],g,round(d,1),round(k,1),store(i,g)) for i,(g,d,k) in best.items()],columns=["sid","g","mi","gkm2","store"]); o.to_csv(out,index=False); print(len(o),"stretches on a river with a gauge,",round(x.len_m[list(best)].sum()/1609),"mi;",o.g.nunique(),"gauges; farthest",o.mi.max(),"mi")
