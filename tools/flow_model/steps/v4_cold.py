"""does a creek's measured summer temperature tell of its springs? The miss of the hidden estimate (ln real / est, late-summer low) against how much colder or warmer the creek runs than its height and size suggest (water_temp_near.csv: miss, °C), measured on the same river line within 2.5 times the drainage. -> out/cold.npz"""
import numpy as np,pandas as pd,os; exec(open("code/v2_fcode.py").read().split("fc=np.full")[0].split('"""',2)[2]); T=np.full(n,np.nan); TW=np.zeros(n); same=np.zeros(n,bool)
for m in sorted(set(M)-{""}):
    R=f"/Users/mac/Fishing/local/test5-{m}" if m in("central_vt","jackson","lexington_va") else "/Users/mac/Fishing"; f=f"{R}/data/raw/{m}/_shared/water_temp_near.csv"
    if not os.path.exists(f): print("no temperatures",m); continue
    t=pd.read_csv(f); p=pd.read_csv(f"{R}/data/raw/{m}/_shared/flow/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi; t["path"]=p.reindex(t.comid).values; t=t[t.path.notna()&(t.rel>0)]; by={k:v for k,v in t.groupby("path")}; i=np.flatnonzero((M==m)&np.isfinite(com)); pp=p.reindex(com[i]).values; c=0
    for j,q in zip(i,pp):
        v=by.get(q)
        if v is None: continue
        d=abs(np.log(v.da_km2.values/z["km2"][j])); k=d<np.log(2.5)
        if k.any(): w=v.rel.values[k]*np.exp(-d[k]/.4); T[j]=np.average(v.miss.values[k],weights=w); TW[j]=w.sum(); same[j]=(v.comid.values[k]==com[j]).any(); c+=1
    print(m,len(t),"temperature places |",c,"flow places with one on their line",end=" ; ")
np.savez_compressed("out/cold.npz",T=T,TW=TW,same=same); print(); names=list(z["names"]); ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(z["X"][:,names.index("carbresid")]),100*np.nan_to_num(z["L"][:,ln.index("carb_ws")])); ok=np.isfinite(e)&~z["closed"]&np.isfinite(T); E_=np.isin(M,["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]); W=lambda v:1/np.unique(z["river"][v],return_counts=True)[1][np.unique(z["river"][v],return_inverse=True)[1]]; cl=np.clip(e,-1.5,1.5)
for a,v in (("Virginia",M=="lexington_va"),("Virginia, limestone 20 %+",(M=="lexington_va")&(carb>=20)),("Virginia, no limestone",(M=="lexington_va")&(carb<2)),("Virginia under 25 sq mi",(M=="lexington_va")&(mi<25)),("East",E_),("East, limestone 20 %+",E_&(carb>=20)),("East under 25",E_&(mi<25)),("East, 60 %+",E_&(carb>=60)),("West",(M!="")&~E_)):
    w=ok&v; r=np.corrcoef(T[w],cl[w])[0,1]; o=[f"{t_}: {k.sum()} x{np.exp(np.median(e[k])):.2f}" for t_,k in (("colder by 2 °C+",w&(T<-2)),("1-2 colder",w&(T>=-2)&(T<-1)),("within 1",w&(abs(T)<=1)),("1-2 warmer",w&(T>1)&(T<=2)),("2+ warmer",w&(T>2)))]; print(f"{a:28s} {w.sum():4d} places, r {r:+.2f} | real/est, "+", ".join(o))
