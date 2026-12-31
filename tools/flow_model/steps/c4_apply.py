"""the places of the 11 other maps take the description of the stretch they stand on (out/desc_<map>.npz, c3_described.py) -> out/p.npz changed in place"""
import glob,numpy as np
z=dict(np.load("out/p.npz")); X=z["X"].copy(); how=z["how"].copy(); c=0
for f in sorted(glob.glob("out/desc_*.npz")): d=np.load(f); i=d["i"]; assert (z["site"][i].astype("U24")==d["site"].astype("U24")).all(),f; assert X.shape[1]==d["X"].shape[1]; X[i]=d["X"]; how[i]=d["how"]; c+=len(i)
z["X"],z["how"]=X,how; np.savez_compressed("out/p.npz",**z); print("described by their stretch",c,"| still without a description",int((~np.isfinite(X[:,list(z["names"]).index("precip9120")])).sum()))
