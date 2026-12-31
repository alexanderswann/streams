"""T16's bars on out/t16b_*.pkl"""
import pandas as pd, numpy as np, glob
G=pd.concat([pd.read_csv(f,dtype={"site_no":str}).assign(map=f[8:-4][5-len("t16bg_"):] if 0 else f.split("t16bg_")[1][:-4]) for f in sorted(glob.glob("out/t16bg_*.csv"))]); E=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob("out/t16b_*.pkl"))])
G["cls"]=pd.cut(G.days,[-1,3,10,30,90,1e9],labels=["under 3","3-10","10-30","30-90","over 90"]).astype(str); G["size"]=pd.cut(G.sq,[0,25,95,1e9],labels=["under 25","25-95","over 95"]).astype(str)
H,L_=np.log10(2.5),np.log10(1.5); E["hi"]=E.r>H; E["miss"]=E.hi&(E.er<L_); E["sayhi"]=E.er>H; E["false"]=E.sayhi&(E.r<L_)
g=E.groupby(["map","s"]).agg(n=("r","size"),em=("em","mean"),um=("um","mean"),hi=("hi","sum"),miss=("miss","sum"),say=("sayhi","sum"),false=("false","sum"),fac=("r",lambda r:10**np.abs(r-E.loc[r.index,"er"]).median())).reset_index().merge(G.rename(columns={"site_no":"s"})[["map","s","station_nm","sq","days","dam","purpose","part","dams","cls","size"]],on=["map","s"]); g=g[g.n>=50]
nat=g[g.cls=="under 3"]; b=nat.groupby(["map","size"]).em.mean(); bm=nat.groupby("map").em.mean(); g["nat"]=[b.get((a,c),np.nan) for a,c in zip(g["map"],g["size"])]; g["nat"]=g.nat.fillna(g["map"].map(bm))
g.to_pickle("out/all_t16b.pkl")
if __name__=="__main__":
    print("gauges by class and size, mean error of the estimate / as usual / natural ones of the same map and size / x times / better than usual / high days, missed of 100")
    for c in ("under 3","3-10","10-30","30-90","over 90"):
        for z in ("under 25","25-95","over 95"):
            x=g[(g.cls==c)&(g["size"]==z)]
            if len(x): print(f"{c:9}{z:9} gauges {len(x):3} on {x['map'].nunique():2} maps | {x.em.mean():5.1f} | {x.um.mean():5.1f} | {x.nat.mean():5.1f} | x{x.em.mean()/x.nat.mean():.2f} | {100*(x.em<x.um).mean():3.0f} of 100 | high {int(x.hi.sum()):5} missed {100*x.miss.sum()/max(x.hi.sum(),1):4.1f} | said high {int(x.say.sum())} false {100*x.false.sum()/max(x.say.sum(),1):4.1f}")
    print(); print(g[g.cls=="10-30"].sort_values("sq")[["map","station_nm","sq","days","part","purpose","dam","em","um","nat","hi","miss"]].round(1).to_string(index=False))
