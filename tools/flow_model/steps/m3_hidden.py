"""every open place of the 14 maps, its river hidden, by the production path -> out/m3.npz (K usual, Q the like places' 10-90 share of the late-summer low): the errors the ranges are set by"""
import sys,time; sys.path[:0]=["code","prod"]; import flowlearn as FL; sys.argv=["x"]; from h1 import *; M=FL.Places("prod/places.npz"); t0=time.time(); import csv
BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}; ALL=sorted(set(z["map"][own])&set(BX))
def one(m,k):
    i=np.flatnonzero(own&(fold==k)&(z["map"]==m)); 
    if not len(i): return i,np.zeros((0,24)),np.zeros((0,2))
    y,q=FL.usual(M,M.x[i],M.four[i],z["lat"][i],z["lon"][i],z["km2"][i],BX[m],(fold==k)|~op,1); return i,y,q
R_=Parallel(4)(delayed(one)(m,k) for m in ALL for k in range(10)); K=np.full((n,24),np.nan); QQ=np.full((n,2),np.nan)
for i,y,q in R_: K[i]=y; QQ[i]=q
np.savez_compressed("out/m3.npz",K=K,Q=QQ); print(len(ALL),"maps",int(np.isfinite(K).all(1).sum()),"places",round(time.time()-t0),"s")
