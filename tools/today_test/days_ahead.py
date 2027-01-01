"""How a creek's flow goes on over the next days, map by map -> data/today/days_ahead.json (todaylive.own_step() hands a map its own numbers).

    python days_ahead.py <raw data folder> <rain folder> [write]          e.g. /Users/mac/Fishing/data/raw  .../flow2/fm/rain

The page's sum (todaylive.PAR step: nine numbers, map_today.js ahead()) was fitted in the East. In the West creeks fed by snow and springs hardly change from day to
day, and "same as today" was nearer than that sum on six maps (Jackson's flow in three days: 32 % off, 10 % if left as it is; Dec 31, 2026). So each map is judged by its
own gauges, October 2019 to September 2024, each water year foretold from the other four, with the rain that fell:
  common  the nine numbers for all maps      same  as today      rain  same as today plus the rain (three numbers)      own  the map's own nine
Miss: mean |log10(said / measured)| of the flow over its usual, 1, 2 and 3 days ahead. A map leaves the common numbers only if another's miss is smaller on each day, by 10 % or
more on average, surely so (95 % of 2,000 draws of whole weeks) and no larger than that of "same". Of those that pass, the simplest within 3 % of the best. "rain" and
"own" need eight gauges. High water (the card's word), one, two and three days ahead: not more than one in a hundred fewer of its days
foretold than with the common numbers, and no more false alarms for each right one. A map that misses only this is marked open and keeps the common numbers until somebody decides.
A map's numbers go to its page only when they have held on 2026 as well, with forecast rain (CONFIRMED, by weather/steps.py): before a map gets its live score.
Jackson, Apr 15 to Nov 30, 2026 (every second day, 7 gauges): tomorrow 11.1 % off -> 4.8 %, in three days 29.0 -> 10.8 %.
JACKSON IS AN EXCEPTION, taken by the overview on Dec 31, 2026; the limit on false alarms is NOT met there. One to three days ahead together, false ones for each right one: 0.0862 against 0.0856
(50 for 580, against 45 for 526), until Aug 15 0.082 against 0.043, from Aug 17 on, not looked at before, 0.143 against 0.600. Taken all the same because of 620 days over the line it misses 40 instead
of 94 and the red word finds 494 instead of 448 of 530 (false 50, before 33), and all ten false ones for tomorrow stood at the line, the flow said 3 to 19 % above the one measured: a warning too many
there costs less than a missed one. It rests on 7 gauges, and in the second half 15 of the 16 high days for tomorrow are one river's (Fish Creek at Wilson).
Tried and left out: the melt in spring by the air's distance from its usual (no gain on eight maps).

Gauges: days_ahead_sites.csv, creeks and rivers without a dam above that holds ten days of their flow, with daily rain (PRISM at the gauge). Jackson's three on rivers of the flow
model's blind test are not in it. Nothing is asked of any service."""
import json, math, os, sys
from statistics import NormalDist
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
FIRST, LAST, FEW, GAIN, NEAR = "2019-10-01", "2024-09-30", 8, 0.10, 1.03
KINDS = ("common", "same", "rain", "own")
SAME = [1, 0, 0, 0, 0, 0, 0, 0, 0]
CONFIRMED = {"jackson": "Apr 15 to Nov 30, 2026"}          # the maps whose numbers held on days after 2024 too, with the rain as it was forecast (weather/run.py, steps.py)
# a map that goes by its own numbers although it misses a limit: who took it, when, and by how much (in the data file too; see above)
EXCEPTION = {"jackson": "the overview, Dec 31, 2026: misses the limit on false alarms (2026: 0.0862 for each right one, 0.0856 with the common numbers), finds 580 instead of 526 of 620 high-water days; 7 gauges"}
lin = lambda t, v: np.interp(v, [a for a, _ in t], [b for _, b in t])


def terms(kind, r, p1, p0, warm):                       # the sum of map_today.js ahead(), or its rain alone
    p5 = np.maximum(p1 - 0.5, 0)
    return np.column_stack([p1, p5, p0] if kind == "rain" else [r, np.maximum(r, 0), p1, p5, p1 * r, p1 * warm, p0, p0 * r, np.ones(len(r))])


def fit(kind, x):                                       # -> nine numbers
    if kind == "same":
        return np.array(SAME, float)
    a = terms(kind, x.r0.values, x.p1.values, x.p0.values, x.warm.values)
    b = np.linalg.lstsq(a, (x.r1 - x.r0 if kind == "rain" else x.r1).values, rcond=None)[0]
    return np.array([1, 0, b[0], b[1], 0, 0, b[2], 0, 0]) if kind == "rain" else b


def ahead(step, x):                                     # one, two, three days on
    r, out = x.r0.values, []
    for i in (1, 2, 3):
        r = terms("own", r, x[f"p{i}"].values, x[f"p{i - 1}"].values, x.warm.values) @ np.asarray(step, float)
        out.append(r)
    return np.column_stack(out)


def table(daily, rain_of, usual, pcs):
    """a row a gauge and day: its standing (log10 of the flow over the usual of the date) that day and the three after, the rain of the same days"""
    z_of, i50, X = np.array([NormalDist().inv_cdf(p / 100) for p in pcs]), pcs.index(50), []
    for s, g in daily[daily.date.between(FIRST, LAST)].groupby("site_no"):
        rain = rain_of(s)
        if s not in usual or len(g) < 1095 or rain is None:
            continue
        yr, q = usual[s]
        r = pd.Series(np.log10(np.maximum(g.cfs.values, .01)), pd.to_datetime(g.date)).asfreq("D")
        x = 2 * (r.index.month - 1) + (r.index.day - 8) / 15
        i = np.floor(x).astype(int)
        f = (x - i).to_numpy()[:, None]
        qq = q[i % 24] * (1 - f) + q[(i + 1) % 24] * f
        z = np.array([np.interp(v, k + np.arange(len(pcs)) * 1e-5, z_of) if np.isfinite(v) else np.nan for v, k in zip(r.values, qq)])
        h = r.index.month * 2 - 2 + (r.index.day > 15)
        rr, ly, zz = (pd.Series(v, r.index) for v in (r.values - qq[:, i50], qq[:, i50] - yr, z))
        e = dict(s=s, d=r.index, warm=((h >= 10) & (h <= 19)).astype(float))
        for k in range(4):
            e.update({f"r{k}": rr.shift(-k).values, f"p{k}": rain.shift(-k).reindex(r.index).values, f"l{k}": ly.shift(-k).values, f"z{k}": zz.shift(-k).values})
        X.append(pd.DataFrame(e).dropna())
    return pd.concat(X, ignore_index=True) if X else None


def prism(folder, s):                                   # its day ends at 12 UTC: 17 hours of a calendar day come with the next one's number. Rain alone: none at a day's mean of 34 F or less
    p = f"{folder}/{s}.csv"
    if not os.path.exists(p):
        return None
    d = pd.read_csv(p, parse_dates=["date"]).set_index("date")
    r, t = pd.to_numeric(d["in"], errors="coerce"), pd.to_numeric(d["f"], errors="coerce")
    r[r < 0], t[t < -90] = np.nan, np.nan
    return ((17 * r.shift(-1) + 7 * r) / 24).where(t > 34, 0).clip(upper=3)


def high(par, r, rise, z, ly):                          # the card's word for high water (map_today.js wade)
    hw = np.minimum(lin(par["high"], 10 ** r), lin(par["big"], 10 ** (r + ly)))
    return (hw < 0.92) | ((rise > 0.15) & (50 * (1 + np.vectorize(math.erf)(z / 2 ** .5)) > 60))


def judge(x, par):
    """-> dict(pick, open, step, gauges, miss, water): water a kind [[of 100 days of high water said, false alarms a right one] for 1, 2, 3 days ahead]"""
    n, wy = x.s.nunique(), (x.d + pd.Timedelta(days=92)).dt.year.values
    said = {"common": ahead(par["step"], x), "same": ahead(SAME, x)}
    for k in ("rain", "own") if n >= FEW else ():
        said[k] = np.zeros((len(x), 3))
        for y in np.unique(wy):
            said[k][wy == y] = ahead(fit(k, x[wy != y]), x[wy == y])
    real, r0 = x[["r1", "r2", "r3"]].values, x.r0.values[:, None]
    ly, rise = x[["l1", "l2", "l3"]].values, lambda v: np.diff(np.column_stack([r0, v]), axis=1)
    was = high(par, real, rise(real), x[["z1", "z2", "z3"]].values, ly)
    miss = {k: np.abs(v - real) for k, v in said.items()}
    weeks, w = np.unique(x.d.dt.strftime("%G-%V").values, return_inverse=True)
    c, draws = np.bincount(w), np.random.default_rng(1).integers(0, len(weeks), (2000, len(weeks)))
    good, water = {}, {}
    for k, v in said.items():
        t = high(par, v, rise(v), np.clip(x.z0.values[:, None] + 2.7 * (v - r0), -3, 3), ly)
        water[k] = [[100 * (t & was)[:, j].sum() / max(was[:, j].sum(), 1), (t & ~was)[:, j].sum() / max((t & was)[:, j].sum(), 1)] for j in range(3)]
        g = (miss["common"] - miss[k]).mean(1)
        lo = np.percentile(np.bincount(w, g, len(weeks))[draws].sum(1) / c[draws].sum(1), 2.5)
        good[k] = k != "common" and g.mean() >= GAIN * miss["common"].mean() and lo > 0 and (miss[k].mean(0) < miss["common"].mean(0)).all() and miss[k].mean() <= miss["same"].mean() + 1e-12
    ok = [k for k in KINDS if good.get(k)]
    pick = next((k for k in ok if miss[k].mean() <= NEAR * min(miss[q].mean() for q in ok)), "common")
    open_ = any(a < b - 1 or f > e for (a, f), (b, e) in zip(water[pick], water["common"]))
    step = par["step"] if pick == "common" else [round(float(v), 3) for v in fit(pick, x)]
    return dict(pick=pick, open=bool(open_), step=step, gauges=n, miss={k: [round(float(100 * (10 ** a - 1)), 1) for a in v.mean(0)] for k, v in miss.items()}, water={k: np.round(v, 2).tolist() for k, v in water.items()})


def main(raw, folder, write=False):
    sys.path.insert(0, f"{ROOT}/scripts")
    os.environ.setdefault("AREA", "lexington_va")
    import todaylive
    sites, out = pd.read_csv(f"{HERE}/days_ahead_sites.csv", dtype=str), {}
    for m, g in sites.groupby("map"):
        q = pd.read_csv(f"{raw}/{m}/_shared/flow/gauges_daily.csv.gz", dtype={"site_no": str})
        q = q[q.site_no.isin(g.site_no) & q.cfs.notna()]
        x = table(q, lambda s: prism(folder, s), todaylive.usual_flow(q, set(g.site_no)), list(todaylive.PC))
        out[m] = o = judge(x, todaylive.PAR)
        print(f"{m:14s} {o['gauges']:3d} gauges | miss in % 1/2/3 days: " + ", ".join(f"{k} {'/'.join(map(str, v))}" for k, v in o["miss"].items()) + f" | => {o['pick']}{' (high water: open)' if o['open'] else ''}")
        print("                high water said of 100, false a right one, 1 and 3 days: " + ", ".join(f"{k} {v[0][0]:.1f} {v[0][1]:.2f}, {v[2][0]:.1f} {v[2][1]:.2f}" for k, v in o["water"].items()))
    if write:
        text = lambda d: "{\n" + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in d.items()) + "\n}\n"
        open(f"{ROOT}/data/today/days_ahead.json", "w").write(text({m: dict(kind=o["pick"], step=o["step"], gauges=o["gauges"], miss=o["miss"][o["pick"]], miss_common=o["miss"]["common"], **(dict(open=1) if o["open"] else {}), **(dict(confirmed=CONFIRMED[m]) if m in CONFIRMED else {}), **(dict(exception=EXCEPTION[m]) if m in EXCEPTION else {}))
                                                                   for m, o in out.items() if o["pick"] != "common"}))
    return out


if __name__ == "__main__":
    main(*sys.argv[1:3], write="write" in sys.argv[3:])
