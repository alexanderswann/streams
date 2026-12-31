"""how the live gauges are weighed for the news: reach, size, nugget, pull to usual; at every gauge around the maps with its own usual (each river hidden), July-October and April-June"""
import os,sys; os.environ["WIN"]="1"; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; t0=time.time(); use=live&opn
near=[np.flatnonzero(opn&(z["d_"+m][rows]<=60)&(np.isfinite(Q).sum(1)>300)) for m in MAPS]; near=[np.random.default_rng(0).permutation(v)[:60] for v in near]; al_=np.unique(np.concatenate(near)); step=np.arange(0,ND,3); Z3=Z[:,step]; Q3=Q[:,step]; mo3=mo[step]; J=np.isin(mo3,[7,8,9,10]); A=np.isin(mo3,[4,5,6]); el=np.nan_to_num(X[:,nm.index("elev")],nan=300.); pr=np.nan_to_num(X[:,nm.index("precip9120")],nan=7.)
def nw(i,L=60.,S=6*np.log(10),nug=.08,M=4.,reach=100,mx=25,E=None,pw=1.,V=Z3):
    d=np.hypot(*(XY[rows]-XY[rows[i]]).T); k=np.flatnonzero(use&(r[rows]!=r[rows[i]])&(d<=reach)); k=k[np.argsort(d[k])][:mx]; a=rows[k]; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1]); ee=(lambda x,y:abs(x-y)/E) if E else (lambda x,y:0); c=lambda d,l,e:np.exp(-(d/L)**pw-l/S-e)+M; C=c(D,abs(la[a][:,None]-la[a][None]),ee(el[a][:,None],el[a][None]))+nug*np.eye(len(k)); c0=c(d[k],abs(la[a]-la[rows[i]]),ee(el[a],el[rows[i]])); v=V[k]; m=np.isfinite(v)&(v>-20); out=np.full(v.shape[1],np.nan); key=np.packbits(m,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        t=np.flatnonzero(inv==q); j=np.flatnonzero(m[:,t[0]])
        if len(j)>=2: out[t]=solve(C[np.ix_(j,j)],c0[j])@v[np.ix_(j,t)]
    return out
VAR={"page":{},"L 30":dict(L=30.),"L 120":dict(L=120.,reach=150),"L 240":dict(L=240.,reach=150),"size 3x":dict(S=2.),"size 6x":dict(S=6.),"nug .03":dict(nug=.03),"nug .2":dict(nug=.2),"nug .5":dict(nug=.5),"M .3":dict(M=.3),"M 1":dict(M=1.),"M 0":dict(M=0.),"reach 60":dict(reach=60),"40 donors 150 mi":dict(reach=150,mx=40),"height 500 m":dict(E=500.),"height 1500 m":dict(E=1500.),"smooth 1.5":dict(pw=1.5),"L120 nug.2 S6 E1500":dict(L=120.,nug=.2,S=6.,E=1500.,reach=150)}
def one(t): return t,np.array([nw(i,**VAR[t]) for i in al_])
R_=dict(Parallel(4)(delayed(one)(t) for t in VAR)); pos={i:q for q,i in enumerate(al_)}; print(round(time.time()-t0),"s;",[len(v) for v in near],"gauges"); base={}
for t,N in R_.items():
    s=f"{t:22s}"
    for m,v in zip(MAPS,near):
        q=[pos[i] for i in v]; e=N[q]-Z3[v]; a=np.minimum(abs(e),1.5); f=lambda c:np.nanmean(np.nanmean(a[:,c],1)); s+=f" | {m} Jul-Oct {f(J):.4f} Apr-Jun {f(A):.4f} rest {f(~J&~A):.4f}"
    print(s)
np.savez_compressed("out/e5.npz",al=al_,step=step,**{t.replace(" ","_"):N.astype("f4") for t,N in R_.items()})
