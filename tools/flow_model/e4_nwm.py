"""does NOAA's National Water Model say more about the day? the boosted news with and without rain and with and without that model's own departures from its usual (at the creek against at the donors); and that model by itself. 2020-2022"""
import os,sys; os.environ["WIN"]="1"; sys.path.insert(0,"code"); sys.argv=["x","rain"]; import e2_news as E2; from e2_news import *; import glob; from n0_nwm import wanted
sys.argv=["x"]; t0=time.time(); z_,com,_=wanted(); com=com[rows]; D={}; C={}; n0=(day0-dt.date(1979,2,1)).days; NN=np.zeros((len(rows),ND)); CC=np.zeros((len(rows),ND)); at={}
for i,c in enumerate(com):
    if np.isfinite(c): at.setdefault(int(c),[]).append(i)
for f in glob.glob("raw/nwm/[0-9]*_*.npz"):
    q=np.load(f); k=q["day"]-n0; ok=(k>=0)&(k<ND)
    for j,s in enumerate(q["seg"]):
        for i in at.get(int(s),[]): NN[i,k[ok]]+=q["s"][ok,j]; CC[i,k[ok]]+=q["n"][ok]
NW=np.where(CC==24,NN/24*35.3147,np.nan); L_=np.log(np.maximum(NW,.02)); have_=np.isfinite(L_).sum(1)>800; print("gauges with the model's flow",have_.sum(),round(time.time()-t0),"s",flush=True); S3=np.array([d>=dt.date(2020,1,8) and d<=dt.date(2022,12,20) for d in days])
us=np.full((len(rows),24),np.nan)
for h in range(24): k=np.isin(hh,[(h-1)%24,h,(h+1)%24])&S3; us[have_,h]=np.nanmedian(L_[have_][:,k],1)
AN=L_-onday(us)
if __name__=="__main__":
    J=[j for j in range(len(idx)) if have_[idx[j]]]; FF=Parallel(3)(delayed(E2.feats)(j) for j in J); J=[j for j,f in zip(J,FF) if f is not None]; FF=[f for f in FF if f is not None]; XT=[]
    for j in J:
        i=idx[j]; d=np.hypot(*(XY[rows]-XY[rows[i]]).T); k=np.flatnonzero(use&have_&(r[rows]!=r[rows[i]])&(d<=100)); w=np.exp(-d[k]/60-abs(la[rows[k]]-la[rows[i]])/4); o=np.argsort(-w)[:8]; k,w=k[o],w[o]/w[o].sum(); dn=np.einsum("k,kt->t",w,np.nan_to_num(AN[k])); XT.append(np.c_[AN[i],AN[i]-dn,np.r_[np.nan,np.diff(AN[i])]])
    NB=FF[0].shape[1]-2*len(E2.HL); print(len(J),"gauges",round(time.time()-t0),"s",flush=True); fr=fold[rows[idx[J]]]; rg=np.random.default_rng(2); out={}; test=[a for a,j in enumerate(J) if boxd[idx[j]]<=0]
    def fitp(kind,k):
        cols=(lambda a:np.c_[FF[a][:,:NB],FF[a][:,NB:] if "rain" in kind else np.zeros((ND,0)),XT[a] if "nwm" in kind else np.zeros((ND,0))]); A,B=[],[]; rg=np.random.default_rng(k)
        for a in range(len(J)):
            if fr[a]==k: continue
            y=Q[idx[J[a]]]-own_[idx[J[a]]]-FF[a][:,0]; v=np.flatnonzero(np.isfinite(y)&S3&np.isfinite(XT[a][:,0])); v=rg.choice(v,min(300,len(v)),replace=False); A.append(cols(a)[v]); B.append(y[v])
        M=HB(loss="absolute_error",max_iter=80,learning_rate=.1,max_leaf_nodes=16,min_samples_leaf=200,l2_regularization=10,max_features=.5,random_state=0).fit(np.concatenate(A),np.clip(np.concatenate(B),-2,2)); return {a:FF[a][:,0]+M.predict(cols(a)) for a in test if fr[a]==k}
    KS=["plain","rain","nwm","rain nwm"]; R_=Parallel(3)(delayed(fitp)(q,k) for q in KS for k in range(10)); ti=idx[[J[a] for a in test]]; q_=np.where(S3,Q,np.nan)[ti]; u=onday(U[rows[ti]])+la[rows[ti]][:,None]; ow=own_[ti]; E={"usual est x page news":u+np.array([FF[a][:,0] for a in test])}; E["own usual x page news"]=ow+np.array([FF[a][:,0] for a in test]); E["that model alone"]=L_[ti]; E["own usual x its departures"]=ow+AN[ti]
    for a_,q in enumerate(KS): o={}; [o.update(x) for x in R_[a_*10:(a_+1)*10]]; v=np.array([o[a] for a in test]); E["usual est x "+q]=u+v; E["own usual x "+q]=ow+v
    table(E,q_,ti,sorted(E,reverse=True)); np.savez_compressed("out/e4.npz",ti=ti,**{k.replace(" ","_"):v.astype("f4") for k,v in E.items()}); print(round(time.time()-t0),"s")
