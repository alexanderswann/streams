"""flows add up downstream: does the sum of the land above say a hidden river's gauge better than the stretch's own estimate? The whole map filled ten times, a tenth of the rivers hidden each time. argv: map, built folder -> out/t20_<map>.npz"""
import sys,time; sys.path[:0]=["prod"]; import numpy as np,train as TR,flowlearn as FL,stretches as S,describe; t0=time.time(); m,built=sys.argv[1:3]; describe.PRISM="raw/prism.npz"; P=FL.Places("prod/places.npz"); s=S.table(built); X,four,how=S.described(s,TR.held("raw/keep",m),TR.held("raw/keep","area_"+m)); box=(s.lon.min(),s.lat.min(),s.lon.max(),s.lat.max()); km=s.km2.values; down=s.down.values; own=P.known&~P.closed; R=np.unique(P.river[own]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%10)); fold=np.array([f.get(x,-1) for x in P.river]); keep={}; old=FL.along
def along(y,k,d,fx): keep["y"]=y.copy(); a,b=old(y,k,d,fx); keep["a"]=a; return a,b
FL.along=along; order=[]; left=np.bincount(down[down>=0],minlength=len(km)); todo=list(np.flatnonzero(left==0)); l2=left.copy()
while todo:
    i=todo.pop(); order.append(i); k=down[i]
    if k>=0:
        l2[k]-=1
        if l2[k]==0: todo.append(k)
inc=km.copy(); ok=(down>=0)&(km<=1.02*np.where(down>=0,km[down],0)); np.subtract.at(inc,down[ok],km[ok]); inc=np.maximum(inc,0)
def acc(y):
    q=inc[:,None]*np.exp(y)
    for i in order:
        if ok[i]: q[down[i]]+=q[i]
    a=inc.copy()
    for i in order:
        if ok[i]: a[down[i]]+=a[i]
    return np.log(np.maximum(q,1e-9)/np.maximum(a,1e-9)[:,None])
I,J,A,B,C=[],[],[],[],[]
for k in range(10):
    out=P.closed|(fold==k); i,j=TR.own_gauges(P,s,m,P.closed|(fold!=k))
    if not len(i): continue
    TR.fill(P,s,X.values,four,box,out,m); I.append(i); J.append(j); A.append(keep["y"][j]); B.append(keep["a"][j]); C.append(acc(keep["y"])[j]); print(k,len(i),round(time.time()-t0),"s",flush=True)
np.savez_compressed(f"out/t20_{m}.npz",i=np.concatenate(I),j=np.concatenate(J),y=np.concatenate(A),along=np.concatenate(B),acc=np.concatenate(C))
