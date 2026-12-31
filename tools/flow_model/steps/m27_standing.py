import sys,time; sys.path[:0]=["prod"]; import numpy as np,flowlearn as FL,stretches as S
P=FL.Places("prod/places.npz"); t=time.time()
for m,b in [x for x in (("jackson","test5-jackson"),("lexington_va","test5-lexington_va"),("central_vt","test5-central_vt")) if x[1] in sys.argv[1:]]:
    s=S.table(f"/Users/mac/Fishing/local/{b}/output/{m}"); on=np.flatnonzero(P.map==m); was=P.sid[on].astype(str); now=S.standing(s,s.line.values,P.lat[on],P.lon[on],np.exp(P.size[on]),was); alone=S.standing(s,s.line.values,P.lat[on],P.lon[on],np.exp(P.size[on]),np.full(len(on),"")); km=dict(zip(s.sid,s.km2))
    print(b,len(s),"places",len(on),"| kept",(now==was).sum(),"none",(now=="").sum(),"| by place alone the same",(alone==was).sum(),"none",(alone=="").sum(),round(time.time()-t),"s"); bad=[(str(P.name[i])[:34],w,n,round(float(np.exp(P.size[i]))/2.59,2),round(km.get(w,0)/2.59,2),round(km.get(n,0)/2.59,2)) for i,w,n in zip(on,was,now) if n==""][:8]; print("   none:",bad)
