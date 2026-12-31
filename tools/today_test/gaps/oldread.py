"""T15: an ordinary creek's own gauge, its reading h hours old, against the estimate by the gauges near: how far off in the day's marks for flow, on all days and on days the creeks rise.
Sub-daily readings aren't held for all gauges, so a reading h hours before noon is taken from the daily means (log, between the middles of the days); checked on six gauges with 15-minute readings (iv.json)"""
import json,sys,numpy as np,pandas as pd
sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/scripts"); import todaylive as tl
P=tl.PAR; lin=lambda c,v:np.interp(v,np.log10([a for a,_ in c]),[b for _,b in c]); mark=lambda r:100*lin(P["high"],r)*lin(P["low"],r)
H={"lexington_va":sys.argv[1],"jackson":sys.argv[2],"central_vt":sys.argv[3]}
for m,tag in H.items():
    h=pd.read_pickle(f"out/hide_{tag}.pkl"); h=h[(h.live==1)&(h.reg==0)]; q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); q=q[q.date>="2019-12-01"]; W=np.log10(q.assign(day=pd.to_datetime(q.date)).pivot_table(index="day",columns="site_no",values="cfs").asfreq("D").clip(lower=.01))
    up=(W-W.shift(1))[[c for c in h.s.unique() if c in W]].median(axis=1); d=pd.to_datetime(h.day); rows=[]
    lag=lambda hrs:(lambda k,f:W.shift(k)*(1-f)+W.shift(k+1)*f)(int(hrs//24),hrs%24/24)
    now=W; h=h.assign(up=up.reindex(d).values)
    for hrs in (6,12,18,24,36):
        L=lag(hrs)-now; o=np.array([L.at[a,s] if s in L.columns and a in L.index else np.nan for a,s in zip(d,h.s)]); h[f"o{hrs}"]=np.abs(mark(h.r+o)-mark(h.r)); h[f"r{hrs}"]=h.r+o
    h["near"]=np.abs(mark(h.er)-mark(h.r)); wet=h.up>=np.log10(1.25); hi=h.r>=np.log10(2.5)
    def row(x): g=x.groupby("s").mean(numeric_only=True); return pd.Series({**{f"{k} h old":g[f"o{k}"].mean() for k in (6,12,18,24,36)},"by gauges near":g.near.mean(),"days":len(x),"gauges":len(g)})
    def miss(x): return pd.Series({**{f"{k} h old":100*(x[f"r{k}"]<np.log10(2)).mean() for k in (6,12,18,24,36)},"by gauges near":100*(x.er<np.log10(2)).mean(),"days":len(x),"gauges":x.s.nunique()})
    print(m); print(pd.DataFrame({"marks off, all days":row(h),"days the creeks rise by a quarter":row(h[wet]),"other days":row(h[~wet]),"high water not seen, of 100":miss(h[hi]),"... on rising days":miss(h[hi&wet])}).T.round(1).to_string())
J=json.load(open("../live-score/t4out/iv.json")); R=[]
for t in J["value"]["timeSeries"]:
    s=pd.Series({pd.Timestamp(x["dateTime"]).tz_convert("UTC"):float(x["value"]) for x in t["values"][0]["value"] if float(x["value"])>0}); s=np.log10(s).resample("15min").mean(); D=s.resample("D").mean(); sm=D.copy(); sm.index=sm.index+pd.Timedelta(hours=12); sm=sm.reindex(s.index.union(sm.index)).interpolate("time").reindex(s.index)
    for hrs in (6,12,24,36): k=hrs*4; e=(s.shift(k)-s).abs(); R.append((t["sourceInfo"]["siteCode"][0]["value"],hrs,10**e.quantile(.5),10**e.quantile(.9),10**e.max()))
print("three days with a storm, 15-minute readings: factor between the old reading and now (middle, 90 of 100, most)"); print(pd.DataFrame(R,columns="site hours mid p90 most".split()).pivot(index="site",columns="hours",values=["mid","p90"]).round(2).to_string())
