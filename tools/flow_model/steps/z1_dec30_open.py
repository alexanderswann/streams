"""after the second blind test was opened (Dec 31, 2026): the version of Dec 30 (prod6/) on the open rivers of Vermont and Virginia, each river hidden, in the same three splits as the improved one (out/m3*.npz) -> out/z1_<split>_<worker>.npz. For the groups with fewer than 5 opened gauges. argv: worker, workers, split"""
import sys,csv; sys.path[:0]=["prod6"]; import numpy as np,flowlearn as FL; P=FL.Places("prod6/places.npz"); a,b,sp=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; N=np.load("prod/places.npz"); fold=np.load(f"out/m3{sp}_0.npz")["fold"]; BX={q["map"]:tuple(float(q[k]) for k in "wsen") for q in csv.DictReader(open("raw/boxes.csv"))}; key=lambda s,g,m:(str(s),bool(g),"" if g else str(m)); at={key(s,g,m):f for s,g,m,f in zip(N["site"],N["gauge"],N["map"],fold)}; mine=np.array([at.get(key(s,g,m),-1) for s,g,m in zip(P.site,P.gauge,P.map)])
F={}      # a river of prod6's is hidden with the split its places have in the improved one's
for r,f in zip(P.river,mine):
    if f>=0: F.setdefault(r,[]).append(f)
one={r:max(set(v),key=v.count) for r,v in F.items()}; f6=np.array([one.get(r,-1) for r in P.river]); O=[]
for k in range(a,10,b):
    out=P.closed|(f6==k)|(mine==k)
    for m in ("central_vt","lexington_va"):
        i=np.flatnonzero((mine==k)&(P.map==m)&P.known&~P.closed)
        if len(i): y,_=FL.usual(P,P.x[i],P.four[i],P.lat[i].astype(float),P.lon[i].astype(float),P.km2[i].astype(float),BX[m],out); O.append((i,y))
    print(k,flush=True)
i=np.concatenate([o[0] for o in O]); np.savez_compressed(f"out/z1_{sp or 's3'}_{a}.npz",site=P.site[i].astype(str),gauge=P.gauge[i],map=P.map[i].astype(str),y=np.concatenate([o[1] for o in O]))
