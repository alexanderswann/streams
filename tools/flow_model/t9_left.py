"""the neighbours' leftover of the usual flow: by distance and size alone, or by likeness in warmth, rain, height, rock too; every open place, whole rivers hidden (one inverse); chosen far from the three maps, told near them"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; t0=time.time(); P=np.load("out/h1_xl_t.npz")["P"]; k=own&np.isfinite(P).all(1); i=np.flatnonzero(k); lp=P[i][:,12:20].min(1); y=low[i]-lp; bx=np.min([z["d_"+m][i] for m in MAPS],0)<=0; w=wl[i]; gg=g[i]; f=lambda c:np.where(np.isfinite(X[i,nm.index(c)]),X[i,nm.index(c)],np.nanmedian(X[i,nm.index(c)])).astype(float); D=np.hypot(XY[i][:,None,0]-XY[i][None,:,0],XY[i][:,None,1]-XY[i][None,:,1]); dl=abs(la[i][:,None]-la[i][None]); F={c:abs(f(c)[:,None]-f(c)[None]) for c in ("tmean9120","precip9120","elev","carbresid","clay","rckdep","wetindex","forest","alluvcoast")}; cb=np.nan_to_num(L[i,list(z["lnames"]).index("carb_ws")]); yv=np.nan_to_num(L[i,list(z["lnames"]).index("yvol")]); F["carb_ws"]=abs(cb[:,None]-cb[None]); F["yvol"]=abs(yv[:,None]-yv[None]); F["lp"]=abs(lp[:,None]-lp[None]); sd={c:np.std(f(c)) if c in nm else dict(carb_ws=.3,yvol=.3,lp=.7)[c] for c in F}; gi=[np.flatnonzero(r[i]==x) for x in np.unique(r[i])]; reg=np.array([str(x) for x in z["map"][i]]); regs=np.unique(reg)
wr=np.zeros(len(i)); 
for e in gi: wr[e]=1/len(e)
def loo(c):
    o=np.zeros(len(i)); K=c.get("sill",.05)*np.exp(-D/c.get("mi",15)-dl/c.get("sz",1.5)-sum(F[q]/(v*sd[q]) for q,v in c.items() if q in F))+c.get("wide",.02)*np.exp(-D/c.get("mw",150)); nug=np.where(gg,c.get("nug",.06),c.get("hn",.25))/w
    for m in regs:      # maps lie far apart: one at a time
        a=np.flatnonzero(reg==m); pos={v:n for n,v in enumerate(a)}; Ki=np.linalg.inv(K[np.ix_(a,a)]+np.diag(nug[a])); b=Ki@y[a]
        for e in gi:
            q=[pos[v] for v in e if v in pos]
            if q: o[a[q]]=y[a[q]]-np.linalg.solve(Ki[np.ix_(q,q)],b[q])
    return o
def sc(o): e=np.minimum(abs(y-o),1.5); f=lambda v:np.average(e[v],weights=wr[v]); return f(~bx),f(bx),f(bx&gg),f(bx&~gg),f(bx&(cb>.6))
cur=dict(sill=.1,mi=15,wide=0,carb_ws=1); s=sc(loo(cur)); print(len(i),"places; none",[round(x,4) for x in sc(0*y)],"now",[round(x,4) for x in s]); best=s[0]
with Parallel(4,prefer="threads") as par:
    for it in range(8):
        T_=[{**cur,q:v} for q in F for v in (1,2,4)]+[{a:b for a,b in cur.items() if a!=q} for q in cur]+[{**cur,k_:v} for k_,vs in dict(sill=(.03,.1,.2,.3),mi=(8,30,60),sz=(3,8),wide=(0,.05,.1),mw=(60,300),nug=(.03,.12,.25),hn=(.15,.5)).items() for v in vs]
        R_=par(delayed(lambda c:sc(loo(c)))(c) for c in T_); v=[q[0] for q in R_]; b=int(np.argmin(v))
        if v[b]>best*.998 or time.time()-t0>80: break
        best=v[b]; cur=T_[b]; print([round(x,4) for x in R_[b]],cur,round(time.time()-t0),"s",flush=True)
