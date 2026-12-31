import numpy as np,os
P=np.load("prod/places.npz"); T,low,g,mi=P["t24"],P["low"],P["gauge"],P["km2"]/2.59; e=lambda x:np.minimum(abs(x),1.5).mean()
for m in ("central_vt","jackson","lexington_va","feather_yuba","la","s_sierra","shasta_lassen","se_pa"):
    f=f"out/t20_{m}.npz"
    if not os.path.exists(f): continue
    z=np.load(f); i=z["i"]; G=g[i]&np.isfinite(T[i]).all(1); H=~g[i]&np.isfinite(low[i]); V={"own estimate":z["y"],"at least its inflow":z["along"],"1/4 sum":.75*z["y"]+.25*z["acc"],"half sum":.5*z["y"]+.5*z["acc"],"the sum":z["acc"]}; big=mi[i]>=15; print(m,G.sum(),"gauges",H.sum(),"by hand")
    for t,y in V.items(): print(f"  {t:20s} Jul-Oct {e((y-T[i])[G][:,12:20]):.3f} (lean x{np.exp(np.median((y-T[i])[G][:,12:20])):.2f}) Apr-Jun {e((y-T[i])[G][:,6:12]):.3f} rest {e((y-T[i])[G][:,[0,1,2,3,4,5,20,21,22,23]]):.3f} | by hand, low {e((y[:,12:20].min(1)-low[i])[H]) if H.any() else 0:.3f} (over 15 sq mi {e((y[:,12:20].min(1)-low[i])[H&big]) if (H&big).any() else 0:.3f})")
