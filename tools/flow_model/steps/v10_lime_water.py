"""measured alkalinity (data/alkalinity_stations.csv.gz, mg/l) as a sign of springs: more than the mapped limestone suggests? against the hidden miss. A station within 1.5 miles of the flow place with a drainage within 1.5 times"""
import numpy as np,pandas as pd,sys; sys.path[:0]=["prod"]; exec(open("code/v5_coldfit.py").read().split("C=[(")[0].replace("out/m3{t}","out/v10/out/m3{t}")); import flowlearn as FL
a=pd.read_csv("/Users/mac/Fishing/local/test5-lexington_va/data/alkalinity_stations.csv.gz"); a=a[(a.alk>0)&(a.km2>0)]; xa=FL.plane(a.lat.values,a.lon.values); xy=FL.plane(z["lat"],z["lon"]); A=np.full(n,np.nan)
for j in np.flatnonzero(ok):
    d=np.hypot(*(xa-xy[j]).T); s=abs(np.log(a.km2.values/z["km2"][j])); k=np.flatnonzero((d<1.5)&(s<np.log(1.5)))
    if len(k): A[j]=np.log(a.alk.values[k[np.argmin(d[k]+2*s[k])]])
h=ok&np.isfinite(A); X_=np.c_[np.ones(n),np.clip(carb/20,0,1),carb/100]; w=h; b=np.linalg.lstsq(X_[w],A[w],rcond=None)[0]; r=A-X_@b
for t,v in (("Virginia",M=="lexington_va"),("Virginia lime 20+",(M=="lexington_va")&(carb>=20)),("East",E_),("East lime 20+",E_&(carb>=20)),("East no lime",E_&(carb<2)),("West",~E_)):
    q=h&v; print(f"{t:20s} {q.sum():4d} places, r with the miss {np.corrcoef(r[q],np.clip(e[q],-1.5,1.5))[0,1]:+.2f} | softer third x{np.exp(np.median(e[q&(r<np.quantile(r[q],.33))])):.2f}, middle x{np.exp(np.median(e[q&(r>=np.quantile(r[q],.33))&(r<=np.quantile(r[q],.67))])):.2f}, harder third x{np.exp(np.median(e[q&(r>np.quantile(r[q],.67))])):.2f}" if q.sum()>15 else f"{t} {q.sum()}")
