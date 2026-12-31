"""a forest that answers with the middle (or a share) of the places it holds alike, not their mean: weights by common leaves"""
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor as ET
class Alike:
    def __init__(s,n=200,leaf=3,mf=.4,jobs=1,seed=1): s.m=ET(n,min_samples_leaf=leaf,max_features=mf,n_jobs=jobs,random_state=seed)
    def fit(s,A,Y,w): s.Y=Y if Y.ndim==2 else Y[:,None]; s.w=w; s.m.fit(A,Y,w); s.L=s.m.apply(A); return s
    def weights(s,B):      # test x training, each row adds to 1
        Lb=s.m.apply(B); W=np.zeros((len(B),len(s.w)))
        for t in range(Lb.shape[1]):
            a=s.L[:,t]; n=a.max()+1; tot=np.bincount(a,s.w,minlength=max(n,Lb[:,t].max()+1)); o=np.argsort(a,kind="stable"); st=np.searchsorted(a[o],np.arange(len(tot)+1)); lb=Lb[:,t]; c=st[lb+1]-st[lb]; i=np.repeat(np.arange(len(B)),c); k=o[np.concatenate([np.arange(st[l],st[l+1]) for l in lb])] if len(lb) else o[:0]; W[i,k]+=s.w[k]/tot[lb[i]]
        return W/Lb.shape[1]
    def share(s,B,q=.5,W=None,chunk=4000):      # q: one share or several -> places x columns (x shares)
        qs=np.atleast_1d(q); out=np.zeros((len(B),s.Y.shape[1],len(qs))); o=np.argsort(s.Y,0,kind="stable")
        for a in range(0,len(B),chunk):
            V=(s.weights(B[a:a+chunk]) if W is None else W[a:a+chunk]).astype("f4")
            for c in range(s.Y.shape[1]):
                C=np.cumsum(V[:,o[:,c]],1); C/=C[:,-1:]; y=s.Y[o[:,c],c]
                for j,v in enumerate(qs): out[a:a+chunk,c,j]=y[np.argmax(C>=v-1e-6,1)]
        return out[:,:,0] if np.isscalar(q) else out
