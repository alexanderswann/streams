"""tables from cmp1.csv: typical times off, within 25 and 50 %, by map and by size; how sure the difference is (rivers drawn again 2,000 times)"""
import pandas as pd,numpy as np,sys; D=pd.read_csv("g2.csv",dtype={"site":str},low_memory=False); ME=dict(score="score",card="card",learned="avg",mix="avgcard"); D["size"]=pd.cut(D.mi,[0,5,25,100,1e9],labels=["under 5","5-25","25-100","over 100"]).astype(str); W=["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]; rng=np.random.default_rng(1)
D=D[np.isfinite(D[list(ME.values())]).all(axis=1)&np.isfinite(D.est)].reset_index(drop=True); D["riv"]=D["map"]+D.g.astype(str); print(len(D),"places",D.riv.nunique(),"rivers; gauges",int(D.kind.eq("gauge").sum()),"short",int(D.kind.eq("short").sum()),"hand",int(D.kind.eq("hand").sum()))
ok=lambda c,by:(abs(np.exp(D[c])/np.exp(D.est)-1)<=by)|((np.exp(D[c])<.1)&(np.exp(D.est)<.1))
for n,c in ME.items(): D["e_"+n]=(D[c]-D.est).abs().clip(upper=2.5); D["r_"+n]=(D[c]-D.est).clip(-2.5,2.5); D["25_"+n]=ok(c,.25)*1.; D["50_"+n]=ok(c,.5)*1.
def row(q,nm):
    if len(q)<5: return
    o=dict(what=nm,places=len(q),rivers=q.riv.nunique())
    for n in ME: o[f"off {n}"]=round(float(np.exp(q["e_"+n].median())),2)
    for n in ME: o[f"lean {n}"]=round(float(np.exp(q["r_"+n].median())),2)
    for by in ("25","50"):
        for n in ME: o[f"{by} {n}"]=round(100*q[f"{by}_{n}"].mean())
    c=pd.factorize(q.riv)[0]; k=c.max()+1; 
    for a in ("score","card"):
        d=np.bincount(c,q["50_learned"]-q["50_"+a],k); s=np.bincount(c,minlength=k); e=np.bincount(c,q["e_"+a]-q["e_learned"],k); i=rng.integers(0,k,(2000,k)); o["sure>"+a]=f"{100*(d[i].sum(1)>0).mean():.0f}/{100*(e[i].sum(1)>0).mean():.0f}"
    return o
pd.set_option("display.width",330); pd.set_option("display.max_columns",60)
sm=~D.kind.eq("gauge"); T=[]
for nm,q in (("ALL PLACES",D),("OFF the daily gauges (hand and short)",D[sm]),("daily gauges",D[~sm])):
    r=[row(q,"all"),row(q[~q["map"].isin(W)],"East"),row(q[q["map"].isin(W)],"West")]+[row(q[q["size"]==s],s) for s in ("under 5","5-25","25-100","over 100")]+[row(q[q["map"]==m],m) for m in sorted(D["map"].unique())]
    t=pd.DataFrame([x for x in r if x]); t.insert(0,"set",nm); T.append(t); print(nm); print(t.drop(columns="set").to_string(index=False))
q=D[sm]; r=[row(q[(q["map"]==m)&(q["size"]==s)],f"{m} {s}") for m in sorted(D["map"].unique()) for s in ("under 5","5-25","25-100")]; t=pd.DataFrame([x for x in r if x]); t.insert(0,"set","by map and size, off the daily gauges"); T.append(t); print(t.drop(columns="set").to_string(index=False)); pd.concat(T).to_csv("cmp4.csv",index=False)
