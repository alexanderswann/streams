"""the news of the day by boosting: what the live gauges around say, seen several ways, their trend, the season, the creek; each river hidden from its donors and from the learning. argv: map or all, rain (with rain)"""
import sys; sys.path.insert(0,"code"); A2=sys.argv[1:]; sys.argv=["x"]; from e1_daily import *; from sklearn.ensemble import HistGradientBoostingRegressor as HB
use=live&opn; RAIN="rain" in A2; t0=time.time(); P=load(["old","xl","xlo","around"]); U=(P["old"]+P["xl"]+P["xlo"]+np.where(np.isfinite(P["around"]),P["around"],(P["old"]+P["xl"]+P["xlo"])/3))/4
idx=np.flatnonzero(opn&np.isfinite(U[rows]).all(1)&(np.isfinite(Q).sum(1)>200)); boxd=np.min([z["d_"+m] for m in MAPS],0)[rows]; so=np.full((len(rows),24),np.nan)      # a gauge's swing around its usual, by half-month
hh=np.array([(d.month-1)*2+(d.day>15) for d in days])
for h in range(24): k=np.isin(hh,[(h-1)%24,h,(h+1)%24]); v=Z[:,k]; so[:,h]=np.where(np.isfinite(v).sum(1)>60,(np.nanpercentile(v,84,1)-np.nanpercentile(v,16,1))/2,np.nan)
ls=np.log(np.clip(so,.08,3)); ls=np.where(np.isfinite(ls),ls,np.nanmean(ls,1)[:,None]); ls=np.where(np.isfinite(ls),ls,np.nanmedian(ls,0)); SD=np.exp(onday(ls)); Zs=Z/SD
RF="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/rain/"; HL=(1,3,10,30,90)
def weather():      # rain that reaches the ground as water (snow kept back and melted by the air's warmth), fading with five half-lives, over the place's own mean: ln
    W_=np.full((len(rows),len(HL)+1,ND),np.nan,"f4")
    for a,i in enumerate(rows):
        f=f"{RF}{z['site'][i]}.csv"
        if not os.path.exists(f): continue
        t=np.genfromtxt(f,delimiter=",",skip_header=1,usecols=(1,2)); 
        if len(t)!=ND: continue
        p,c=np.nan_to_num(np.clip(t[:,0],0,None)),(np.nan_to_num(t[:,1],nan=50)-32)/1.8; sn=0.; w=np.zeros(ND)
        for d in range(ND):
            if c[d]<0: sn+=p[d]; w[d]=0
            else: m=min(sn,.12*c[d]); sn-=m; w[d]=p[d]+m
        for q,h in enumerate(HL):
            x=np.zeros(ND); k=.5**(1/h); v=w.mean()
            for d in range(ND): v=k*v+(1-k)*w[d]; x[d]=v
            W_[a,q]=np.log(x/w.mean()+.05)
        W_[a,-1]=np.log(sn+.1) if False else np.log(np.r_[0,np.cumsum(0*w)][:-1]+1)
    return W_
WX=weather() if RAIN else None
def feats(j):
    i=idx[j]; d=np.hypot(*(XY[rows]-XY[rows[i]]).T); k=np.flatnonzero(use&(r[rows]!=r[rows[i]])&(d<=100)); k=k[np.argsort(d[k]/60+abs(la[rows[k]]-la[rows[i]])/4)][:8]
    if len(k)<2: return None
    a=news(i,use); b=news(i,use,L=20.,S=3.,M=1.); c=news(i,use,V=Zs); V=Z[k]; VS=Zs[k]; srt=np.sort(np.where(np.isfinite(V),V,np.nan),0); F=[a,b,c,np.nanmean(V,0),np.nanstd(V,0),*[V[q] if q<len(k) else np.full(ND,np.nan) for q in range(4)]]; lag=lambda x,n:np.r_[np.full(n,np.nan),x[:-n]] if n>0 else np.r_[x[-n:],np.full(-n,np.nan)]
    F+= [a-lag(a,1),a-lag(a,3),a-lag(a,7),a-lag(a,30)]; dm=np.nanmean(np.r_[d[k][:4]]); F+=[np.full(ND,v) for v in (la[rows[i]],dm,d[k[0]],np.mean(la[rows[k]])-la[rows[i]])]+[np.cos(2*np.pi*hx/24),np.sin(2*np.pi*hx/24)]
    st=[X[rows[i],nm.index(c_)] for c_ in("wetindex","clay","perm","forest","pctimp2019","precip9120","swe4","elev","carbresid")]; F+=[np.full(ND,v) for v in st]; u=onday(U[rows[i]][None])[0]; F+=[u,np.full(ND,u.mean())]
    if RAIN:
        c_=np.exp(-d[k]/60-abs(la[rows[k]]-la[rows[i]])/4); c_/=c_.sum(); me=WX[i][:len(HL)]; ot=np.einsum("k,kht->ht",c_,np.nan_to_num(WX[k][:,:len(HL)])); F+=list(me)+list(me-ot)
    return np.array(F,"f4").T
if __name__=="__main__":
    J=[j for j in range(len(idx))]; FF=Parallel(4)(delayed(feats)(j) for j in J); ok=[j for j in J if FF[j] is not None]; print(len(ok),"gauges with donors",round(time.time()-t0),"s",flush=True); rg=np.random.default_rng(2); test=[j for j in ok if boxd[idx[j]]<=0]; rv=r[rows[idx]]; fr=fold[rows[idx]]; out={}
    for name,own_t in (("own",True),("est",False)):
        O=np.full((len(idx),ND),np.nan)
        for k in range(10):  # parts
            te=[j for j in test if fr[j]==k]
            if not te: continue
            A,B,W_=[],[],[]
            for j in ok:
                if fr[j]==k: continue
                y=Q[idx[j]]-(own_[idx[j]] if own_t else onday(U[rows[idx[j]]][None])[0]+la[rows[idx[j]]]); v=np.flatnonzero(np.isfinite(y)&np.isfinite(FF[j][:,0])); v=rg.choice(v,min(300,len(v)),replace=False); A.append(FF[j][v]); B.append(y[v]-FF[j][v,0]); W_.append(np.full(len(v),np.exp(-boxd[idx[j]]/200)))
            M=HB(loss="absolute_error",max_iter=80,learning_rate=.1,max_leaf_nodes=16,min_samples_leaf=200,l2_regularization=10,max_features=.5,random_state=0).fit(np.concatenate(A),np.clip(np.concatenate(B),-2,2),np.concatenate(W_))
            for j in te: O[j]=FF[j][:,0]+M.predict(FF[j])
        out[name]=O; print(name,round(time.time()-t0),"s",flush=True)
    ti=np.array(test); u=onday(U[rows[idx[ti]]])+la[rows[idx[ti]]][:,None]; N=np.array([FF[j][:,0] for j in test]); ow=own_[idx[ti]]; E={"blend x page news":u+N,"blend x boosted":u+out["own"][ti],"boosted on the estimate":u+out["est"][ti],"own x page news":ow+N,"own x boosted":ow+out["own"][ti]}; table(E,Q,idx[ti],list(E)); np.savez_compressed("out/e2_rain.npz" if RAIN else "out/e2.npz",ti=idx[ti],rows=rows,**{k.replace(" ","_"):v.astype("f4") for k,v in E.items()})
