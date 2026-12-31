"""the best way to put a creek's visits together: how the misses of visits in two months go together at the same gauge (C), a visit's own scatter by how far the day was from usual; weights = the unbiased combination with the least error. Learned on half of the rivers' gauges, judged on the other half -> out/w10.npz (C, scatter)"""
import sys; WEST=sys.argv[1:]==["west"]; import numpy as np; r=np.load("out/w4w.npy" if WEST else "out/w4.npy"); r=r[np.isfinite(r[:,3])]; cap=lambda x:np.minimum(abs(x),1.5); G=np.unique(r[:,0]); rng=np.random.default_rng(1); half=set(rng.permutation(G)[:len(G)//2]); summer=np.isin(r[:,1],[7,8,9,10])
e=np.where(summer&np.isfinite(r[:,2])&(abs(r[:,5])<.7),(np.clip(r[:,2],-1.5,1.5)+np.clip(r[:,3],-1.5,1.5))/2,np.clip(r[:,3],-1.5,1.5))      # a summer visit near the usual: the middle of both readings
def learn(S):
    m=r[:,1].astype(int)-1; T=np.array([g in S for g in r[:,0]]); A=np.zeros((12,12)); N=np.zeros((12,12))
    for g in S:
        q=(r[:,0]==g); x=np.zeros(12); n=np.zeros(12); np.add.at(x,m[q],e[q]); np.add.at(n,m[q],1); xx=np.zeros(12); np.add.at(xx,m[q],e[q]**2); c=np.outer(x,x); np.fill_diagonal(c,x**2-xx); k=np.outer(n,n); np.fill_diagonal(k,n*(n-1)); ok=k>0; A[ok]+=(c[ok]/k[ok]); N[ok]+=1
    C=A/np.maximum(N,1); K=np.zeros((12,12))
    for i in range(12):
        for j in range(12): K[i,j]=np.mean([C[(i+a)%12,(j+b)%12] for a in(-1,0,1) for b in(-1,0,1)])      # smoothed over the months beside
    w,V=np.linalg.eigh((K+K.T)/2); K=(V*np.maximum(w,.001))@V.T; v=[]
    for lo,hi in ((0,.25),(.25,.5),(.5,.75),(.75,1),(1,1.5),(1.5,2),(2,9)): q=T&(abs(r[:,4])>=lo)&(abs(r[:,4])<hi); v.append(max(.01,np.mean(e[q]**2)-np.mean(K[m[q],m[q]])))
    return K,np.maximum.accumulate(v)
ED=np.array([.25,.5,.75,1,1.5,2]); K,v=learn(half); print("the same-gauge covariance, by month (x100):"); print((K*100).round(1)); print("a visit's own scatter by the day's news",np.sqrt(v).round(2))
def comb(q,E,K=K,v=v): m=r[q,1].astype(int)-1; C=K[np.ix_(m,m)]+np.diag(v[np.searchsorted(ED,abs(r[q,4]),"right")]); w=np.linalg.solve(C,np.ones(len(q))); w=np.maximum(w,0); w/=w.sum(); return w@E[q],w@C@w
print("judged on the other half: a creek visited k times in any month"); test=[g for g in G if g not in half]
for k in (1,2,3,6,10,20,40):
    now,new,had,med,sd,few=[],[],0,[],[],[]
    for g in test:
        q=np.flatnonzero(r[:,0]==g)
        for _ in range(6):
            j=rng.choice(q,min(k,len(q)),replace=False); s=j[summer[j]&(abs(r[j,5])<.7)&np.isfinite(r[j,2])]; x,vv=comb(j,e); new.append(x); sd.append(vv); med.append(np.median(e[j]))
            if len(s): now.append(np.median(r[s,2])); had+=1; few.append(x)
    print(f"{k:3d}: as now {np.mean(cap(np.array(now))):.3f} where a summer visit counts ({100*had/len(new):.0f} % of the creeks), weighed there {np.mean(cap(np.array(few))):.3f} | weighed, all creeks {np.mean(cap(np.array(new))):.3f}, plain middle {np.mean(cap(np.array(med))):.3f} | told spread {np.sqrt(np.mean(sd)):.2f} real {np.sqrt(np.mean(np.array(new)**2)):.2f}")
K,v=learn(set(G)); np.savez("out/w10w.npz" if WEST else "out/w10.npz",K=K,v=v,ed=ED)
