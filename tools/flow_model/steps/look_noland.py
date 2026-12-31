import sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
S=["NOLAND CREEK","MIDDLE CREEK NEAR PIGEON","W PR LITTLE PIGEON RIVER ABOVE","SLICKROCK","CATALOOCHEE","OCONALUFTEE RIVER AT BIRD","LITTLE RIVER ABOVE TOWNS","FORNEY","DEEP CREEK NEAR BRYSON"]; c=["elev","precip9120","tmean9120","wetindex","clay","sand","perm","rckdep","wtdep","forest","carbresid","psum","swe4","wbyr"]
print("name | how | elev ft drawn...",c)
for s in S:
    for i in [k for k in range(n) if s in str(z["name"][k]).upper()][:3]: print(str(z["name"][i])[:42],"g" if g[i] else "h","how",z["how"][i],"sq mi",round(z["km2"][i]/2.59,1),"stretch elev ft",round(float(L[i,list(z["lnames"]).index("elev_m")])*3.28),[round(float(X[i,nm.index(k)]),2) for k in c],"low/sq mi",round(float(np.exp(low[i])*2.59),2) if np.isfinite(low[i]) else None)
