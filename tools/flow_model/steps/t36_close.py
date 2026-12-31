"""the day's news: a term for creeks close by (they share the storm whatever their climate figures say), beside the likeness of basins: k = exp(-miles/60 - size - warmth - rain) + same river + b exp(-miles/L). Hidden gauges of the 14 maps, own usual known; only the gauge itself hidden (as the page is), and its whole river hidden. 700 days"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; from e1_daily import _f; import itertools
mp=z["map"][rows]; f1,f2=_f("tmean9120")[rows]/3.1,_f("precip9120")[rows]/.36; lz=la[rows]; riv=r[rows]; u=np.flatnonzero(live&opn); G=np.flatnonzero(opn&(mp!="")&(np.isfinite(Q).sum(1)>600)); rg=np.random.default_rng(5); T_=np.sort(rg.choice(ND,700,replace=False)); mi=z["km2"][rows]/2.59; J=np.isin(mo[T_],[7,8,9,10]); print(len(G),"gauges",(mi[G]<25).sum(),"under 25 sq mi,",(mi[G]<15).sum(),"under 15"); xy_=XY[rows]
def kern(a,b,p):
    d=np.hypot(xy_[a][:,None,0]-xy_[b][None,:,0],xy_[a][:,None,1]-xy_[b][None,:,1]); s=abs(lz[a][:,None]-lz[b][None]); c=abs(f1[a][:,None]-f1[b][None])+abs(f2[a][:,None]-f2[b][None]); same=riv[a][:,None]==riv[b][None]; return np.exp(-d/p.get("L",60)-s/p.get("S",13.8)-p.get("c",1)*c)+.25*same*np.exp(-s/3)+p.get("b",0)*np.exp(-d/p.get("l",10)-s/p.get("s2",1e9))+p.get("M",4)
def one(i,p,whole):
    d=np.hypot(*(xy_[u]-xy_[i]).T); k=u[(d<=150)&(u!=i)&((riv[u]!=riv[i])|(not whole))]; k=k[np.argsort(np.hypot(*(xy_[k]-xy_[i]).T))][:25]; V=Z[k][:,T_]; ok=np.isfinite(V); out=np.full(len(T_),np.nan); C=kern(k,k,p)+p.get("n",.08)*np.eye(len(k)); c0=kern(np.array([i]),k,p)[0]; key=np.packbits(ok,axis=0).T; q_,inv=np.unique(key,axis=0,return_inverse=True); inv=np.ravel(inv)
    for q in range(len(q_)):
        t=np.flatnonzero(inv==q); j=np.flatnonzero(ok[:,t[0]])
        if len(j)>=3: out[t]=np.linalg.solve(C[np.ix_(j,j)],c0[j])@V[np.ix_(j,t)]
    return out
real=Z[G][:,T_]; nn=np.array([np.sort(np.hypot(*(xy_[u[u!=i]]-xy_[i]).T))[0] for i in G]); print("nearest live gauge within 5 miles:",(nn<5).sum())
GR={"all":np.ones(len(G),bool),"<25":mi[G]<25,"<15":mi[G]<15,"near <8 mi":nn<8,"Vermont":mp[G]=="central_vt","Virginia":mp[G]=="lexington_va","Jackson":mp[G]=="jackson","California":np.isin(mp[G],["la","s_sierra","feather_yuba","shasta_lassen"])}
def show(n,p,whole=False):
    E=np.array(Parallel(3)(delayed(one)(i,p,whole) for i in G)); e=np.minimum(abs(E-real),1.5); a=np.nanmean(e,1); s=np.nanmean(e[:,J],1); print(f"{n:34s}"+" ".join(f"{k} {np.nanmean(a[v]):.4f}/{np.nanmean(s[v]):.4f}" for k,v in GR.items()),flush=True); return a
if __name__=="__main__":
    print("mean miss of the ratio, all year/July-October; only the gauge itself hidden")
    show("now",{}); show("as the page (no climate terms)",dict(c=0))
    for b,l in itertools.product((.25,.5,1),(5,10,20)): show(f"close by: {b} within {l} mi",dict(b=b,l=l))
