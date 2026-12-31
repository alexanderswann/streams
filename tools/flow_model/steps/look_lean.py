import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
K=np.load("out/m3.npz")["K"]; old=load(["old"])["old"]; mi=z["km2"]/2.59
for m in MAPS:
    for a,b in ((0,2),(2,5),(5,15),(15,100),(100,1e9)):
        for t,v in (("gauges",g),("by hand",~g)):
            s=v&op&own&(z["d_"+m]<=0)&(mi>=a)&(mi<b)&np.isfinite(K).all(1)&np.isfinite(old).all(1); 
            if s.sum()>3: f=lambda P:(P[:,12:20].min(1)-low)[s]; print(f"{m:12s} {a}-{b:.0f} sq mi {t:8s} {s.sum():3d}: est/real before x{np.exp(np.median(f(old))):.2f} off x{np.exp(np.median(abs(f(old)))):.2f} | after x{np.exp(np.median(f(K))):.2f} off x{np.exp(np.median(abs(f(K)))):.2f}")
