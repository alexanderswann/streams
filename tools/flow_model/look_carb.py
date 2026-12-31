import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
P=load(["xl","x","around"]); P=(P["xl"]+P["x"]+P["around"])/3; ln=list(z["lnames"]); c=L[:,ln.index("carb_ws")]; mi=z["km2"]/2.59; e=P[:,12:20].min(1)-low; s=(z["d_lexington_va"]<=0)&op&np.isfinite(e); print(ln)
for t,v in (("gauge",g),("by hand 1-2 visits",~g&(z["n"]<=2)),("by hand 3+",~g&(z["n"]>2))):
    for a,b in ((-1,.02),(.02,.3),(.3,.6),(.6,1.01)):
        for lo,hi in ((0,15),(15,100),(100,1e9)):
            k=s&v&(c>a)&(c<=b)&(mi>=lo)&(mi<hi)
            if k.sum()>1: print(f"{t:20s} carbonate {max(a,0):.2f}-{b:.2f} {lo:4.0f}-{hi:<6.0f} mi2: {k.sum():3d} places {len(np.unique(r[k])):3d} rivers | real cfs/mi2 {np.exp(np.median(low[k]))*2.59:.3f} est {np.exp(np.median(P[k][:,12:20].min(1)))*2.59:.3f} | est/real {np.exp(np.median(e[k])):.2f} | off x{np.exp(np.median(abs(e[k]))):.2f}")
