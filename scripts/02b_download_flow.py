"""Current flow evidence for all regions (replaces the retired NHD perennial/intermittent label in the score).

  nhdplus_v2.gpkg       NHDPlus V2 flowlines (COMID network the flow model is keyed to)
  natural_flows.csv     Modelled monthly flow per COMID for the dry season (Jul-Oct) of recent years.
                        California (areas with the "tnc_flows" source): the California Natural Flows Database
                        (The Nature Conservancy), modelled unimpaired monthly flow, 1950 -> last month.
                        Elsewhere: NHDPlus V2's EROM mean flow for the month (gauge-adjusted long-term mean, on
                        every flowline in the country) x that year's regional index from this area's own USGS
                        gauges: the median, over the gauges, of the month's mean flow / the gauge's long-term mean
                        for that month. So the year-to-year swing (droughts, wet summers) is measured, and its
                        spread along the network is EROM's. One index for the whole area: small headwaters that
                        dry faster than the gauged creeks in a drought are over-rated then.
  gauges_daily.csv.gz   USGS daily discharge since 1950 at every stream gauge in the study area with 5+ years of
                        daily values (ground truth for validation), from the USGS Water Data API
  nwm_summer.csv        National Water Model v3.0 retrospective (nwm.py): modelled July-October flow per COMID and year
                        (nwm_summer_ak.csv in Alaska); from nwm.py's cache, downloaded only with NWM_FETCH=1. No score reads it
  gauge_sites.gpkg      gauge locations, drainage area, and the span and count of their daily values

No REGION needed. Re-run to refresh; downloads are cached per COMID batch / site for CACHE_DAYS (REFRESH=1 forces).
A download that fails (no network, a server that doesn't answer: netfetch.py) keeps its earlier copy, with a dated NOTE
in the log: the gauge list and their sites (kept as last good copies), a Natural Flows batch, a gauge's daily record.
Only one with no copy at all stops the step (the NHDPlus table and the level paths are fetched only when missing).
"""
import os, time, json, requests, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, AREA, AREA_STATES, has
import netfetch
import nhdplus
import nwm

ALASKA = "AK" in AREA_STATES    # no NHDPlus V2 there: the same table from NHDPlus HR and the gauges (akflow.py)
FLOW = f"{SHARED}/flow"
os.makedirs(f"{FLOW}/nf_batches", exist_ok=True)
UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}
FIRST_YEAR = 2011          # recent climate incl. the 2012-16 and 2020-22 droughts
DRY_MONTHS = (7, 10)       # July..October
# Natural Flows gains a month at a time and the gauges a day at a time, so a cached download is used for CACHE_DAYS and
# then fetched again (REFRESH=1 forces it now). Kept for good, the 2026 dry season stayed at July-September: October
# wasn't out yet when the batches were first downloaded.
CACHE_DAYS = 30


def fresh(path):
    return (os.path.exists(path) and os.environ.get("REFRESH") != "1"
            and time.time() - os.path.getmtime(path) < CACHE_DAYS * 86400)

area = gpd.GeoSeries([box(*v["bbox"]).buffer(2000) for v in REGIONS.values()], crs=CRS)
boxes = area.to_crs(4326).bounds.values


def get(url, headers=None, **kw):
    """GET with retries. A server over its request limit (HTTP 429) is waited out as long as it asks, 3 times at most."""
    r, waits = None, 0
    for attempt in range(5):
        try:
            r = netfetch.get(url, headers={**UA, **(headers or {})}, timeout=300, **kw)
            if r.ok:
                return r
            if r.status_code == 429 and waits < 3:
                s = r.headers.get("Retry-After", "")
                s = int(s) if s.isdigit() else 600
                netfetch.rate_wait(s + 5, url)     # (or the last good copy, when the wait is long)
                waits += 1
                continue
        except requests.RequestException:
            pass
        if attempt < 4:
            netfetch.wait(5 * (attempt + 1), url)
    if r is None:
        raise requests.ConnectionError(f"no response from {url}")
    r.raise_for_status()


# ---- NHDPlus V2 flowlines ----
v2_path = f"{FLOW}/nhdplus_v2.gpkg"
v2_meta = v2_path + ".regions.json"     # the ranges the cached download covers: re-download when ranges are added
if ALASKA:
    import akflow
    v2 = akflow.flowlines()
    v2.to_file(v2_path + ".tmp.gpkg", driver="GPKG")       # its flow columns are filled once the gauges are in
    os.replace(v2_path + ".tmp.gpkg", v2_path)
    # the gauges that scale the flows are looked for over the whole units, not only the boxes (akflow.flowlines)
    area = gpd.GeoSeries([box(*v2.total_bounds)], crs=CRS)
    boxes = area.to_crs(4326).bounds.values
    json.dump(sorted(REGIONS), open(v2_meta, "w"))
elif not os.path.exists(v2_path) or not os.path.exists(v2_meta) or set(json.load(open(v2_meta))) != set(REGIONS):
    # from EPA's bulk files of NHDPlus V2.1 since 2026-12-15 (nhdplus.py: the USGS WFS is gone). With the columns:
    # divergence / streamcalc / dnminorhyd are NHDPlus's marks for split channels (flowlib.minor_arms), since
    # 2026-11-19. A table cached before then has none; delete it (and its .regions.json) to fetch them
    v2 = nhdplus.flowlines(boxes)
    v2 = v2.to_crs(CRS)
    v2.to_file(v2_path + ".tmp.gpkg", driver="GPKG")
    os.replace(v2_path + ".tmp.gpkg", v2_path)
    json.dump(sorted(REGIONS), open(v2_meta, "w"))
v2 = gpd.read_file(v2_path)
print("NHDPlus V2 flowlines", len(v2))
from flowlib import level_paths            # NHDPlus's main paths, for 05c_drainages.py's trunks (cached in FLOW)
print("NHDPlus V2 main paths", len(level_paths()))

# ---- Natural Flows (TNC; California) ----
comids = sorted(v2.comid.astype(int))
B = 40
files = []
for i in range(0, len(comids) if has("tnc_flows") else 0, B):
    chunk = comids[i:i + B]
    f = f"{FLOW}/nf_batches/{chunk[0]}_{chunk[-1]}_{len(chunk)}.csv"   # named by content, so a changed network
    files.append(f)                                                    # never reuses a batch of other COMIDs
    if fresh(f):
        continue
    def batch(chunk=chunk, f=f):
        r = get("https://flow-api.codefornature.org/v2/stream/", params=dict(
            comids=",".join(map(str, chunk)), statistics="mean,min", variables="estimated,p10,p90",
            begin_year=FIRST_YEAR, begin_month=DRY_MONTHS[0], end_month=DRY_MONTHS[1]))
        open(f + ".tmp", "w").write(r.text)
        os.replace(f + ".tmp", f)
    netfetch.keep_old(f, batch, "Natural Flows (TNC)")
    if len(files) % 25 == 0:
        print(f"natural flows: {len(files)} of {-(-len(comids) // B)} batches", flush=True)
    time.sleep(0.3)
if has("tnc_flows"):
    nf = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    nf = nf[nf.month.between(*DRY_MONTHS) & (nf.year >= FIRST_YEAR)]
    nf.to_csv(f"{FLOW}/natural_flows.csv.tmp", index=False)
    os.replace(f"{FLOW}/natural_flows.csv.tmp", f"{FLOW}/natural_flows.csv")
    print("natural flows rows", len(nf), "| comids", nf.comid.nunique(), "| years", nf.year.min(), "-", nf.year.max())

# ---- USGS gauges: every stream gauge in the area with 5+ years of daily discharge ----
# From the USGS Water Data OGC API (api.waterdata.usgs.gov), which replaces WaterServices (shut down on 2027-02-22).
# It allows a set number of requests an hour (1,000 without a key). A free key from
# https://api.waterdata.usgs.gov/signup/ (USGS_API_KEY, or the private file ~/.config/usgs/api_key) gets 1,000 an hour
# of its own, not shared with the connection; netfetch.usgs_key sends it only to this API.
WD = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"


def items(coll, **params):
    """Every feature a query matches, following the "next" links (daily values come at most 50,000 to a page)."""
    js, feats = get(f"{WD}/{coll}/items", headers=netfetch.usgs_key(WD), params=dict(f="json", **params)).json(), []
    while True:
        feats += js["features"]
        nxt = next((l["href"] for l in js.get("links", []) if l.get("rel") == "next"), None)
        if nxt is None or not js["features"]:
            return feats
        js = get(nxt, headers=netfetch.usgs_key(nxt)).json()


# daily-mean discharge series (statistic 00003) in each box. A series spanning under 5 years can't have 5 years of
# values, so it's dropped before downloading; a missing begin or end keeps it.
ts = pd.DataFrame(netfetch.last_good(f"usgs-series-{netfetch.key(boxes.tolist())}", lambda: [
    f["properties"] for w, s, e, n in boxes for f in items(
        "time-series-metadata", bbox=f"{w:.4f},{s:.4f},{e:.4f},{n:.4f}", parameter_code="00060", statistic_id="00003",
        skipGeometry="true", limit=10000)], "USGS gauge series"))
span = pd.to_datetime(ts.end, utc=True) - pd.to_datetime(ts.begin, utc=True)
ids = sorted(set(ts.monitoring_location_id[~(span < pd.Timedelta(days=5 * 365 - 2))]))
# name, site type and drainage area (sq mi); 40 sites a request, since long URLs are refused
ml = netfetch.last_good(f"usgs-sites-{netfetch.key(boxes.tolist())}", lambda: [
    f for i in range(0, len(ids), 40) for f in items(
        "monitoring-locations", id=",".join(ids[i:i + 40]), limit=1000,
        properties="monitoring_location_name,site_type_code,drainage_area")], "USGS gauge sites")
gs = gpd.GeoDataFrame.from_features(ml, crs=4326)
gs["site_no"] = [f["id"].removeprefix("USGS-") for f in ml]
# streams and their canal and ditch subtypes, as WaterServices' siteType=ST gave
gs = gs[gs.site_type_code.str.startswith("ST", na=False) & gs.to_crs(CRS).intersects(area.union_all())]
gs = gs.sort_values("site_no")
usgs_all = gs.to_crs(CRS).assign(area_km2=pd.to_numeric(gs.drainage_area, errors="coerce").values * 2.58999)


def record(t):
    """One gauge's daily-mean rows as (date, cfs), sorted (they come unsorted). A gauge with two series measures two
    things (the aqueduct at the Warne powerplant: generation, and generation + bypass), so only the one with more
    days is kept, as WaterServices' first series was."""
    t = t.assign(cfs=pd.to_numeric(t.value, errors="coerce")).dropna(subset=["cfs"])
    if len(t):
        t = t[t.time_series_id == t.groupby("time_series_id").size().idxmax()]
    return t.rename(columns={"time": "date"}).sort_values("date")[["date", "cfs"]]


# whole daily-mean records, cached per site. Gauges go several to a request, as many as the spans of their series
# say fit in one page (one value a day), to keep to the hourly request limit.
est = ts.assign(days=(span.dt.days + 1).fillna(49000)).groupby("monitoring_location_id").days.sum()
batches = []
for s in gs.site_no:
    if fresh(f"{FLOW}/daily_{s}.csv"):
        continue
    d = est.get(f"USGS-{s}", 49000)
    if not batches or batches[-1][1] + d > 49000 or len(batches[-1][0]) == 40:
        batches.append(([], 0))
    batches[-1] = (batches[-1][0] + [s], batches[-1][1] + d)
for i, (b, _) in enumerate(batches, 1):
    def records(b=b):    # (written only when the whole batch came: a failed one keeps the earlier records)
        t = pd.DataFrame([x["properties"] for x in items(
            "daily", monitoring_location_id=",".join(f"USGS-{s}" for s in b), parameter_code="00060", statistic_id="00003",
            properties="monitoring_location_id,time,value,time_series_id", skipGeometry="true", limit=50000)],
            columns=["monitoring_location_id", "time", "value", "time_series_id"])
        for s in b:
            f = f"{FLOW}/daily_{s}.csv"
            record(t[t.monitoring_location_id == f"USGS-{s}"]).to_csv(f + ".tmp", index=False)
            os.replace(f + ".tmp", f)
    netfetch.keep_old([f"{FLOW}/daily_{s}.csv" for s in b], records, "USGS daily discharge")
    if i % 10 == 0 or i == len(batches):
        print(f"gauge daily records: {i} of {len(batches)} requests", flush=True)
    time.sleep(0.3)
dv = {s: pd.read_csv(f"{FLOW}/daily_{s}.csv", parse_dates=["date"]) for s in gs.site_no}
gs["count_nu"] = [len(dv[s]) for s in gs.site_no]
gs = gs[gs.count_nu >= 5 * 365].copy()
gs["begin_date"] = [f"{dv[s].date.min():%Y-%m-%d}" for s in gs.site_no]
gs["end_date"] = [f"{dv[s].date.max():%Y-%m-%d}" for s in gs.site_no]
gs = gs.rename(columns={"monitoring_location_name": "station_nm", "drainage_area": "drain_area_va"})
gs[["site_no", "station_nm", "drain_area_va", "begin_date", "end_date", "count_nu", "geometry"]].to_file(
    f"{FLOW}/gauge_sites.gpkg")
# the daily values since 1950, when the Natural Flows model starts
dv = pd.concat([dv[s].assign(site_no=s) for s in gs.site_no], ignore_index=True)
dv = dv[dv.date >= "1950-01-01"][["site_no", "date", "cfs"]]
dv.to_csv(f"{FLOW}/gauges_daily.csv.gz", index=False)
print("gauges", gs.site_no.nunique(), "| daily rows", len(dv))
# the stations and dam releases of other operators (USACE CWMS, CDEC; opgauges.py, 2026-12-10), apart from these:
# op_sites.gpkg and op_daily.csv.gz. (The yearly flow index below stays on the USGS gauges: most of those stations
# measure regulated water.)
import opgauges
opgauges.records(area.union_all(), usgs_all)
# the states' water rights: the consumptive surface-water points of diversion with their rates (diversions.py), for
# 05b_flow.py's diversions found from the data -> water_rights.csv
import diversions
diversions.fetch(area.to_crs(4326).union_all()).to_csv(f"{FLOW}/water_rights.csv", index=False)
# more of what the agencies publish along the gauges (dups.py): South Carolina's StreamStats points with their flood
# statistics (ss_points_sc.csv, ss_stats_sc.csv.gz)
import dups
dups.fetch(area.to_crs(4326).union_all())
# flood, drought and climate-projection datasets of the area's states (storedsets.py, table stored_sets.csv): the
# reach-keyed ones read for the area's COMIDs, the rest catalogued -> _shared/flood; no score uses them
import storedsets
storedsets.records()
# the ArcGIS layers on flow, water rights and channels of the area's states, read whole and joined to the NHDPlus lines
# (arcgislayers.py, table arcgis_layers.csv): stored in _shared/layers, no score uses them
import arcgislayers
arcgislayers.records(area.to_crs(4326).union_all())
# the Corps' Sacramento District hourly reservoir reports (Pine Flat, Englebright, Isabella, Terminus, Success), kept as
# a growing record (spkreports.py): _shared/flow/spk_hourly.csv.gz; stored only
if "CA" in AREA_STATES:
    import spkreports
    spkreports.records(FLOW)
# field observations and models of stream flow permanence (FLOwPER, PROSPER, SDAM, OWRD/BLM/ODF points, headwater
# gauges, 3DHP and look-up probabilities; permanence.py, table permanence_sets.csv): stored along the NHDPlus lines
# as permanence_*.csv.gz for permanence_check.py; no rule or score reads them
import permanence
permanence.fetch(area.to_crs(4326).union_all(), FLOW, v2_path, AREA_STATES, area_name=AREA)
# the tables the agencies publish only in PDF reports and web pages (tables.py, scripts/table_sources.csv): stored whole in
# _shared/tables/ and joined to the gauges and reaches by id, position and name; no score or display uses them
import tables
tables.run()
# USGS StreamStats regression equations of the area's states, and their drainage-only equations evaluated on each
# NHDPlus V2 line (flowmodels.py): _shared/models/nss_equations.csv, nss_estimates.csv.gz. Estimates; stored only.
import flowmodels
flowmodels.fetch(area.to_crs(4326).union_all(), v2, f"{SHARED}/models")
# flow statistics, model output, data releases and forecasts (flowstats.py, scripts/flow_stats.csv, 2026-12-10): stored per
# reach and gauge in _shared/flow/stats/; no score reads them
import flowstats
flowstats.records(area.to_crs(4326).union_all())
# the other withdrawal, diversion and water-right layers and tables of the area's states (rights.py, table
# rights_sources.csv), stored in _shared/rights along the reaches; no score uses them
import rights
rights.records(area.to_crs(4326).union_all())
# the tables that are only stored (add12.py, 2026-12-10): DRBC dockets, SRBC mitigation releases, CDEC's other sensors
import add12
add12.store(area.to_crs(4326).union_all())

# ---- Alaska: the table's own monthly means from the gauges, before the yearly index below reads them ----
if ALASKA:
    v2 = akflow.in_boxes(akflow.fill_flows(v2, gpd.read_file(f"{FLOW}/gauge_sites.gpkg"), dv))
    v2.to_file(v2_path + ".tmp.gpkg", driver="GPKG")
    os.replace(v2_path + ".tmp.gpkg", v2_path)

# ---- outside California: EROM monthly means x the gauges' index of each year ----
if not has("tnc_flows"):
    months = list(range(DRY_MONTHS[0], DRY_MONTHS[1] + 1))
    g = dv[dv.date.dt.month.isin(months)]
    mm = g.groupby(["site_no", g.date.dt.year.rename("year"), g.date.dt.month.rename("month")]).cfs.agg(["mean", "size"])
    mm = mm[mm["size"] >= 25]["mean"].reset_index()                    # whole months only
    # each gauge's long-term mean for the month: over 1971-2000 (EROM's period) where it has 10+ of those years,
    # else over its whole record of 10+ years
    base = mm[mm.year.between(1971, 2000)].groupby(["site_no", "month"])["mean"].agg(["mean", "size"])
    whole = mm.groupby(["site_no", "month"])["mean"].agg(["mean", "size"])
    lt = base["mean"].where(base["size"] >= 10).reindex(whole.index).fillna(whole["mean"].where(whole["size"] >= 10))
    mm["longterm"] = lt.reindex(pd.MultiIndex.from_frame(mm[["site_no", "month"]])).values
    mm = mm[(mm.year >= FIRST_YEAR) & (mm.longterm > 0)]
    mm["ratio"] = mm["mean"] / mm.longterm
    idx = mm.groupby(["year", "month"]).ratio.agg(["median", "size"])
    idx = idx[idx["size"] >= 3]["median"]                               # 3+ gauges, or no index for that month
    if idx.empty:
        raise SystemExit(f"{AREA}: under 3 USGS gauges with 10+ years of record; no yearly flow index can be built")
    print(f"yearly flow index from {mm.site_no.nunique()} gauges (lowest month of each summer, x the long-term mean):")
    print("  " + "  ".join(f"{y}: {v:.2f}" for y, v in idx.groupby(level="year").min().items()))
    q = v2[["comid"]].copy()
    for m in months:
        qe, qa = pd.to_numeric(v2[f"qe_{m:02d}"], errors="coerce"), pd.to_numeric(v2[f"qa_{m:02d}"], errors="coerce")
        q[m] = qe.where(qe >= 0, qa.where(qa >= 0))                     # -9998 = no value
    q = q.melt("comid", var_name="month", value_name="erom").dropna()
    q["month"] = q.month.astype(int)
    nf = q.merge(idx.rename("ratio").reset_index(), on="month")
    nf = nf.assign(statistic="mean", variable="estimated", value=(nf.erom * nf.ratio).round(4))[
        ["comid", "statistic", "variable", "year", "month", "value"]].sort_values(["comid", "year", "month"])
    nf.to_csv(f"{FLOW}/natural_flows.csv.tmp", index=False)
    os.replace(f"{FLOW}/natural_flows.csv.tmp", f"{FLOW}/natural_flows.csv")
    print("EROM x gauge index rows", len(nf), "| comids", nf.comid.nunique(), "| years", nf.year.min(), "-", nf.year.max())

# ---- National Water Model retrospective: its own modelled summer flow per line and year (nwm.py); stored only, last
# here so nothing above waits on it or depends on it ----
nwm.records(v2, area.to_crs(4326).bounds.values, AREA_STATES, FLOW)
