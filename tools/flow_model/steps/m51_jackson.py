"""Jackson's open places one by one: the late-summer low by the old model and the new one (each river hidden, mean of three splits)"""
import sys,glob; sys.path.insert(0,"code"); m_=(sys.argv+["jackson"])[1]; sys.argv=["x"]; from h1 import *
old=load(["old"])["old"]; lo=lambda P:P[:,12:20].min(1); KS=[]; A=[]
for t in ("","s11","s12"):
    K=np.full((n,24),np.nan); B=K.copy()
    for f in glob.glob(f"out/m3{t}_[0-3].npz"): q=np.load(f); K[q["i"]]=q["near"]; B[q["i"]]=q["around"]
    KS.append(K); A.append(B)
f=lambda c:X[:,nm.index(c)]; ln=list(z["lnames"]); mi=z["km2"]/2.59; s=np.flatnonzero((z["map"]==m_)&op&np.isfinite(low)&np.isfinite(KS[0]).all(1)); s=s[np.argsort(mi[s])]; print("low flow cfs a sq mi: real, old, near, around"); u=2.59
c=lambda v:np.exp(v)*u
for i in s: print(f"{str(z['name'][i])[:44]:44s} {'gauge' if z['gauge'][i] else 'hand ':5s} n {z['n'][i] if not z['gauge'][i] else z['years'][i]:4.0f} sq mi {mi[i]:7.1f} elev {f('elev')[i]:5.0f} rain {f('precip9120')[i]:5.0f} lime {f('carbresid')[i]:3.0f}/{100*L[i,ln.index('carb_ws')]:3.0f} | {c(low[i]):6.3f} | {c(lo(old)[i]):6.3f} {c(np.mean([lo(K)[i] for K in KS])):6.3f} {c(np.nanmean([lo(B)[i] for B in A])):6.3f} | miss old {low[i]-lo(old)[i]:+.2f} new {low[i]-np.mean([lo((2*K+B)/3)[i] for K,B in zip(KS,A)]):+.2f} {r[i]}")
