"""visits.py against handflow's reading, on w12's drawn visits. argv: settings to try (scatter wide odd e1 e2 w), k list by default"""
import sys; sys.path[:0]=["prod"]; import numpy as np,visits,time; z=np.load("out/w12.npz"); r,G=z["r"],z["gauge"]; low=z["low"]; km=z["km2"]; EA=["central_pa","central_vt","lexington_va","n_georgia","ne_ct","se_pa","smokies","w_nc"]; E=np.isin(z["map"],EA); cap=lambda x:np.minimum(abs(x),1.5); by={g:r[r[:,0]==g] for g in G}; fl=np.log(z["year"].astype(float)*0+1)
def run(kw,ks=(1,3,8,20),reps=3,seed=1):
    out={}
    for k in ks:
        rng=np.random.default_rng(seed); O=[]
        for g in G:
            q=by[g]; q=q[np.isfinite(q[:,3])]
            for _ in range(reps):
                j=q[rng.choice(len(q),min(k,len(q)),replace=False)]; j=j[j[:,2]<np.log(5)+z["year"][g]]
                if not len(j): continue
                m,sd,b=visits.low(j[:,2],j[:,4],j[:,3],**kw); s=j[np.isin(j[:,1],[7,8,9,10])&(abs(j[:,5])<.7)]; a=np.median(s[:,2]-s[:,5]) if len(s) else np.nan; O.append((g,m-max(low[g],np.log(.003)),sd,a-low[g]))
        out[k]=np.array(O)
    return out
def show(o,t):
    for k,O in o.items():
        g=O[:,0].astype(int); h=np.isfinite(O[:,3]); L=[]
        for n,v in (("East",E[g]),("East, limestone",E[g]&(z["rock"][g]>=.2)),("East <25",E[g]&(km[g]<65)),("low under .1 cfs",low[g]<np.log(.1)),("West",~E[g])):
            L.append(f"{n} {cap(O[v,1]).mean():.3f} ({cap(O[v&h,3]).mean():.3f} -> {cap(O[v&h,1]).mean():.3f}, {100*h[v].mean():.0f} %)")
        print(f"{t} k={k:2d} | "+" | ".join(L)+f" | in the told spread {100*np.mean(abs(O[:,1])<O[:,2]):.0f} %, in twice {100*np.mean(abs(O[:,1])<2*O[:,2]):.0f} %")
if __name__=="__main__":
    print("mean miss of the low (ln): all draws (where a visit counts today: as now -> new, share of draws)"); show(run({}),"new")
