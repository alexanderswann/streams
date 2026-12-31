"""places measured by hand: how much each should count (visits, places on one river); error with each river once. argv: none"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; import h1; from h1 import *
h=~g; cnt=np.array([((r==x)&h).sum() for x in r]); base=wl.copy(); N_=np.maximum(z["n"],1); V={"now":base,"river once":np.where(h,base/np.maximum(cnt,1)**.5,base),"river once, fully":np.where(h,base/np.maximum(cnt,1),base),"by error":np.where(h,np.clip(.25/(.18+.55/N_),.2,1)*np.where(z["old"]==1,.7,1)/np.maximum(cnt,1)**.5,base)}
def ev(P,m):
    s=(z["d_"+m]<=0)&op&np.isfinite(P).all(1)&np.isfinite(low); l=np.minimum(abs(P[:,12:20].min(1)-low),1.5); gg=s&have; e=np.minimum(abs(P-T),1.5)[:,12:20].mean(1); riv=lambda v,q:np.mean([q[v&(r==x)].mean() for x in np.unique(r[v])]); return f"{m} gauges {riv(gg,e):.3f} hand {riv(s&h,l):.3f} (<15 {riv(s&h&(z['km2']/2.59<15),l):.3f}; 6+ visits {riv(s&h&(N_>5),l):.3f}; lean x{np.exp(np.median((P[:,12:20].min(1)-low)[s&h])):.2f})"
def one(t,s,k): h1.wl=V[t]; return t,s,k,h1.local(k,SETS[s])
O={}
for t,s,k,(te,v) in Parallel(4)(delayed(one)(t,s,k) for t in V for s in("XL",) for k in range(10)): O.setdefault(t,np.full((n,24),np.nan))[te]=v
for t in V: print(f"{t:18s}"," | ".join(ev(O[t],m) for m in MAPS))
