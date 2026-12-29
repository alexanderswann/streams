"""Flows USGS measured by hand, and the short daily gauges: what they say of a creek's late-summer low flow.

The flow model's late-summer figure (05b_flow.py's dry_cfs) is tied to the gauges, which stand on bigger creeks. USGS has
also waded thousands of small ones with a current meter, a few visits each, and ran many gauges for under five years; the
project read neither until 2026-12-29.

  on_cards()  06_map.py: the low flow a card shows (low_cfs), corrected by what was measured, and the words for the place
              measured on the stretch (low_note). Off the gauged river lines the model read x2.4 high in the middle on the
              six maps where hidden places gain by the correction (gate()); a place measured by hand or gauged carries
              along its own river line. The class and the score don't read it
  fetch()     02b_download_flow.py: the measurements (field-measurements, discharge) at stream places in the map's boxes,
              and the daily values of the gauges with under 5 years of them, from the USGS Water Data API ->
              hand_flows.csv.gz (site_no, date, cfs), hand_sites.csv (site_no, name, lat, lon, area_km2),
              short_daily.csv.gz (site_no, date, cfs), beside the map's other flow inputs
"""
import os
import numpy as np, pandas as pd

HAND, SITES, SHORT = "hand_flows.csv.gz", "hand_sites.csv", "short_daily.csv.gz"


def _save(df, path):
    df.to_csv(path + ".tmp", index=False, **({"compression": "gzip"} if path.endswith(".gz") else {}))
    os.replace(path + ".tmp", path)


def fetch(items, boxes, inside, series, have, flow_dir, fresh=lambda p: False):
    """The three tables above. items(collection, **params): 02b's reader of the USGS Water Data API; boxes: the map's
    boxes in degrees; inside(lon, lat) -> bool array: on the map; series: 02b's daily discharge series (its
    time-series-metadata table); have: the gauges whose record 02b keeps."""
    import netfetch
    paths = [f"{flow_dir}/{n}" for n in (HAND, SITES, SHORT)]
    if all(fresh(p) for p in paths):
        return
    bb = [f"{w:.4f},{s:.4f},{e:.4f},{n:.4f}" for w, s, e, n in boxes]

    def load():
        rows = [f["properties"] for b in bb for f in items(
            "field-measurements", bbox=b, parameter_code="00060", skipGeometry="true", limit=10000,
            properties="monitoring_location_id,time,value,unit_of_measure")]
        q = pd.DataFrame(rows, columns=["monitoring_location_id", "time", "value", "unit_of_measure", "id"])
        q["cfs"] = pd.to_numeric(q.value, errors="coerce")
        q = q[q.unit_of_measure.eq("ft^3/s") & (q.cfs >= 0) & q.monitoring_location_id.str.startswith("USGS-")]
        q = pd.DataFrame({"site_no": q.monitoring_location_id.str.removeprefix("USGS-"), "date": q.time.str[:10],
                          "cfs": q.cfs}).drop_duplicates()                # (a visit in two boxes comes twice)
        short = sorted({s.removeprefix("USGS-") for s in series.monitoring_location_id if s.startswith("USGS-")} - set(have))
        ids = sorted(set(q.site_no) | set(short))
        ml = [f for i in range(0, len(ids), 40) for f in items(
            "monitoring-locations", id=",".join("USGS-" + s for s in ids[i:i + 40]), limit=1000,
            properties="monitoring_location_name,site_type_code,drainage_area")]
        s = pd.DataFrame([dict(site_no=f["id"].removeprefix("USGS-"), name=f["properties"].get("monitoring_location_name"),
                               lon=f["geometry"]["coordinates"][0], lat=f["geometry"]["coordinates"][1],
                               area_km2=f["properties"].get("drainage_area"), kind=f["properties"].get("site_type_code"))
                          for f in ml if f.get("geometry")], columns=["site_no", "name", "lon", "lat", "area_km2", "kind"])
        # (ST: a stream; ST-CA, ST-DCH, ST-TS: a canal, a ditch, a tidal stream, none of them a creek's own flow)
        s = s[s.kind.eq("ST")].drop_duplicates("site_no").sort_values("site_no")
        s = s[inside(s.lon.to_numpy(float), s.lat.to_numpy(float))] if len(s) else s
        s["area_km2"] = (pd.to_numeric(s.area_km2, errors="coerce") * 2.58999).round(3)
        on = set(s.site_no)
        short = [x for x in short if x in on]
        d = pd.DataFrame([x["properties"] for i in range(0, len(short), 20) for x in items(
            "daily", monitoring_location_id=",".join("USGS-" + x for x in short[i:i + 20]), parameter_code="00060",
            statistic_id="00003", properties="monitoring_location_id,time,value,time_series_id", skipGeometry="true",
            limit=50000)], columns=["monitoring_location_id", "time", "value", "time_series_id"])
        d["cfs"] = pd.to_numeric(d.value, errors="coerce")
        d = d.dropna(subset=["cfs"])
        n = d.groupby(["monitoring_location_id", "time_series_id"]).cfs.transform("size")
        d = d.assign(n=n).sort_values(["n", "time_series_id"], ascending=False, kind="stable").drop_duplicates(
            ["monitoring_location_id", "time"])            # a gauge with two series: the longer one's day first
        d = pd.DataFrame({"site_no": d.monitoring_location_id.str.removeprefix("USGS-"), "date": d.time.str[:10], "cfs": d.cfs})
        _save(q[q.site_no.isin(on)].sort_values(["site_no", "date"], kind="stable"), paths[0])
        _save(s[["site_no", "name", "lat", "lon", "area_km2"]].round({"lat": 6, "lon": 6}), paths[1])
        _save(d.sort_values(["site_no", "date"], kind="stable"), paths[2])
    netfetch.keep_old(paths, load, "USGS flows measured by hand")
    q, d = pd.read_csv(paths[0], dtype={"site_no": str}), pd.read_csv(paths[2], dtype={"site_no": str})
    print(f"flows USGS measured by hand: {len(q):,} at {q.site_no.nunique():,} places ({len(set(q.site_no) - set(have)):,} of "
          f"them no gauge of this map); short daily gauges: {d.site_no.nunique()}")


# ---- a place's usual late-summer low, from its visits ----
FIRST_YEAR = 2011           # the summers a card's "typical July-October" is read over (02b_download_flow.py)
MONTHS = (7, 10)
NEAR_KM, FAR_KM = 40.0, 97.0       # the gauges' weight falls to 1/e at 25 mi, and ends at 60 mi
MIN_GAUGES = 3
USUAL = 0.7                 # ln: a visit counts where the gauges around ran within x2 of their usual low that day
FLOOR = 0.01                # cfs: the least a meter reads; a visit that found no flow counts as this
KM_DEG = 111.2


def yearly_lows(daily):
    """Per gauge and summer the lowest July-October monthly mean (whole months, all four), as 05b_flow.py's figure is made."""
    d = daily[daily.date.dt.month.between(*MONTHS) & (daily.cfs >= 0)]
    m = d.groupby(["site_no", d.date.dt.year.rename("year"), d.date.dt.month.rename("month")]).cfs.agg(["mean", "size"])
    m = m[m["size"] >= 25]["mean"].groupby(level=["site_no", "year"]).agg(["min", "size"])
    return m[m["size"] == 4]["min"].unstack()


def usual_lows(yearly, min_years=5):
    """Per gauge its usual low (cfs), the median since FIRST_YEAR; a gauge without min_years summers since then: its own
    years' median, brought to today's summers by what the map's other gauges did from the one time to the other."""
    y = np.log(yearly.clip(lower=FLOOR))
    n = y.notna().sum(axis=1)
    y = y[n >= min_years]
    recent = [c for c in y.columns if c >= FIRST_YEAR]
    a, b = y.median(axis=1), pd.Series(0.0, index=y.columns)
    for _ in range(20):                 # year by year: how the whole map's gauges stood against their own middle
        b = y.sub(a, axis=0).median().fillna(0.0)
        a = y.sub(b, axis=1).median(axis=1)
    now = a + (np.median(b[recent]) if recent else 0.0)
    own = y[recent].median(axis=1).where(y[recent].notna().sum(axis=1) >= min_years) if recent else now * np.nan
    return np.exp(own.fillna(now))


class Index:
    """How low the creeks around a place ran on a day: the gauges' flow that day against their own usual low (ln)."""

    def __init__(self, daily, gauges):
        """daily: site_no, date (datetime), cfs; gauges: site_no, lat, lon"""
        low = usual_lows(yearly_lows(daily))
        low = low[low > 5 * FLOOR]
        d = daily[daily.site_no.isin(low.index) & daily.date.dt.month.between(*MONTHS) & (daily.cfs >= 0)]
        z = d.pivot_table(index="date", columns="site_no", values="cfs")
        z = np.log(z.clip(lower=FLOOR)) - np.log(low.reindex(z.columns))
        # a gauge whose summers do not go with the others' (a dam or a canal sets its flow) is no measure of the creeks'
        mid = z.median(axis=1)
        self.goes = z.corrwith(mid)
        z = z[self.goes[self.goes >= 0.6].index]
        g = gauges.drop_duplicates("site_no").set_index("site_no").reindex(z.columns)
        ok = g.lat.notna().to_numpy()
        self.z, self.g, self.low = z.loc[:, ok], g[ok], low

    def at(self, lat, lon, dates, but=()):
        """ln of the gauges' flow over their usual low around (lat, lon) on each of `dates` (NaN: too few gauges)."""
        z = self.z.reindex(pd.DatetimeIndex(dates)).to_numpy(float)
        km = np.hypot((self.g.lat.to_numpy(float) - lat) * KM_DEG,
                      (self.g.lon.to_numpy(float) - lon) * KM_DEG * np.cos(np.radians(lat)))
        w = np.where(km < FAR_KM, np.exp(-km / NEAR_KM), 0.0) * ~self.z.columns.isin(list(but))
        w = np.where(np.isfinite(z), w, 0.0)
        s = w.sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where((w > 0).sum(axis=1) >= MIN_GAUGES, (np.nan_to_num(z) * w).sum(axis=1) / s, np.nan)


# ---- the places of a map ----
CALIB = (0.10, 8.0, 26.0)   # ln, km2: day samples at the full gauges read this much under the gauge's own usual low below
                            # 3 sq mi, nothing from 10 sq mi up (264 gauges of 13 maps, 2026-12-29)
NOT_A_CREEK = (r"\bDAM\b|\bWEIR\b|EFFLUENT|OUTFALL|SEWER|\bSTP\b|\bWWTP\b|DISCHARGE|SEEP|BOREHOLE|MINE DRAIN|HATCHERY|"
               r"\bPLANT\b|\bOUTLET\b|\bSPRINGS? (?:AT|NEAR|NR|IN|ON)\b")
FLOOD = 5.0                 # a visit that found more than this many times the yearly mean flow of the map's gauges, by drainage,
                            # measured a flood (12,000 cfs on 15 sq mi of the Smokies, 1951-09-01: a local storm, with the
                            # gauges around at their usual low); USGS's table doesn't mark them
DAMS_SINCE = 1980           # below a dam or diversion a record counts from this year on (nearly all the dams stood by then: the
                            # Cheoah's gauge of 1924-27 measured the river, not what Santeetlah Dam lets by)
AT_M, LIKE = 150.0, 1.35    # a place is on the reach this near whose drainage is within this ratio of its own
TIED = (0.2, 8.0, 16.0)     # a gauge on the same river line with 0.2 to 8 times the drainage: NHDPlus has fitted its flow
                            # there to the gauge, and hand-measured places show no lean (x0.94-1.24; x1.5 where no gauge is);
                            # beyond, the tie fades to nothing at 16 times
LIMY = (0.2, 0.4)           # share of the watershed on limestone, and km2 (50 and 100 sq mi): from the first to the second
BIG = (130.0, 260.0)        # today's figure comes to stand. Hidden places there gained nothing (117 of 30 % and more, x1.68
                            # off before, x1.93 after; 27 of over 100 sq mi, x1.67 and x1.73)


def places(flow_dir, v2, crs):
    """Every place of the map with a measured late-summer flow: site, name, kind ("gauge", "short", "hand"), geometry (crs),
    ka (km2, NaN unknown), est (ln cfs: the usual low its days say), n (days that count: at most 10 of a short gauge), days,
    y0, y1, lo, hi (cfs, July-October; a short gauge's middle 80 % of days), path (NHDPlus's river line)."""
    import geopandas as gpd, flowlib
    f = lambda n: f"{flow_dir}/{n}"
    d = pd.read_csv(f("gauges_daily.csv.gz"), dtype={"site_no": str}, parse_dates=["date"])
    g = gpd.read_file(f("gauge_sites.gpkg")).to_crs(4326)
    g = pd.DataFrame({"site_no": g.site_no.astype(str), "name": g.station_nm, "lat": g.geometry.y, "lon": g.geometry.x,
                      "area_km2": pd.to_numeric(g.drain_area_va, errors="coerce") * 2.58999,
                      "y0": g.begin_date.astype(str).str[:4].astype(int),
                      "y1": g.end_date.astype(str).str[:4].astype(int)}).drop_duplicates("site_no")
    ix = Index(d, g)
    s = pd.read_csv(f(SITES), dtype={"site_no": str}).set_index("site_no")
    a = g.set_index("site_no").area_km2
    mean = (d.groupby("site_no").cfs.mean() / a.where(a > 0)).median()          # cfs a km2
    out, full = [], g.set_index("site_no")
    for k in ix.low.index.intersection(full.index):
        # (a gauge whose summers don't go with the map's is held by a dam or canal: it says nothing of its creek)
        if ix.goes.get(k, 0.0) >= 0.6:
            out.append(dict(site=k, name=full.name[k], kind="gauge", lat=full.lat[k], lon=full.lon[k], ka=full.area_km2[k],
                            est=np.log(ix.low[k]), n=99, days=999, y0=full.y0[k], y1=full.y1[k], lo=ix.low[k], hi=ix.low[k]))
    for name, kind in ((HAND, "hand"), (SHORT, "short")):
        q = pd.read_csv(f(name), dtype={"site_no": str})
        q["date"] = pd.to_datetime(q.date)                      # (a map without any: an empty table)
        q = q[q.date.dt.month.between(*MONTHS) & (q.cfs >= 0) & q.site_no.isin(s.index) & ~q.site_no.isin(full.index)]
        for k, v in q.groupby("site_no"):
            p = s.loc[k]
            if kind == "hand" and p.area_km2 > 0:
                v = v[v.cfs <= FLOOD * mean * p.area_km2]
            if not len(v):
                continue
            c = v.cfs.to_numpy(float)
            r = ix.at(p.lat, p.lon, v.date)
            ok = np.isfinite(r) & (np.abs(r) < USUAL)
            lo, hi = (c.min(), c.max()) if kind == "hand" else np.percentile(c, [10, 90])
            out.append(dict(site=k, name=p["name"], kind=kind, lat=p.lat, lon=p.lon, ka=p.area_km2, n=min(ok.sum(), 10),
                            est=np.median(np.log(np.maximum(c, FLOOR))[ok] - r[ok]) if ok.any() else np.nan,
                            days=v.date.dt.date.nunique(), y0=v.date.dt.year.min(), y1=v.date.dt.year.max(), lo=lo, hi=hi))
    p = pd.DataFrame(out).sort_values(["n", "days"], ascending=False, kind="stable").drop_duplicates("site")
    bad = p.name.fillna("").str.contains(flowlib.PLUMBING, case=False) & ~p.name.fillna("").str.contains(flowlib.ABOVE, case=False)
    p = p[~bad & ~p.name.fillna("").str.contains(NOT_A_CREEK, case=False)].reset_index(drop=True)
    p["ka"] = p.ka.where(p.ka > 0)
    c, lo, hi = CALIB
    small = np.clip((np.log(hi) - np.log(p.ka)) / np.log(hi / lo), 0, 1).fillna(0.0)
    p["est"] += c * small * p.kind.ne("gauge")
    p = gpd.GeoDataFrame(p, geometry=gpd.points_from_xy(p.lon, p.lat), crs=4326).to_crs(crs)
    path = pd.read_csv(f("nhdplus_v2_paths.csv")).drop_duplicates("comid").set_index("comid").levelpathi
    p["path"] = flowlib.match_points(p.geometry, p.ka, v2, max_dist=250).map(path).to_numpy(float)
    return p


def features(s, paths, gauges):
    """What the correction reads of the reaches s (metric CRS; sid, area_full_km2, area_km2, dry_cfs, comid, flow_src,
    below_dam, carb_ws, water_class, flow_from): x, y (m, the reach's middle), ka, la, ours (ln cfs), carb, path (NaN: its
    own line isn't NHDPlus's: 05b_flow.py scaled it from the creek below), dam (what holds or takes its water, "|" nothing),
    keep (0 to 1: how far today's figure stands against the trend: TIED, LIMY, BIG). gauges: path, ka of the map's gauges."""
    mid = s.geometry.interpolate(0.5, normalized=True)
    ka = s.area_full_km2.fillna(s.area_km2).to_numpy(float)
    text = lambda c: s[c].where(s[c].notna(), "").astype(str).to_numpy(object) if c in s else np.full(len(s), "", object)
    r = pd.DataFrame({"sid": s.sid.to_numpy(object), "x": mid.x.to_numpy(), "y": mid.y.to_numpy(), "ka": ka, "la": np.log(np.maximum(ka, .01)),
                      "cfs": pd.to_numeric(s.dry_cfs).to_numpy(float), "dam": text("below_dam"),
                      "carb": pd.to_numeric(s.carb_ws).fillna(0.0).to_numpy(float) if "carb_ws" in s else 0.0}, index=s.index)
    r["ours"] = np.log(np.maximum(r.cfs, FLOOR))
    r["path"] = s.comid.map(paths).where(~s.flow_src.eq("scaled")).to_numpy(float)
    r["keep"] = np.max([tie(r.path.to_numpy(float), r.la.to_numpy(float), gauges),
                        np.clip((r.carb - LIMY[0]) / (LIMY[1] - LIMY[0]), 0, 1),
                        np.clip((r.la - np.log(BIG[0])) / np.log(BIG[1] / BIG[0]), 0, 1)], axis=0)
    r["dam"] += "|" + pd.Series(text("below_div"), index=r.index)          # (a diversion parts a creek as a dam does)
    r["ok"] = (r.cfs > 0) & (r.ka > 0) & ~s.water_class.eq("reservoir") & (s.flow_from.isna() if "flow_from" in s else True)
    r["free"] = r.ok & (r.dam == "|")
    return r


def tie(path, la, gauges):
    """0 to 1 per reach: how far its river line's flow is already fitted to a gauge (TIED)."""
    g = gauges.dropna(subset=["path", "ka"])
    by = {k: np.log(v.to_numpy(float)) for k, v in g.groupby("path").ka}
    lo, hi, end = np.log(TIED)
    out = np.zeros(len(path))
    for i, (p, a) in enumerate(zip(path, la)):
        if p in by:
            q = by[p] - a
            up = np.clip((end - q) / (end - hi), 0, 1)                     # a bigger gauge below
            down = np.clip((q - lo) / np.log(1.5) + 1, 0, 1)               # a smaller one above
            out[i] = np.max(np.minimum(up, down))
    return out


def on_reaches(p, r, geoms):
    """The places p with the reach each stands on (row of r; -1: none): the nearest within AT_M whose drainage is like its
    own. Returns p's rows on a reach with the reach's features, `ours` brought to the place's own drainage; use: its usual
    low is known and the model has a figure there, so the correction may read it."""
    import shapely
    t, ka, row, own = shapely.STRtree(geoms), r.ka.to_numpy(float), [], []
    for g, k in zip(p.geometry.values, p.ka.to_numpy(float)):
        j = t.query(g, predicate="dwithin", distance=AT_M)
        d = shapely.distance(geoms[j], g)
        if np.isfinite(k):
            ok = (ka[j] / k < LIKE) & (k / ka[j] < LIKE)
        else:                       # no drainage given: only where the reaches around are of one size
            ok = np.full(len(j), len(j) > 0 and ka[j].max() < 2 * max(ka[j].min(), .01))
        j, d = j[ok], d[ok]
        row.append(j[np.argmin(d)] if len(j) else -1)
    q = p.assign(row=row)
    q = q[q.row >= 0].reset_index(drop=True)
    f = r.iloc[q.row.to_numpy(int)].reset_index(drop=True)
    q["ka"] = q.ka.fillna(f.ka)
    for c in ("carb", "dam", "keep", "sid", "free", "ok"):
        q[c] = f[c]
    q["path"] = f.path.fillna(q.path)
    q["la"] = np.log(q.ka)
    q["ours"] = f.ours + np.clip(q.la - f.la, -np.log(LIKE), np.log(LIKE))
    q["x"], q["y"] = q.geometry.x, q.geometry.y
    now = (q.y0 >= DAMS_SINCE) | (q.kind.eq("gauge") & (q.y1 >= FIRST_YEAR + 5))
    q["ok"] &= q.dam.eq("|") | now
    q["use"] = q.ok & q.est.notna() & (q.n > 0)
    return q


# ---- the correction: ln(measured usual low) - ln(the model's), over a map ----
# One Gaussian process a map. Off the gauged lines a trend (a constant, the model's own low flow per sq mi, drainage, the
# share of limestone, and places near by), and along one river line what its own gauges and measured places say. Variances
# in ln2, fitted once on all maps' hidden places and the same for every map (2026-12-29)
HP = dict(const=.5, yld=.15, area=.05, lime=.5, near=.3, near_mi=15.0, near_ln=1.5, line=.30, line_ln=1.5, own=.05, visit=.30)
MOST = np.log(5.0)          # no figure moves by more than this, but where the stretch itself was measured
SHARE = 0.8                 # of the trend is used: USGS measured some places because they run low. At 187 places nobody
                            # fitted (state agencies' and river commissions' visits, EPA's sites drawn at random), the
                            # model reads x2.12 high before, x0.83 with the whole trend and x1.00 with 0.8 of it (the
                            # agencies alone ask for 0.75, EPA's random sites for 0.7 to 0.9)
RESIDUAL = 3.0              # ln: a place further off than this (a creek the model runs and the visits found dry) counts so


def _trend(a, b, ref, h):
    d = np.hypot(a.x.to_numpy(float)[:, None] - b.x.to_numpy(float), a.y.to_numpy(float)[:, None] - b.y.to_numpy(float)) / 1609.344
    la, lb = a.la.to_numpy(float), b.la.to_numpy(float)
    clip = lambda v, c: np.clip(v, *ref[c][1:]) - ref[c][0]
    ya, yb = clip(a.ours.to_numpy(float) - la, "yld"), clip(b.ours.to_numpy(float) - lb, "yld")
    k = (h["const"] + h["yld"] * np.outer(ya, yb) + h["area"] * np.outer(clip(la, "la"), clip(lb, "la"))
         + h["lime"] * np.outer(a.carb.to_numpy(float), b.carb.to_numpy(float))
         + h["near"] * np.exp(-d / h["near_mi"]) * np.exp(-np.abs(la[:, None] - lb) / h["near_ln"]))
    return k * np.outer(1 - a.keep.to_numpy(float), 1 - b.keep.to_numpy(float))


def _line(a, b, h):
    pa, pb = a.path.to_numpy(float)[:, None], b.path.to_numpy(float)
    same = (pa == pb) & (a.dam.to_numpy(object)[:, None] == b.dam.to_numpy(object))
    return h["line"] * same * np.exp(-np.abs(a.la.to_numpy(float)[:, None] - b.la.to_numpy(float)) / h["line_ln"])


def fit(p, trend=True, line=True, h=HP):
    """The correction fitted on the places p (on_reaches()); trend, line: the parts that earned their place (gate())."""
    y = np.clip((p.est - p.ours).to_numpy(float), -RESIDUAL, RESIDUAL)
    f = p[p.free & (p.keep < 0.5)] if (p.free & (p.keep < 0.5)).any() else p
    ref = {"yld": (f.ours - f.la).quantile([.5, .02, .98]).to_numpy(float), "la": f.la.quantile([.5, .02, .98]).to_numpy(float)}
    m = dict(p=p, ref=ref, h=h, trend=trend, line=line)
    k = _cov(p, p, m)
    noise = h["own"] + h["visit"] / p.n.clip(1, 10).to_numpy(float) * p.kind.ne("gauge").to_numpy(float)
    noise = noise + (0 if line else h["line"])
    v = noise.copy()
    for _ in range(6):              # a place far off what the others say counts less (Huber)
        m["a"] = np.linalg.solve(k + np.diag(v), y)
        v = noise * np.maximum(1.0, np.abs(y - k @ m["a"]))
    return m


def _cov(a, b, m, share=1.0):
    k = np.zeros((len(a), len(b)))
    if m["trend"]:
        k += share * _trend(a, b, m["ref"], m["h"]) * np.outer(a.free.to_numpy(bool), b.free.to_numpy(bool))
    if m["line"]:
        k += _line(a, b, m["h"])
    return k


def predict(m, r):
    """ln of the factor on the model's low flow, per row of r."""
    return _cov(r, m["p"], m, SHARE) @ m["a"]


HERE = np.log(1.35)         # a stretch counts as measured itself where the place's drainage is within this of its own
MIN_VISITS = 3              # ... on this many days that count (one or two only pull the figure, in fit())


def measured(p, r, c):
    """The correction c of the reaches r, brought to what was measured on the same stretch: the river line's nearest place
    (by drainage) with MIN_VISITS or more, scaled by drainage; n visits weigh n / (n + 1) against the map's figure, less
    with the difference in drainage. Returns the new c, and the row of p each reach leans on (-1: none)."""
    c, src = np.array(c, float), np.full(len(r), -1)
    q = p.assign(at=np.arange(len(p)))[(p.n >= MIN_VISITS).to_numpy()]
    by = {k: v.to_numpy() for k, v in q[q.path.notna()].groupby(["path", "dam"])["at"]}
    if "sid" in r:              # (on the reach itself, also where its line isn't NHDPlus's)
        by.update({("sid", k): v.to_numpy() for k, v in q.groupby("sid")["at"]})
    la, est, w = p.la.to_numpy(float), p.est.to_numpy(float), (p.n / (p.n + 1.0)).to_numpy(float)
    sid = r.sid.astype(str).str.split("+").str[0] if "sid" in r else [None] * len(r)
    for i, (s_, path, dam, a, ours, ok) in enumerate(zip(sid, r.path, r.dam, r.la, r.ours, r.ok)):
        j = (by.get(("sid", s_)) if by.get(("sid", s_)) is not None else by.get((path, dam))) if ok else None
        if j is None:
            continue
        gap = np.abs(la[j] - a)
        k = np.argmin(gap / HERE - 0.5 * w[j])                  # (a long record a little further beats three visits)
        if gap[k] < HERE:
            share = w[j[k]] * (1 - (gap[k] / HERE) ** 2)
            c[i] += share * (est[j[k]] + a - la[j[k]] - ours - c[i])
            src[i] = j[k]
    return c, src


FOLDS, SEEDS, MIN_PLACES, SQUARE_M = 12, 3, 5, 40234.0
SURE, GAIN = 0.9, 0.98      # a part of the correction is used where this share of the places' resamples gain by it, and the
                            # typical error falls by 2 % or more


def hidden(p, by, trend=True, line=True, here=False):
    """The correction at each place, fitted without it: by "path" its whole river line hidden, "square" its 25-mile square,
    "place" itself alone (its line's other places and gauges stay; here: with measured() too)."""
    key = (p.path.where(p.path.notna(), -1.0 - np.arange(len(p))) if by == "path" else
           p.x.floordiv(SQUARE_M) * 1e5 + p.y.floordiv(SQUARE_M) if by == "square" else pd.Series(np.arange(len(p))))
    g = pd.factorize(key)[0]
    out, k = np.zeros(len(p)), min(FOLDS, g.max() + 1)
    if k < 2:
        return out * np.nan
    for s in range(SEEDS):
        f = np.random.default_rng(s).permutation(g.max() + 1)[g] % k
        for i in range(k):
            m = fit(p[f != i].reset_index(drop=True), trend, line)
            q = p[f == i]
            c = predict(m, q)
            out[f == i] += (measured(m["p"], q, c)[0] if here else c) / SEEDS
    return out


def errors(e):
    """(typical error as x N, lean as ours / measured, rms of ln held at 2.5) of residuals e = ln measured - ln ours"""
    e = np.asarray(e, float)
    return (float(np.exp(np.median(np.abs(e)))), float(np.exp(-np.median(e))), float(np.sqrt(np.mean(np.clip(e, -2.5, 2.5) ** 2))))


def gains(e0, e1):
    """The hidden places gain: a smaller typical error (GAIN), and a smaller rms in SURE of their resamples."""
    if len(e0) < MIN_PLACES or errors(e1)[0] > GAIN * errors(e0)[0]:
        return False
    d = np.clip(e0, -2.5, 2.5) ** 2 - np.clip(e1, -2.5, 2.5) ** 2
    d = np.asarray(d, float)
    pick = np.random.default_rng(0).integers(0, len(d), (2000, len(d)))
    return bool((d[pick].sum(axis=1) > 0).mean() >= SURE)


def gate(q):
    """Which parts of the correction this map uses, by its own places hidden: trend (off the gauged lines), with whole
    river lines hidden and with 25-mile squares hidden; line, with each place and gauge hidden alone. Returns
    dict(trend, line, table: rows of what, n, before, after (errors()))."""
    off = (q.kind.ne("gauge") & q.free & (q.keep < 0.5)).to_numpy(bool)
    e, rows, say = (q.est - q.ours).to_numpy(float), [], []
    for by in ("path", "square"):
        c = hidden(q, by) if off.sum() >= MIN_PLACES else np.zeros(len(q))
        say.append(gains(e[off], (e - c)[off]))
        if off.any():
            rows.append((by, int(off.sum()), errors(e[off]), errors((e - c)[off]), say[-1]))
    trend = all(say)
    on = ~off & q.path.notna().to_numpy(bool)
    c = hidden(q, "place", trend=False, here=True) if on.sum() >= MIN_PLACES else np.zeros(len(q))
    line = gains(e[on], (e - c)[on])
    if on.any():
        rows.append(("place", int(on.sum()), errors(e[on]), errors((e - c)[on]), line))
    return dict(trend=trend, line=line, table=rows)


# ---- the cards ----
LEAST = 0.05                # cfs: a creek the model gives this much is never shown with less (USGS found it dry on some
                            # visits: the card says so in words; its class stays)
COLS = ["low_from", "low_note"]


def correct(r, q, g=None, step=4000):
    """Per row of r (features()): low (cfs, the figure to show), factor (on the model's), low_from: "gauge", "hand", "short"
    (measured on this stretch: at, the row of q), "map" (estimated, corrected by the measured places), None (as the model has
    it). q: on_reaches(); g: gate()."""
    rows = np.flatnonzero(q.use)
    use = q.iloc[rows].reset_index(drop=True)
    g = g or gate(use)
    c = np.zeros(len(r))
    if len(use) and (g["trend"] or g["line"]):
        m = fit(use, g["trend"], g["line"])
        for i in range(0, len(r), step):
            c[i:i + step] = predict(m, r.iloc[i:i + step])
    c = np.where(r.ok, np.clip(c, -MOST, MOST), 0.0)
    c, at = measured(use, r, c)
    out = pd.DataFrame({"factor": np.exp(c)}, index=r.index)
    low = r.cfs * out.factor
    out["low"] = np.where(r.ok, np.maximum(low, np.minimum(r.cfs, LEAST)), r.cfs)
    out["factor"] = np.where(r.ok, out.low / r.cfs.where(r.cfs > 0), 1.0)
    out["at"] = np.where(at >= 0, rows[at] if len(rows) else -1, -1)
    kind = q.kind.to_numpy(object)[out["at"]] if len(q) else np.full(len(r), None, object)
    out["low_from"] = np.where(at >= 0, kind, np.where(np.abs(np.log(out.factor.astype(float))) >= np.log(1.1), "map", None))
    return out


def _cfs(v):
    return "0" if v <= 0 else f"{v:.0f}" if v >= 10 else f"{v:.1f}" if v >= 0.95 else f"{v:.2f}".rstrip("0") if v >= 0.005 else "under 0.01"


def words(p, miles=0.0, down=True):
    """What was measured at the place p, for a card. miles: from the stretch, 0 on it; down: the place lies downstream."""
    where = f"{max(miles, 0.1):.1f} mi {'down' if down else 'up'} this creek" if miles else ""
    years = f"{p.y0:.0f}" if p.y0 == p.y1 else f"{p.y0:.0f}\u2013{p.y1:.0f}"
    if p.kind == "gauge":
        return (f"the USGS gauge {where or 'here'} ({years}) puts the low flow of a typical July\u2013October at "
                f"{_cfs(np.exp(p.est))} cfs")
    span = f"{_cfs(p.lo)} cfs" if _cfs(p.lo) == _cfs(p.hi) else f"{_cfs(p.lo)} to {_cfs(p.hi)} cfs"
    if p.kind == "short":
        return f"measured by a USGS gauge {where or 'here'}, {years}: {span} on most July\u2013October days"
    visits = "one summer visit" if p.days == 1 else f"{p.days:.0f} summer visits"
    return f"measured by USGS {where + ' ' if where else ''}on {visits}, {years}: {'no flow' if p.hi <= 0 else span}"


def notes(r, q, geoms):
    """Per row of r the words for the place measured on its stretch (None: none): on the reach itself first, else the river
    line's nearest within HERE by drainage, with no dam between; one with more days before a slightly nearer one."""
    import shapely
    out, by = np.full(len(r), None, object), {}
    on = q[q.ok]
    for i, (sid, path, dam) in enumerate(zip(on.sid, on.path, on.dam)):
        by.setdefault(("sid", sid), []).append(i)
        if np.isfinite(path):
            by.setdefault((path, dam), []).append(i)
    la, days = on.la.to_numpy(float), on.days.to_numpy(float)
    for i, (sid, path, dam, a, ok) in enumerate(zip(r.sid, r.path, r.dam, r.la, r.ok)):
        own = by.get(("sid", str(sid).split("+")[0]))
        j = np.array(own or (by.get((path, dam)) if ok else None) or [], int)
        if not ok or not len(j):
            continue
        gap = np.abs(la[j] - a)
        k = j[np.argmin(gap / HERE - 0.5 * days[j] / (days[j] + 1))]
        if own or abs(la[k] - a) < HERE:
            p = on.iloc[k]
            mi = 0.0 if own else shapely.distance(geoms[i], p.geometry) / 1609.344
            out[i] = words(p, 0.0 if mi * 1609.344 <= AT_M else mi, la[k] >= a)
    return out


def on_cards(s, flow_dir):
    """s (06_map.py's reaches after cardflow.on_cards()) with the low flow its cards show (low_cfs, low_cfs_dry) corrected by
    the flows USGS measured, and COLS: low_from, low_note. The class, the score and what they read (dry_cfs) stay. A
    stretch whose figure cardflow.py set (flow_from) stays too."""
    import geopandas as gpd
    from config import CRS
    s = s.copy()
    for c in COLS:
        s[c] = pd.Series([None] * len(s), index=s.index, dtype=object)
    if not all(os.path.exists(f"{flow_dir}/{n}") for n in (HAND, SITES, SHORT, "gauges_daily.csv.gz", "nhdplus_v2.gpkg")):
        print("NOTE: no hand-measured flows here (02b_download_flow.py): the cards' low flows are the model's own")
        return s
    v2 = gpd.read_file(f"{flow_dir}/nhdplus_v2.gpkg").to_crs(CRS)
    path = pd.read_csv(f"{flow_dir}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    m = s.to_crs(CRS)
    p = places(flow_dir, v2, CRS)
    r = features(m, path, p[p.kind.eq("gauge")])
    q = on_reaches(p, r, m.geometry.values)
    g = gate(q[q.use].reset_index(drop=True))
    f = correct(r, q, g)
    k = r.ok.to_numpy(bool)
    s.loc[k, "low_cfs"] = f.low[k].round(2)
    s.loc[k, "low_cfs_dry"] = np.minimum(pd.to_numeric(s.dry_cfs_drought) * f.factor, f.low)[k].round(2)
    s["low_from"] = pd.Series(list(f.low_from), index=s.index, dtype=object)
    s["low_note"] = pd.Series(list(notes(r, q, m.geometry.values)), index=s.index, dtype=object)
    mi = (s.to_crs(5070).length / 1609.344)
    print(f"cards' low flows: {len(q):,} places USGS measured on the drawn creeks ({q.kind.eq('hand').sum():,} by hand); "
          f"{mi[s.low_from.isin(['hand', 'short', 'gauge'])].sum():,.0f} mi go by one on their own stretch, "
          f"{mi[s.low_from.eq('map')].sum():,.0f} mi by those around")
    for by, n, a, b, ok in g["table"]:
        print(f"  {'off the gauged lines, ' + by + ' hidden' if by != 'place' else 'along the river lines, itself hidden'}: {n} places, "
              f"typical error x{a[0]:.2f} -> x{b[0]:.2f}, model / measured x{a[1]:.2f} -> x{b[1]:.2f}{'' if ok else ' (no sure gain: not used)'}")
    return s


def on_drops(kp, s):
    """The drops kp (after cardflow.on_drops()) with their reach's correction on low_cfs."""
    from cardflow import DROP_M
    import geopandas as gpd
    if not len(kp) or "low_from" not in s or not s.low_from.notna().any():
        return kp
    x = s[["flow_from", "low_cfs", "dry_cfs", "low_from", "geometry"]].to_crs(5070)
    x["by"] = (pd.to_numeric(x.low_cfs) / pd.to_numeric(x.dry_cfs)).where(x.low_from.notna() & x.flow_from.isna() & (pd.to_numeric(x.dry_cfs) > 0), 1.0)
    near = gpd.sjoin_nearest(kp[["geometry"]].to_crs(5070), x[["by", "geometry"]], max_distance=DROP_M)
    by = near[~near.index.duplicated()].by.reindex(kp.index).fillna(1.0)
    kp = kp.copy()
    kp["low_cfs"] = pd.to_numeric(kp.low_cfs) * by.where(kp.flow_from.isna(), 1.0)
    return kp
