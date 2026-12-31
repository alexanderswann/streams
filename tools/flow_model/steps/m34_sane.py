"""before the freeze: (1) late-summer low per sq mi on the stretches nobody measured against the gauges and hand places, by height and size, new beside what the page had (raw/keep/filled_<map>.npz against data/today's table); (2) small creeks: is the estimate too low or too high at hidden places, and how often is the real flow over 3 times it"""
import os,sys,glob,json,gzip,base64,io; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *; import pandas as pd
OLD="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/data/today"; ln=list(z["lnames"]); B={"central_vt":"test5-central_vt","jackson":"test5-jackson","lexington_va":"test5-lexington_va"}
for m in MAPS:
    q=dict(np.load(f"raw/keep/filled_{m}.npz",allow_pickle=True)); q["sid"]=q["sid"].astype("U40"); s=pd.read_csv(f"/Users/mac/Fishing/local/{B[m]}/output/{m}/stream_reaches_ranked.csv",usecols=["sid","elev_m"],low_memory=False).drop_duplicates("sid").set_index("sid"); el=s.elev_m.reindex(q["sid"]).values*3.28; mi=q["km2"]/2.59; lo_=np.exp(q["Q"][:,12:20].min(1))/mi; f=f"{OLD}/{m}_flow.csv.gz.b64"; d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f).read())))).drop_duplicates("sid").set_index("sid").reindex(q["sid"]); C=np.array(json.load(open(f"{OLD}/{m}_flow.json"))["shapes"],float)/100; have_=d.l.notna().values; lp=np.full(len(mi),np.nan); lp[have_]=np.exp(d.l.values[have_]/100+C[d.s.values[have_].astype(int)][:,12:20].min(1))/mi[have_]
    p=np.flatnonzero((z["map"]==m)&op&np.isfinite(low)); pe=L[p,ln.index("elev_m")]*3.28; pm=z["km2"][p]/2.59; pl=np.exp(low[p])*2.59; e=np.quantile(el,[0,.25,.5,.75,1]); print(f"\n{m}: {len(mi)} stretches, old table knows {have_.mean():.0%} | late-summer low, cfs a sq mi, middle [and 10-90 %]")
    for a,b in ((0,2),(2,10),(10,1e9)):
        for i in range(4):
            k=(mi>=a)&(mi<b)&(el>=e[i])&(el<e[i+1]+(i==3)); w=(pm>=a)&(pm<b)&(pe>=e[i])&(pe<e[i+1]+(i==3)); t=lambda v:f"{np.median(v):.3f} [{np.percentile(v,10):.3f} {np.percentile(v,90):.3f}]" if len(v) else "-"
            if k.sum()>30: print(f"  {a}-{b:.0f} sq mi, {e[i]:5.0f}-{e[i+1]:5.0f} ft: {k.sum():6d} stretches new {t(lo_[k])} old {t(lp[k&np.isfinite(lp)])} | measured {w.sum():3d}: {t(pl[w])}")
K=np.load("out/m3.npz")["K"]; old=load(["old"])["old"]; mi=z["km2"]/2.59; l=lambda P:P[:,12:20].min(1); b=op&np.isfinite(low)&np.isfinite(K).all(1)&np.isfinite(old).all(1)
print("\nsmall creeks, hidden: middle of estimate/real; real over 3x the estimate; estimate over 3x the real")
for m in MAPS+["all 14"]:
    for a,c in ((0,2),(2,5),(5,25)):
        s=b&(mi>=a)&(mi<c)&((z["map"]==m)|(m=="all 14"))&(z["map"]!=""); 
        if s.sum()>=5: print(f"  {m:13s} {a}-{c} sq mi {s.sum():4d}: "+" | ".join(f"{t} x{np.exp(np.median((l(P)-low)[s])):.2f} {100*np.mean((low-l(P))[s]>np.log(3)):.0f} {100*np.mean((l(P)-low)[s]>np.log(3)):.0f}" for t,P in (("old",old),("new",K))))
