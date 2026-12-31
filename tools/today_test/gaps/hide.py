"""each gauge hidden in turn on 400 past days, estimated by the page's own code from the others -> out/hide_<tag>.pkl (day, gauge, real and estimated standing).
hide.py <site> <map> <tag> [targets=nat|reg|all] [silent=site,site] [ice=1: gauges iced that half-month don't speak] [months=12,1,2,3]     FIX=... in the environment"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin")
from page import *
import fix
site, m, tag = sys.argv[1:4]; A = dict(a.split("=") for a in sys.argv[4:]); fix.js(open(f"{H}/online/{m}/stream_map.html").read())
q = pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz", dtype={"site_no": str}, parse_dates=["date"])
w = q[q.date >= "2019-12-30"].pivot_table(index="date", columns="site_no", values="cfs").asfreq("D"); N = int(A.get("n", 400))
pick = sorted(np.random.default_rng(3).choice(np.arange(5, len(w) - 30), N, replace=False)); mo = [int(x) for x in A.get("months", "").split(",") if x]
days = [dict(day=str(w.index[i].date()), flow={s: [float(w.iloc[i][s]), 0, 0, None if np.isnan(w.iloc[i - 1][s]) else float(w.iloc[i - 1][s])] for s in w if np.isfinite(w.iloc[i][s])}) for i in pick if not mo or w.index[i].month in mo]
import re
def river(n): return re.sub(r"[^A-Z ]", "", re.split(r"\b(?:NEAR|NR|AT|BELOW|BL|ABOVE|AB|ABV|ON|@|BLW)\b", n.upper().replace("(STAUNTON)", ""))[0]).replace("  ", " ").strip()
st_ = pd.read_csv(f"{H}/out/gdays_{m}.csv", dtype=str).set_index("site_no").station_nm if A.get("river") else {}
A["riv"] = {k: river(v) for k, v in st_.items()} if A.get("river") else {}
JS = """([days,A])=>{const C=troutToday.core,X=C.X,T=(window.LBL||MAP3D.lbl).cal,out=[],[y0,x0,st,nx]=X.D.cell,sil=new Set((A.silent||'').split(',')),want=A.targets||'nat';
 const iceOf=g=>{let b=null,e=.02;T.gauges.forEach(q=>{const d=Math.hypot(q[1]-g.y,q[2]-g.x);if(d<e&&Math.abs(q[0]-g.a)<.15){e=d;b=q}});return b&&b[5]},ice=new Map(X.g.map(g=>[g.s,A.ice?iceOf(g):null]));
 for(const d of days){const mm=+d.day.slice(5,7),dd=+d.day.slice(8),h=2*(mm-1)+(dd>15?1:0),S={day:d.day,t:0,flow:d.flow,temp:{},now:{},wx:null,err:[]};C.digest(S);const own=new Map(C.L.own),shut=s=>{const i=ice.get(s);return !!i&&i[h]>=.5},f0={};
  for(const s in d.flow) if(!sil.has(s)&&!shut(s)) f0[s]=d.flow[s];
  for(const g of X.g){if(!own.has(g.s)||(want==='nat'?g.reg:want==='reg'?!g.reg:false))continue;const f=Object.assign({},f0);delete f[g.s];const rn=(A.riv||{})[g.s];if(rn)for(const s in f)if(A.riv[s]===rn)delete f[s];C.digest(Object.assign({},S,{flow:f}));
   const o=own.get(g.s),c=Math.floor((g.y-y0)/st)*nx+Math.floor((g.x-x0)/st),n=C.near(c,Math.round((g.a+2)/.08));out.push([d.day,g.s,g.a,g.reg,o.z,o.r,o.rise,n.live?n.z:0,n.live?n.r:0,n.live?n.rise:0,n.live?1:0,C.L.rows.length,shut(g.s)?1:0,n.mi??null])}}
 return {out,g:X.D.g,par:X.D.par,pc:X.D.pc}}"""
with page(site, m, "as", today=True, js=fix.js) as g: got = g.evaluate(JS, [days, A])
P, G, pc = got["par"], {a[0]: a for a in got["g"]}, got["pc"]; cal = json.load(open(f"{H}/packs/{m}_lbl.json"))["cal"]
d = pd.DataFrame(got["out"], columns="day s a reg z r rise ez er erise live n iced mi".split()); d["sq"] = 10 ** d.a * .386102; x = pd.to_datetime(d.day); hx = 2 * (x.dt.month - 1) + (x.dt.day - 8) / 15
def season(s, h):
    u = np.array(G[s][6]).reshape(24, len(pc))[:, pc.index(50)] / 100; i = int(np.floor(h)); return u[i % 24] * (1 - h + i) + u[(i + 1) % 24] * (h - i)
d["ly"] = [season(s, h) for s, h in zip(d.s, hx)]; L = lambda t, v: np.interp(v, [a for a, _ in t], [b for _, b in t]); nt = np.array([np.nan if v is None else v for v in cal["clarity"]["ntu"]], float)[((x.dt.month - 1) * 2 + (x.dt.day > 15)).values]
def mark(r, rise):
    low = L(P["low"], 10 ** (r + np.maximum(d.ly, 0) / 2 * (r < 0))); hi = np.minimum(L(P["high"], 10 ** r), L(P["big"], 10 ** (r + d.ly))); n = nt * 10 ** (np.where(r < 0, P["mud"][0], P["mud"][1]) * r + np.where(r > 0, P["mud"][2] * np.maximum(rise, 0), 0)); return low * hi * np.where(np.isnan(nt), 1, L(cal["clar"], n)) * 100
d["m"], d["e"], d["u"] = mark(d.r, d.rise), mark(d.er, d.erise), mark(d.r * 0, d.rise * 0); d["em"], d["um"] = (d.e - d.m).abs(), (d.u - d.m).abs(); d["away"] = d.z.abs() > .674
d["sea"] = x.dt.month.map({12: "Dec-Mar", 1: "Dec-Mar", 2: "Dec-Mar", 3: "Dec-Mar", 4: "Apr-Jun", 5: "Apr-Jun", 6: "Apr-Jun", 7: "Jul-Oct", 8: "Jul-Oct", 9: "Jul-Oct", 10: "Jul-Oct", 11: "Nov"}); d.to_pickle(f"{H}/out/hide_{tag}.pkl"); print(tag, len(d), "estimate off", round(d.em.mean(), 2), "usual off", round(d.um.mean(), 2))
