"""the Dec 30 version (prod6/) asked for its usual flow and how far its like places spread (which range a card gets), at Virginia's gauges: the 22 opened on Dec 31, the 35 opened on Dec 30 (it never learned from either), and the open ones, each river hidden, three splits as z1 -> out/z5_<worker>.npz. argv: worker (0-3)"""
import sys,csv; sys.path[:0]=["prod6"]; import numpy as np,flowlearn as FL; P=FL.Places("prod6/places.npz"); a=int(sys.argv[1]); N=np.load("prod/places.npz"); BX={q["map"]:tuple(float(q[k]) for k in "wsen") for q in csv.DictReader(open("raw/boxes.csv"))}["lexington_va"]; key=lambda s,g,m:(str(s),bool(g),"" if g else str(m)); s6=P.site.astype(str); O=[]
def ask(i,out,t):
    if len(i): y,sh=FL.usual(P,P.x[i],P.four[i],P.lat[i].astype(float),P.lon[i].astype(float),P.km2[i].astype(float),BX,out); O.append((s6[i],np.full(len(i),t,"U4"),y,sh[:,1]-sh[:,0])); print(t,len(i),flush=True)
if a==0:
    u=set(N["site"].astype(str)[np.load("out/blind2_lexington_va.npz")["lexington_va_i"]]); v=np.load("out/blind_lexington_va.npz")["lexington_va_i"]; w=np.load("out/v6/places.npz")["site"].astype(str)[v]; assert P.closed[np.isin(s6,list(u|set(w)))&P.gauge].all(),"it learned from one of them"
    ask(np.flatnonzero(np.isin(s6,list(u))&P.gauge),P.closed,"u31"); ask(np.flatnonzero(np.isin(s6,list(set(w)))&P.gauge),P.closed,"u30")
for sp in ("","s11","s12"):
    fold=np.load(f"out/m3{sp}_0.npz")["fold"]; at={key(s,g,m):f for s,g,m,f in zip(N["site"],N["gauge"],N["map"],fold)}; mine=np.array([at.get(key(s,g,m),-1) for s,g,m in zip(P.site,P.gauge,P.map)]); F={}
    for r,f in zip(P.river,mine):
        if f>=0: F.setdefault(r,[]).append(f)
    one={r:max(set(v),key=v.count) for r,v in F.items()}; f6=np.array([one.get(r,-1) for r in P.river])
    for k in range(a,10,4): ask(np.flatnonzero((mine==k)&(P.map=="lexington_va")&P.gauge&P.known&~P.closed),P.closed|(f6==k)|(mine==k),sp or "s3")
np.savez_compressed(f"out/z5_{a}.npz",site=np.concatenate([o[0] for o in O]),split=np.concatenate([o[1] for o in O]),y=np.concatenate([o[2] for o in O]),spread=np.concatenate([o[3] for o in O]))
