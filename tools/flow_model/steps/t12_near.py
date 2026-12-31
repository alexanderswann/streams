"""the forest's like places, weighed again by how near they are and how alike in size: how far should a place count? near learner (gauges and hand places of the 14 maps), descriptions: national + four of the stretch"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; from forest_sk import Alike
ln=list(z["lnames"]); F=na(np.c_[X,L[:,[ln.index(x) for x in ("elev_m","gradient_pct","strahler","canopy_pct")]]]); cnt=dict(zip(*np.unique(r[own],return_counts=True))); b3=np.min([z["d_"+m] for m in MAPS],0)<=0; lp=np.maximum(low,np.log(.004/2.59))
KS=[(1e9,1e9),(400,1e9),(150,1e9),(60,1e9),(25,1e9),(150,3),(60,3),(1e9,2)]
def one(k,leaf,mf,n_=200):
    tr=np.flatnonzero(own&(fold!=k)); te=np.flatnonzero(own&(fold==k)); t=tr[have[tr]]; out=[]
    a=Alike(n_,leaf,mf).fit(F[t],T[t],wy[t]); Wa=a.weights(F[te]); b=Alike(n_,leaf,mf).fit(F[tr],low[tr],wl[tr]); Wb=b.weights(F[te]); f=lambda s:(np.hypot(XY[te][:,None,0]-XY[s][None,:,0],XY[te][:,None,1]-XY[s][None,:,1]),abs(la[te][:,None]-la[s][None])); da,sa=f(t); db,sb=f(tr)
    for L1,S1 in KS:
        k1,k2=np.exp(-da/L1-sa/S1)+1e-4,np.exp(-db/L1-sb/S1)+1e-4; p=a.share(F[te],.5,Wa*k1); q=b.share(F[te],.5,Wb*k2)[:,0]; out.append(p+ZH*(q-p[:,12:20].min(1))[:,None])
    return te,out
J=[(2,.4),(5,.4),(2,.8)]; R_=Parallel(4)(delayed(one)(k,*j) for j in J for k in range(10))
def f(q,v): return np.average(q[v],weights=[1/cnt[x] for x in r[v]])
print("Jul-Oct at gauges: far, Vermont, Jackson, Lexington, all | Apr-Jun all | low by hand: far, three")
for a,j in enumerate(J):
    for c,kk in enumerate(KS):
        P=np.full((n,24),np.nan)
        for te,v in R_[a*10:(a+1)*10]: P[te]=v[c]
        E_=np.minimum(abs(P-T),1.5); e=E_[:,12:20].mean(1); ap=E_[:,6:12].mean(1); l=np.minimum(abs(P[:,12:20].min(1)-low),1.5); hv=own&have; print(f"leaf {j[0]} mf {j[1]} near {kk[0]:.0f} mi size {kk[1]:.0f}: {f(e,hv&~b3):.3f} "+" ".join(f"{f(e,hv&(z['d_'+m]<=0)):.3f}" for m in MAPS)+f" {f(e,hv):.3f} | {f(ap,hv):.3f} | {f(l,own&~g&~b3):.3f} {f(l,own&~g&b3):.3f}")
