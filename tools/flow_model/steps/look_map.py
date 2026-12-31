"""where the filled map and the gauge table disagree at the maps' own gauges. argv: map"""
import sys; sys.path.insert(0,"code"); m=sys.argv[1]; sys.argv=["x"]; from h1 import *
s=dict(np.load(f"out/s_{m}.npz")); f=np.load(f"out/f_{m}.npz"); P=load(["xl","x","around"]); P=(P["xl"]+P["x"]+P["around"])/3; l=dict(np.load(f"out/l_{m}.npz")); at=dict(zip(f["rows"],f["at"])); hn_=["elev","wetindex","clay","sand","perm","precip9120","tmean9120","forest","carbresid","psum","swe4","rckdep","bfi"]; hn_=[c for c in hn_ if c in nm]
o=[(e,i) for i in f["rows"] if have[i] for e in [abs(P[i]-f["H"][i])[12:20].mean()]]
for e,i in sorted(o,reverse=True)[:7]:
    j=at[i]; print(f"{z['site'][i]} {z['km2'][i]/2.59:.1f} sq mi (map {s['km2'][j]/2.59:.1f}); Jul-Oct real {np.exp(T[i][12:20].mean())*2.59:.2f} table {np.exp(P[i][12:20].mean())*2.59:.2f} map {np.exp(f['H'][i][12:20].mean())*2.59:.2f}")
    a,b=X[i],s["X"][j]; d=np.abs(a-b)/(np.nanstd(X[have],0)+1e-9); k=np.argsort(-np.nan_to_num(d,nan=0))[:9]; print("   ",", ".join(f"{nm[q]} {a[q]:.3g}->{b[q]:.3g}" for q in k)); a,b=L[i],l["L"][j]; d=np.abs(a-b)/(np.nanstd(L[have],0)+1e-9); k=np.argsort(-np.nan_to_num(d,nan=9))[:6]; print("    local:",", ".join(f"{z['lnames'][q]} {a[q]:.3g}->{b[q]:.3g}" for q in k))
