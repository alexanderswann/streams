"""a stretch whose late-summer low is known (measured by hand), nothing else: how should that carry to the other months? Gauges with their river hidden but their own late-summer low given: as now (July-October only), times the same factor all year, or the same cfs added all year"""
import pandas as pd,numpy as np
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); U=np.load("usual.npy"); cv=np.load("cvk.npz"); K=cv["K"]; Y=U-np.log(G.km2.values)[:,None]; E=~G["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values&np.isfinite(Y).all(1); T=np.array([0]*10+[.2,.5,.8,.9,1,1,1,1,1,.9,.5,.2]+[0]*2,float); lo=K[:,12:20].min(1); L=Y[:,12:20].min(1); d=np.clip(L-lo,-2.5,2.5)
q=np.exp(K); add=q+(np.exp(lo+d)-np.exp(lo))[:,None]; V={"July-October only":K+T*d[:,None],"times, all year":K+d[:,None],"half, all year":K+(T+(1-T)*.5)*d[:,None],"cfs added":np.log(np.maximum(add,1e-5)),"nothing":K}
V["mean of added and as now"]=(V["cfs added"]+V["July-October only"])/2
oth=np.r_[0:10,22:24]; c=G.carb_ws.fillna(0).values>=.3; f=lambda e:f"x{np.exp(np.median(abs(e))):.2f} ({np.exp(np.median(e)):.2f})"
for nm,k in (("all East",E),("limestone",E&c),("low given far higher (over 1.5x)",E&(d>.4)),("far lower",E&(d<-.4)),("spring-like: low over half the year's middle",E&(Y[:,12:20].min(1)>np.median(Y,1)-.7))):
    print(nm,int(k.sum())); [print("   ",v.ljust(26),"Nov-June",f((M-Y)[k][:,oth]),"| below its own low:",round(float((M[k][:,oth].min(1)<M[k][:,12:20].min(1)-.05).mean()),3)) for v,M in V.items()]
