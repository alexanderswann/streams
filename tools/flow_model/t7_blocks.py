"""the neighbours' leftover: by the distance of the outlets, or of the basins (24 points each); whole rivers hidden"""
import sys; sys.path.insert(0,"code"); A_=sys.argv; sys.argv=["x"]; from h1 import *; import itertools; t0=time.time(); P=load(["old_t","xl_t","xlo_t","around_t"]); base=(P["old_t"]+P["xl_t"]+P["xlo_t"]+P["around_t"])/4
lowp=base[:,12:20].min(1); RL=np.where(np.isfinite(low),low-lowp,np.nan); RT=np.where(have[:,None],T-base,np.nan)
for m in MAPS:
    b=np.load(f"out/b_{m}.npz"); i=b["rows"]; k=own[i]&np.isfinite(lowp[i]); i=i[k]; q=[xy(b["lat"][k][:,c],b["lon"][k][:,c]) for c in range(24)]; pts=np.stack(q,1); D=np.hypot(pts[:,None,:12,None,0]-pts[None,:,None,:12,0],pts[:,None,:12,None,1]-pts[None,:,None,:12,1]).astype("f4"); d0=np.hypot(XY[i][:,None,0]-XY[i][None,:,0],XY[i][:,None,1]-XY[i][None,:,1]); dl=abs(la[i][:,None]-la[i][None]); hid=r[i][:,None]==r[i][None]; w=wl[i]; gg=g[i]&have[i]; y=RL[i]
    gi=[np.flatnonzero(r[i]==x) for x in np.unique(r[i])]
    def loo(C,nug,y,use):      # each river left out in turn, from one inverse: y - (Ki_gg)^-1 (Ki y)_g
        Ki=np.linalg.inv(C+np.diag(nug/w)); a=Ki@y; out=np.zeros(len(i))
        for e in gi: out[e]=y[e]-np.linalg.solve(Ki[np.ix_(e,e)],a[e])
        return out
    say=lambda o:" ".join(f"{t} {np.minimum(abs(y-o)[v],1.5).mean():.3f} x{np.exp(np.median(abs(y-o)[v])):.2f}" for t,v in (("gauges",gg),("by hand",~gg),("all",gg|~gg)))
    print(m,len(i),"places; no neighbours:",say(0*y)); use=np.isfinite(y)
    for kind in("outlets","basins"):
        best=[]
        for L in (5,10,20,40,80):
            C1=np.exp(-d0/L) if kind=="outlets" else np.exp(-D/L).mean((2,3))
            for s,nug,sz in itertools.product((.05,.1,.2,.4),(.1,.3),(1.5,4,1e9) if kind=="outlets" else (1e9,)): o=loo(s*C1*np.exp(-dl/sz),nug,y,use); best.append((np.minimum(abs(y-o),1.5).mean(),L,s,nug,sz,o))
        best.sort(key=lambda t:t[0]); print(f"  {kind:8s} {best[0][1:5]} {say(best[0][5])} | {best[1][1:5]} {best[1][0]:.3f} | {best[6][1:5]} {best[6][0]:.3f}  {time.time()-t0:.0f}s",flush=True)
