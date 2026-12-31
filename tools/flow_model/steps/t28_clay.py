"""is the day's share of the usual as good on clay as elsewhere? hidden gauges, whole river out, by the clay in their basin (StreamCat claybasin's column), against the shipped range of the share"""
import sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; from e1_daily import _f
R=json.load(open("out/ratio.json")); TB=np.log(np.array(R["range"])); nm=[str(n) for n in z["names"]]; c=[n for n in nm if "clay" in n]; print("columns",c); cl=_f(c[0])[rows]; mp=z["map"][rows]; mi=z["km2"][rows]/2.59; u=live&opn; J=SEA["Jul-Oct"].astype(int)
east=np.isin(mp,["central_vt","ne_ct","central_pa","se_pa","lexington_va","smokies","w_nc","n_georgia"]); G=np.flatnonzero(opn&(mp!="")&(np.isfinite(Q).sum(1)>300)&np.isfinite(cl)); E=np.array(Parallel(3)(delayed(news)(i,u) for i in G)); e=Z[G]-E; wt=np.where(E<-.25,0,np.where(E>.25,2,1)); s_=np.searchsorted(R["sq_mi"],mi[G],"right"); d=np.array([np.sort(np.hypot(*(XY[rows[u&(r[rows]!=r[rows[i]])]]-XY[rows[i]]).T))[2] for i in G]); rg=TB[s_[:,None],J[None],wt,np.searchsorted(R["third"],d,"right")[:,None]]; ok=np.isfinite(e); ins=np.where(ok,(e>=rg[...,0])&(e<=rg[...,1]),np.nan)
def say(t,v): print(f"  {t:34s} {v.sum():3d} gauges: all year miss {np.nanmean(np.nanmean(np.minimum(abs(e[v]),1.5),1)):.3f}, inside {100*np.nanmean(np.nanmean(ins[v],1)):.0f} | July-October miss {np.nanmean(np.nanmean(np.minimum(abs(e[v][:,J==1]),1.5),1)):.3f}, inside {100*np.nanmean(np.nanmean(ins[v][:,J==1],1)):.0f}")
for t,w in (("all maps",np.ones(len(G),bool)),("eastern maps",east[G]),("central_vt",mp[G]=="central_vt")):
    print(t); 
    for a,b in ((0,20),(20,35),(35,101)):
        v=w&(cl[G]>=a)&(cl[G]<b)
        if v.sum(): say(f"clay {a} to {min(b,100)} %",v)
