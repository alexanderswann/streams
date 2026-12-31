"""which likeness of two basins says that their days are alike: one more measure at a time on top of distance, size and height. Every gauge near the maps with its own usual, its river hidden"""
import os,sys; os.environ["WIN"]="1"; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; t0=time.time(); use=live&opn
near=[np.flatnonzero(opn&(z["d_"+m][rows]<=100)&(np.isfinite(Q).sum(1)>300)) for m in MAPS]; near=[v[np.argsort(z["d_"+m][rows[v]],kind="stable")][:70] for m,v in zip(MAPS,near)]; al_=np.unique(np.concatenate(near)); step=np.arange(0,ND,3); Z3=Z[:,step]; mo3=mo[step]; J=np.isin(mo3,[7,8,9,10]); A=np.isin(mo3,[4,5,6])
f=lambda c:np.where(np.isfinite(X[:,nm.index(c)]),X[:,nm.index(c)],np.nanmedian(X[:,nm.index(c)])).astype(float); P=load(["xl","x","around"]); P=(P["xl"]+P["x"]+P["around"])/3; Pq=np.where(np.isfinite(P),P,np.nanmedian(P,0)); lv=Pq[:,12:20].mean(1); sw=Pq[:,4:9].mean(1)-Pq[:,14:20].mean(1); yr=Pq.mean(1)
F={"height":f("elev"),"rain":f("precip9120"),"forest":f("forest"),"clay":f("clay"),"wet":f("wetindex"),"perm":f("perm"),"carb":f("carbresid"),"rock depth":f("rckdep"),"sand":f("sand"),"low usual (est)":lv,"year usual (est)":yr,"spring over fall (est)":sw,"April snow":f("swe4"),"warmth":f("tmean9120"),"water table":f("wtdep"),"lat":XY[:,1],"lon":XY[:,0]}
F={k:v[rows] for k,v in F.items()}; sd={k:np.std(v[np.unique(np.concatenate(near))]) for k,v in F.items()}; print({k:round(float(v),2) for k,v in sd.items()})
def nw(i,like,L=60.,S=6*np.log(10),nug=.08,M=4.,reach=100,mx=25,V=Z3):
    d=np.hypot(*(XY[rows]-XY[rows[i]]).T); k=np.flatnonzero(use&(r[rows]!=r[rows[i]])&(d<=reach)); k=k[np.argsort(d[k])][:mx]; a=rows[k]; D=np.hypot(XY[a][:,None,0]-XY[a][None,:,0],XY[a][:,None,1]-XY[a][None,:,1])/L+abs(la[a][:,None]-la[a][None])/S; d0=d[k]/L+abs(la[a]-la[rows[i]])/S
    for n_,s_ in like.items(): D=D+abs(F[n_][k][:,None]-F[n_][k][None])/s_; d0=d0+abs(F[n_][k]-F[n_][i])/s_
    C=np.exp(-D)+M+nug*np.eye(len(k)); c0=np.exp(-d0)+M; v=V[k]; m=np.isfinite(v)&(v>-20); out=np.full(v.shape[1],np.nan); key=np.packbits(m,axis=0).T; u,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(u)):
        t=np.flatnonzero(inv==q); j=np.flatnonzero(m[:,t[0]])
        if len(j)>=2: out[t]=solve(C[np.ix_(j,j)],c0[j])@v[np.ix_(j,t)]
    return out
if __name__=="__main__":
    VAR={"page":{}, "height 800":{"height":800.}}|{f"height + {k} {w} sd":{"height":800.,k:w*sd[k]} for k in F if k!="height" for w in (2,)}
    one=lambda t:(t,np.array([nw(i,VAR[t]) for i in al_])); R_=dict(Parallel(4)(delayed(one)(t) for t in VAR)); pos={i:q for q,i in enumerate(al_)}; print(round(time.time()-t0),"s;",[len(v) for v in near],"gauges")
    for t,N in R_.items():
        s=f"{t:38s}"; tot=0
        for m,v in zip(MAPS,near):
            a=np.minimum(abs(N[[pos[i] for i in v]]-Z3[v]),1.5); g_=lambda c:np.nanmean(np.nanmean(a[:,c],1)); s+=f" | {m} {g_(J):.4f} {g_(A):.4f} {g_(~J&~A):.4f}"; tot+=g_(J)/3
        print(s+f" | Jul-Oct {tot:.4f}")
