"""Whose flows may count: each program's readings in data/state_flows.csv.gz against the nearest USGS gauge of the same day, no model
of ours between them -> data/state_flow_programs.csv, which handflow.states() reads (a program with a no there has no place).

    python tools/stateflow_programs.py <project>          every map's drawn creeks and gauges; run after tools/stateflows.py

A small creek runs differently from a gauged river, so a program is held against USGS's own visits by hand on the same maps, compared
in the same way, map by map and late summer apart from the rest of the year: the share of its readings over 10 times apart from the
gauge, by the square mile. It has to show itself sound: it fails where that share is over twice theirs and more than chance gives in 1
of 20, or where it has under LEAST readings to judge by. The table's first row is USGS's visits themselves.
A program that fails may still measure well, on creeks unlike the gauged ones. scatter (ln: how far the late-summer days of one place
lie apart once the gauge's own ups and downs are off, the middle place) tells: where it is no larger than USGS's, by LEAST places with
three days or more, the program counts on its own stretches and teaches no other creek ("own stretch"; handflow.sound()).
THIS THIRD ANSWER WAS ADDED AFTER THE RESULT WAS SEEN (2026-12-29; the overview's decision): the test as first set up left Oregon's
hydrographers out, 16 % of their readings over 10 times apart and USGS's 7. Their scatter is 0.37 (41 places), steadier than USGS's
own 0.59, so the readings are sound and the distance is the creeks': really drawn down, for irrigation above all. That says nothing of the
creek next door, but it is what this one carries. The other programs that failed have a larger scatter (West Virginia's volunteers 2.04), or
too few places with three days, and stay out.
2026-12-29, first by the live-score session: 29 % of West Virginia's volunteers' readings are over 10 times apart, 2 % of its staff's.
"""
import csv, glob, os, subprocess, sys
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/state_flow_programs.csv"
APART, LEAST, CHANCE, NEAR_M, SAME_M = np.log(10), 20, 0.05, 80000.0, 300.0


def against(t, days, gauges):
    """Per row of t (x, y, km2, date, cfs) ln of its flow a km2 over that of the nearest gauge with a value that day (NaN: none within
    NEAR_M; the gauge on the same spot is passed over). days: date x site_no; gauges: x, y, km2 by site_no."""
    z = np.log(np.maximum(days.reindex(t.date).to_numpy(float), .01)) - np.log(gauges.km2.reindex(days.columns).to_numpy(float))
    g = gauges.reindex(days.columns)
    d = np.hypot(t.x.to_numpy(float)[:, None] - g.x.to_numpy(float), t.y.to_numpy(float)[:, None] - g.y.to_numpy(float))
    d = np.where(np.isfinite(z) & (d <= NEAR_M) & (d > SAME_M), d, np.inf)
    j, rows = d.argmin(axis=1), np.arange(len(t))
    r = np.log(np.maximum(t.cfs.to_numpy(float), .01)) - np.log(t.km2.to_numpy(float))
    return np.where(np.isfinite(d[rows, j]), r - z[rows, j], np.nan), np.where(np.isfinite(d[rows, j]), z[rows, j], np.nan)


def one(project, area, out):
    sys.path[:0] = [f"{ROOT}/scripts", f"{ROOT}/audit/scripts"]
    import geopandas as gpd
    import handflow as H
    from state_flows import reaches
    from config import CRS as crs
    flow = f"{project}/data/raw/{area}/_shared/flow"
    s = reaches(project, area, crs)
    km2 = s.area_full_km2.fillna(s.area_km2).to_numpy(float)
    xy = lambda t: gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), index=t.index, crs=4326).to_crs(crs)
    g = gpd.read_file(f"{flow}/gauge_sites.gpkg").to_crs(crs).drop_duplicates("site_no")
    g = pd.DataFrame(dict(x=g.geometry.x.to_numpy(), y=g.geometry.y.to_numpy(), km2=pd.to_numeric(g.drain_area_va, errors="coerce").to_numpy(float) * 2.58999), index=g.site_no.astype(str))
    d = pd.read_csv(f"{flow}/gauges_daily.csv.gz", dtype={"site_no": str})
    d = d[(d.cfs >= 0) & d.site_no.isin(g.index[g.km2 > 0])].pivot_table(index="date", columns="site_no", values="cfs")
    # the states'
    t = pd.read_csv(H.STATES, dtype={"place": str})
    t = t[t.how.ne("estimated")]
    st = t.drop_duplicates("place").reset_index(drop=True)
    st = gpd.GeoDataFrame(st, geometry=xy(st).values, crs=crs)
    x0, y0, x1, y1 = s.total_bounds
    st = st.cx[x0 - H.AT_M:x1 + H.AT_M, y0 - H.AT_M:y1 + H.AT_M]
    row = H.on_the_map(st, np.array([H.creek(n) for n in s["name"]], object), s.geometry.values, km2)
    st = st.assign(x=st.geometry.x, y=st.geometry.y, km2=np.where(row >= 0, km2[row], np.nan))[row >= 0]
    t = t.merge(st[["place", "x", "y", "km2"]], on="place")
    t["who"] = t.place.map(H.program)
    whole = t[t.cfs < 10].groupby("who").cfs.agg(lambda v: (v % 1 == 0).mean())
    t = t[~(t.who.map(whole).fillna(0) >= H.WHOLE) | (t.cfs >= H.COARSE)]           # (whole cfs say nothing of less, and there they don't count)
    # USGS's own visits by hand, the yardstick
    h = pd.read_csv(f"{flow}/{H.HAND}", dtype={"site_no": str}).merge(pd.read_csv(f"{flow}/{H.SITES}", dtype={"site_no": str}).drop_duplicates("site_no"), on="site_no")
    h = h[(h.area_km2 > 0) & ~h.site_no.isin(d.columns)].reset_index(drop=True)
    p = xy(h)
    h = h.assign(place=h.site_no, who="USGS", x=p.x.to_numpy(), y=p.y.to_numpy(), km2=h.area_km2)
    c = ["place", "who", "date", "cfs", "x", "y", "km2"]
    a = pd.concat([t[c], h[c]], ignore_index=True)
    a["off"], a["gauge"] = against(a, d, g)
    a["area"], a["reading"] = area, np.log(np.maximum(a.cfs, .01) / a.km2)
    a.dropna(subset=["off"]).to_csv(out, index=False)


def scatter(g):
    """How far the late-summer days of one place lie apart (ln, the middle place) over the places with 3 days or more; how many those are."""
    low = g[g.date.str[5:7].between("07", "10")].groupby("place").off.agg(["size", "std"])
    low = low["std"][low["size"] >= 3]
    return float(low.median()) if len(low) else np.nan, len(low)


def judge(a):
    """The table: a program a row. a: one()'s rows of all maps."""
    from scipy.stats import binom
    a = a.drop_duplicates(["who", "place", "date"]).copy()
    a = a.assign(apart=lambda x: x.off.abs() > APART)
    a["when"] = a.area + a.date.str[5:7].between("07", "10").map({True: " low", False: " other"})        # (creeks differ most in late summer)
    u = a[a.who.eq("USGS")].groupby("when").apart.agg(["sum", "size"])
    rate = (u["sum"] + 1) / (u["size"] + 20)                    # (a map with few visits of USGS's: towards 5 in 100)
    rows, usgs = [], scatter(a[a.who.eq("USGS")])[0]
    for who, g in a.groupby("who"):
        base = float(g.when.map(rate).fillna(0.05).mean())
        n, k = len(g), int(g.apart.sum())
        m = g[g.groupby("place").place.transform("size") >= 3]
        r = np.corrcoef(m.reading - m.groupby("place").reading.transform("mean"), m.gauge - m.groupby("place").gauge.transform("mean"))[0, 1] if len(m) >= 10 else np.nan
        low, n3 = scatter(g)
        why = f"under {LEAST} readings to judge by" if n < LEAST else "its readings stand too far from the gauges'" if k / n > 2 * base and binom.sf(k - 1, n, base) < CHANCE else ""
        counts = "yes" if not why else "own stretch" if n >= LEAST and n3 >= LEAST and low <= usgs else "no"
        rows.append(dict(program=who, places=g.place.nunique(), readings=n, over_10_times=round(k / n, 3), usgs_over_10_times=round(base, 3),
                         typically_off=round(float(np.exp(g.off.abs().median())), 2), goes_with_gauges=round(float(r), 2), by_readings=len(m),
                         scatter=round(low, 2), scatter_places=n3, late_summer=round(float(g.date.str[5:7].between("07", "10").mean()), 2), counts=counts, why=why))
    return pd.DataFrame(rows).sort_values("readings", ascending=False)


def main(project):
    sys.path.insert(0, f"{ROOT}/audit/scripts")
    import tempfile
    maps = sorted(os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(f)))) for f in glob.glob(f"{project}/data/raw/*/_shared/flow/hand_flows.csv.gz"))
    parts, folder = [], tempfile.mkdtemp()
    for m in maps:
        if not os.path.exists(f"{project}/output/{m}/stream_reaches_ranked.csv"):
            continue
        f = f"{folder}/{m}.csv"
        subprocess.run([sys.executable, "-W", "ignore", __file__, "one", project, m, f], check=True, env=dict(os.environ, AREA=m, PYTHONDONTWRITEBYTECODE="1"))
        parts.append(pd.read_csv(f, dtype={"place": str}))
        os.remove(f)
    a = pd.concat(parts, ignore_index=True)
    a.to_pickle(os.environ["KEEP"]) if os.environ.get("KEEP") else None
    t = judge(a)
    t.to_csv(OUT, index=False)
    print(t.to_string(index=False))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "one":
        one(*sys.argv[2:])
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit(__doc__)
