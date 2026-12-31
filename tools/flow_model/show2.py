import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; from joblib import Parallel
def one(d): P={t:np.load(f"{d}h1_{t}.npz")["P"] for t in("xl","x")}; P["around"]=np.nanmean([np.load(f"{d}h1_around_{m}.npz")["P"] for m in MAPS],0); return (P["xl"]+P["x"]+P["around"])/3,P
a,_=one("out/v1/"); b,B=one("out/"); show({"before":a,"right segments":b,"  xl":B["xl"],"  x":B["x"],"  around":B["around"]},["before","right segments","  xl","  x","  around"])
