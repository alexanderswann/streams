"""the water temperature's part of the verdict, by map, half, odd and even weeks, with and without the biggest storm: water.py (beside judge.py; the limits are the plan's)"""
import json,gzip,datetime as dt,numpy as np,pandas as pd
plus=lambda d,k:(dt.date.fromisoformat(d)+dt.timedelta(k)).isoformat(); iso=lambda d:dt.date.fromisoformat(d).isocalendar(); R=[]
for m in ("jackson","lexington_va"):
    A=json.load(gzip.open(f"out_{m}.json.gz"))
    for d in A["days"]:
        for s,p in list(A["pred"][d].items())+[("none",[A["pred"][d]["now"][0]]*4)]:
            for k in (1,2,3):
                obs=A["temp"].get(plus(d,k)) or {}
                for n,(site,_) in enumerate(A["th"]):
                    v=p[k][1][n] if len(p[k])>1 else None
                    if v is None or site not in obs: continue
                    if v[1]=="here": v=v[0]
                    else: continue
                    if v is not None: R.append((m,d,"%d-%02d"%iso(d)[:2],iso(d)[1]%2,s,k,site,float(v)-obs[site]))
T=pd.DataFrame(R,columns="m d wk odd src k site e".split()); T["a"]=T.e.abs(); rng=np.random.default_rng(1)
def gain(x,c,k):
    P=x[x.k==k].pivot_table(index=["m","wk","d","site"],columns="src",values="a").dropna(subset=["now",c]).reset_index()
    if not len(P): return None
    P["g"]=P["now"]-P[c]; g=P.groupby("wk").g.agg(["sum","count"]); i=rng.integers(0,len(g),(2000,len(g))); b=g["sum"].to_numpy()[i].sum(1)/g["count"].to_numpy()[i].sum(1); return P.g.mean(),np.percentile(b,2.5),np.percentile(b,97.5),len(P),P.site.nunique(),P["now"].mean(),P[c].mean()
storm={"jackson":"2026-10-11","lexington_va":"2026-11-26"}
near=T.apply(lambda r:-3<=(dt.date.fromisoformat(r.d)-dt.date.fromisoformat(storm[r.m])).days<=1,axis=1)
for m,x in T.groupby("m"):
    print("==",m,"days",x.d.nunique(),x.d.min(),x.d.max(),"thermometers",sorted(x.site.unique()))
    for part,y in (("all",x),("no storm",x[~near[x.index]]),("odd weeks",x[x.odd==1]),("even weeks",x[x.odd==0]),("Apr-Aug 16",x[x.d<"2026-08-17"]),("Aug 17 on",x[x.d>="2026-08-17"])):
        for c in ("nbm","ecmwf","gfs","avg3","none"):
            r=gain(y,c,1)
            if r: print(f"  {part:11s} {c:6s} now {r[5]:.2f} -> {r[6]:.2f} F, gain {r[0]:+.2f} ({r[1]:+.2f} to {r[2]:+.2f}), {r[3]} readings")
    print(x[x.k==1].groupby(["site","src"]).a.mean().unstack().round(2).to_string()); print("lean, F:",x[x.k==1].groupby("src").e.mean().round(2).to_dict())
    for k in (2,3): print(f"  {k} days:",{c:"%+.2f (%+.2f to %+.2f)"%gain(x,c,k)[:3] for c in ("nbm","ecmwf","gfs","avg3","none")})
