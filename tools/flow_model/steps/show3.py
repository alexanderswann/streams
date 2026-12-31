import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
def one(d): P={t:np.load(f"{d}h1_{t}.npz")["P"] for t in("xl","x")}; P["around"]=np.nanmean([np.load(f"{d}h1_around_{m}.npz")["P"] for m in MAPS],0); return (P["xl"]+P["x"]+P["around"])/3
A3=[a for a in sys.argv] ; show({"before":one("out/v3/"),"now":one("out/")},["before","now"])
