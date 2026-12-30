"""May the card of a brook under 1 sq mi, on a map that knows no flow in cfs, say less than "wading is dangerous" in high water (map_today.js
tiny())? At every gauge on such a brook, from the days' flow at the gauges near it alone (nearest first, up to 4 within 80 miles) and the map's mean
flow: how often the milder words would have stood, and how often the brook was over the danger line (todaylive PAR.wade) then.

    python small_brooks.py <data/raw> <gauges.csv: site_no, q_ann_cfs (the map's mean flow, cfs), area (sq km)> [peaks.csv: s, date, peak]

peaks: USGS's yearly peaks (nwis/peak), for what a day's mean hides. Dec 30, 2026, 31 brooks, 31,000 high days, 93 yearly peaks over the line: milder
words on 20 of 100 high days, on none of those peaks, never with the day's mean over the line. With a margin of 6 instead of 10, 7 of 87 peaks had them;
with June to September in, one more (Englesby Brook, Vermont's only one: a cloudburst the gauges near didn't see). Margin and season were chosen on these
same brooks, 26 of them in the West and none near Jackson: a peak like that can still come."""
import os, re, sys
import geopandas as gpd, numpy as np, pandas as pd
js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts", "map_today.js")).read()
AMAX, MARGIN, LEAST, FLOOD, H0, H1 = (float(v) for v in re.search(r"const SMALL = \[([^\]]+)\]", js).group(1).split(","))
line = lambda sq: 30 * sq ** .37
HIGH, BIG = ([2, 3, 5, 8, 15], [1, .8, .5, .25, .1]), ([2.2, 3.5, 5, 10], [1, .65, .4, .15])          # todaylive PAR high, big
at = lambda c, v: np.interp(np.log10(np.maximum(v, 1e-3)), np.log10(c[0]), c[1])
raw, Q = sys.argv[1], pd.read_csv(sys.argv[2], dtype={"site_no": str}, low_memory=False)
Q["site_no"] = Q.site_no.str.zfill(8)
Q = Q.drop_duplicates("site_no").set_index("site_no")
out, seen = [], set()
for area in sorted(os.listdir(raw)):
    d = f"{raw}/{area}/_shared/flow"
    if not os.path.exists(f"{d}/gauge_sites.gpkg"):
        continue
    s = gpd.read_file(f"{d}/gauge_sites.gpkg").drop_duplicates("site_no").set_index("site_no")
    small = [x for x in s.index[s.drain_area_va.between(.01, AMAX, inclusive="left")] if x not in seen]
    if not small:
        continue
    g = pd.concat([pd.read_csv(f"{d}/{f}", low_memory=False) for f in ("gauges_daily.csv.gz", "short_daily.csv.gz") if os.path.exists(f"{d}/{f}")])
    g["site_no"], g["cfs"] = g.site_no.astype(str).str.zfill(8), pd.to_numeric(g.cfs, errors="coerce")
    w = g[g.cfs >= 0].drop_duplicates(["site_no", "date"]).pivot(index="date", columns="site_no", values="cfs")
    w.index = pd.to_datetime(w.index)
    w = w[[c for c in w if c in s.index]]
    typ = w[w > 0].median()
    w, typ = w.loc[:, typ > 0], typ[typ > 0]
    usual = w.groupby((w.index.month - 1) * 2 + (w.index.day > 15)).transform("median")
    Y, U = np.log10((w / typ).clip(lower=1e-3)), np.log10((w / np.maximum(usual, .02 * typ.reindex(w.columns).values)).clip(lower=1e-3))
    for x in small:
        if x not in w or w[x].notna().sum() < 365 or (w[x].dropna() > 0).mean() < .5:
            continue
        seen.add(x)
        far = np.hypot((s.geometry.x - s.geometry.x[x]) * np.cos(np.radians(s.geometry.y[x])), s.geometry.y - s.geometry.y[x]) * 69
        o = far[[c for c in w if c != x]].sort_values()
        o = o[o < 80].index[:12]
        have = Y[o].notna() & (Y[o].notna().cumsum(axis=1) <= 4)
        big, r = 10 ** Y[o].where(have).mean(axis=1), 10 ** U[o].where(have).mean(axis=1)
        a = s.drain_area_va[x]          # (a gauge the map has no flow for: 0.7 of the brook's own mean, a map that is too low)
        sq, mean = (Q.area[x] * .386102, Q.q_ann_cfs[x]) if x in Q.index and Q.q_ann_cfs[x] > 0 else (a, .7 * w[x].mean())
        t = pd.DataFrame(dict(s=x, date=w.index, q=w[x].values, a=a, sq=sq, big=big.values, hi=np.minimum(at(HIGH, r), at(BIG, big))))[(have.sum(axis=1) >= 2).values & w[x].notna().values]
        half = 2 * (t.date.dt.month - 1) + (t.date.dt.day > 15)
        t["any"] = (sq < AMAX) & (t.big < FLOOD) & (MARGIN * max(mean, LEAST * sq) * t.big < line(sq))
        t["mild"] = t["any"] & ~half.between(H0, H1 - 1)
        out.append(t[t.hi < .92])
R = pd.concat(out)
Z = R[R.mild]
print(f"{R.s.nunique()} brooks under {AMAX:g} sq mi, {len(R):,} days on which the card says high water; milder words on {100 * R.mild.mean():.0f} % ({Z.s.nunique()} brooks)")
print(f"... then over 30 cfs {100 * (Z.q >= 30).mean():.3f} %, over the danger line {100 * (Z.q >= line(Z.a)).mean():.3f} %, twice the day's mean over it {100 * (2 * Z.q >= line(Z.a)).mean():.3f} %")
if len(sys.argv) > 3:
    p = pd.read_csv(sys.argv[3], dtype={"s": str}, parse_dates=["date"]).merge(R, on=["s", "date"])
    p = p[p.peak >= line(p.a)]
    print(f"yearly peaks over the line on such days: {len(p)}, with the strong words {int((~p.mild).sum())}, with the milder ones {int(p.mild.sum())} (if summer had them too: {int(p['any'].sum())})")
    print("... the brooks:", p.groupby("s").agg(peaks=("peak", "size"), mild=("mild", "sum")).join(R.groupby("s").a.first()).to_dict("index"))
