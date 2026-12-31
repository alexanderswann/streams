"""AFTER the opening: why Lexington's limestone and small creeks came out worse on the closed rivers. Changes no verdict. Low flow place by place: real, old, old without the two published estimates fitted to gauges, new"""
import sys; sys.path[:0]=["prod"]; import numpy as np,flowlearn as FL,flowest
P=FL.Places("prod/places.npz"); z=np.load("out/p.npz"); nm=list(P.names); CARB=np.fmax(np.nan_to_num(P.x[:,nm.index("carbresid")]),100*np.nan_to_num(z["L"][:,list(z["lnames"]).index("carb_ws")])); m=sys.argv[1]; b=np.load(f"out/blind_{m}.npz"); i,h=b[m+"_i"],b[m+"_h"]; F=flowest.Flow("out/today",m)
def tab(f): o=np.load(f); t=o["map"]==m; return {(s,bool(g)):k for s,g,k in zip(o["site"][t],o["gauge"][t],o["K"][t])}
A,B=tab("out/old_closed.npz"),tab("out/old_closed_nofit.npz"); R=[]
for k in list(i)+list(h):
    key=(P.site[k],bool(P.gauge[k]))
    if key not in A or P.map[k]!=m or not np.isfinite(P.low[k]): continue
    s=P.size[k]; t=F.t.loc[P.sid[k]] if P.sid[k] in F.t.index else None
    if t is None: continue
    new=t.l/100+(np.array(F.j["shapes"][int(t.s)])/100)[12:20].min(); R.append((k,P.low[k]+s,A[key][12:20].min()+s,B[key][12:20].min()+s,new))
R=np.array(R); k=R[:,0].astype(int); mi=P.km2[k]/2.59; gr=set(P.river[P.gauge]); on=np.array([P.river[a] in gr for a in k]); e=np.minimum(abs(R[:,2:]-R[:,1:2]),1.5); u,c=np.unique(P.river[k],return_inverse=True); w=1/np.bincount(c)[c]
print(m,"mean miss of the low flow: old | old without the published estimates | new")
for t,v in (("all",mi>0),("limestone",CARB[k]>=20),("under 25 sq mi",mi<25),("no gauge on the river",~on),("a gauge on the river",on),("limestone, gauge on the river",on&(CARB[k]>=20)),("limestone, none",~on&(CARB[k]>=20))):
    if v.sum(): print(f"  {t:32s} {v.sum():3d} places {len(set(P.river[k][v])):3d} rivers: "+" ".join(f"{np.average(e[v,j],weights=w[v]):.3f}" for j in range(3)))
o=np.argsort(-(e[:,2]-e[:,0])*w); print("where the new one loses most:")
for a in o[:12]: print(f"  {str(P.name[k[a]])[:42]:42s} {'g' if P.gauge[k[a]] else 'h'} {mi[a]:6.1f} sq mi limestone {CARB[k[a]]:3.0f} | real {np.exp(R[a,1]):7.2f} old {np.exp(R[a,2]):7.2f} old2 {np.exp(R[a,3]):7.2f} new {np.exp(R[a,4]):7.2f}")
print("where it wins most:")
for a in o[::-1][:6]: print(f"  {str(P.name[k[a]])[:42]:42s} {'g' if P.gauge[k[a]] else 'h'} {mi[a]:6.1f} sq mi limestone {CARB[k[a]]:3.0f} | real {np.exp(R[a,1]):7.2f} old {np.exp(R[a,2]):7.2f} old2 {np.exp(R[a,3]):7.2f} new {np.exp(R[a,4]):7.2f}")
