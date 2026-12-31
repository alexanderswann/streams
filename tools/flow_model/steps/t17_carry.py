"""a gauge up or down the same river: how much of its leftover still helps a stretch once the forest and the kriging have used it (m5_gauge.py: only the place itself hidden). Pairs on one river among our own gauges"""
import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
def got(p):
    A=np.full((n,24),np.nan)
    for f_ in glob.glob(p): q=np.load(f_); A[q["i"]]=q["y"]
    return A
K,GK=got("out/m3_[0-3].npz"),got("out/m5g_[0-3].npz"); ok=have&own&np.isfinite(K).all(1)&np.isfinite(GK).all(1); i=np.flatnonzero(ok); e0,e1=T-K,T-GK; s=slice(12,20); m=lambda x:np.minimum(abs(x),1.5).mean(); riv,cnt=np.unique(r[i],return_counts=True); many=np.isin(r[i],riv[cnt>1]); print(len(i),"gauges,",many.sum(),"with another on their river: Jul-Oct error river hidden",m(e0[i][many][:,s]).round(3),"only itself hidden",m(e1[i][many][:,s]).round(3)); A,B=[],[]
for x in riv[cnt>1]:
    q=i[r[i]==x]
    for a in q:
        for b in q:
            if a!=b: A.append(a); B.append(b)
A,B=np.array(A),np.array(B); rt=abs(la[A]-la[B]); d=np.hypot(*(XY[A]-XY[B]).T); c_=lambda v:np.clip(v,-1.5,1.5)
for lo,hi in ((0,.4),(.4,1),(1,1.6),(1.6,2.5),(2.5,4),(4,8)):
    k=(rt>=lo)&(rt<hi)&(d<80); 
    if k.sum()<15: continue
    x,y=c_(e0[A[k]][:,s].mean(1)),c_(e1[B[k]][:,s].mean(1)); c=(x*y).sum()/(x*x).sum(); print(f"drainage x{np.exp(lo):.1f}-{np.exp(hi):.1f}: {k.sum():4d} pairs, {np.median(d[k]):.0f} mi | share still to carry {c:.2f} | off {m(y):.3f} -> {m(y-c*x):.3f}")
