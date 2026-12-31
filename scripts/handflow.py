"""Flows measured by hand, by USGS and by the states' crews, and the short daily gauges: what they say of a creek's
late-summer low flow.

The flow model's late-summer figure (05b_flow.py's dry_cfs) is tied to the gauges, which stand on bigger creeks. USGS has
also waded thousands of small ones with a current meter, a few visits each, and ran many gauges for under five years; the
project read neither until 2026-12-29.

  on_cards()  06_map.py: the low flow a card shows (low_cfs), corrected by what was measured, and the words for the place
              measured on the stretch (low_note). Off the gauged river lines the model read x2.4 high in the middle on the
              six maps where hidden places gain by the correction (gate()); a place measured by hand or gauged carries
              along its own river line, and no figure stands apart from what was found on its own stretch (held()). One creek
              is one line as it is drawn, also where 05b_flow.py found no NHDPlus line for a piece of it (its_line()), and
              from a stretch to the next with the same drainage the figure doesn't jump (shares(), evened();
              audit/scripts/flow_steps.py counts what is left). The
              gauges whose record ended before 1950 count there too, by 02b's whole records, a gauge on its own creek
              whose drainage ours doesn't follow (own_creek()), and USGS's published low-flow statistics where nothing
              else was measured (published()). A gauge below a dam or a canal, at a big spring or on a creek that dries up
              says nothing of other creeks, but its own stretch carries what it measured (places(): alone; side()). Off the measured stretches of the maps whose hidden places gain by it
              the figure is the middle of that and of what trees learned from every map's places say (learnedlow.py,
              learned()). The class and the score don't read it
  states()    the days other agencies' crews measured (data/state_flows.csv.gz, tools/stateflows.py), each on the creek its
              station's name gives: places as USGS's are, but where USGS has one itself; a program whose creeks are unlike the
              gauged ones speaks for its own stretches only (sound())
  around()    what the places around a creek say of it. Alone they never show it under 0.1 cfs where the model has more
  springs()   the reaches our marks call spring-fed: there USGS's places alone speak
  fetch()     02b_download_flow.py: the measurements (field-measurements, discharge) at stream places in the map's boxes,
              and the daily values of the gauges with under 5 years of them, from the USGS Water Data API ->
              hand_flows.csv.gz (site_no, date, cfs), hand_sites.csv (site_no, name, lat, lon, area_km2),
              short_daily.csv.gz (site_no, date, cfs), beside the map's other flow inputs
"""
import os, re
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


# ---- the creek a station's name gives ----
_SHORT = {k: v for v, ks in {
    "CREEK": "C CR CK CRK", "RIVER": "R RV RIV", "BRANCH": "BR BRCH", "BROOK": "BK BRK", "RUN": "RN", "FORK": "F FK FRK",
    "PRONG": "PR", "NORTH": "N NO", "SOUTH": "S SO", "EAST": "E", "WEST": "W", "MIDDLE": "M MID", "LITTLE": "L LTL LIT LT",
    "LAKE": "LK", "SPRING": "SPG", "MOUNTAIN": "MTN", "MOUNT": "MT", "CANYON": "CYN", "WASH": "WS", "SLOUGH": "SL",
    "NORTH FORK": "NF NFK", "SOUTH FORK": "SF SFK", "EAST FORK": "EF", "WEST FORK": "WF", "MIDDLE FORK": "MF",
    "NORTH BRANCH": "NB", "SOUTH BRANCH": "SB", "EAST BRANCH": "EB", "WEST BRANCH": "WB", "WEST PRONG": "WP"}.items() for k in ks.split()}
_PLACE = (r"\b(?:AT|A|AB|ABV|ABOVE|BL|BLW|BEL|BELOW|NR|NEAR|IN|ON|BTW|BET|BETWEEN|UPSTREAM|DOWNSTREAM|US|DS|OPPOSITE|OPP|ALONG|"
          r"FROM|INTO|TO)\b|[@(\[,/]")
_SIDE = r"\b(?:TRIB|TRIBS|TRIBUTARY|TR|UNT|UNNAMED|SITE)\b"


def creek(name):
    """The creek in a station's or a reach's name, as one spelling ("BULLPASTURE R AT WILLIAMSVILLE, VA" -> "BULLPASTURE
    RIVER"; Falls and Fall Creek are one); None for a creek's tributary, or no name."""
    t = re.sub(r"[.'\u2019`]", "", name.upper()).replace("-", " ") if isinstance(name, str) else ""
    t = re.split(_PLACE, t, maxsplit=1)[0]
    if re.search(_SIDE, t):
        return None
    w = " ".join(_SHORT.get(x, x) for x in t.split()).split()
    return " ".join(x[:-1] if x.endswith("S") and len(x) > 3 else x for x in w if x not in ("THE", "OF")) or None


_LED = r"RELEASE|\bREL\b|SIPHON|\bWEIR\b|INTAKE|LEAKAGE|SHAFT|SPRINGS?\s*$"  # (beside flowlib.PLUMBING and NOT_A_CREEK)
_SUM = r"\+|COMBINED|\bTOTAL\b|TAILRACE|OVERFLOW"      # a river and its canal added up is no water that runs anywhere


def plumbed(name):
    """Whether a station's name has a canal, a dam or the like in it, and isn't of the creek above one."""
    import flowlib
    t = name if isinstance(name, str) else ""
    return bool(re.search(NOT_A_CREEK, t, re.I) or re.search(flowlib.PLUMBING, t, re.I) and not re.search(flowlib.ABOVE, t, re.I))


def itself(name):
    """Whether a station measures the creek itself, by its name: what stands before the first word of place is no canal, tunnel,
    release or dam, and the figure is no sum. "Jackson River below Gathright Dam" and "Slate Creek below the diversion dam" do,
    what their creek is there; "Slate Creek tunnel", "Rock Creek fish release" and "Mill Creek + canals" don't."""
    import flowlib
    t = name if isinstance(name, str) else ""
    its = re.split(_PLACE, t, maxsplit=1, flags=re.I)[0]
    return bool(its.strip()) and not re.search(_SUM, t, re.I) and not re.search(f"{flowlib.PLUMBING}|{NOT_A_CREEK}|{_LED}", its, re.I)


ON_IT = 2
_CUTS = r"\bDAM\b(?! R(?:OA)?D)|\bWEIR\b|\bDIV\b|DIVERSION|\bRES\b|RESERVOIR|\bRSVR\b|INTAKE|POWERHOUSE|\bPH\b|\bPP\b"    # what changes a creek's flow


def side(name):
    """Which way along its creek a station holds that stands at a dam, a diversion, a plant or a spring, by its name: 1 down from
    it ("below Gathright Dam"), -1 up from it ("above the powerhouse"), ON_IT on its own reach alone ("Spread Creek at the
    diversion dam": 2.5 cfs, and 40 above it), 0 both ways (any other; a creek at a treatment plant is the same creek). What a
    dam lets by isn't what runs above it."""
    if not plumbed(name):
        return 0
    w = re.search(_PLACE, name, re.I)
    return {"BL": 1, "BLW": 1, "BEL": 1, "BELOW": 1, "DS": 1, "DOWNSTREAM": 1, "AB": -1, "ABV": -1, "ABOVE": -1, "US": -1,
            "UPSTREAM": -1}.get(w.group(0).upper() if w else "", ON_IT if re.search(_CUTS, name, re.I) else 0)


def other_creeks(names, geoms, ka, gauges):
    """Whose gauge each is (gauges: station_nm, area_km2, geometry; names: creek() per reach): own, the row of the reach of
    its own creek at it (-1: none drawn within AT_M that drains as it does), and per reach and gauge whether the reach is
    another creek's: it has a name, not the gauge's, while the gauge's own creek is drawn there. The end of a gauge's model
    line lies at a junction, and the other creek's reaches there took its record (05b_flow.py's tie, 2026-12-29: Donner
    Creek's gauge spoke for 3 mi of Cold Creek, the Bullpasture's for the Cowpasture). Where the gauge's creek isn't
    drawn by that name the names say nothing: the Ocoee's gauge stands on what the map calls the Toccoa."""
    import shapely
    names, ka, tree = np.asarray(names, object), np.asarray(ka, float), shapely.STRtree(geoms)
    own, other = np.full(len(gauges), -1), np.zeros((len(names), len(gauges)), bool)
    named = np.array([isinstance(n, str) for n in names], bool)
    for k, (nm, a, g) in enumerate(zip(gauges.station_nm, gauges.area_km2, gauges.geometry.values)):
        c = creek(nm)
        j = tree.query(g, predicate="dwithin", distance=AT_M)
        j = j[(names[j] == c) & (ka[j] / a < LIKE) & (a / np.maximum(ka[j], .01) < LIKE)] if c else j[:0]
        if len(j):
            own[k] = j[np.argmin(shapely.distance(geoms[j], g))]
            other[:, k] = named & (names != c)
    return own, other


def on_own_creeks(record, names, geoms, ka, gauges):
    """record(rows, gauges) (flowlib.gauge_record's table for those reaches), with no reach tied to another creek's gauge
    (other_creeks()): such a reach gets the next gauge that is its own, or none."""
    out = record(np.arange(len(names)), gauges)
    if not len(gauges):
        return out
    other = other_creeks(names, geoms, ka, gauges)[1]
    at = pd.Series(np.arange(len(gauges)), index=gauges.site_no.to_numpy())
    at = out.gauge_site.map(at[~at.index.duplicated()])
    wrong = np.flatnonzero(at.notna().to_numpy() & other[np.arange(len(names)), at.fillna(0).astype(int)])
    for not_ in {tuple(np.flatnonzero(other[i])) for i in wrong}:
        rows = np.array([i for i in wrong if tuple(np.flatnonzero(other[i])) == not_])
        out.iloc[rows] = record(rows, gauges.drop(index=gauges.index[list(not_)]).reset_index(drop=True)).to_numpy(object)
    return out


# ---- a place's usual late-summer low, from its visits ----
FIRST_YEAR = 2011           # the summers a card's "typical July-October" is read over (02b_download_flow.py)
MONTHS = (7, 10)
SINCE = pd.Timestamp("1950-01-01")          # gauges_daily.csv.gz begins here
NEAR_KM, FAR_KM = 40.0, 97.0       # the gauges' weight falls to 1/e at 25 mi, and ends at 60 mi
MIN_GAUGES = 3
USUAL = 0.7                 # ln: a visit counts where the gauges around ran within x2 of their usual low that day
FLOOR = 0.01                # cfs: the least a meter reads; a visit that found no flow counts as this
KM_DEG = 111.2
MIN_VISITS = 3              # a place measured on this many days that count is the stretch's own figure (measured()); fewer
                            # only pull it (fit()) and hold it (held())
OFF = 1.25                  # ... what a visit found, less how the gauges around ran that day, is off the creek's usual low by
                            # this (typical, on 71,000 days drawn at the gauges as USGS visited)
UNKNOWN = 2.0               # no day that counts (no gauge ran then, or far off their usual low), but MIN_VISITS or more: the
                            # usual low lies between the least found, over this, and the most found, times OFF. One or two such
                            # visits say too little: held to them, 744 hidden summers came to rms 0.80 from 0.74. Only what
                            # they found while the creeks ran far above their usual low is a ceiling (at the gauges the usual
                            # low lies over it 3 times in 100; 368 hidden summers: rms 0.80 -> 0.78)


def yearly_lows(daily):
    """Per gauge and summer the lowest July-October monthly mean (whole months, all four), as 05b_flow.py's figure is made."""
    d = daily[daily.date.dt.month.between(*MONTHS) & (daily.cfs >= 0)]
    m = d.groupby(["site_no", d.date.dt.year.rename("year"), d.date.dt.month.rename("month")]).cfs.agg(["mean", "size"])
    m = m[m["size"] >= 25]["mean"].groupby(level=["site_no", "year"]).agg(["min", "size"])
    return m[m["size"] == 4]["min"].unstack()


def half_days(daily):
    """Per gauge how far the middle day of a summer's driest month lies under that month's mean, the middle of its summers (since
    FIRST_YEAR where it has five): a month's mean has its storms in it. Cranberry River:
    33 cfs, and half the days of its driest months under 22."""
    d = daily[daily.date.dt.month.between(*MONTHS) & (daily.cfs >= 0)]
    m = d.groupby(["site_no", d.date.dt.year.rename("year"), d.date.dt.month.rename("month")]).cfs.agg(["mean", "median", "size"])
    m = m[(m["size"] >= 25) & (m.groupby(level=["site_no", "year"])["size"].transform("size") == 4)].reset_index()
    m = m.sort_values("mean", kind="stable").drop_duplicates(["site_no", "year"])
    m["by"] = np.log(m["median"].clip(lower=FLOOR) / m["mean"].clip(lower=FLOOR)).clip(upper=0.0)
    now = m[m.year >= FIRST_YEAR].groupby("site_no").by.agg(["median", "size"])
    return np.exp(now["median"][now["size"] >= 5].combine_first(m.groupby("site_no").by.median()))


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


def own_low(y):
    """The usual low (cfs) of a gauge that says nothing of other creeks (places(): alone), by its own summers y (its row of
    yearly_lows()) and no other gauge's: the middle of those since FIRST_YEAR, else since DAMS_SINCE, else of all, whichever
    first has five; and whether they are of today (since DAMS_SINCE)."""
    y = np.log(y.dropna().clip(lower=FLOOR))
    for since in (FIRST_YEAR, DAMS_SINCE):
        if (y.index >= since).sum() >= 5:
            return float(np.exp(y[y.index >= since].median())), True
    return float(np.exp(y.median())), False


class Index:
    """How low the creeks around a place ran on a day: the gauges' flow that day against their own usual low (ln)."""

    def __init__(self, daily, gauges):
        """daily: site_no, date (datetime), cfs; gauges: site_no, lat, lon"""
        y = yearly_lows(daily)
        low = usual_lows(y[[c for c in y.columns if c >= SINCE.year]])     # (the older years only where they are all there is)
        low = low.combine_first(usual_lows(y))
        low = low[low > 5 * FLOOR]
        d = daily[daily.site_no.isin(low.index) & daily.date.dt.month.between(*MONTHS) & (daily.cfs >= 0)]
        z = d.pivot_table(index="date", columns="site_no", values="cfs")
        z = np.log(z.clip(lower=FLOOR)) - np.log(low.reindex(z.columns))
        # a gauge whose summers do not go with the others' (a dam or a canal sets its flow) is no measure of the creeks'.
        # By its days since 1950 where it has five summers of them: most of the dams came after that
        mid, late = z.median(axis=1), z.index >= SINCE
        self.goes = z[late].corrwith(mid[late]).where(z[late].notna().sum() >= 500).fillna(z.corrwith(mid))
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
               r"\bPLANT\b|\bOUTLET\b|STORM DRAIN|\bSPRINGS? (?:AT|NEAR|NR|IN|ON)\b")
NO_CREEK = "it measures a canal, a dam, an outfall or a spring"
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
BIG = (130.0, 260.0)        # today's figure comes to stand. Hidden places there gained nothing: with the shares of 2026-12-29
                            # (geomaps.py) the figure as it is, half corrected and corrected, x1.56, x1.59 and x1.66 off on 42
                            # places of 20-40 %, x1.68, x1.66 and x1.66 on 45 of 40-70 %, x1.71, x1.77 and x1.88 on 64 over
                            # 70 %; marks at 40-70 % or 70-100 %, or none, were no better on the maps with a trend. An empty
                            # share counts as 0, which is the trend without its limestone term. (27 of over 100 sq mi, x1.67
                            # and x1.73)


def whole_records(flow_dir, sites, since):
    """02b's daily values (since: gauges_daily.csv.gz, from 1950 on, where the Natural Flows model starts) with the gauges'
    July-October days before them, from the whole records it keeps (daily_<site>.csv): 154 of its gauges were read by nobody,
    their summers all or mostly older, and the visits before 1950 had no gauge to say how the creeks ran."""
    old = [since]
    for k in sites:
        f = f"{flow_dir}/daily_{k}.csv"
        if os.path.exists(f):
            t = pd.read_csv(f, dtype={"date": str})
            t = t[t.date.str[5:7].isin([f"{m:02d}" for m in range(MONTHS[0], MONTHS[1] + 1)]).to_numpy(bool)]
            t = t.assign(date=pd.to_datetime(t.date), site_no=k)
            old.append(t[t.date < SINCE][["site_no", "date", "cfs"]])
    return pd.concat(old, ignore_index=True)


# another agency that keeps a USGS gauge going under USGS's own number: its days (written by flowmodels.py: site, date, cfs), how it writes the
# number, and who. Teton Creek near Driggs: USGS 1946-52 and 2013-15, Wyoming 2012 to today
CARRIED = [("../models/wy_seo_daily.csv.gz", "Discharge.Daily Mean@", "the Wyoming State Engineer's Office")]
SAME_DAYS, SAME_BY = 60, 1.1            # the two are one station where they have this many days together and lie this near in the middle


def carried_on(flow_dir, daily, sites):
    """The daily values with the days other agencies measured at USGS's gauges after USGS or between its years, and {site: (who, the first
    year that is theirs alone)}. A record that has no days with USGS's to show it is the same water stays out, and so does one that differs."""
    who, out = {}, [daily]
    for name, mark, by in CARRIED:
        f = os.path.join(flow_dir, name)
        if not os.path.exists(f):
            continue
        t = pd.read_csv(f, dtype={"site": str}, parse_dates=["date"])
        t = t[t.site.str.startswith(mark) & (t.cfs >= 0) & t.date.dt.month.between(*MONTHS)]
        t = t.assign(site_no=t.site.str[len(mark):])[["site_no", "date", "cfs"]]
        for k, v in t[t.site_no.isin(set(sites))].groupby("site_no"):
            own = daily[daily.site_no.eq(k)]
            both = v.merge(own[own.cfs > 0], on="date", suffixes=("", "_usgs"))
            if len(both) < SAME_DAYS or abs(np.log(np.maximum(both.cfs, FLOOR) / both.cfs_usgs).median()) > np.log(SAME_BY):
                continue
            v = v[~v.date.isin(own.date)]
            if len(v):
                out.append(v)
                after = v.date[v.date > own.date.max()]
                who[k] = (by, int((after if len(after) else v.date).min().year))
    return (pd.concat(out, ignore_index=True) if len(out) > 1 else daily), who


LATE = ("est", "n", "days", "y0", "lo", "hi", "least", "most", "ran")


def by_days(v, r, ok, kind):
    """What the days v (date, cfs) of a place measured by its days say: LATE's fields and spread. r: how the gauges around ran on
    them (Index.at()), ok: which of them count."""
    c = v.cfs.to_numpy(float)
    span = lambda x: (x.min(), x.max()) if kind != "short" else np.percentile(x, [10, 90])
    lo, hi = span(c)
    u, wet, days = np.log(np.maximum(c, FLOOR)) - np.nan_to_num(r), np.nan_to_num(r) >= USUAL, v.date.dt.date.nunique()
    least, most = (np.array(span(u[ok])) + (-np.log(OFF), np.log(OFF)) if ok.any() else
                   np.array(span(u)) + (-np.log(UNKNOWN), np.log(OFF)) if days >= MIN_VISITS
                   else (-np.inf, np.log(max(c[wet].max(), FLOOR) * OFF)) if wet.any() else (np.nan, np.nan))
    return dict(est=np.median(u[ok]) if ok.any() else np.nan, n=min(ok.sum(), 10), days=days, y0=v.date.dt.year.min(), lo=lo, hi=hi,
                least=least, most=most, ran=np.median(r[np.isfinite(r)]) if np.isfinite(r).any() else np.nan,
                spread=np.std(u[ok], ddof=1) if kind == "state" and ok.sum() >= 3 else np.nan)


def places(flow_dir, v2, crs, more=None):
    """Every place of the map with a measured late-summer flow: site, name, kind ("gauge", "short", "hand"; "state": another
    agency's crews, more: states(), with who measured and the row of the reach it stands on), geometry (crs),
    ka (km2, NaN unknown), est (ln cfs: the usual low its days say), n (days that count: at most 10 of a short gauge), days,
    y0, y1, lo, hi (cfs, July-October; a short gauge's middle 80 % of days), least, most (ln cfs: the usual low its days
    allow, NaN: they say too little), ran (ln: how the gauges around ran on them, against their usual low), old (a record
    before 1950, below), path (NHDPlus's river line), alone (a gauge that says what its own stretch carries and nothing of any
    other creek: a dam, a canal or a big spring sets its summers, it is as good as dry, or it stands at a dam), today (alone:
    by summers since DAMS_SINCE), late (what the record says by its days since DAMS_SINCE alone, where it is older too: LATE; for a
    place below a dam). attrs["unread"]: the gauges downloaded that are none, and why."""
    import geopandas as gpd, flowlib
    f = lambda n: f"{flow_dir}/{n}"
    d = pd.read_csv(f("gauges_daily.csv.gz"), dtype={"site_no": str}, parse_dates=["date"])
    g = gpd.read_file(f("gauge_sites.gpkg")).to_crs(4326)
    g = pd.DataFrame({"site_no": g.site_no.astype(str), "name": g.station_nm, "lat": g.geometry.y, "lon": g.geometry.x,
                      "area_km2": pd.to_numeric(g.drain_area_va, errors="coerce") * 2.58999,
                      "y0": g.begin_date.astype(str).str[:4].astype(int),
                      "y1": g.end_date.astype(str).str[:4].astype(int)}).drop_duplicates("site_no")
    d, kept = carried_on(flow_dir, d, g.site_no)
    g["y1"] = np.maximum(g.y1, d[d.site_no.isin(kept)].groupby("site_no").date.max().dt.year.reindex(g.site_no).fillna(0).to_numpy()).astype(int)
    days = whole_records(flow_dir, g.site_no, d)
    ix = Index(days, g)
    today, whole = yearly_lows(d).notna().sum(axis=1), yearly_lows(days)
    today = set(today.index[today >= 5])                        # (enough summers since 1950 for a usual low of their own)
    s = pd.read_csv(f(SITES), dtype={"site_no": str}).set_index("site_no")
    a = g.set_index("site_no").area_km2
    mean = (d.groupby("site_no").cfs.mean() / a.where(a > 0)).median()          # cfs a km2
    out, why, full, half = [], {}, g.set_index("site_no"), half_days(days)
    for k in full.index:
        # A gauge whose summers don't go with the map's (a dam, a canal or a big spring sets them) says nothing of other creeks,
        # nor does one as good as dry, or one at a dam. What its own stretch carries it measured, though, and until 2026-12-31
        # nobody read it: the Smith River's below Philpott Dam (231 cfs, the card 123), Lick Run's big spring in Roanoke (5.7,
        # 1.3), Indian Creek's at Alpine (dry in seven summers, 22). Their summers before 1980 are x1.20 off their own since 2011
        # (15 gauges outside California), the cards there were x1.49 off
        goes = ix.goes.get(k, 1.0) >= 0.6
        if goes and k not in today:
            continue                                            # (measured by its days, as the short ones: below)
        alone = not goes or k not in ix.low.index or plumbed(full.name[k])
        if alone and not itself(full.name[k]):
            why[k] = NO_CREEK
            continue
        low, now = own_low(whole.loc[k]) if alone else (ix.low[k], True)
        said = lambda low, y0: dict(est=np.log(low), n=99, days=999, y0=y0, lo=low, hi=low, least=np.log(low / OFF), most=np.log(low * OFF), ran=0.0)
        late = whole.loc[k].dropna()
        summers = (int(late.index.min()), int(late.index.max()))
        late = late[late.index >= DAMS_SINCE]
        out.append(dict(site=k, name=full.name[k], kind="gauge", lat=full.lat[k], lon=full.lon[k], ka=full.area_km2[k],
                        **said(low, full.y0[k]), y1=full.y1[k], old=False, alone=alone, today=now, half=half.get(k, np.nan), summers=summers,
                        late=said(own_low(late)[0], late.index.min()) if full.y0[k] < DAMS_SINCE and len(late) >= 5 else None,
                        **({"kept": kept[k]} if k in kept else {})))
    # the gauges with too few summers since 1950 are measured places as the short ones are, by all their days: NHDPlus never
    # read them, so they tie nothing (tie()), and below a dam they say nothing of today (DAMS_SINCE). Where the record goes on
    # after 1950, the days before it say the usual low since within x1.15 (363 gauges; x1.12 outside California), where hidden
    # places come to x1.34. old: such a gauge, or visits before 1950 only. It speaks for its own stretch and stays out of the
    # fit: put into it, the other hidden places gained nothing (1,914: rms 0.760 and 0.761)
    done = set(why) | {x["site"] for x in out}
    older = days[days.site_no.isin(set(full.index) - done)]
    s = pd.concat([s, full.loc[~full.index.isin(s.index), ["name", "lat", "lon", "area_km2"]]])
    hand, short = (pd.read_csv(f(n), dtype={"site_no": str}) for n in (HAND, SHORT))
    kinds, left = [(hand, "hand"), (pd.concat([short, older[~older.site_no.isin(short.site_no)]]), "short")], {}
    if more is not None:
        left = dict(more.attrs.get("left", {}))
    if more is not None and len(more):
        theirs = ~copied(more, pd.concat([hand, short, d.assign(date=d.date.dt.strftime("%Y-%m-%d"))]), s, crs)
        left["every day of it is USGS's own figure"] = more.site.nunique() - more.site[theirs].nunique()
        more = more[theirs]
        kinds.append((more.rename(columns={"site": "site_no"})[["site_no", "date", "cfs"]], "state"))
        s = pd.concat([s, more.drop_duplicates("site").set_index("site")[["name", "lat", "lon", "area_km2", "who", "row", "whole", "own"]]])
    for q, kind in kinds:
        q = q.assign(date=pd.to_datetime(q.date))               # (a map without any: an empty table)
        q = q[q.date.dt.month.between(*MONTHS) & (q.cfs >= 0) & q.site_no.isin(s.index) & ~q.site_no.isin(done)]
        for k, v in q.groupby("site_no"):
            p = s.loc[k]
            if kind in ("hand", "state") and p.area_km2 > 0:
                v = v[v.cfs <= FLOOD * mean * p.area_km2]
            if not len(v):
                continue
            r = ix.at(p.lat, p.lon, v.date, but=(k,))
            ok = np.isfinite(r) & (np.abs(r) < USUAL)
            old = k in full.index or not (ok & (v.date >= SINCE).to_numpy(bool)).any()
            if not old:                                         # (visits since 1950 before older ones)
                ok &= (v.date >= SINCE).to_numpy(bool)
            if kind == "state" and p.whole and np.median((np.log(v.cfs.clip(lower=FLOOR)) - np.nan_to_num(r))[ok if ok.any() else slice(None)]) < np.log(COARSE):
                left["too little water for flows written in whole cfs"] = left.get("too little water for flows written in whole cfs", 0) + 1
                continue
            late = (v.date.dt.year >= DAMS_SINCE).to_numpy(bool)
            out.append(dict(site=k, name=p["name"], kind=kind, lat=p.lat, lon=p.lon, ka=p.area_km2, **by_days(v, r, ok, kind),
                            y1=v.date.dt.year.max(), old=bool(old and ok.any()),
                            late=by_days(v[late], r[late], (np.isfinite(r) & (np.abs(r) < USUAL))[late], kind)
                            if not late.all() and v.date[late].dt.date.nunique() >= MIN_VISITS else None,
                            **(dict(who=p.who, row=int(p.row), own=bool(p.own)) if kind == "state" else {})))
    p = pd.DataFrame(out)
    if "who" in p:
        near = beside(p, crs)
        left["USGS measured there"] = int(near.sum())
        p = p[~near]
    p = p.sort_values(["n", "days"], ascending=False, kind="stable").drop_duplicates(["site", "old"])
    named = p["name"].map(plumbed).astype(bool)
    bad = named & ~p["name"].map(itself).astype(bool)
    p["alone"] = (p.alone.eq(True) if "alone" in p else False) | named
    why.update({k: NO_CREEK for k in p.site[bad]})
    p = p[~bad].reset_index(drop=True)
    p["ka"] = p.ka.where(p.ka > 0)
    c, lo, hi = CALIB
    small = c * np.clip((np.log(hi) - np.log(p.ka)) / np.log(hi / lo), 0, 1).fillna(0.0) * p.kind.ne("gauge")
    for k in ("est", "least", "most"):
        p[k] += small
    p["late"] = [{**x, **{k: x[k] + by for k in ("est", "least", "most")}} if isinstance(x, dict) else None for x, by in zip(p.late, small)]
    p = gpd.GeoDataFrame(p, geometry=gpd.points_from_xy(p.lon, p.lat), crs=4326).to_crs(crs)
    path = pd.read_csv(f("nhdplus_v2_paths.csv")).drop_duplicates("comid").set_index("comid").levelpathi
    p["path"] = flowlib.match_points(p.geometry, p.ka, v2, max_dist=250).map(path).to_numpy(float)
    # every gauge 02b downloaded is a place here, or has its reason (119 with no day since 1950 had none, 2026-12-29)
    got = {n[6:-4] for n in os.listdir(flow_dir) if n.startswith("daily_") and n.endswith(".csv")} | set(full.index)
    for k in got - set(p.site) - set(why):
        n = f(f"daily_{k}.csv")
        why[k] = ("USGS has no daily value of it" if os.path.exists(n) and os.path.getsize(n) < 20 else
                  "no July-October day" if k in full.index or k in set(short.site_no) else "its days are in no table")
    p.attrs["unread"] = {k: why[k] for k in sorted(got - set(p.site))}
    p.attrs["mean"], p.attrs["left"] = mean, {k: n for k, n in left.items() if n}
    return p


def copied(more, usgs, sites, crs):
    """Per row of states() whether its flow is what USGS has for that day within COPY_M (to half a per cent)."""
    import geopandas as gpd, shapely
    at = lambda t: gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), index=t.index, crs=4326).to_crs(crs)
    u = usgs[usgs.site_no.isin(sites.index) & usgs.date.isin(more.date.unique()) & (usgs.cfs > 0)]
    v = more.reset_index(drop=True).rename_axis("i").reset_index()[["i", "site", "date", "cfs"]].merge(u, on="date", suffixes=("", "_u"))
    v = v[np.abs(v.cfs / v.cfs_u - 1) < 0.006]
    a, b = at(more.drop_duplicates("site").set_index("site")), at(sites[~sites.index.duplicated()])
    v = v[shapely.distance(a.reindex(v.site).values, b.reindex(v.site_no).values) <= COPY_M]
    return np.isin(np.arange(len(more)), v.i.unique())


def beside(p, crs):
    """Per row of places()' table whether it is another agency's place where USGS has one that says something: within SAME_M,
    and of like drainage where USGS gives its own."""
    import geopandas as gpd, shapely
    g = gpd.GeoSeries(gpd.points_from_xy(p.lon, p.lat), crs=4326).to_crs(crs).values
    ka, ours = pd.to_numeric(p.ka).to_numpy(float), np.flatnonzero(p.kind.ne("state") & (p.est.notna() | p.most.notna()))
    i, j = shapely.STRtree(g[ours]).query(g, predicate="dwithin", distance=SAME_M)
    with np.errstate(all="ignore"):
        like = ~(np.abs(np.log(ka[i] / ka[ours[j]])) >= np.log(LIKE))
    out = np.zeros(len(p), bool)
    out[i[like]] = True
    return out & p.kind.eq("state").to_numpy()


# USGS's published low-flow statistics (GageStats, flowstats.py) as a usual low: ln(ours) - ln(theirs), the middle of 230-650
# gauges on 14 maps each, best first (typical error x1.15, x1.10, x1.19, x1.20, x1.22, x1.24, x1.33, x1.42)
STATS = {"M30D2Y": 0.22, "M14D2Y": 0.37, "D80": -0.07, "D90": 0.29, "M7D2Y": 0.43, "D95": 0.55, "M30D10Y": 0.86, "M7D10Y": 1.03}
STAT_DAYS = 4               # it weighs as four visits do
STAT_YEARS = 5              # of record at least, where the source says
WATER = r"\b(?:C|CR|CRK|CREEK|R|RIVER|RUN|RN|BROOK|BK|BRANCH|BR|FORK|FK|PRONG|PR)\b"


def published(flow_dir, p, crs):
    """The stations with a published low flow and none of ours (p: places()), as rows of p: kind "stat". They speak for their
    own stretch and stay out of the fit: put into it, the other hidden places gained nothing on 10 maps (2026-12-29), but at
    places we have measured ourselves the published figure came nearer to that than the card did with the place hidden (221
    by hand: x1.46 -> x1.31 off; 81 short gauges: rms 1.11 -> 0.63). 20 stations of the Smokies' own, read by nobody
    before, found the model x2.15 off and the corrected cards x1.23."""
    import geopandas as gpd, flowlib
    f = [f"{flow_dir}/stats/gagestats_{n}.csv.gz" for n in ("sites", "stats")]
    if not all(map(os.path.exists, f)):
        return p.iloc[:0]
    g, v = (pd.read_csv(x, dtype={"code": str}, low_memory=False) for x in f)
    if "stat" not in v or v.stat.isna().all():                  # (read before the statistics had names)
        print("NOTE: USGS's published low flows have no names here: run flowstats.py again")
        return p.iloc[:0]
    v = v[v.stat.isin(STATS) & v.unit.eq("ft^3/s") & (v.value >= 0)
          & ~(pd.to_numeric(v.years_of_record) < STAT_YEARS)]                # (the Winooski's, of one year: no flow at all)
    v = v.assign(o=v.stat.map({k: i for i, k in enumerate(STATS)}), pref=v.preferred.eq(True)).sort_values(
        ["o", "pref"], ascending=[True, False], kind="stable").drop_duplicates("code").set_index("code")
    read = set(p.site[p.est.notna() | p.most.notna()]) | set(p.attrs["unread"])         # (places whose visits say something)
    g = g[g.code.isin(v.index) & ~g.code.isin(read) & g.agency_id.eq(1) & ~g.is_regulated.eq(True)].drop_duplicates("code")
    nm = g.name.fillna("")
    g = g[nm.str.contains(WATER, case=False) & ~nm.str.contains(NOT_A_CREEK, case=False)
          & (~nm.str.contains(flowlib.PLUMBING, case=False) | nm.str.contains(flowlib.ABOVE, case=False))]
    if not len(g):
        return p.iloc[:0]
    s = pd.read_csv(f"{flow_dir}/{SITES}", dtype={"site_no": str}).drop_duplicates("site_no").set_index("site_no").area_km2
    ka = pd.to_numeric(g.drainage_sqmi).mul(2.58999) if "drainage_sqmi" in g else pd.Series(np.nan, index=g.index)
    ka = ka.fillna(g.code.map(s))
    q = v.value.reindex(g.code).to_numpy(float)
    low = np.log(np.maximum(q, FLOOR)) + v.stat.reindex(g.code).map(STATS).to_numpy(float)
    out = pd.DataFrame({"site": g.code, "name": g.name, "kind": "stat", "lat": g.lat, "lon": g.lon, "ka": ka.where(ka > 0),
                        "est": low, "n": STAT_DAYS, "days": STAT_DAYS, "y0": np.nan, "y1": np.nan, "lo": np.exp(low),
                        "hi": np.exp(low), "least": np.nan, "most": np.nan, "ran": 0.0, "old": False, "path": np.nan})
    out = out[~(out.lo > FLOOD * p.attrs["mean"] * out.ka)]      # (Schenks Branch, 1.4 sq mi: 2,913 "cfs")
    return gpd.GeoDataFrame(out, geometry=gpd.points_from_xy(out.lon, out.lat), crs=4326).to_crs(crs)


# ---- the places other agencies' crews measured (data/state_flows.csv.gz, tools/stateflows.py) ----
STATES = f"{os.path.dirname(os.path.dirname(os.path.realpath(__file__)))}/data/state_flows.csv.gz"
_WATERS = {"CREEK", "RIVER", "RUN", "BRANCH", "BROOK", "FORK", "PRONG", "KILL", "STREAM"}
_ON = r"\b(?:ON|OVER)\b|[@(\[]"               # after these a station's name may give its creek last ("Rt 11 Bridge over Cooks Creek")
_TRIB = r"\b(?:TRIB|TRIBS|TRIBUTARY|TR|UNT|UT|UNNAMED)\b"
_ROAD = r"\b(?:RT|RTE|ROUTE|HWY|HIGHWAY|SR|CR(?= ?\d)|US|RD|ROAD|ST|STREET|AVE|AVENUE|LANE|PIKE|BRIDGE)\b"


def its_creek(name):
    """What a station's name says of its creek: ("creek", words) a creek of that name first in it, ("code", letters) a creek's
    letters before its river mile ("CLOV15.7"), (None, None) nothing (a road, a park, a creek's tributary)."""
    t = re.sub(r"[.'\u2019`](?!\d)", "", name.upper()).strip() if isinstance(name, str) else ""
    code = re.match(r"([A-Z]{3,5}) ?\d+\.\d", t)
    if code:
        return "code", code.group(1)
    for x in [re.split(f"{_PLACE}|{_ON}", t, maxsplit=1)[0]] + [re.split(_PLACE, x)[0] for x in re.split(_ON, t)[1:]]:
        if re.search(_TRIB, x):
            return None, None
        road = re.search(_ROAD, x)
        w = " ".join(_SHORT.get(y, y) for y in x.replace("-", " ").split()).split()
        w = [y[:-1] if y.endswith("S") and len(y) > 3 else y for y in w if y not in ("THE", "OF")]
        while w and (w[0] in ("SITE", "STATION") or re.search(r"\d", w[0])):          # ("Site 3 Fishing Creek")
            w = w[1:]
        if _WATERS & set(w[1:]) and not road:
            return "creek", w
    return None, None


def _of(w, c):
    """Whether the station's words w give the reach's creek c (creek()): they begin with it and go on with no more of a
    creek's name. "Fishing Creek Lower", "Lower Fishing Creek" and "East Fork Fishing" (for East Fork Fishing Creek) do,
    "Fishing Creek Left Branch" and "Little Fishing Creek" do not. White Oak Run is Whiteoak Run."""
    c = c.split() if isinstance(c, str) else []
    if not c:
        return False
    for v in (w, w[1:] if w[0] in ("UPPER", "LOWER") else []):
        if any("".join(v[:k]) == "".join(c) and not _WATERS & set(v[k:]) for k in range(1, len(v) + 1)):
            return True
    return w == c[:-1] and c[-1] in _WATERS and w[-1] not in _WATERS


def _spelled(w, c):
    """The same name but for a letter ("Cartoogachaye" and "Cartoogechaye Creek"): never North for South, or Mill for Hill."""
    import difflib
    c = c.replace(" ", "") if isinstance(c, str) else ""
    return any("".join(w[:k])[:1] == c[:1] and difflib.SequenceMatcher(None, "".join(w[:k]), c).ratio() >= 0.93 and not _WATERS & set(w[k:])
               for k in range(2, len(w) + 1)) if c else False


def _coded(code, c):
    """Whether a creek's code stands for the creek c: its first letter, and the others in their order ("KTTL": Kettle Creek)."""
    c = c.replace(" ", "") if isinstance(c, str) else ""
    i = iter(c)
    return c[:1] == code[0] and all(x in i for x in code)


def on_the_map(t, names, geoms, ka=None):
    """Per station of t (name, geometry; off_m: how far it may be off its point, drainage_sqmi: its drainage as its own file
    has it, both blank as a rule) the reach it stands on (-1: not known): the nearest within AT_M, or off_m, of the creek its
    own name gives. Nothing else will do: against the cards made of USGS's places alone 388 stations placed by name came to
    rms 0.87 (ln), 58 with no creek in their name on the only water of a size there to 1.19, 11 on an unnamed one to 1.37
    (2026-12-29). With ka (km2 per reach): none where the creek's reaches within off_m drain more than LIKE apart (it may
    stand above or below the side creek), or where the station's own drainage is no reach's there."""
    import shapely
    tree, out = shapely.STRtree(geoms), []
    n = len(t)
    off = pd.to_numeric(t["off_m"], errors="coerce").fillna(0).to_numpy(float) if "off_m" in t else np.zeros(n)
    its = pd.to_numeric(t["drainage_sqmi"], errors="coerce").to_numpy(float) * 2.58999 if "drainage_sqmi" in t else np.full(n, np.nan)
    for g, name, o, a in zip(t.geometry.values, t["name"], off, its):
        what, w = its_creek(name)
        j = tree.query(g, predicate="dwithin", distance=max(AT_M, o)) if what else []
        j = j[np.argsort(shapely.distance(geoms[j], g), kind="stable")] if len(j) else []
        own = [i for i in j if (_of if what == "creek" else _coded)(w, names[i])]
        if what == "creek":
            own = [i for i in own if names[i] == " ".join(w)] or own or [i for i in j if _spelled(w, names[i])]
        elif len({names[i] for i in own}) > 1:          # (a code that would do for two creeks there)
            own = []
        if ka is not None and own and a > 0:
            own = [i for i in own if 1 / LIKE < ka[i] / a < LIKE]
        elif ka is not None and own and o > AT_M and max(ka[i] for i in own) > LIKE * min(ka[i] for i in own):
            own = []
        out.append(own[0] if own else -1)
    return np.array(out, int)


COPY_M, SAME_M = 5000.0, 300.0      # a flow that is USGS's own of that day this near is a copy of it (378 of Pennsylvania's 1,912 days,
                            # read off the gauge for a water sample); places this near on water of like drainage are one
WHOLE, COARSE = 0.9, 2.5    # an agency that wrote this share of its flows under 10 cfs in whole cfs measured no finer (Virginia's
                            # and North Carolina's older records): a usual low under 2.5 cfs isn't known from them, and their 0
                            # is no dry creek


def program(place):
    """Whose station it is: the portal's organization, before the first hyphen of its id ("WVDEP_WIB_WQX-1234")."""
    return str(place).split("-")[0]


OWN = "own stretch"         # (state_flow_programs.csv, counts)
def sound(path):
    """The programs whose readings stood the test against the gauges around (tools/stateflow_programs.py's table beside the
    file of flows): West Virginia's volunteers were over 10 times off on 18 of 100 readings, where USGS's own visits by hand
    are on 8. One the table doesn't have was never tested, and doesn't count either. Returns {program: "yes", or OWN where
    its readings count on the stretch they were taken on and teach no other}."""
    f = path.replace("state_flows.csv.gz", "state_flow_programs.csv")
    if f == path or not os.path.exists(f):
        return {}
    t = pd.read_csv(f)
    return {p: c for p, c in zip(t.program, t.counts) if c in ("yes", OWN)}


def states(names, geoms, ka, mean, crs, path=STATES, programs=None):
    """What other agencies' crews measured in July to October on the reaches (names: creek() per reach, geoms, ka, mean: the
    yearly mean flow, cfs), a row a place and day: site, name, who (the agency), lat, lon, area_km2 (the reach's: their files
    give none), row (the reach), whole (written in whole cfs), date, cfs. A day that ran over the creek's yearly mean is
    left out: a local storm, with the gauges around at their usual low (nine creeks of West Virginia's mountains at 4 to 5
    cfs a sq mi, one day each in 2014). Places within SAME_M on one creek are one, under the name of the one with
    more days. own: they count for their own stretch only (sound()). programs: read these instead of the sound ones (the
    check of audit/scripts/state_flows.py). attrs["left"]: how many stations at the map's creeks aren't read, and why."""
    import geopandas as gpd, shapely
    cols = ["site", "name", "who", "lat", "lon", "area_km2", "row", "whole", "own", "date", "cfs"]
    none = pd.DataFrame(columns=cols)
    none.attrs["left"] = {}
    if not os.path.exists(path) or not len(geoms):
        return none
    t = pd.read_csv(path, dtype={"place": str})
    low = t[t.cfs < 10]
    whole = (low.cfs % 1 == 0).groupby(low.source).mean() >= WHOLE
    t = t[t.date.str[5:7].astype(int).between(*MONTHS) & t.how.ne("estimated")]        # ("estimated": by eye)
    one = t.drop_duplicates("place")
    g = gpd.GeoDataFrame(one, geometry=gpd.points_from_xy(one.lon, one.lat), crs=4326).to_crs(crs)
    x0, y0, x1, y1 = shapely.total_bounds(geoms)
    g = g.cx[x0 - AT_M:x1 + AT_M, y0 - AT_M:y1 + AT_M]
    if not len(g):
        return none
    near = shapely.STRtree(geoms).query(g.geometry.values, predicate="dwithin", distance=AT_M)[0]
    q = g.assign(row=on_the_map(g, names, geoms, np.asarray(ka, float)))
    left = {"their names don't say which creek, or not where on it": len(np.unique(near)) - int((q.row >= 0).sum())}
    q = q[q.row >= 0]
    counts = q.place.map(program).map(sound(path) if programs is None else dict.fromkeys(programs, "yes"))
    q["own"], good = counts.eq(OWN).to_numpy(bool), counts.notna().to_numpy(bool)
    left["their program's readings failed the test against the gauges, or were too few for it"] = int((~good).sum())
    q = q[good].reset_index(drop=True)
    if not len(q):
        none.attrs["left"] = left
        return none
    q["area_km2"] = np.asarray(ka, float)[q.row.to_numpy(int)]
    # places of one spot
    t = t[t.place.isin(q.place)]
    days = t.groupby("place").date.nunique().reindex(q.place).to_numpy()
    i, j = shapely.STRtree(q.geometry.values).query(q.geometry.values, predicate="dwithin", distance=SAME_M)
    a, c = np.log(q.area_km2.to_numpy(float)), np.asarray(names, object)[q.row.to_numpy(int)]
    ok = (np.abs(a[i] - a[j]) < np.log(LIKE)) & np.array([x == y for x, y in zip(c[i], c[j])], bool) & (q.own.to_numpy()[i] == q.own.to_numpy()[j])
    first, taken = np.full(len(q), -1), np.argsort(-days, kind="stable")
    for k in taken:
        if first[k] < 0:
            m = j[(i == k) & ok]
            first[m[first[m] < 0]] = k
    q["first"] = q.place.to_numpy(object)[first]
    t = t.merge(q[["place", "first"]], on="place").rename(columns={"first": "site"})
    who = t.groupby(["site", "source"]).date.nunique().rename("n").reset_index().sort_values(["site", "n"], ascending=[True, False], kind="stable")
    who = who.groupby("site").source.agg(lambda x: " and the ".join(dict.fromkeys(agency(v) for v in x)))
    t["whole"] = t.source.map(whole).fillna(False).to_numpy(bool)
    d = t.groupby(["site", "date"]).agg(cfs=("cfs", "median"), whole=("whole", "max")).reset_index()
    d = d.merge(q.rename(columns={"place": "site"})[["site", "name", "lat", "lon", "area_km2", "row", "own"]], on="site")
    wet = (d.cfs > np.asarray(mean, float)[d.row.to_numpy(int)]).to_numpy(bool)
    left["measured only while it ran over its yearly mean"] = d.site.nunique() - d.site[~wet].nunique()
    d = d[~wet]
    d["who"] = d.site.map(who)
    d = d[cols]
    d.attrs["left"] = left
    return d


_STATE_OF = {"NCDENR": "North Carolina DENR", "TDEC": "Tennessee DEC", "NJDEP": "New Jersey DEP", "PA": "Pennsylvania", "WV": "West Virginia"}         # (as they sign, with the state's name)


def agency(name):
    """An agency's name as a card says it: without what is in brackets, a shouted one in small letters, its state first."""
    t = re.sub(r"\s*\([^)]*\)", "", name.replace("&amp;", "&")).strip()
    of = re.search(r" - State of (.+)$", t)
    t = re.split(r" - |-(?=[A-Z][a-z])", t)[0].strip()
    if t.isupper() and " " in t:
        t = " ".join(w if len(w) == 2 and w != "OF" else w.capitalize() for w in t.split()).replace(" Of ", " of ")
    t = " ".join(_STATE_OF.get(w.split("-")[0], w) for w in t.split())
    return f"{of.group(1)} {t}" if of else t


JOIN_M = 25.0               # a reach's end this near another's start runs into it (cardflow.JOIN_M)
RIVER = 0.3                 # a reach on a model line with under this share of its drainage was not matched to it by its size (flowlib.match_points()):
                            # it lies in that river, and the drainage printed is the side creek's that comes in there


def network(geoms, ka):
    """Per drawn reach (lines run down): down, the reach it runs into, and up, its biggest arm (rows; -1: none)."""
    import shapely
    g = shapely.line_merge(np.asarray(geoms, object))
    a, b, n = shapely.get_point(g, 0), shapely.get_point(g, -1), len(g)
    out = []
    for at, ends in ((b, a), (a, b)):               # (from its lower end to the starts there, from its start to the ends)
        ok = np.flatnonzero(~shapely.is_missing(at))
        i, j = shapely.STRtree(ends).query(at[ok], predicate="dwithin", distance=JOIN_M) if len(ok) else (np.zeros(0, int),) * 2
        i = ok[i]
        k = i != j
        i, j = i[k], j[k]
        o, to = np.lexsort((j, -np.asarray(ka, float)[j], i)), np.full(n, -1)
        first = o[np.r_[True, i[o][1:] != i[o][:-1]]] if len(o) else o
        to[i[first]] = j[first]
        out.append(to)
    return out[0], out[1]


def its_line(path, ln_ka, down, up, lake):
    """Per reach the rows a, b of the reaches of the same creek whose river line, dam and model flow hold for it too, and how far
    the second counts (0 to 1); its own row: its own. The drawn creek is followed up its biggest arm, and down as long as it
    is that of the reach below and runs into no lake (lake: bool; Bryant Brook ends in Waterbury Reservoir). A reach without a river line of its own takes the line above it, else the one below, and the
    flow of both by the difference in drainage: 05b_flow.py found no line of its size beside it and scaled the river's
    further down, at that river's yield, and no measurement on the creek reached it (Pacific Creek: 52 cfs by its gauge, 161
    on a mile in between, 52 again). So does one on another line between two reaches of one line (the arm of a split that
    NHDPlus sends no water down: Willis River 20, 0.1, 22 cfs)."""
    path, ln_ka, n = np.asarray(path, float), np.asarray(ln_ka, float), len(path)
    a, b, t, known = np.arange(n), np.arange(n), np.zeros(n), np.isfinite(path)

    def first(i, to):
        k, was, seen = to[i], i, 0
        while k >= 0 and seen < 400 and (to is up or up[k] == was and not lake[k]):
            if known[k] and path[k] != path[i]:
                return k
            was, k, seen = k, to[k], seen + 1
        return -1

    def between(i, u, d):
        a[i], b[i] = (u if u >= 0 else d), (d if d >= 0 else u)
        x, y = abs(ln_ka[i] - ln_ka[a[i]]), abs(ln_ka[i] - ln_ka[b[i]])
        t[i] = x / (x + y) if x + y > 0 else 0.5
    for i in np.flatnonzero(~known | (known & (up >= 0) & (path != path[up]))):
        u, d = first(i, up), first(i, down)
        if not known[i]:
            if u >= 0 or d >= 0:
                between(i, u, d)
        elif u >= 0 and d >= 0 and path[u] == path[d] and abs(ln_ka[u] - ln_ka[d]) < HERE:
            k = i                   # (from the line's first stretch here the whole of it follows)
            while k >= 0 and path[k] == path[i] and k != d:
                between(k, u, d)
                k = down[k]
    return a, b, t


SAME, STEP = np.log(1.05), np.log(1.5)  # from a reach to the next with less drainage than SAME between them the model has no reason for
                            # a step over STEP (the smaller ones, a tenth here and there down a gauged river, are left)


def evened(y, ln_ka, dam, up, down, path, gauges):
    """ln of the model's flow per drainage with its own steps taken out: where it changes from a reach to the next of one
    creek with the same drainage (SAME) and no dam or diversion between, one NHDPlus line fitted to a gauge ends there,
    or another creek's begins (Meadow River: 14.8 cfs, 35.7 on the next stretch). The two sides meet at the step and come back to
    their own figures over HERE of drainage; the one with a gauge on it (gauges: path, ka) stays the more the nearer that
    is, and without one each goes half way."""
    g = {p: np.sort(np.log(v.to_numpy(float))) for p, v in gauges.dropna(subset=["path", "ka"]).groupby("path").ka}
    none = np.log(TIED[2])              # (as far as a gauge's fit goes)
    y, out = np.asarray(y, float), np.array(y, float)
    j = np.flatnonzero(up >= 0)
    i = up[j]
    step = y[j] - y[i]
    k = (np.abs(ln_ka[j] - ln_ka[i]) < SAME) & (dam[i] == dam[j]) & np.isfinite(step) & (np.abs(step) > STEP)
    for i, j, d in zip(i[k], j[k], step[k]):
        above, below = (ln_ka[i] - x for x in (g.get(path[i], np.zeros(0)), g.get(path[j], np.zeros(0))))
        above = min(above[above >= 0].min(initial=none), none) + 0.01
        below = min(-below[below < 0].max(initial=-none), none) + 0.01
        for at, to, by in ((i, up, d * above / (above + below)), (j, down, -d * below / (above + below))):
            start, was, n = ln_ka[at], at, 0
            while at >= 0 and n < 400 and (to is up or n == 0 or up[at] == was) and dam[at] == dam[i]:
                left = 1 - abs(ln_ka[at] - start) / HERE
                if left <= 0:
                    break
                out[at] += by * left
                was, at, n = at, to[at], n + 1
    return out


def features(s, paths, gauges):
    """What the correction reads of the reaches s (metric CRS; sid, area_full_km2, area_km2, dry_cfs, comid, flow_src,
    below_dam, carb_ws, water_class, flow_from): x, y (m, the reach's middle), ka, ln_ka, ours (ln cfs), carb, path (NaN: its
    own line isn't NHDPlus's: 05b_flow.py scaled it from the creek below), dam (what holds or takes its water, "|" nothing),
    keep (0 to 1: how far today's figure stands against the trend: TIED, LIMY, BIG), down, up (network()). path, dam and cfs
    are the creek's own where another stretch of it says them (its_line()); ka is the river's where the reach lies in one
    (RIVER, by line_km2, the drainage of its model line). gauges: path, ka of the map's gauges (places(): kind "gauge")."""
    gauges = gauges[~gauges.alone] if "alone" in gauges else gauges          # (NHDPlus's natural flows aren't fitted to these)
    mid = s.geometry.interpolate(0.5, normalized=True)
    ka = printed = s.area_full_km2.fillna(s.area_km2).to_numpy(float)
    if "line_km2" in s:
        line = pd.to_numeric(s.line_km2).to_numpy(float)
        ka = np.where(s.flow_src.eq("model").to_numpy(bool) & (ka < RIVER * line), line, ka)
    text = lambda c: s[c].where(s[c].notna(), "").astype(str).to_numpy(object) if c in s else np.full(len(s), "", object)
    r = pd.DataFrame({"sid": s.sid.to_numpy(object), "x": mid.x.to_numpy(), "y": mid.y.to_numpy(), "ka": ka,
                      "ln_ka": np.log(np.maximum(ka, .01)), "cfs": pd.to_numeric(s.dry_cfs).to_numpy(float), "dam": text("below_dam"),
                      "carb": pd.to_numeric(s.carb_ws).fillna(0.0).to_numpy(float) if "carb_ws" in s else 0.0,
                      "creek": [creek(n) for n in s["name"]] if "name" in s else None,
                      "mean": pd.to_numeric(s.q_ann_cfs).to_numpy(float) * ka / np.maximum(printed, .01) if "q_ann_cfs" in s else np.nan}, index=s.index)
    r["path"] = s.comid.map(paths).where(~s.flow_src.eq("scaled")).to_numpy(float)
    r["dam"] += "|" + pd.Series(text("below_div"), index=r.index)          # (a diversion parts a creek as a dam does)
    r["down"], r["up"] = network(s.geometry.values, ka)
    a, b, t = its_line(r.path.to_numpy(float), r.ln_ka.to_numpy(float), r.down.to_numpy(int), r.up.to_numpy(int),
                       r.dam.str.startswith("in:").to_numpy(bool))
    of = a != np.arange(len(r))
    with np.errstate(all="ignore"):
        y = np.log(np.where(r.cfs > 0, r.cfs / ka, np.nan))
    y = np.where(np.isfinite(y[a]) & np.isfinite(y[b]), (1 - t) * y[a] + t * y[b], np.where(np.isfinite(y[a]), y[a], y[b]))
    r["path"] = r.path.to_numpy(float)[a]
    r["dam"] = np.where(of, r.dam.str.removeprefix("in:").to_numpy(object)[a], r.dam)
    y = evened(y, r.ln_ka.to_numpy(float), r.dam.to_numpy(object), r.up.to_numpy(int), r.down.to_numpy(int),
               r.path.to_numpy(float), gauges)
    with np.errstate(all="ignore"):
        r["cfs"] = np.where(np.isfinite(y) & (r.cfs > 0), np.exp(y) * ka, r.cfs)
    r["ours"] = np.log(np.maximum(r.cfs, FLOOR))
    r["keep"] = np.max([tie(r.path.to_numpy(float), r.ln_ka.to_numpy(float), gauges),
                        np.clip((r.carb - LIMY[0]) / (LIMY[1] - LIMY[0]), 0, 1),
                        np.clip((r.ln_ka - np.log(BIG[0])) / np.log(BIG[1] / BIG[0]), 0, 1)], axis=0)
    r["ok"] = (r.cfs > 0) & (r.ka > 0) & ~s.water_class.eq("reservoir") & (s.flow_from.isna() if "flow_from" in s else True)
    r["free"] = r.ok & (r.dam == "|")
    return r


def tie(path, ln_ka, gauges):
    """0 to 1 per reach: how far its river line's flow is already fitted to a gauge (TIED)."""
    g = gauges.dropna(subset=["path", "ka"])
    by = {k: np.log(v.to_numpy(float)) for k, v in g.groupby("path").ka}
    lo, hi, end = np.log(TIED)
    out = np.zeros(len(path))
    for i, (p, a) in enumerate(zip(path, ln_ka)):
        if p in by:
            q = by[p] - a
            up = np.clip((end - q) / (end - hi), 0, 1)                     # a bigger gauge below
            down = np.clip((q - lo) / np.log(1.5) + 1, 0, 1)               # a smaller one above
            out[i] = np.max(np.minimum(up, down))
    return out


FAR_M, ALIKE = 600.0, 1.25  # a place farther off than AT_M is on the creek of its own name whose drainage is within ALIKE of its own: USGS's old
                            # points lie that far off (2026-12-30: 5 of Jackson's gauges and 12 of Lexington's were read by nobody, Teton Creek's
                            # near Driggs among them, 730 ft off: 82 cfs on the card, where ten summers read 28)
FIT_M = 700.0               # no reach this near has the station's own drainage: ours is wrong there, or its figure
LEAST_OF, MOST_BY_HAND = 0.5, 2.0       # ... ours is at least half of it (less is a side channel or a piece at a map's edge),
                            # and for a place visited by hand at most twice (its point, too, may be wrong)


def own_creek(names, ka, name, k, kind, near, wide):
    """The reach of `near` (rows, nearest first) the station stands on where none there drains as it does: the creek of its own
    name, and no reach of `wide` has its drainage k. None: there is none. NHDPlus sends 256 sq mi of closed lava plain
    down Bear Creek (Shasta), so its gauge (84 sq mi, dry in September; the model: 57 cfs) was read by nobody, as those of
    Fall River (410 cfs in late summer; 62) and Rising River (230; 0.5). Which drainage is right doesn't matter to the flow:
    it was measured there. Cut to USGS's drainage the model's figures came no nearer (Fall River's to 20 cfs: the plain's
    rain comes up in its springs)."""
    c = creek(name)
    if c is None or ((ka[wide] / k < LIKE) & (k / ka[wide] < LIKE)).any():
        return None
    most = MOST_BY_HAND if kind == "hand" else np.inf
    return next((i for i in near if names[i] == c and LEAST_OF <= ka[i] / k <= most), None)


def on_reaches(p, r, geoms):
    """The places p with the reach each stands on (row of r; -1: none): the nearest within AT_M whose drainage is like its
    own, the creek of its name before another; else own_creek(). Returns p's rows on a reach with the reach's features,
    `ours` brought to the place's own drainage; use: its usual low is known and the model has a figure there, so the
    correction may read it; aside: it speaks for its own stretch alone, and stays out of the fit (a record before 1950, a
    published figure, a creek whose drainage is off: off, its ka is the reach's; another agency's place below a dam, or of a
    program that counts there only: own); fed:
    its usual low is over the yearly mean its drainage yields, so its water comes from beyond it (Fish Creek at Wilson, 137
    cfs, Mossy Creek, the Metolius; a canal's feeder): it carries along its own river line and teaches no other creek."""
    import shapely
    t, ka, row, off = shapely.STRtree(geoms), r.ka.to_numpy(float), [], []
    names = r.creek.to_numpy(object) if "creek" in r else np.full(len(r), None, object)
    known = p.row.to_numpy(float) if "row" in p else np.full(len(p), np.nan)         # (states(): by the creek's name, there)
    for g, k, name, kind, at in zip(p.geometry.values, p.ka.to_numpy(float), p["name"], p.kind, known):
        if np.isfinite(at):
            row.append(int(at))
            off.append(False)
            continue
        j = t.query(g, predicate="dwithin", distance=AT_M)
        j = j[np.argsort(shapely.distance(geoms[j], g), kind="stable")]
        if np.isfinite(k):
            ok = j[(ka[j] / k < LIKE) & (k / ka[j] < LIKE)]
            if not len(ok) and creek(name) is not None:
                w = t.query(g, predicate="dwithin", distance=FAR_M)
                w = w[(ka[w] / k < ALIKE) & (k / ka[w] < ALIKE) & (names[w] == creek(name))]
                ok = w[np.argsort(shapely.distance(geoms[w], g), kind="stable")][:1]
            own = own_creek(names, ka, name, k, kind, j, t.query(g, predicate="dwithin", distance=FIT_M)) if not len(ok) else None
        else:                       # no drainage given: only where the reaches around are of one size
            ok, own = j if len(j) and ka[j].max() < 2 * max(ka[j].min(), .01) else j[:0], None
            c = creek(name)         # ... and never on a creek of another name (Trail Creek's side channel, 0.3 cfs, on Fish Creek, 190)
            ok = ok[[c is None or not isinstance(names[i], str) or _of(c.split(), names[i]) or _spelled(c.split(), names[i]) for i in ok]]
        same = ok[names[ok] == creek(name)]
        ok = same if len(same) else ok
        row.append(ok[0] if len(ok) else -1 if own is None else own)
        off.append(own is not None)
    q = p.assign(row=row, off=off)
    q = q[q.row >= 0].reset_index(drop=True)
    f = r.iloc[q.row.to_numpy(int)].reset_index(drop=True)
    q["ka"] = q.ka.fillna(f.ka).where(~q.off, f.ka)
    for c in ("carb", "dam", "keep", "sid", "free", "ok"):
        q[c] = f[c]
    q["on"] = f.creek if "creek" in f else None
    q["path"] = f.path.fillna(q.path)
    # below a dam a record that goes back before the dams, and ended or thinned out since, says today's low by its days since then
    # (Flat Creek near Jackson, 1933-1993: 23 cfs, where the card stood at 64)
    alone = q.alone.eq(True) if "alone" in q else pd.Series(False, index=q.index)
    now = (q.y0 >= DAMS_SINCE) | (q.kind.eq("gauge") & (q.y1 >= FIRST_YEAR + 5))
    now = now.where(~(alone & q.kind.eq("gauge")), q.today.eq(True)) if alone.any() else now
    for i in np.flatnonzero(q.dam.ne("|") & ~now & q.late.map(lambda x: isinstance(x, dict))) if "late" in q else ():
        for c in LATE:
            q.loc[i, c] = q.late[i][c]
        now[i] = True
    q["ln_ka"], q["ln_at"] = np.log(q.ka), f.ln_ka
    q["ours"] = f.ours + np.clip(q.ln_ka - f.ln_ka, -np.log(LIKE), np.log(LIKE))
    q["x"], q["y"] = q.geometry.x, q.geometry.y
    q["fed"] = (q.est > np.log(np.maximum(f["mean"] * (q.ka / f.ka).clip(1 / LIKE, LIKE), FLOOR))) if "mean" in f else False
    q["open"] = q.free
    q["free"] &= ~q.fed
    q["ok"] &= q.dam.eq("|") | now
    # a gauge that found its creek as good as dry, and hasn't a summer since FIRST_YEAR to say it still is, sets no figure and teaches
    # nobody (the user: never show a wet creek as dry. Of 21 such records that go on into these years 7 are over 0.05 cfs today). The
    # estimate stands, and the card tells of the gauge beside it (once_dry())
    last = np.array([x[1] if isinstance(x, tuple) else y for x, y in zip(q.summers if "summers" in q else [None] * len(q), q.y1)], float)
    # (a short one none of whose days say the usual low holds the figure by the most it found: held())
    low = q.est.fillna(q.most) if "most" in q else q.est
    q["ended"] = (q.ok & q.kind.isin(["gauge", "short"]) & (low < np.log(5 * FLOOR)) & (last < FIRST_YEAR)).to_numpy(bool)
    q["ok"] &= ~q.ended
    q["use"] = q.ok & q.est.notna() & (q.n > 0) & ~(q.kind.eq("stat") & ((q.est - q.ours).abs() > RESIDUAL))
    # (another agency's place below a dam or a diversion: for its own stretch, where USGS's speak for what the dam lets by too)
    q["aside"] = alone | q.old.astype(bool) | q.off | q.kind.eq("stat") | (q.kind.eq("state") & q.dam.ne("|")) | (q.own.eq(True) if "own" in q else False) | (f.lake if "lake" in f else False)
    return q


def spring_fed(r, q):
    """Per row of r whether its river line's nearest measured place, by drainage, is a fed one (on_reaches()): the trend and
    the learned figure say nothing of it."""
    out, z = np.zeros(len(r), bool), q[(q.use & ~q.aside & q.path.notna()).to_numpy(bool)]
    for (path, dam), v in z.groupby(["path", "dam"]) if z.fed.any() else []:
        if v.fed.any():
            i = np.flatnonzero((r.path.eq(path) & r.dam.eq(dam)).to_numpy(bool))
            gap = np.abs(r.ln_ka.to_numpy(float)[i, None] - v.ln_ka.to_numpy(float))
            out[i] = v.fed.to_numpy(bool)[gap.argmin(axis=1)]
    return out


SPRING_M = 1609.0
SPRINGS = f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/data/spring_flows.csv.gz"
FED = 0.5                   # springs on record that give this share of a creek's low flow make it spring-fed in full


def springs(s, low, down, path=SPRINGS):
    """Per reach of s how far our own marks call it spring-fed (0 to 1): the share of its watershed on limestone, from LIMY[0]
    to LIMY[1], or that of its low flow (low, cfs) which springs with a flow on record of DRY or more give (path: measured, listed or
    allowed by a water right; the live-score work's table of the inventories' springs, 2026-12-29). A spring's water comes
    in at the drawn reach nearest to it, within a mile, and runs down the creek (down: network()). Until 2026-12-30 every
    reach within a mile of a spring was marked, a spring of 0.1 cfs beside a creek of 33 among them, and none past the
    mile: on Jackson, where the marked ones keep the model's figure and the others take a third of it, creeks went up and
    down by x3 at 22 such places. There the correction stays as USGS's places alone have it, the
    fed ones among those that teach (usgs_alone()). 32 measured places are fed, on 16 creeks, 12 of them on Fish Creek at
    Wilson: with their river hidden rms 1.67 by the old way, 1.91 where they teach nobody, 1.73 with these marks, all of
    that by Fish Creek's; letting them teach the marked reaches gave 1.77, every reach 1.69 (squares hidden). So few can't
    show that a mark works. A spring NHD maps within a mile is no mark: it is on 17,000 mi, and sent two creeks of
    audit/scripts/state_flows.py's check set back to 2.4 and 3.5 times what was measured."""
    import geopandas as gpd, shapely
    out = np.clip((pd.to_numeric(s.carb_ws).fillna(0.0).to_numpy(float) - LIMY[0]) / (LIMY[1] - LIMY[0]), 0, 1) if "carb_ws" in s else np.zeros(len(s))
    if os.path.exists(path):
        t = pd.read_csv(path)
        t = t[t.cfs >= DRY]
        g = gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(s.crs)
        k, i = shapely.STRtree(s.geometry.values).query_nearest(g.values, max_distance=SPRING_M, all_matches=False)
        cfs = np.zeros(len(s))
        for j, q in zip(i, t.cfs.to_numpy(float)[k]):
            for _ in range(2000):               # (on down the creek; the drawn network has no rings, but a cut one might)
                cfs[j] += q
                j = down[j]
                if j < 0:
                    break
        out = np.maximum(out, np.clip(cfs / np.maximum(np.asarray(low, float), FLOOR) / FED, 0, 1))
    return out


YEAR_DAYS, MEAN_YEARS = 350, 3


def yearly_mean(flow_dir, site):
    """The mean flow (cfs) of a gauge's whole years, by 02b's whole record; NaN with fewer than MEAN_YEARS."""
    f = f"{flow_dir}/daily_{site}.csv"
    if not os.path.exists(f):
        return np.nan
    d = pd.read_csv(f, dtype={"date": str})
    y = d[d.cfs >= 0].groupby(d.date.str[:4]).cfs.agg(["mean", "size"])
    y = y["mean"][y["size"] >= YEAR_DAYS]
    return float(y.mean()) if len(y) >= MEAN_YEARS else np.nan


# ---- the correction: ln(measured usual low) - ln(the model's), over a map ----
# One Gaussian process a map. Off the gauged lines a trend (a constant, the model's own low flow per sq mi, drainage, the
# share of limestone, and places near by), and along one river line what its own gauges and measured places say. Variances
# in ln2, fitted once on all maps' hidden places and the same for every map (2026-12-29)
HP = dict(const=.5, yld=.15, area=.05, lime=.5, near=.3, near_mi=15.0, near_ln=1.5, line=.30, line_ln=1.5, own=.05, visit=.30)
MOST = np.log(5.0)          # no figure moves by more than this, but where the stretch itself was measured
# (Tried 2026-12-29 for Jackson's low foothill creeks, which the trend takes too far down, and not built: the reach's elevation in
# the trend, or one river basin, each side of the Tetons its own. 572 places on 7 maps, rivers hidden: rms 0.921 as it is, 0.920 with
# the elevation, 0.926 with the basin, and three of the four creeks stayed as low. All 13 places that teach Jackson's trend lie from
# 6,590 to 8,075 ft up. A second `near` over 40 mi gave 0.905, with or without the elevation, and did nothing for those creeks. Not built
# either: two maps lose by it (central_vt, or_cascades: worse in 99 of 100 resamples), and by gate()'s rule only Jackson would take it, on
# 13 places, 5 of them on Pilgrim Creek. A pass on so few means nothing: given 10 to 16 neighbouring places of a map with many, it made
# the rest worse in 117 of 200 draws and better in 74, and worse in 6 of the 7 where the rule had passed it.)
SHARE = 0.8                 # of the trend is used: USGS measured some places because they run low. At 187 places nobody
                            # fitted (state agencies' and river commissions' visits, EPA's sites drawn at random), the
                            # model reads x2.12 high before, x0.83 with the whole trend and x1.00 with 0.8 of it (the
                            # agencies alone ask for 0.75, EPA's random sites for 0.7 to 0.9)
RESIDUAL = 3.0              # ln: a place further off than this (a creek the model runs and the visits found dry) counts so


def _trend(a, b, ref, h):
    d = np.hypot(a.x.to_numpy(float)[:, None] - b.x.to_numpy(float), a.y.to_numpy(float)[:, None] - b.y.to_numpy(float)) / 1609.344
    ln_ka, ln_kb = a.ln_ka.to_numpy(float), b.ln_ka.to_numpy(float)
    clip = lambda v, c: np.clip(v, *ref[c][1:]) - ref[c][0]
    ya, yb = clip(a.ours.to_numpy(float) - ln_ka, "yld"), clip(b.ours.to_numpy(float) - ln_kb, "yld")
    k = (h["const"] + h["yld"] * np.outer(ya, yb) + h["area"] * np.outer(clip(ln_ka, "ln_ka"), clip(ln_kb, "ln_ka"))
         + h["lime"] * np.outer(a.carb.to_numpy(float), b.carb.to_numpy(float))
         + h["near"] * np.exp(-d / h["near_mi"]) * np.exp(-np.abs(ln_ka[:, None] - ln_kb) / h["near_ln"]))
    return k * np.outer(1 - a.keep.to_numpy(float), 1 - b.keep.to_numpy(float))


def _line(a, b, h):
    pa, pb = a.path.to_numpy(float)[:, None], b.path.to_numpy(float)
    same = (pa == pb) & (a.dam.to_numpy(object)[:, None] == b.dam.to_numpy(object))
    return h["line"] * same * np.exp(-np.abs(a.ln_ka.to_numpy(float)[:, None] - b.ln_ka.to_numpy(float)) / h["line_ln"])


def per_visit(p, h=HP):
    """The variance (ln2) of one day's flow, less how the gauges ran, round the place's usual low: h["visit"], and where the
    place says how far its own days lie apart (spread: the states' places) the middle of the two, by their number."""
    v = np.full(len(p), h["visit"])
    if "spread" in p:
        n, own = p.n.to_numpy(float), p.spread.to_numpy(float)
        v = np.where(np.isfinite(own), (3 * v + (n - 1) * np.nan_to_num(own) ** 2) / (n + 2), v)
    return v


def fit(p, trend=True, line=True, h=HP):
    """The correction fitted on the places p (on_reaches()); trend, line: the parts that earned their place (gate())."""
    y = np.clip((p.est - p.ours).to_numpy(float), -RESIDUAL, RESIDUAL)
    f = p[p.free & (p.keep < 0.5)] if (p.free & (p.keep < 0.5)).any() else p
    ref = {"yld": (f.ours - f.ln_ka).quantile([.5, .02, .98]).to_numpy(float), "ln_ka": f.ln_ka.quantile([.5, .02, .98]).to_numpy(float)}
    m = dict(p=p, ref=ref, h=h, trend=trend, line=line)
    k = _cov(p, p, m)
    noise = h["own"] + per_visit(p, h) / p.n.clip(1, 10).to_numpy(float) * p.kind.ne("gauge").to_numpy(float)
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
MOSTLY = 0.5                # ... and its card says "measured" where the places are this much of its figure


def _same_water(q, r):
    """A test (rows of q, a row of r) -> those of the rows whose record holds on that reach of their river line. All, but
      off    a place where our drainage is off stays on the creek of its name and on lines without one. The drainages don't tell
             there what joins in between: a stretch of Fall River read Bear Creek's 0.3 cfs, 3 mi above its own gauge's 411
      alone  a gauge that says nothing of other creeks stays on the one it stands on (on: the map's name of it; the North Fork
             Tule's, 0.3 cfs, lies on the Middle Fork's line). One named for the dam it stands below holds from there down
             (side()), and so does one that found its creek as good as dry (ended: only its words do, once_dry()): the canyon above may still run (as
             flowlib.gauge_record() has it for the class)"""
    n = len(q)
    alone, off = (q[c].eq(True).to_numpy(bool) if c in q else np.zeros(n, bool) for c in ("alone", "off"))
    ended = q["ended"].to_numpy(bool) if "ended" in q else np.zeros(n, bool)
    alone = alone | ended
    if not alone.any() and not off.any():
        return lambda j, i: j
    way = np.array([(1 if d or g == "gauge" and e <= np.log(5 * FLOOR) else side(m)) if x else 0
                    for m, x, g, e, d in zip(q["name"], alone, q.kind, q.est, ended)], int)
    only = (way == ON_IT) & q.dam.eq("|").to_numpy(bool)            # (at a dam the map has, the reaches say which side they lie on)
    way = np.where(way == ON_IT, 0, way)
    its = np.array([creek(m) if o else w if a and isinstance(w, str) else None for m, o, a, w in
                    zip(q["name"], off, alone, q["on"] if "on" in q else [None] * n)], object)
    named = off | np.array([isinstance(x, str) for x in its], bool)
    at = r.creek.to_numpy(object) if "creek" in r else np.full(len(r), None, object)
    ka, a = _at(q), r.ln_ka.to_numpy(float)
    here, sid = (t.sid.astype(str).str.split("+").str[0].to_numpy(object) if "sid" in t else np.full(len(t), "", object) for t in (q, r))

    def holds(j, i):
        ok = (way[j] * (a[i] - ka[j]) >= -1e-6) & (~only[j] | (here[j] == sid[i]))
        return j[ok & (~named[j] | (its[j] == at[i]))] if isinstance(at[i], str) else j[ok]
    return holds


def _at(q):
    """Where the places q stand along their creek: ln of the drainage of the reach each stands on, as the map has it."""
    return q["ln_at" if "ln_at" in q else "ln_ka"].to_numpy(float)


def stretch(q, r, which):
    """(i, j) per row i of r that has any: the rows j of q (of `which`, bool) that were measured on it, or on its river line
    with no dam between; on the reach of a gauge that runs, the gauge alone (_runs())."""
    by, runs = {}, _runs(q)
    its = q.sid.to_numpy(object) if "sid" in q else np.full(len(q), None, object)
    which = np.asarray(which, bool) & (runs | ~pd.Series(its).isin(set(its[runs])).to_numpy(bool))
    for j in np.flatnonzero(which):
        if "sid" in q:          # (on the reach itself, also where its line isn't NHDPlus's)
            by.setdefault(("sid", q.sid.iat[j]), []).append(j)
        if np.isfinite(q.path.iat[j]):
            by.setdefault((q.path.iat[j], q.dam.iat[j]), []).append(j)
    ours_too = _same_water(q, r)
    sid = r.sid.astype(str).str.split("+").str[0] if "sid" in r else [None] * len(r)
    for i, (s_, path, dam, ok) in enumerate(zip(sid, r.path, r.dam, r.ok)):
        j = sorted({*by.get(("sid", s_), ()), *by.get((path, dam), ())}) if ok else ()
        j = ours_too(np.array(j, int), i) if j else []
        j = j[runs[j] & (its[j] == s_)] if len(j) and (runs[j] & (its[j] == s_)).any() else j
        if len(j):
            yield i, j


def shares(gap, w=1.0, days=1.0):
    """What each place of a stretch weighs in a reach's figure, by the difference in drainage (gap, ln) and the place's own
    weight w (0 to 1); beside others also by its days: the nearest most, and none of them in steps along the creek. Between two places the figure goes over
    from the one to the other (one took over from the other half way, and at HERE it was gone from one reach to the next:
    North Fork Shenandoah, 9 cfs and 22 on the two sides of one point)."""
    fade = w * np.clip(1 - (gap / HERE) ** 2, 0, None)
    near = days * fade / (gap + 0.01) ** 2          # (0.01: on the place's own reach it is all but alone)
    return fade * near / max(near.sum(), 1e-12)


def _runs(q):
    """Per row of q whether it is a gauge that runs today. Its summers are what a usual low is, the others' days only stand for
    it. So it has the last word on its own reach (stretch()), and a place on that reach has none beside it: by nearness alone
    USGS's published statistic (2.7 cfs), at the same bridge, took a third of the card from Linville Creek's gauge and its 41
    summers (9.2; 7.4 on the card, 2026-12-31)."""
    if "sid" not in q or "y1" not in q:
        return np.zeros(len(q), bool)
    return (q.kind.eq("gauge") & (q.y1 >= FIRST_YEAR + 5) & q.est.notna() & q.ok).to_numpy(bool)


def _weights(p):
    """What a place of a stretch weighs at most (shares()): n visits n / (n + 1) against the map's figure."""
    w = p.n.to_numpy(float) / (p.n + per_visit(p) / HP["visit"]).to_numpy(float)
    return np.where(p.off, 1.0, w) if "off" in p else w     # (where our drainage is off the model's figure is for another creek)


def measured_share(p, r):
    """Per row of r how much of its figure measured() takes from its stretch's places (0 to 1)."""
    out, at, w, a = np.zeros(len(r)), _at(p), _weights(p), r.ln_ka.to_numpy(float)
    for i, j in stretch(p, r, (p.n >= MIN_VISITS).to_numpy()):
        out[i] = shares(np.abs(at[j] - a[i]), w[j]).sum()
    return out


def measured(p, r, c):
    """The correction c of the reaches r, brought to what was measured on the same stretch: the river line's places within
    HERE with MIN_VISITS or more, scaled by drainage; n visits weigh n / (n + 1) against the map's figure, less with the
    difference in drainage (shares()). Returns the new c, and the row of p each reach leans on: the one that weighs most,
    where they are MOSTLY its figure (-1: none)."""
    c, src = np.array(c, float), np.full(len(r), -1)
    ln_ka, at, est, w = p.ln_ka.to_numpy(float), _at(p), p.est.to_numpy(float), _weights(p)
    a, ours = r.ln_ka.to_numpy(float), r.ours.to_numpy(float)
    for i, j in stretch(p, r, (p.n >= MIN_VISITS).to_numpy()):
        share = shares(np.abs(at[j] - a[i]), w[j])
        c[i] += share @ (est[j] + a[i] - ln_ka[j] - ours[i] - c[i])
        if share.sum() >= MOSTLY:
            src[i] = j[np.argmax(share)]
    return c, src


def told(r, q, at):
    """Per row of r the row of q its card tells of (-1: none): the place its figure leans on (at: rows of q, -1 none), else
    one on the reach itself, else the river line's nearest within HERE by drainage, with no dam between; one with more days
    before a slightly nearer one."""
    out, sid = np.array(at, int), r.sid.astype(str).str.split("+").str[0].to_numpy(object)
    at, days, a = _at(q), q.days.to_numpy(float), r.ln_ka.to_numpy(float)
    for i, j in stretch(q, r, q.ok.to_numpy(bool)):
        own = j[q.sid.to_numpy(object)[j] == sid[i]]
        j = own if len(own) else j
        gap = np.abs(at[j] - a[i])
        k = np.argmin(gap / HERE - 0.5 * days[j] / (days[j] + 1))
        if out[i] < 0 and (gap[k] < HERE or len(own)):
            out[i] = j[k]
    return out


def held(c, r, q):
    """The correction c of the reaches r, held to what the visits on its stretch allow for the usual low (places(): least,
    most), by drainage: limestone, a tie or the trend says less there than a measurement. One summer's visits held to what
    the other summers' say (4,637 at 686 places): x1.33 off -> x1.26. 649 hidden places held to a neighbour's on their
    stretch: no worse (rms 0.495 -> 0.494). The hold lets go with the difference in drainage (shares()). Returns the new c,
    and whether a hold that moved it is MOSTLY at work."""
    c, on = np.array(c, float), np.zeros(len(r), bool)
    ln_ka, least, most = (q[k].to_numpy(float) if len(q) else np.zeros(0) for k in ("ln_ka", "least", "most"))
    to, at, days = (r.ln_ka - r.ours).to_numpy(float), _at(q) if len(q) else None, q.days.clip(1, 10).to_numpy(float) if "days" in q else np.ones(len(q))
    for i, j in stretch(q, r, q.ok.to_numpy(bool) & np.isfinite(most)) if len(q) else ():
        share = shares(np.abs(at[j] - r.ln_ka.iat[i]), days=days[j])
        by = share * (np.clip(c[i], least[j] + to[i] - ln_ka[j], most[j] + to[i] - ln_ka[j]) - c[i])
        c[i] += by.sum()
        on[i] = share.sum() >= MOSTLY and np.abs(by).sum() > 1e-9
    return c, on


FOLDS, SEEDS, MIN_PLACES, SQUARE_M = 12, 3, 5, 40234.0
SURE, GAIN = 0.9, 0.98      # a part of the correction is used where this share of the places' resamples gain by it, and the
                            # typical error falls by 2 % or more


def hidden(p, by, trend=True, line=True, here=False, keep=None):
    """The correction at each place, fitted without it: by "path" its whole river line hidden, "square" its 25-mile square,
    "place" itself alone (its line's other places and gauges stay; here: with measured() too). keep: the hidden places' own."""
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
            q = p[f == i] if keep is None else p[f == i].assign(keep=keep[f == i])
            c = predict(m, q)
            out[f == i] += (measured(m["p"], q, c)[0] if here else c) / SEEDS
    return out


def errors(e):
    """(typical error as x N, lean as ours / measured, rms of ln held at 2.5) of residuals e = ln measured - ln ours"""
    e = np.asarray(e, float)
    return (float(np.exp(np.median(np.abs(e)))), float(np.exp(-np.median(e))), float(np.sqrt(np.mean(np.clip(e, -2.5, 2.5) ** 2))))


def gains(e0, e1, by=None):
    """The hidden places gain: a smaller typical error (GAIN), and a smaller rms in SURE of their resamples (by: of the
    groups, as rivers, whole)."""
    e0, e1 = np.asarray(e0, float), np.asarray(e1, float)
    if len(e0) < MIN_PLACES or errors(e1)[0] > GAIN * errors(e0)[0]:
        return False
    d = np.clip(e0, -2.5, 2.5) ** 2 - np.clip(e1, -2.5, 2.5) ** 2
    d = d if by is None else np.bincount(pd.factorize(by)[0], d)
    pick = np.random.default_rng(0).integers(0, len(d), (2000, len(d)))
    return bool((d[pick].sum(axis=1) > 0).mean() >= SURE)


def gate(q):
    """Which parts of the correction this map uses, by its own places hidden: trend (off the gauged lines), with whole
    river lines hidden and with 25-mile squares hidden, and as well with the places measured on one day only left out
    altogether (LA's sent 1,600 mi down on two dry visits of single days; the seven other maps that have one keep it);
    line, with each place and gauge hidden alone. A trend needs no more than that: given 5 to 8 neighbouring rivers only of
    a map with many, one that passed took the rest from rms 1 to 0.74 (80 draws on 8 maps, worse in 13), and small creeks
    from larger ones only (71 places under 2 sq mi by those from 6 up: rms 1.53 to 1.13). Returns dict(trend, line, learned
    (gate_learned()), table: rows of what, n, before, after (errors()))."""
    def off_the_lines(q):
        off, e, rows = (q.kind.ne("gauge") & q.free & (q.keep < 0.5)).to_numpy(bool), (q.est - q.ours).to_numpy(float), []
        for by in ("path", "square") if off.any() else ():
            c = hidden(q, by) if off.sum() >= MIN_PLACES else np.zeros(len(q))
            rows.append((by, int(off.sum()), errors(e[off]), errors((e - c)[off]), gains(e[off], (e - c)[off])))
        return rows, bool(rows) and all(r[-1] for r in rows)
    rows, trend = off_the_lines(q)
    if trend and (q.n <= 1).any():
        its, trend = off_the_lines(q[q.n > 1].reset_index(drop=True))
        rows += [(f"{r[0]}, no single visits", *r[1:]) for r in its] if not trend else []
    e, off = (q.est - q.ours).to_numpy(float), (q.kind.ne("gauge") & q.free & (q.keep < 0.5)).to_numpy(bool)
    on = ~off & q.path.notna().to_numpy(bool)
    c = hidden(q, "place", trend=False, here=True) if on.sum() >= MIN_PLACES else np.zeros(len(q))
    line = gains(e[on], (e - c)[on])
    if on.any():
        rows.append(("place", int(on.sum()), errors(e[on]), errors((e - c)[on]), line))
    half, its = gate_learned(q, trend, line)
    return dict(trend=trend, line=line, learned=half, table=rows + its)


def standing(q):
    """How far the figure stands against the trend by its limestone and its size alone (features()' keep without the ties)."""
    return np.max([np.clip((q.carb - LIMY[0]) / (LIMY[1] - LIMY[0]), 0, 1),
                   np.clip((q.ln_ka - np.log(BIG[0])) / np.log(BIG[1] / BIG[0]), 0, 1)], axis=0)


def half_share(r):
    """How much of the learned half a stretch or place takes: 1 from SEEN[1] on, 0 under SEEN[0]."""
    a, b = np.log(SEEN)
    return np.clip((r.ln_ka.to_numpy(float) - a) / (b - a), 0.0, 1.0)


def with_learned(r, c, half=1.0):
    """The correction c moved to the middle of itself and the learned figure (r.learned), as far as half_share() goes (half: 0 to 1,
    how much of that)."""
    to = np.where(np.isfinite(r.learned.to_numpy(float)), r.learned.to_numpy(float) - r.ours.to_numpy(float), c)
    return np.clip(c + half * half_share(r) * 0.5 * (to - c), -MOST, MOST)


def gate_learned(q, trend, line):
    """Whether this map's cards take the middle of their own figure and the learned one (learnedlow.py; q.learned, learned_sq:
    ln cfs at the places, from trees that never saw their river, or their 25-mile square), and the rows for the table. Its
    places have to gain by it with their whole river hidden from the card (rivers redrawn; a hidden river's gauges tie
    nothing) and with their whole square hidden, as the trend has to, and lose nothing with the place alone hidden, as most
    stretches stand: a gauge or a visit elsewhere on their river speaks for them."""
    if "learned" not in q:
        return False, []
    free = q.free.to_numpy(bool) & ~(q.kind.eq("state") & q.learned.isna()).to_numpy(bool)
    if free.sum() < MIN_PLACES or not np.isfinite(q.learned.to_numpy(float)[free]).all():
        return False, []
    e = (q.est - q.ours).to_numpy(float)
    river = q.path.where(q.path.notna(), -1.0 - np.arange(len(q))).to_numpy()
    square = (q.x.floordiv(SQUARE_M) * 1e5 + q.y.floordiv(SQUARE_M)).to_numpy()
    out, rows = [], []
    for by, group in (("river", river), ("whole square", square), ("alone", None)):
        c = np.zeros(len(q))
        if by == "alone" and (trend or line):
            c = hidden(q, "place", trend, line, here=True)
        elif by != "alone" and trend:
            c = hidden(q, "path" if by == "river" else "square", trend=True, line=False, keep=standing(q))
        c = np.clip(c, -MOST, MOST)
        half = q.assign(learned=q.learned_sq) if by == "whole square" else q
        e0, e1 = (e - c)[free], (e - with_learned(half, c))[free]
        a, b = errors(e0), errors(e1)
        out.append(gains(e0, e1, group[free]) if by != "alone" else b[0] <= a[0] and b[2] <= a[2])
        rows.append((by, int(free.sum()), a, b, out[-1]))
    return all(out), rows


# ---- the cards ----
SEEN = (1.29, 2.59)         # km2 (half a sq mi, one): the learned figure counts from the first on, as a half from the second. Of the
                            # places on the maps that take it only 15 are smaller, and it is no better there (x1.76 -> x1.94)
DRY = 0.1                   # cfs: under this a creek is as good as dry
LEAST = 0.05                # cfs: a creek the model gives this much is never shown with less (USGS found it dry on some
                            # visits: the card says so in words; its class stays)
COLS = ["low_from", "low_note"]


def around(r, p, g, step=4000):
    """What the places p around say of the reaches r (the parts of g: gate()): the correction, and the least it may be. The
    trend, or the learned figure, alone never brings a creek under DRY that the model has above it: only the measured places
    of its own river line do, as far as their part goes. A wet creek isn't shown as dry: without this the trend had 9,700 mi
    of the live maps under it (2026-12-29), on Jackson half a sq mi in the middle, where the smallest place measured has
    4.6. With their rivers hidden, 7 of the 96 places really under it are still told, 12 before, and 3 of 2,152 wrongly, 10
    before."""
    c, line = np.zeros(len(r)), np.zeros(len(r))
    if len(p) and (g["trend"] or g["line"]):
        m = fit(p, g["trend"], g["line"])
        for i in range(0, len(r), step):
            c[i:i + step] = predict(m, r.iloc[i:i + step])
            line[i:i + step] = _line(r.iloc[i:i + step], p, m["h"]) @ m["a"] if g["line"] else 0.0
    ours = r.ours.to_numpy(float)
    wet = r.ok & (ours >= np.log(DRY - 0.005))                  # (a card writes 0.095 as 0.1)
    least = np.where(wet, np.minimum(np.minimum(np.log(DRY) - ours, 0.0), np.clip(line, -MOST, MOST)), -np.inf)
    return np.maximum(np.where(r.ok, np.clip(c, -MOST, MOST), 0.0), least), least


def usgs_alone(q):
    """The places q as they stood before the other agencies' came: USGS's, the fed ones among those that teach."""
    q = q[q.kind.ne("state")].reset_index(drop=True)
    return q.assign(free=q.open) if "open" in q else q


def correct(r, q, g=None):
    """Per row of r (features()): low (cfs, the figure to show), factor (on the model's), low_from: "gauge", "hand", "short"
    ("state": it goes by what was measured on this stretch), "map" (estimated, corrected by the measured places), "like" (estimated,
    the middle of that and of what trees learned from the measured places of all maps: r.learned), None (as the model has
    it); at: the row of q its card tells of (told()). q: on_reaches(); g: gate(), with `springs`, the gate() of
    usgs_alone(), for the reaches marked so (r.springs: springs())."""
    rows = np.flatnonzero(q.use)
    use = q.iloc[rows].reset_index(drop=True)
    now = use[~use.aside].reset_index(drop=True)
    g = g or gate(now)
    ok, open_ = r.ok.to_numpy(bool), r.open if "open" in r else r.free
    c, floor = around(r, now, g)
    half, free = np.full(len(r), float(bool(g.get("learned")))), r.free.to_numpy(bool)
    fed = r.springs.to_numpy(float) if g.get("springs") else np.zeros(len(r))
    k = fed > 0
    if k.any():                 # (as far as the marks go: 0 to 1)
        c_, floor_ = around(r[k].assign(free=open_[k]), usgs_alone(now), g["springs"])
        c[k] += fed[k] * (c_ - c[k])
        floor[k] = np.where(np.isfinite(floor_), (1 - fed[k]) * np.where(np.isfinite(floor_), floor[k], 0.0) + fed[k] * np.where(np.isfinite(floor_), floor_, 0.0), floor_)
        half += fed * (float(bool(g["springs"].get("learned"))) - half)
        free = np.where(k, open_, free)
    like = (half > 0) & ok & free & (np.isfinite(r.learned.to_numpy(float)) & (half_share(r) > 0) if half.any() else False)
    if like.any():              # (none of it on a stretch that goes by its own measurement, and the less the nearer to one)
        half = half * (1 - np.clip(measured_share(use, r) / MOSTLY, 0, 1))
        c = np.where(like, np.maximum(with_learned(r, c, half), floor), c)
    base = c
    c, at = measured(use, r, c)
    at = np.where(at >= 0, rows[at] if len(rows) else -1, -1)
    # (a published figure further along doesn't speak before a visit near by: Little River, 35 cfs by its visit, 62 without)
    k = told(r, q, np.where((at >= 0) & (q.kind.eq("stat").to_numpy()[at] if len(q) else False), -1, at))
    # (nor does one day of a state's crew alone: it may have been the wrong branch, or a dry week)
    one = np.isin(k, np.flatnonzero(q.kind.eq("state") & (q.days == 1)))
    least = np.where(one, np.minimum(base, np.log(DRY) - r.ours.to_numpy(float)), -np.inf)
    c, on = held(c, r, q)
    c, by = np.maximum(c, least), ((at >= 0) | on) & (k >= 0)
    like &= ~by
    out = pd.DataFrame({"factor": np.exp(c)}, index=r.index)
    low = r.cfs * out.factor
    out["low"] = np.where(r.ok, np.maximum(low, np.minimum(r.cfs, LEAST)), r.cfs)
    out["factor"] = np.where(r.ok, out.low / r.cfs.where(r.cfs > 0), 1.0)
    out["at"] = k
    # (an ended gauge that found its creek dry: told of where the figure is the map's own, on the reaches it would have spoken for)
    no = np.full(len(r), -1)
    out["dry_at"] = np.where(by, -1, told(r, q.assign(ok=q.ended), no)) if "ended" in q and q.ended.any() else no
    kind = q.kind.to_numpy(object)[k] if len(q) else np.full(len(r), None, object)
    out["low_from"] = np.where(by, kind, np.where(np.abs(np.log(out.factor.astype(float))) >= np.log(1.1), np.where(like, "like", "map"), None))
    return out


SPELL = np.log(1.5)         # the card says so where the gauges around ran this far off their usual low on the visits


def _cfs(v):
    return "0" if v <= 0 else f"{v:.0f}" if v >= 10 else f"{v:.1f}" if v >= 0.95 else f"{v:.2f}".rstrip("0") if v >= 0.005 else "under 0.01"


STORMY = 1 / OFF            # the middle day of the driest month against its mean, from which a card tells of both: further off than one
                            # visit's reading is (13 gauges in 100 of 748 on 14 maps; at 1 / 1.5, 6, and neither the Cranberry's nor Shavers Fork's)


def words(p, miles=0.0, down=True):
    """What was measured at the place p, for a card. miles: from the stretch, 0 on it; down: the place lies downstream."""
    where = f"{max(miles, 0.1):.1f} mi {'down' if down else 'up'} this creek" if miles else ""
    years = "" if p.kind == "stat" else f"{p.y0:.0f}" if p.y0 == p.y1 else f"{p.y0:.0f}\u2013{p.y1:.0f}"
    if p.kind in ("hand", "short", "state") and abs(p.ran) >= SPELL:
        years += f", when creeks here ran {'below' if p.ran < 0 else 'above'} their usual low"
    if p.kind == "gauge":
        if isinstance(getattr(p, "kept", None), tuple):
            years += f", since {p.kept[1]} kept by {p.kept[0]}"
        # (the figure is the driest month's mean. Where its storms make that far more than the creek mostly runs, the card says so)
        half = getattr(p, "half", np.nan)
        most = f", the average of its driest month; half that month's days run under about {_cfs(half * np.exp(p.est))}" if half <= STORMY else ""
        return (f"the USGS gauge {where or 'here'} ({years}) puts the low flow of a typical July\u2013October at "
                f"{_cfs(np.exp(p.est))} cfs{most}")
    span = f"{_cfs(p.lo)} cfs" if _cfs(p.lo) == _cfs(p.hi) else f"{_cfs(p.lo)} to {_cfs(p.hi)} cfs"
    if p.kind == "stat":
        return (f"USGS's published low-flow statistics for its station {where or 'here'} come to about {_cfs(np.exp(p.est))} cfs in a "
                f"typical July\u2013October")
    if p.kind == "short":
        return f"measured by a USGS gauge {where or 'here'}, {years}: {span} on most July\u2013October days"
    who, what = ("USGS", "visit") if p.kind == "hand" else (f"the {p.who}", "day")
    visits = f"one summer {what}" if p.days == 1 else f"{p.days:.0f} summer {what}s"
    return f"measured by {who} {where + ' ' if where else ''}on {visits}, {years}: {'no flow' if p.hi <= 0 else span}"


def once_dry(p, miles=0.0, down=True, low=np.nan):
    """What a card says beside its estimate (low, cfs) of an ended gauge p that found its creek as good as dry (on_reaches(): ended).
    measuredwords.ONCE_DRY knows these words by their beginning."""
    a, b = p.summers if isinstance(getattr(p, "summers", None), tuple) else (int(p.y0), int(p.y1))
    where = f"{max(miles, 0.1):.1f} mi {'down' if down else 'up'} this creek" if miles else "here"
    return (f"a gauge {where} measured almost no water in late summer, {a if a == b else f'{a} to {b}'}"
            + ("; today's creek may be far smaller than this estimate" if low >= DRY - 0.005 else ""))


def notes(r, q, k, geoms, say=lambda p, miles, down, i: words(p, miles, down)):
    """Per row of r the words for the place its card tells of (k: rows of q, told(); None: none)."""
    import shapely
    out = np.full(len(r), None, object)
    sid = r.sid.astype(str).str.split("+").str[0].to_numpy(object)
    for i in np.flatnonzero(np.asarray(k) >= 0):
        p = q.iloc[k[i]]
        m = 0.0 if p.sid == sid[i] else shapely.distance(geoms[i], p.geometry)
        out[i] = say(p, 0.0 if m <= AT_M else m / 1609.344, p.ln_ka >= r.ln_ka.iat[i], i)
    return out


def mean_told(s):
    """s without a mean flow (q_ann_cfs) where the late-summer low USGS measured on the stretch is over it: that mean is
    NHDPlus's estimate and wrong there (the Metolius: 398 cfs over the year, 1,170-1,190 measured in late summer), and by how
    much nobody measured, so the card gives none. An estimated low flow over the mean may be the wrong one itself: it stays
    for audit/scripts/low_vs_mean.py to count."""
    if "q_ann_cfs" not in s:
        return s
    low, mean = pd.to_numeric(s.low_cfs), pd.to_numeric(s.q_ann_cfs)
    mean_measured = s.mean_from.eq("gauge") if "mean_from" in s else False
    k = s.low_from.isin(["gauge", "hand", "short", "state"]) & (low > 1.02 * mean) & ~mean_measured
    return s.assign(q_ann_cfs=mean.where(~k))


def learned(m, r, q, flow_dir):
    """r and q with `learned`: ln cfs of the learned low flow (learnedlow.py) per reach and at the places (their river hidden
    from the trees that say it; learned_sq: their 25-mile square), brought to the place's own drainage. A state's place the
    trees weren't grown with has none: they may have seen its river. Returns q; both without the column where the trees' file
    is missing."""
    import learnedlow
    from config import AREA
    t = learnedlow.load()
    if t is None:
        return q
    r["learned"] = learnedlow.predict(learnedlow.features(m, flow_dir), t)
    row = q.row.to_numpy(int)
    here = r.learned.to_numpy(float)[row] + q.ln_ka.to_numpy(float) - r.ln_ka.to_numpy(float)[row] if len(q) else np.zeros(0)
    here = np.where(q.kind.eq("state").to_numpy(bool), np.nan, here)
    k = [f"{AREA}:{x}" for x in q.site]
    return q.assign(learned=learnedlow.hidden(k, here, t), learned_sq=learnedlow.hidden(k, here, t, "square"))


def on_cards(s, flow_dir):
    """s (06_map.py's reaches after cardflow.on_cards()) with the low flow its cards show (low_cfs, low_cfs_dry) corrected by
    the flows USGS measured, and COLS: low_from, low_note. The class, the score and what they read (dry_cfs) stay. A
    stretch whose figure cardflow.py set (flow_from) stays too, but for a creek below lakes no dam holds ("lake": an
    estimate) that was measured itself (Rising River: 1.5 cfs, where its gauge read 318 in the middle)."""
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
    if "totdasqkm" in v2 and "comid" in m:
        m["line_km2"] = m.comid.map(v2.drop_duplicates("comid").set_index("comid").totdasqkm)
    lake = s.flow_from.eq("lake").to_numpy(bool) if "flow_from" in s else np.zeros(len(s), bool)
    if lake.any():
        m.loc[lake, ["dry_cfs", "dry_cfs_drought"]] = s.loc[lake, ["low_cfs", "low_cfs_dry"]].to_numpy(float)
        for c in ("flow_from", "below_dam"):
            m[c] = m[c].astype(object).where(~lake, None)
    names = np.array([creek(n) for n in m["name"]] if "name" in m else [None] * len(m), object)
    km2 = m.area_full_km2.fillna(m.area_km2).to_numpy(float)
    mean = pd.to_numeric(m.q_ann_cfs).to_numpy(float) if "q_ann_cfs" in m else np.full(len(m), np.nan)
    p = places(flow_dir, v2, CRS, states(names, m.geometry.values, km2, mean, CRS))
    r = features(m, path, p[p.kind.eq("gauge")]).assign(lake=lake)
    more = published(flow_dir, p, CRS)
    unread, left = p.attrs["unread"], p.attrs["left"]
    if len(more):
        p = pd.concat([p[~p.site.isin(more.site)], more], ignore_index=True)
    q = on_reaches(p, r, m.geometry.values)
    # (the trend holds below a dam too, at the 9 hidden places off the gauged lines there x2.62 -> x1.51: they teach nobody)
    r["free"] = r.ok
    r["open"], r["springs"] = r.free, springs(m, r.cfs, r.down.to_numpy(int))
    r["free"] &= ~spring_fed(r, q)
    q = learned(m, r, q, flow_dir)
    now = q[q.use & ~q.aside].reset_index(drop=True)
    g = gate(now)
    if (r.springs > 0).any() and (now.kind.eq("state") | now.fed).any():
        g["springs"] = gate(usgs_alone(now))
    f = correct(r, q, g)
    as_was = lake & ~f.low_from.isin(["gauge", "short", "hand", "state", "stat"]).to_numpy(bool)
    f.loc[as_was, "at"], f.loc[as_was, "low_from"] = -1, None
    k = r.ok.to_numpy(bool) & ~as_was
    # (the factor on what the model has here; its flow may have come from the creek's next stretch: features())
    f["factor"] = (f.low / pd.to_numeric(m.dry_cfs)).where(pd.to_numeric(m.dry_cfs) > 0, f.factor)
    f.loc[k & f.low_from.isna().to_numpy(bool) & (np.abs(np.log(f.factor.astype(float).clip(1e-9))) >= np.log(1.1)).to_numpy(bool), "low_from"] = "map"
    s.loc[k, "low_cfs"] = f.low[k].round(2)
    # (a drought year's figure is under DRY by the same reasons only: the model's own, or what was measured there)
    drought = pd.to_numeric(m.dry_cfs_drought)
    least = np.minimum(drought, DRY).where(f.low_from.isin(["map", "like"]) & (drought >= DRY - 0.005) & (f.low >= DRY - 0.005), 0.0)
    s.loc[k, "low_cfs_dry"] = np.minimum(np.maximum(drought * f.factor, least), f.low)[k].round(2)
    if (lake & k).any():
        s["flow_from"] = s.flow_from.astype(object).where(~(lake & k), None)
    s["low_from"] = pd.Series(list(f.low_from), index=s.index, dtype=object)
    said = notes(r, q, f["at"].to_numpy(int), m.geometry.values)
    dry = notes(r, q, np.where(k, f.dry_at, -1), m.geometry.values, lambda p, miles, down, i: once_dry(p, miles, down, f.low.iat[i]))
    s["low_note"] = pd.Series([a if b is None else b if a is None else f"{b}; {a}" for a, b in zip(said, dry)], index=s.index, dtype=object)
    # the yearly mean goes by our drainage too: where that is off, the gauge's own
    at = f["at"].to_numpy(int)
    for i in np.flatnonzero(q.off & q.use & q.kind.isin(["gauge", "short"])) if "q_ann_cfs" in s else []:
        mean = yearly_mean(flow_dir, q.site[i])
        on = (at == i) & k & s.low_from.eq(q.kind[i]).to_numpy(bool)
        if np.isfinite(mean) and on.any():
            s.loc[on, "q_ann_cfs"] = np.round(mean * np.exp(r.ln_ka[on] - q.ln_ka[i]), 2)
            if "mean_from" in s:
                s.loc[on, "mean_from"] = "gauge"
    s = mean_told(s)
    # where the creeks were measured, for canalwater.py: a canal that ends below such a place brings water it never saw
    ll = gpd.GeoSeries(q.geometry.values, crs=CRS).to_crs(4326)
    s.attrs["measured_at"] = [(int(i), float(g.x), float(g.y)) for i, g in zip(q.row, ll)], f["at"].astype(int).tolist()
    mi = (s.to_crs(5070).length / 1609.344)
    n_st = q.site[q.kind.eq("state")].nunique()
    print(f"cards' low flows: {q.site.nunique() - n_st:,} places USGS measured on the drawn creeks ({q.site[q.kind.eq('hand')].nunique():,} by hand, "
          f"{q.site[q.old].nunique():,} before 1950 only, {q.site[q.kind.eq('stat')].nunique():,} by a published figure; "
          f"{q.site[q.off].nunique():,} on a creek whose drainage is off), {n_st:,} other agencies' crews did; "
          f"{mi[s.low_from.isin(['hand', 'short', 'gauge', 'state', 'stat'])].sum():,.0f} mi go by one on their own stretch, "
          f"{mi[s.low_from.eq('map')].sum():,.0f} mi by those around, {mi[s.low_from.eq('like')].sum():,.0f} mi half by what all maps' places taught")
    if q.ended.any():
        print(f"  gauges that found their creek dry and ended before {FIRST_YEAR}: {q.site[q.ended].nunique()}, told of beside the estimate on "
              f"{mi[(f.dry_at >= 0) & k].sum():,.1f} mi")
    if left:
        print("  other agencies' places not read: " + "; ".join(f"{n} ({k})" for k, n in left.items()))
    if unread:
        why = pd.Series(unread).value_counts()
        print("  gauges downloaded and not read: " + "; ".join(f"{n} ({k})" for k, n in why.items()))
    say = {"place": "along the river lines, itself hidden", "river": "half by what all maps' places taught, the whole river hidden",
           "whole square": "half by what all maps' places taught, the 25-mile square hidden",
           "alone": "half by what all maps' places taught, itself hidden"}
    for by, n, a, b, ok in g["table"]:
        print(f"  {say.get(by, 'off the gauged lines, ' + by + ' hidden')}: {n} places, "
              f"typical error x{a[0]:.2f} -> x{b[0]:.2f}, model / measured x{a[1]:.2f} -> x{b[1]:.2f}{'' if ok else ' (no sure gain: not used)'}")
    return s


def on_drops(kp, s):
    """The drops kp (after cardflow.on_drops()) with their reach's correction on low_cfs; low_less: an ended gauge found the creek
    as good as dry there (once_dry())."""
    from cardflow import DROP_M
    import geopandas as gpd
    if not len(kp) or "low_from" not in s or not (s.low_from.notna().any() or s.low_note.notna().any()):
        return kp
    import measuredwords
    x = s[["flow_from", "low_cfs", "dry_cfs", "low_from", "low_note", "geometry"]].to_crs(5070)
    x["less"] = x.low_note.map(measuredwords.may_be_less).astype(bool)
    x["by"] = (pd.to_numeric(x.low_cfs) / pd.to_numeric(x.dry_cfs)).where(x.low_from.notna() & x.flow_from.isna() & (pd.to_numeric(x.dry_cfs) > 0), 1.0)
    near = gpd.sjoin_nearest(kp[["geometry"]].to_crs(5070), x[["by", "less", "geometry"]], max_distance=DROP_M)
    near = near[~near.index.duplicated()].reindex(kp.index)
    by = near.by.fillna(1.0)
    kp = kp.copy()
    kp["low_less"] = near.less.eq(True)
    kp["low_cfs"] = pd.to_numeric(kp.low_cfs) * by.where(kp.flow_from.isna(), 1.0)
    return kp
