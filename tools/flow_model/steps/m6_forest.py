"""our forest against scikit-learn's: the same errors on hidden rivers?"""
import sys,time; sys.path[:0]=["prod"]; import numpy as np,forest,flowlearn as FL; P=FL.Places("prod/places.npz"); A=FL.none(np.c_[P.x,P.four]); own=P.known&~P.closed; fold=np.zeros(P.n,int)-1; R=np.unique(P.river[own]); f=dict(zip(np.random.default_rng(3).permutation(R),np.arange(len(R))%10)); fold=np.array([f.get(x,-1) for x in P.river]); t0=time.time(); E=[]; E2=[]
for k in range(10):
    tr=np.flatnonzero(own&(fold!=k)); te=np.flatnonzero(own&(fold==k)); v=tr[P.full[tr]]; p=forest.Alike().fit(A[v],P.t24[v],P.w[v]).middle(A[te])[:,:,0]; l=forest.Alike().fit(A[tr],P.low[tr],P.w[tr]).middle(A[te])[:,0,0]; E.append(np.minimum(abs(l-P.low[te]),1.5)); q=P.full[te]; E2.append(np.minimum(abs(p[q]-P.t24[te][q]),1.5)[:,12:20].mean(1)); 
    if k==0: print("one part",round(time.time()-t0,1),"s")
print("ours: low",np.concatenate(E).mean().round(4),"Jul-Oct at gauges",np.concatenate(E2).mean().round(4),round(time.time()-t0),"s")
