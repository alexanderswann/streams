"""the news of the day by a neural network of the LSTM kind: the weather at the creek's own basin, the neighbours' news, the creek's descriptions; each river hidden from donors and learning (5 parts). argv: news (corrects the page's way) | weather (no gauges at all)"""
import os,sys; os.environ["WIN"]="1"; sys.path.insert(0,"code"); KIND=sys.argv[1:] or ["news"]; sys.argv=["x","rain"]; import e2_news as E2; from e2_news import *; import lstm
F2=E2.idx; t0=time.time(); boxd=E2.boxd
def dyn():
    D=np.full((len(rows),ND,4),np.nan,"f4")
    for a,i in enumerate(rows):
        f=f"{RF}{z['site'][i]}.csv"
        if not os.path.exists(f): continue
        t=np.genfromtxt(f,delimiter=",",skip_header=1,usecols=(1,2))
        if len(t)!=ND: continue
        p,c=np.nan_to_num(np.clip(t[:,0],0,None))*25.4,(np.nan_to_num(t[:,1],nan=50)-32)/1.8; D[a]=np.c_[np.log1p(np.where(c>0,p,0)),np.log1p(np.where(c<=0,p,0)),c/10-1,np.clip(c,0,None)/10]
    return D
DY=dyn(); st=[nm.index(c) for c in "la wetindex clay sand perm rckdep forest pctimp2019 precip9120 swe4 elev carbresid wbyr psum tmean9120 hydrlcond".split()]; ST=X[:,st]; ST=np.where(np.isfinite(ST),ST,np.nanmedian(ST[rows],0)); mu,sd=ST[rows].mean(0),ST[rows].std(0)+1e-6; ST=np.clip((ST-mu)/sd,-3,3); Uy=onday(U[rows]); sea=np.c_[np.cos(2*np.pi*hx/24),np.sin(2*np.pi*hx/24)]
def inputs(j,kind):
    a=E2.idx[j]; f=FF[j]; 
    if f is None or not np.isfinite(DY[a]).all(): return None
    base=[DY[a],sea,np.repeat(ST[rows[a]][None],ND,0),(Uy[a]-Uy[a].mean())[:,None],np.full((ND,1),Uy[a].mean()+3)]
    if kind=="news": q=np.nan_to_num(f[:,[0,1,2,3,4]]); c=weights(a); base+=[q,DY[a][:,:2]-np.einsum("k,ktd->td",c[1],np.nan_to_num(DY[c[0]][:,:,:2]))]
    return np.concatenate(base,1).astype("f4")
def weights(a): d=np.hypot(*(XY[rows]-XY[rows[a]]).T); k=np.flatnonzero(use&(r[rows]!=r[rows[a]])&(d<=100)); k=k[np.argsort(d[k]/60+abs(la[rows[k]]-la[rows[a]])/4)][:8]; c=np.exp(-d[k]/60-abs(la[rows[k]]-la[rows[a]])/4); return k,c/c.sum()
if __name__=="__main__":
    FF=Parallel(2)(delayed(E2.feats)(j) for j in range(len(F2))); fr=fold[rows[F2]]%5; print("ready",round(time.time()-t0),"s",flush=True)
    for kind in KIND:
        I=[inputs(j,kind) for j in range(len(F2))]; ok=np.array([j for j in range(len(F2)) if I[j] is not None]); XX=np.stack([I[j] for j in ok]); a=F2[ok]; N0=np.stack([FF[j][:,0] for j in ok]); own_y=Q[a]-own_[a]-(np.nan_to_num(N0) if kind=="news" else 0); est_y=Q[a]-Uy[a]-la[rows[a]][:,None]-(np.nan_to_num(N0) if kind=="news" else 0); O={"own":np.full((len(ok),ND),np.nan),"est":np.full((len(ok),ND),np.nan)}; test=boxd[a]<=0; w=np.exp(-boxd[a]/200)+.05; print(kind,XX.shape,"test",test.sum(),flush=True)
        for tn,y in (("own",own_y),("est",est_y)):
            for k in range(5):
                tr,te=np.flatnonzero(fr[ok]!=k),np.flatnonzero((fr[ok]==k)&test)
                if not len(te): continue
                P_=[lstm.fit(XX[tr],np.clip(y[tr],-2.5,2.5),w[tr]/w[tr].mean(),nh=48,epochs=12,batch=96,seed=s) for s in range(1)]; O[tn][te]=np.mean([lstm.run(p,XX[te]) for p in P_],0)
            print(kind,tn,round(time.time()-t0),"s",flush=True)
        np.savez_compressed(f"out/e3_{kind}.npz",a=a,test=test,own=O["own"],est=O["est"],N0=N0)
        t=np.flatnonzero(test); s=np.array([d>=dt.date(2020,1,1) for d in days]); q=np.where(s,Q,np.nan); base=N0[t] if kind=="news" else 0; u=Uy[a[t]]+la[rows[a[t]]][:,None]; E={"usual est x page news":u+N0[t],"usual est x lstm":u+base+O["own"][t],"lstm on the estimate":u+base+O["est"][t],"own usual x page news":own_[a[t]]+N0[t],"own usual x lstm":own_[a[t]]+base+O["own"][t]}; table(E,q,a[t],list(E))
