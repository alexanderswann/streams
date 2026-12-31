"""the lean in the model's own quantity (its own reading of the lows, all places of the 14 maps it learns from), each map by its own places: late-summer low, rivers hidden"""
import sys; sys.path[:0]=["prod"]; import numpy as np,pandas as pd; sys.path[:0]=["code"]; import lean as LN; z=np.load("out/p.npz"); P=np.load("prod/places.npz"); n=len(z["site"]); K=[]
for t in ("","s11","s12"):
    k=np.full(n,np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"][:,12:20].min(1)
    K.append(k)
K=np.mean(K,0); M=z["map"].astype(str); ok=np.isfinite(K)&np.isfinite(z["low"])&(M!="")&~z["closed"]; i=np.flatnonzero(ok); lat,lon=z["lat"][i],z["lon"][i]; m=M[i]; y=z["low"][i]; k=K[i]; sq=z["km2"][i]/2.59; g=z["gauge"][i]; riv=np.char.add(m,z["river"][i].astype(str)); carb=np.nan_to_num(P["carb"][i]) if len(P["carb"])==n else np.zeros(len(i)); cold=np.load("out/cold.npz")["V"][i]; u,ix=np.unique(riv,return_inverse=True); e=np.clip(y-k,-1.5,1.5); rng=np.random.default_rng(0)
t=pd.DataFrame(dict(x=(lon+80)*69*np.cos(np.radians(lat))*1609.344,y=lat*69*1609.344,ln_ka=np.log(sq*2.59),carb=carb,group=riv)); p=np.zeros(len(i))
for a in np.unique(m): s=m==a; p[s]=LN.lean(t[s],t[s],e[s],riv[s][:,None]==riv[s][None])
rv=lambda v,s:(lambda c:(np.bincount(ix[s],v[s],minlength=len(u))/np.maximum(c,1))[c>0])(np.bincount(ix[s],minlength=len(u)))
def show(n_,s):
    a,b=rv(abs(e),s),rv(np.minimum(abs(y-k-p),1.5),s); j=rng.integers(0,len(a),(1000,len(a))); w=1/np.bincount(ix[s],minlength=len(u))[ix[s]]; print(f"{n_:28s} {s.sum():5d} | {a.mean():.3f} -> {b.mean():.3f} | better in {100*np.mean((a-b)[j].mean(1)>0):.0f} | leans x{np.exp(-np.average(e[s],weights=w)):.2f}")
va=m=="lexington_va"; show("all",m==m); show("Virginia",va); show("Virginia <25",va&(sq<25)); show("Virginia gauges",va&g); show("Virginia gauges <25",va&g&(sq<25)); show("limestone",va&(carb>=.2)); show("no thermometer",va&(carb>=.2)&(cold==0)); show("Vermont",m=="central_vt"); show("Jackson",m=="jackson")
for a in np.unique(m): show(a,m==a)
