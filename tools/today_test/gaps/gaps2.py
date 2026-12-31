"""the page's own answer on every stretch on 24 days of a real year (8th and 23rd), gauges iced over left out where their record says so half the time or more -> out/gaps_<tag>.npz.  gaps.py <site> <map> <tag> [year]"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin")
from page import *
js_ = None
site, m, tag = sys.argv[1:4]
q = pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz", dtype={"site_no": str}, parse_dates=["date"]); q = q[q.date >= "2025-01-01"]
w = q.pivot_table(index="date", columns="site_no", values="cfs").asfreq("D"); last = w.index[-1]
days = []
for mo in range(1, 13):
    for a in (8, 23):
        t = pd.Timestamp(2026, mo, a); t = t if t <= last - pd.Timedelta(days=2) else pd.Timestamp(2025, mo, a); r, y = w.loc[t], w.loc[t - pd.Timedelta(days=1)]
        days.append(dict(day=str(t.date()), flow={s: [float(r[s]), 0, 0, None if np.isnan(y[s]) else float(y[s])] for s in w if np.isfinite(r[s])}))
print(m, "record to", last.date(), [d["day"] for d in days][:3], "...", [len(d["flow"]) for d in days])
JS = """days=>{const C=troutToday.core,X=C.X,T=(window.LBL||MAP3D.lbl).cal,iceOf=g=>{let b=null,e=.02;T.gauges.forEach(q=>{const d=Math.hypot(q[1]-g.y,q[2]-g.x);if(d<e&&Math.abs(q[0]-g.a)<.15){e=d;b=q}});return b&&b[5]};
 const ice=new Map(X.g.map(g=>[g.s,iceOf(g)])),out=[],info=[];
 days.forEach((d,h)=>{const f={};for(const s in d.flow){const i=ice.get(s);f[s]=i&&i[h]>=.5?[d.flow[s][0],0,1,d.flow[s][3]]:d.flow[s]}
  C.digest({day:d.day,t:0,flow:f,temp:{},now:{},wx:null,err:[]}); info.push([d.day,C.L.rows.length,C.L.iced.filter(a=>a[1]).length]);
  const a=[],r=[],u=[],n=[];for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R){a.push(0);r.push(-1);u.push(-1);n.push(-1);continue}const V=C.riverOf(R),HW=q=>q.hw===undefined?q.hi:q.hw,wd=V&&(HW(V.R)<.92||(V.R.rise>.15&&V.R.pc>60)),wv=V&&!R.unk&&(V.R.hw===undefined?wd:wd&&(troutCal.core.lin(X.P.high,V.R.ratio)<.92||V.R.rise>.15));
   a.push(wv?1:R.src==='here'?2:R.src==='river'?3:R.src==='near'?(R.site?5:4):R.held?(!X.rv.get(i)&&!R.site?6:X.rv.get(i)&&X.rv.get(i)[2]&&V?7:8):9);r.push(Math.round(R.rating));u.push(Math.round(C.usualRate(i,h)));n.push(R.N.live?Math.round(R.N.mi):-1)}
  out.push([a.join(''),r,u,n]);});return {out,info,held:Array.from({length:X.n},(_,i)=>X.f[i]%8>>2)}}"""
with page(site, m, "as", today=True, js=js_) as g:
    G = g.evaluate(JS, days); print("natural gauges reading / iced:", [(a[5:], b, c) for a, b, c in G["info"]])
A = np.array([[int(c) for c in o[0]] for o in G["out"]], "int8"); np.savez_compressed(f"{H}/out/gaps_{tag}.npz", a=A, r=np.array([o[1] for o in G["out"]], "int16"), u=np.array([o[2] for o in G["out"]], "int16"), n=np.array([o[3] for o in G["out"]], "int16"), held=np.array(G["held"], "int8"), day=np.array([d["day"] for d in days]))
