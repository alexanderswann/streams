"""How far off is the "Today" flow at a creek without a gauge? Hides each gauge in turn on past days and lets the page's own
code (map_today.js, in a headless browser) estimate it from the others; prints the errors for very low, low, usual, high and
blown-out days, for all gauges and by drainage, beside the error of just taking the usual for the date.

    python hide_gauges.py <area> <address of its 2D page> <flow folder> <calendar.json> [days, default 110]

    e.g. lexington_va http://127.0.0.1:8000/lexington_va/stream_map.html \
         /Users/mac/Fishing/data/raw/lexington_va/_shared/flow /Users/mac/Fishing/output/lexington_va/calendar.json

The page must have its today_data.js beside it. Nothing is asked of USGS or Open-Meteo (both are blocked here): the days
come from the gauges' daily means since 2020 in the flow folder. Gauges below dams are left out, as on the map. Needs
playwright (the miniconda python has it), numpy, pandas. About a minute."""
import json, os, re, sys, urllib.request
import numpy as np, pandas as pd
from statistics import NormalDist
from playwright.sync_api import sync_playwright
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "test_site"))
import stored  # noqa: E402  (no check asks the live services)

area, url, flow, cal = sys.argv[1:5]
N = int(sys.argv[5]) if len(sys.argv) > 5 else 110
Z = NormalDist()
cdf = np.vectorize(Z.cdf)

q = pd.read_csv(f"{flow}/gauges_daily.csv.gz", dtype={"site_no": str}, parse_dates=["date"])
w = q[q.date >= "2019-12-30"].pivot_table(index="date", columns="site_no", values="cfs").asfreq("D")
pick = sorted(np.random.default_rng(3).choice(np.arange(5, len(w) - 30), N, replace=False))
days = [dict(day=str(w.index[i].date()), flow={s: [float(w.iloc[i][s]), 0, 0, None if np.isnan(w.iloc[i - 1][s]) else float(w.iloc[i - 1][s])]
                                               for s in w if np.isfinite(w.iloc[i][s])}) for i in pick]
JS = """days => { const C = troutToday.core, X = C.X, out = [], [y0, x0, st, nx] = X.D.cell;
  for (const d of days) {
    const S = {day: d.day, t: 0, flow: d.flow, temp: {}, now: {}, wx: null, err: []};
    C.digest(S);
    const own = new Map(C.L.own);
    for (const g of X.g) {
      if (g.reg || !own.has(g.s)) continue;
      const f = Object.assign({}, d.flow);
      delete f[g.s];
      C.digest(Object.assign({}, S, {flow: f}));
      const o = own.get(g.s), c = Math.floor((g.y - y0) / st) * nx + Math.floor((g.x - x0) / st), n = C.near(c, Math.round((g.a + 2) / 0.08));
      if (n.live) out.push([d.day, g.s, g.a, o.z, o.r, o.rise, n.z, n.r, n.rise, n.mi]);
    }
  }
  return {out, T: {g: X.D.g, par: X.D.par, pc: X.D.pc}}; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium", headless=True, args=["--use-angle=metal", "--ignore-gpu-blocklist", stored.ARG])
    g = b.new_page(viewport={"width": 900, "height": 700})
    for host in ("api.waterdata.usgs.gov", "waterservices.usgs.gov", "api.open-meteo.com", "archive-api.open-meteo.com"):
        g.route(f"**/{host}/**", lambda r: r.abort())
    g.goto(url + "#mode=fish&when=today", wait_until="domcontentloaded")
    g.wait_for_function("()=>window.troutToday&&troutToday.core.L&&troutToday.core.L.byDrain", timeout=60000)
    got = g.evaluate(JS, days)
    b.close()

P, G, pc = got["T"]["par"], {a[0]: a for a in got["T"]["g"]}, got["T"]["pc"]
cal = json.load(open(cal))
d = pd.DataFrame(got["out"], columns="day s a z r rise ez er erise mi".split())
d["sq"] = 10 ** d.a * .386102
x = pd.to_datetime(d.day)
hx = 2 * (x.dt.month - 1) + (x.dt.day - 8) / 15


def season(s, h):                    # the season's usual against the gauge's typical day of the year (log10)
    m = np.array(G[s][6]).reshape(24, len(pc))[:, pc.index(50)] / 100
    i = int(np.floor(h))
    return m[i % 24] * (1 - h + i) + m[(i + 1) % 24] * (h - i)


d["ly"] = [season(s, h) for s, h in zip(d.s, hx)]
L = lambda t, v: np.interp(v, [a for a, _ in t], [b for _, b in t])
ntu0 = np.array(cal["clarity"]["ntu"], float)[((x.dt.month - 1) * 2 + (x.dt.day > 15)).values]


def mark(r, rise):                   # rate()'s flow and clearness terms, 0-100
    low = L(P["low"], 10 ** (r + np.maximum(d.ly, 0) / 2 * (r < 0)))
    hi = np.minimum(L(P["high"], 10 ** r), L(P["big"], 10 ** (r + d.ly)))
    n = ntu0 * 10 ** (np.where(r < 0, P["mud"][0], P["mud"][1]) * r + np.where(r > 0, P["mud"][2] * np.maximum(rise, 0), 0))
    return low * hi * L(cal["clar"], n) * 100


d["m"], d["e"], d["u"] = mark(d.r, d.rise), mark(d.er, d.erise), mark(d.r * 0, d.rise * 0)
edge = [Z.inv_cdf(v) for v in (.10, .25, .75, .95)]
d["c"] = np.array(["1 very low <10%", "2 low 10-25%", "3 usual 25-75%", "4 high 75-95%", "5 blown out >95%"])[np.searchsorted(edge, d.z, side="right")]
d["off"], d["em"], d["um"] = (d.er - d.r).abs(), (d.e - d.m).abs(), (d.u - d.m).abs()


def table(t, name):
    row = lambda v: pd.Series({"cases": len(v), "flow off, %": 100 * (10 ** v.off.median() - 1), "mark, mean": v.m.mean(), "estimate off": v.em.mean(), "usual off": v.um.mean()})
    k = pd.DataFrame({**{c: row(v) for c, v in t.groupby("c")}, "all": row(t)}).T
    bad = t.m < 45
    print(f"\n{name}: {t.s.nunique()} gauges\n{k.round(1).to_string()}")
    print(f"poor-flow days (mark under 45): {bad.sum()}, called under 55: {100 * (t.e[bad] < 55).mean():.0f} % (by the usual {100 * (t.u[bad] < 55).mean():.0f} %); "
          f"good days (75+) called poor (under 45): {100 * (t.e[t.m >= 75] < 45).mean():.1f} %")


print(f"{area}: {len(days)} days, {len(d):,} hidden readings; nearest gauge {d.mi.median():.0f} mi (median); marks are 0-100 of flow and clearness")
table(d, "All")
for lo, hi, n in ((0, 30, "Under 30 sq mi"), (30, 100, "30-100 sq mi"), (100, 1e9, "100 sq mi or more")):
    if ((d.sq >= lo) & (d.sq < hi)).any():
        table(d[(d.sq >= lo) & (d.sq < hi)], n)
