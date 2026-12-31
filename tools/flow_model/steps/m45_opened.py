"""the closed rivers of Virginia and Vermont that were opened on Dec 30 (used up: learning, no proof): the late-summer low by the old model, by the frozen one and with the limestone repair, learned from the open rivers alone. Only the places of the blind test; Jackson's and the unopened gauges are not looked at"""
import sys,os; sys.path[:0]=["prod6"]; import numpy as np,flowlearn as FL; from forest import Alike; P=FL.Places("prod/places.npz"); p6=np.load("out/p.npz"); ln=[str(x) for x in p6["lnames"]]; OWN=[c for c in ln if c not in("elev_m","gradient_pct","strahler","canopy_pct")]; v6=np.load("out/v6/places.npz"); key=lambda q,i:f'{q["site"][i]}|{bool(q["gauge"][i])}|{q["map"][i] if not q["gauge"][i] else ""}'; at={key(p6,i):i for i in range(len(P.site))}
te=[]
for m in ("lexington_va","central_vt"):
    b=np.load(f"out/blind_{m}.npz"); te+=[at[key(v6,i)] for i in np.r_[b[m+"_i"],b[m+"_h"]].astype(int)]
te=np.array(sorted(set(te))); assert P.closed[te].all(); carb=np.clip(np.fmax(np.nan_to_num(P.x[:,list(P.names).index("carbresid")])/100,np.nan_to_num(p6["L"][:,ln.index("carb_ws")])),0,1); o=np.load("out/old_closed.npz"); ok={f'{a}|{bool(g)}|{m if not g else ""}':k for a,g,m,k in zip(o["site"],o["gauge"],o["map"],o["K"])}; old=np.array([ok.get(key(p6,i),np.full(24,np.nan)) for i in te])
tr=np.flatnonzero(P.known&~P.closed); fu=P.full[tr]; g_=tr[fu]; lev=lambda p,l:p+FL.LATE*(l-p[:,FL.SUMMER].min(1))[:,None]; import csv; BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}
mp=P.map[te]; ar=np.full((len(te),24),np.nan)
for m in ("lexington_va","central_vt"): s=mp==m; ar[s]=FL.around(P,P.x[te[s]],BX[m],P.closed)
def left(y,w,size,wide):
    cov=lambda a,b:FL.SILL*np.exp(-FL.far(P.xy[a],P.xy[b])/FL.NEAR-abs(P.size[a][:,None]-P.size[b][None])/size)+wide*FL.WIDE*np.exp(-FL.far(P.xy[a],P.xy[b])/FL.FAR); return cov(te,g_)@np.linalg.solve(cov(g_,g_)+np.diag(FL.NOISE/w),y)
low=lambda K:K[:,12:20].min(1); T=P.low[te]; mi=P.km2[te]/2.59; V={"old model":old}
for t in ("base","own"):
    A=FL.none(np.c_[P.x,P.four] if t=="base" else np.c_[P.x,P.four,p6["L"][:,[ln.index(c) for c in OWN]]])
    def pair(u,x): v=u[P.full[u]]; return Alike().fit(A[v],P.t24[v],P.w[v]).middle(x)[:,:,0],Alike().fit(A[u],P.low[u],P.w[u]).middle(x)[:,0,0]
    A0=lev(*pair(tr,A[te])); part=FL.parts(P.river,tr,5); p,l=np.zeros((len(tr),24)),np.zeros(len(tr))
    for j in range(5): s=part==j; p[s],l[s]=pair(tr[~s],A[tr[s]])
    y=P.t24[g_]-lev(p,l)[fu]; V[t+": as frozen"]=FL.blend(A0+left(y,P.w[g_],FL.SIZE,1),ar); V[t+": repaired"]=FL.blend(A0+left(y,P.w[g_],1.,0)*(1-carb[te])[:,None],ar); V[t+": no correction"]=FL.blend(A0,ar)
r=P.river[te]; k0=np.isfinite(T)&np.isfinite(old).all(1); np.savez_compressed("out/m45.npz",te=te,**{k.replace(": ","_").replace(" ","_"):v for k,v in V.items()})
for t,s in (("Virginia, limestone 20 % and more",(mp=="lexington_va")&(carb[te]>=.2)),("Virginia, under 25 sq mi",(mp=="lexington_va")&(mi<25)),("Virginia, no limestone",(mp=="lexington_va")&(carb[te]<.05)),("Virginia, all",mp=="lexington_va"),("Vermont, all",mp=="central_vt")):
    s=s&k0; u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); w=1/c[i]; print(f"\n{t}: {s.sum()} places on {len(u)} rivers")
    for n,K in V.items(): e=(T-low(K))[s]; print(f"  {n:22s} miss {np.average(np.minimum(abs(e),1.5),weights=w):.3f}, real over estimate in the middle x{np.exp(np.median(e)):.2f}")
s=(mp=="lexington_va")&(carb[te]>=.2)&k0; print("\nreal over estimate, place by place (old, frozen, repaired with own layers)")
for i in np.flatnonzero(s): print(f"  {str(P.name[te[i]])[:38]:38s} sq mi {mi[i]:6.1f} lime {100*carb[te[i]]:3.0f} {'gauge' if P.gauge[te[i]] else 'hand '} low {np.exp(T[i])*P.km2[te[i]]:7.2f} cfs | x{np.exp((T-low(V['old model']))[i]):.2f} x{np.exp((T-low(V['base: as frozen']))[i]):.2f} x{np.exp((T-low(V['own: repaired']))[i]):.2f}")
