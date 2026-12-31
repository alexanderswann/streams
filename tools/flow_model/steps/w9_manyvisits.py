"""several visits together (w4's 60 drawn days a gauge): the miss of the low by the number of visits, A July-October as now, B any month; plain middle against a middle weighed by how far the day was from usual"""
import numpy as np; r=np.load("out/w4.npy"); rng=np.random.default_rng(0); a=np.unique(r[:,0]); cap=lambda x:np.minimum(abs(x),1.5)
def wmed(x,w): o=np.argsort(x); c=np.cumsum(w[o]); return x[o][np.searchsorted(c,c[-1]/2)]
print("B, one visit, by how far the neighbours stood from their usual that day (ln):"); 
for lo,hi in ((0,.25),(.25,.5),(.5,.75),(.75,1),(1,1.5),(1.5,2),(2,9)): v=(abs(r[:,4])>=lo)&(abs(r[:,4])<hi); s=np.isin(r[:,1],[7,8,9,10]); print(f"  {lo}-{hi}: {v.sum()} visits, B {np.nanmean(cap(r[v,3])):.3f}, lean {np.nanmedian(r[v,3]):+.2f} | wet days only: {np.nanmean(cap(r[v&(r[:,4]>0),3])):.3f}, dry {np.nanmean(cap(r[v&(r[:,4]<0),3])):.3f}")
W=lambda n:1/(.25+abs(n))**2
for k in (1,2,3,6,10,20):
    A,B,Bw=[],[],[]
    for g in a:
        q=r[r[:,0]==g]; su=q[np.isin(q[:,1],[7,8,9,10])&(abs(q[:,5])<.7)&np.isfinite(q[:,2])]; al=q[np.isfinite(q[:,3])]
        for _ in range(4):
            if len(su)>=k: A.append(np.median(su[rng.choice(len(su),k,replace=False),2]))
            if len(al)>=k: j=rng.choice(len(al),k,replace=False); B.append(np.median(al[j,3])); Bw.append(wmed(al[j,3],W(al[j,4])))
    print(f"{k:3d} visits: A {np.mean(cap(np.array(A))):.3f} ({len(A)})  B {np.mean(cap(np.array(B))):.3f}  B weighed {np.mean(cap(np.array(Bw))):.3f} ({len(B)})")
