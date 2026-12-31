import os,sys,glob; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
A,B=np.full((n,24),np.nan),np.full((n,24),np.nan)
for f_ in glob.glob("out/m3_[0-3].npz"): q=np.load(f_); A[q["i"]]=q["near"]; B[q["i"]]=q["around"]
mp=z["map"]; W=dict(near=(1,0),third=(2/3,1/3),half=(.5,.5),twothird=(1/3,2/3),around=(0,1)); print("Jul-Oct at gauges | Apr-Jun | low by hand:",list(W)); TOT={k:[] for k in W}
for m in sorted(set(mp[own])):
    s=(mp==m)&own&np.isfinite(A).all(1)&np.isfinite(B).all(1); G_=s&have; h=s&~g; L1,L2,L3=[],[],[]
    for k,(a,b) in W.items():
        P=a*A+b*B; e=np.minimum(abs(P-T),1.5); L1.append(e[G_][:,12:20].mean()); L2.append(e[G_][:,6:12].mean()); L3.append(np.minimum(abs(P[:,12:20].min(1)-low),1.5)[h].mean() if h.any() else np.nan); TOT[k].append((L1[-1],L2[-1],L3[-1]))
    print(f"{m:13s} {G_.sum():3d} | "+" ".join(f"{x:.3f}" for x in L1)+" | "+" ".join(f"{x:.3f}" for x in L2)+f" | {h.sum():3d} "+" ".join(f"{x:.3f}" for x in L3))
print("mean of maps  "+" | ".join(" ".join(f"{np.nanmean([t[j] for t in TOT[k]]):.3f}" for k in W) for j in range(3)))
