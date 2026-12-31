"""the closed rivers opened in the blind test of Dec 30, 2026 are used up as proof: from now on learned from and tested like the open ones (hidden in their turn). A river with one opened place is open as a whole; the second blind test takes rivers alone of which nobody ever saw a number -> out/p.npz changed in place (closed; closed0 = as drawn by lot)"""
import numpy as np
z=dict(np.load("out/p.npz")); v6=np.load("out/v6/places.npz"); c0=z.get("closed0",z["closed"]).copy(); key=lambda q,i:f'{q["site"][i]}|{bool(q["gauge"][i])}|{q["map"][i] if not q["gauge"][i] else ""}'; at={key(z,i):i for i in range(len(z["site"]))}; op=[]
for m in ("lexington_va","central_vt"):
    b=np.load(f"out/blind_{m}.npz"); op+=[at.get(key(v6,i),-1) for i in np.r_[b[m+"_i"],b[m+"_h"]].astype(int)]
op=np.array(op); assert (op>=0).all(); r=np.unique(z["river"][op]); assert c0[op].all(); z["closed0"]=c0; z["closed"]=c0&~np.isin(z["river"],r); np.savez_compressed("out/p.npz",**z)
print("closed by lot",int(c0.sum()),"places; opened",len(op),"on",len(r),"rivers, with them",int((c0&~z["closed"]).sum()),"places; still closed",int(z["closed"].sum()),"on",len(np.unique(z["river"][z["closed"]])),"rivers")
