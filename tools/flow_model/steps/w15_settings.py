import sys; sys.path[:0]=["prod","code"]; from w13_test import *; from concurrent.futures import ProcessPoolExecutor
S=[{},dict(scatter=.22),dict(scatter=.35),dict(wide=.15),dict(wide=.45),dict(odd=.04),dict(odd=.15),dict(own=(.18,.9,.2)),dict(own=(.35,.9,.25)),dict(own=(.25,1.5,.25)),dict(own=(.25,.9,.4)),dict(far=.12),dict(far=.25),dict(far=.25,scatter=.22),dict(far=.4,scatter=.22)]
def go(kw):
    o=run(kw,ks=(2,6,15),reps=1); L=[]
    for k,O in o.items(): g=O[:,0].astype(int); d=O[:,1]+np.minimum(0,0); y=np.maximum(low[g],np.log(.01))-np.maximum(low[g],np.log(.003)); d=O[:,1]-y; L.append([cap(d[v]).mean() for v in (E[g],E[g]&(km[g]<65),E[g]&(z["rock"][g]>=.2),low[g]<np.log(.1),~E[g])]+[100*np.mean(abs(d)<O[:,2])])
    return L
if __name__=="__main__":
    with ProcessPoolExecutor(5) as P:
        for kw,L in zip(S,P.map(go,S)): print(f"{str(kw):36s}"+" | ".join(" ".join(f"{x:.3f}" for x in l[:5])+f" ({l[5]:.0f} %)" for l in L))
    print("East, under 25, limestone, low under .1, West (within the told spread) for 2, 6, 15 visits")
