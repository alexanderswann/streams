"""(as m3_hidden.py, but whole 25-mile squares hidden, and the rivers in them, for the cards' own test: gate_learned() of handflow.py. -> out/m3sq_*.npz) every open place of the 14 maps, its river hidden, by the production path -> out/m3.npz (K usual, Q the like places' 10-90 share of the late-summer low). For the three maps' places read with the descriptions of the stretch they stand on. SEED (3): the split of the rivers; 11 and 12 go to out/m3s<SEED>. argv: worker number, workers"""
import sys,time,os; sys.path[:0]=["prod"]; import numpy as np,flowlearn as FL,csv; t0=time.time(); P=FL.Places("prod/places.npz"); a,b=int(sys.argv[1]),int(sys.argv[2]); own=P.known&~P.closed; from pyproj import Transformer; x_,y_=Transformer.from_crs(4326,5070,always_xy=True).transform(P.lon,P.lat); sq=(np.floor(np.array(x_)/40234)*1e5+np.floor(np.array(y_)/40234)); R=np.unique(sq[own]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%10)); fold=np.array([f.get(x,-1) for x in sq]); BX={q["map"]:(float(q["w"]),float(q["s"]),float(q["e"]),float(q["n"])) for q in csv.DictReader(open("raw/boxes.csv"))}; O=[]
near3=np.array([np.hypot(*(P.xy-FL.plane(np.clip(P.lat,BX[m][1],BX[m][3]),np.clip(P.lon,BX[m][0],BX[m][2]))).T) for m in ("central_vt","lexington_va","jackson")]); M=np.where(P.map!="",P.map,np.where(near3.min(0)<=150,np.array(["central_vt","lexington_va","jackson"])[near3.argmin(0)],""))      # a gauge off the maps is read as the nearest test map would
for k in range(a,10,b):
    i=np.flatnonzero(own&(fold==k)); out=P.closed|(fold==k)|np.isin(P.river,np.unique(P.river[i])); y,q=FL.near(P,P.x[i],P.four[i],P.lat[i],P.lon[i],P.km2[i],out,P.rock[i]); y=y.copy(); na_=y.copy(); ar=np.full(y.shape,np.nan)
    for m in BX:
        j=M[i]==m
        if j.any():
            b_=FL.around(P,P.x[i[j]],BX[m],out); y[j]=FL.blend(y[j],b_)
            if b_ is not None: ar[j]=b_
    y=FL.own(y,P.km2[i],P.lon[i],P.rock[i],P.cold[i],P.shale[i],P.spring[i])
    O.append((i,y,q,na_,ar)); print(k,round(time.time()-t0),"s",flush=True)
np.savez_compressed(f"out/m3sq_{a}.npz",i=np.concatenate([o[0] for o in O]),y=np.concatenate([o[1] for o in O]),q=np.concatenate([o[2] for o in O]),near=np.concatenate([o[3] for o in O]),around=np.concatenate([o[4] for o in O]),fold=fold)
