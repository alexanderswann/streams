"""the production path on hidden rivers, read off the map's own stretches (three maps): against the test learners"""
import sys,time; sys.path[:0]=["code","prod"]; import flowlearn as FL; sys.argv=["x"]; from h1 import *; M=FL.Places("prod/places.npz"); t0=time.time(); Pz=load(["p_g","around_t"]); ref=(2*Pz["p_g"]+Pz["around_t"])/3
import csv; BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}
def one(m,k):
    s=np.load(f"out/s_{m}.npz"); l=np.load(f"out/l_{m}.npz"); b=np.load(f"out/b_{m}.npz"); i,j=b["rows"],b["stretch"]; v=op[i]&own[i]&(fold[i]==k); i,j=i[v],j[v]
    if not len(i): return m,i,np.zeros((0,24)),np.zeros((0,2))
    ln=list(l["names"]); four=l["L"][j][:,[ln.index(c) for c in PLACE]]; y,q=FL.usual(M,s["X"][j],four,s["lat"][j],s["lon"][j],s["km2"][j],BX[m],(fold==k)|~op,1); return m,i,y,q
R_=Parallel(4)(delayed(one)(m,k) for m in MAPS for k in range(10)); K=np.full((n,24),np.nan); QQ=np.full((n,2),np.nan)
for m,i,y,q in R_: K[i]=y; QQ[i]=q
print(round(time.time()-t0),"s"); show({"three learners":final(),"test path":ref,"production, off the map":K},["three learners","test path","production, off the map"]); np.savez_compressed("out/m2.npz",K=K,Q=QQ)
e=K[:,12:20].min(1)-low; sp=QQ[:,1]-QQ[:,0]; v=np.isfinite(e)&op; inn=((low>=QQ[:,0])&(low<=QQ[:,1]))[v]; print("inside its own 10-90 share:",round(inn.mean(),2)); o=np.argsort(sp[v]); print("spread of the like places against the miss (by fifths):",[(round(float(np.exp(sp[v][q].mean())),1),round(float(np.exp(np.median(abs(e[v][q])))),2)) for q in np.array_split(o,5)])
