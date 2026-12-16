"""Gauge networks other than USGS, CWMS and CDEC: the state, utility and agency networks with daily series
(2026-12-10, the agency-data inventory's gap #12 follow-up "gauges").

One module driven by one table, gauge_networks.csv: a new network is a new row there (and, when its files are in a
shape none of the readers below knows, one small reader). Per row: the network's station list (`api`: arcgis = an
ArcGIS layer queried by the area's box, csv = a published CSV, defs = HADS's station-definition file), the series
reader (`series`), the variables (q = discharge in cfs, stage in ft, temp = water temperature in degrees C: the
network's own code for each), and how a file is cut (`chunk`: all = one request for the whole record, wateryear = one
file per water year, recent = the last day only).

For the stations inside the area that are not USGS gauges (opgauges._not_usgs) it reads the daily means of the summers
(July-October) since FIRST_YEAR, each fetched once through netfetch (a finished year is kept for good, the rest
for CACHE_DAYS; requests paced PACE s apart), and writes:
  - discharge into the tables opgauges.py writes (op_sites.gpkg, op_daily.csv.gz: opgauges.records() calls records()
    here), so flowlib.creek_gauges and gauge_summers read them like any other operator's gauge;
  - water temperature and stage into tables of their own, _shared/flow/op_temp.csv.gz and op_stage.csv.gz (site, date,
    value; degrees C and ft), kept for later use (nothing reads them yet);
  - HADS only: the last day's readings of the DCPs of other owners (op_recent.csv.gz: site, pe, time, value, unit).
Stage is read only for a station with no discharge (a stage-only gauge); a HADS DCP that sits within DUP_M of a station
of another network of this table is that station.
"""
import os, re, io, time, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch
from config import CRS, SHARED

FLOW = f"{SHARED}/flow"
TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gauge_networks.csv")
FIRST_YEAR = 2011
CACHE_DAYS = 7
PACE = 0.4               # s between two requests to one network
DUP_M = 300.0
PLUMB = re.compile(r"\b(CANAL|DITCH|CONDUIT|PIPELINE|FLUME|DIVERSION|PENSTOCK)\b", re.I)
DAMS = re.compile(r"\bDAM\b|RELEASE|OUTFLOW|\bBL\b.*\bRES(ERVOIR)?\b|\bBELOW\b.*\bRES(ERVOIR)?\b", re.I)
HYDRO_PE = {"HG", "HP", "QR", "QT", "TW", "HT"}     # HADS: stage, pool, discharge, water temperature
_last = {}


def table():
    return pd.read_csv(TABLE, dtype=str).fillna("")


def _get(url, net, **kw):
    """One request through netfetch, paced; the response (FetchError / NetworkDown when none usable)."""
    w = PACE - (time.time() - _last.get(net, 0))
    if w > 0:
        time.sleep(w)
    try:
        return netfetch.fetch("GET", url, headers={**netfetch.UA, **kw.pop("headers", {})}, timeout=kw.pop("timeout", 120),
                              ok=kw.pop("ok", None), **kw)
    finally:
        _last[net] = time.time()


def _kind(name):
    n = name or ""
    return "canal" if PLUMB.search(n) else "release" if DAMS.search(n) else "river"


def _inside(lon, lat, area4326):
    p = shapely.points(np.asarray(lon, float), np.asarray(lat, float))
    return shapely.contains(area4326, p) if len(p) else np.zeros(0, bool)


def _empty():
    return pd.DataFrame(columns=["id", "name", "operator", "lat", "lon", "area_km2", "kind", "ref"])


# ---- station lists: one DataFrame (id, name, operator, lat, lon, area_km2, kind, ref) in the area ----
def st_arcgis(n, a4):
    w, s, e, nn = a4.bounds
    js = netfetch.last_good(f"gn-{n.network}-{netfetch.key(w, s, e, nn)}", lambda: _get(n.station_url, n.network, params=dict(
        where=n.station_where, geometry=f"{w},{s},{e},{nn}", geometryType="esriGeometryEnvelope", inSR=4326,
        spatialRel="esriSpatialRelIntersects", outSR=4326, outFields="*", f="json"),
        ok=lambda r: r.ok and "features" in r.json(), pause=(2, 4)).json()["features"], f"{n.operator} stations")
    rows = []
    for f in js:
        a, g = f["attributes"], f.get("geometry") or {}
        if g.get("x") is None:
            continue
        ar = pd.to_numeric(a.get(n.area_field), errors="coerce") if n.area_field else np.nan
        rows.append(dict(id=str(a[n.id_field]).strip(), name=str(a.get(n.name_field) or "").strip().title(),
                         operator=str(a.get(n.operator_field) or n.operator).strip() if n.operator_field else n.operator,
                         lat=g["y"], lon=g["x"], area_km2=ar * float(n.area_to_km2 or 1) if pd.notna(ar) else np.nan,
                         kind=_kind(a.get(n.name_field)), ref={}))
    st = pd.DataFrame(rows, columns=_empty().columns)
    return st[_inside(st.lon, st.lat, a4)] if len(st) else st


def st_csv(n, a4):
    """DWR Water Data Library: the surface-water stations, with the links of their daily-mean files."""
    def rd(url):
        return netfetch.last_good(f"gn-{n.network}-{netfetch.key(url)}", lambda: _get(url, n.network, timeout=180).text,
                                  f"{n.operator} station list")
    stn = pd.read_csv(io.StringIO(rd(n.station_url)), dtype=str)
    k, v = n.station_where.split("=")
    stn = stn[stn[k].eq(v) & stn.latitude.notna() & stn.longitude.notna()]
    stn = stn[_inside(pd.to_numeric(stn.longitude), pd.to_numeric(stn.latitude), a4)]
    if not len(stn):
        return _empty()
    ln = pd.read_csv(io.StringIO(rd(n.series_url)), dtype=str)
    ln = ln[ln.station_number.isin(stn.station_number) & ln.output_interval.eq("DAYMEAN")]
    rows = []
    for r in stn.itertuples():
        ref = {x.parameter: x.download_link for x in ln[ln.station_number == r.station_number].itertuples()}
        ref["cdec_id"] = str(r.cdec_id).strip().upper() if isinstance(r.cdec_id, str) else ""
        rows.append(dict(id=r.station_number, name=str(r.station_name).strip().title(), operator=n.operator,
                         lat=float(r.latitude), lon=float(r.longitude), area_km2=np.nan, kind=_kind(r.station_name),
                         ref=ref))
    return pd.DataFrame(rows, columns=_empty().columns)


def _dms(s):
    d = [float(x) for x in s.split()]
    return np.sign(d[0] or 1) * (abs(d[0]) + d[1] / 60 + d[2] / 3600)


def st_defs(n, a4):
    """HADS's all_dcp_defs.txt (one download, kept as a file): the DCPs of owners other than USGS that report a stage,
    pool, discharge or water temperature, inside the area. id = the NESDIS id, ref carries the NWS id."""
    d = f"{FLOW}/op_gn/{n.network}"
    os.makedirs(d, exist_ok=True)
    p = f"{d}/all_dcp_defs.txt"
    if not os.path.exists(p) or time.time() - os.path.getmtime(p) > CACHE_DAYS * 86400:
        def one():
            with open(p + ".tmp", "wb") as f:
                f.write(_get(n.station_url, n.network, timeout=240).content)
            os.replace(p + ".tmp", p)
        netfetch.keep_old(p, one, "HADS station definitions")
    rows = []
    with open(p, encoding="latin-1") as f:
        for ln in f:
            t = [x.strip() for x in ln.split("|")]
            if len(t) < 14 or t[2].startswith("USGS"):
                continue
            try:
                lat, lon = _dms(t[5]), _dms(t[6])
            except (ValueError, IndexError):
                continue
            if not (-180 < lon < 0 and 0 < lat < 80):
                continue
            pe = set(t[11::5]) & HYDRO_PE
            if pe:
                rows.append(dict(id=t[0], name=t[9].title(), operator=t[2], lat=lat, lon=lon, area_km2=np.nan,
                                 kind=_kind(t[9]), ref={"nwsli": t[1], "pe": sorted(pe), "state": t[3]}))
    st = pd.DataFrame(rows, columns=_empty().columns)
    return st[_inside(st.lon, st.lat, a4)] if len(st) else st


STATIONS = {"arcgis": st_arcgis, "csv": st_csv, "defs": st_defs}


# ---- series readers: (station, variable code, chunk) -> DataFrame(date, v) of daily means ----
def _daily(t, dcol, vcol, fmt=None):
    d = pd.to_datetime(t[dcol], format=fmt, errors="coerce")
    v = pd.to_numeric(t[vcol], errors="coerce")
    o = pd.DataFrame({"date": d.dt.normalize(), "v": v}).dropna()
    return o.groupby("date", as_index=False).v.mean()


def se_owrd(n, s, code, chunk):
    """OWRD per-station tab-delimited download (no key). chunk: 'all' (daily datasets) or a year (instantaneous)."""
    a, b = (f"1/1/{FIRST_YEAR}", dt.date.today().strftime("%m/%d/%Y")) if chunk == "all" else (f"7/1/{chunk}", f"10/31/{chunk}")
    r = _get(n.series_url, n.network, params=dict(station_nbr=s.id, start_date=a, end_date=b, dataset=code, format="tsv"),
             timeout=180, ok=lambda r: r.status_code < 500 or r.text.startswith("station_nbr"))
    if not r.text.startswith("station_nbr"):            # "Invalid data type", or the error page: nothing for it
        return pd.DataFrame(columns=["date", "v"])
    t = pd.read_csv(io.StringIO(r.text), sep="\t", dtype=str)
    return _daily(t, "record_date", t.columns[2], "%m-%d-%Y %H:%M" if " " in str(t.record_date.iat[0]) else "%m-%d-%Y") \
        if len(t) else pd.DataFrame(columns=["date", "v"])


def se_ecy(n, s, code, chunk):
    """Ecology's 15-minute file of a water year (October-September), daily means. A year without file: empty."""
    r = _get(f"{n.series_url}/{s.id}/{s.id}_{chunk}_{code}_FM.TXT", n.network, timeout=180,
             ok=lambda r: r.ok or r.status_code == 404)
    if r.status_code == 404:
        return pd.DataFrame(columns=["date", "v"])
    m = re.findall(r"^(\d\d/\d\d/\d{4})\s+\d\d:\d\d\s+(-?\d+\.?\d*)\s", r.text, re.M)
    return _daily(pd.DataFrame(m, columns=["d", "v"]), "d", "v", "%m/%d/%Y") if m else pd.DataFrame(columns=["date", "v"])


def se_wdl(n, s, code, chunk):
    """DWR Water Data Library: the whole record's daily-mean file of one parameter."""
    url = s.ref.get(code)
    if not url:
        return pd.DataFrame(columns=["date", "v"])
    r = _get(url, n.network, timeout=180, ok=lambda r: r.ok or r.status_code in (403, 404))
    if not r.ok:
        return pd.DataFrame(columns=["date", "v"])
    m = re.findall(r"^(\d\d/\d\d/\d{4}),\s*([-\d.]+),\s*(\d+)", r.text, re.M)
    t = pd.DataFrame(m, columns=["d", "v", "q"])
    t = t[t.q.astype(int) < 200]                         # (255 = missing)
    return _daily(t, "d", "v", "%m/%d/%Y") if len(t) else pd.DataFrame(columns=["date", "v"])


SERIES = {"owrd_tsv": se_owrd, "ecy_wy": se_ecy, "wdl_csv": se_wdl}


def _chunks(n, code_var):
    """[(key, final)]: the files of one variable. A key's file is kept for good when `final`."""
    today = dt.date.today()
    last = today.year if today.month >= 11 else today.year - 1        # the last finished summer
    if n.chunk == "all":
        if n.series == "owrd_tsv" and code_var == "stage":            # 15-minute values: one summer a request
            return [(y, y <= last) for y in range(FIRST_YEAR, today.year + 1)]
        return [("all", False)]
    if n.chunk == "wateryear":
        cur = today.year + (1 if today.month >= 10 else 0)
        return [(y, y < cur) for y in range(FIRST_YEAR, cur + 1)]
    return []


def _fresh(p):
    return os.path.exists(p) and os.environ.get("REFRESH") != "1" and time.time() - os.path.getmtime(p) < CACHE_DAYS * 86400


def read_var(n, s, var, code, only=None):
    """A station's daily means of one variable over the summers since FIRST_YEAR: DataFrame(date, v). `only`: keys of
    chunks to read (stage is read only where there is no discharge). Each file is kept in _shared/flow/op_gn/."""
    d = f"{FLOW}/op_gn/{n.network}"
    os.makedirs(d, exist_ok=True)
    out, fn = [], SERIES[n.series]
    for key, final in _chunks(n, var):
        p = f"{d}/{re.sub(r'[^A-Za-z0-9]', '_', s.id)}_{var}_{key}.csv"
        if not (os.path.exists(p) and (final or _fresh(p))):
            def one(key=key, p=p):
                t = fn(n, s, code, key)
                t.to_csv(p + ".tmp", index=False)
                os.replace(p + ".tmp", p)
            try:
                netfetch.keep_old(p, one, f"{n.operator} daily series")
            except RuntimeError:
                continue
        out.append(pd.read_csv(p))
    t = pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["date", "v"])
    t["date"] = pd.to_datetime(t["date"])
    t = t[t.date.dt.month.between(7, 10) & (t.date.dt.year >= FIRST_YEAR)]
    return t.drop_duplicates("date").sort_values("date")


# ---- HADS: the last day of readings ----
def hads_recent(n, st):
    """DataFrame(site, pe, time, value, unit): each DCP's newest reading of a hydrologic element in the last day
    (24 NESDIS ids a request, pipe-delimited, SHEF codes: HG/HP in ft, QR in cfs, TW in degrees F)."""
    unit = {"HG": "ft", "HP": "ft", "HT": "ft", "QR": "cfs", "QT": "cfs", "TW": "degF"}
    rows = []
    ids = list(st.id)
    for k in range(0, len(ids), 24):
        b = ids[k:k + 24]
        try:
            txt = netfetch.last_good(f"gn-hads-recent-{netfetch.key(sorted(b))}", lambda b=b: _get(
                n.series_url, n.network, params=dict(sinceday=-1, hsa="nil", state="nil", nesdis_ids=",".join(b), of=1),
                timeout=120).text, "HADS recent readings")
        except RuntimeError:
            continue
        for ln in txt.splitlines():
            t = ln.split("|")
            if len(t) >= 5 and t[2] in unit:
                try:
                    rows.append((t[0], t[2], t[3], float(t[4]), unit[t[2]]))
                except ValueError:
                    pass
    o = pd.DataFrame(rows, columns=["nesdis", "pe", "time", "value", "unit"])
    o = o.sort_values("time").groupby(["nesdis", "pe"], as_index=False).last()
    return o


# ---- USGS Water Data OGC API: what 02b leaves out (row 88) ----
def _wd_items(n, coll, **params):
    h = netfetch.usgs_key(n.station_url)
    js, feats = _get(f"{n.station_url}/{coll}/items", n.network, headers=h, params=dict(f="json", **params)).json(), []
    while True:
        feats += js["features"]
        nxt = next((l["href"] for l in js.get("links", []) if l.get("rel") == "next"), None)
        if nxt is None or not js["features"]:
            return feats
        js = _get(nxt, n.network, headers=netfetch.usgs_key(nxt)).json()


def usgs_ogc(n, a4, usgs, temps, stages):
    """USGS gauges in the area that 02b doesn't keep as discharge gauges: (1) daily discharge of gauges whose series span
    under 5 years (they become stations "USGS <no>" with a record; the 5-summer rule keeps them out of the flow rules),
    (2) daily mean water temperature (00010) of every USGS station in the area, and (3) daily mean gage height (00065)
    of those with no discharge series. Temperature and stage go to `temps`/`stages` (site = the USGS number when 02b
    has the gauge, else "USGS <no>"). The key (netfetch.usgs_key) is sent to this API only."""
    w, s, e, nn = a4.bounds
    box = f"{w:.4f},{s:.4f},{e:.4f},{nn:.4f}"
    ts = pd.DataFrame(netfetch.last_good(f"gn-usgs-ts-{netfetch.key(box)}", lambda: [
        dict(f["properties"]) for pc in ("00060", "00010", "00065") for f in _wd_items(
            n, "time-series-metadata", bbox=box, parameter_code=pc, statistic_id="00003", skipGeometry="true", limit=10000)],
        "USGS series list"), columns=["monitoring_location_id", "parameter_code", "begin", "end"])
    ts["b"], ts["e"] = pd.to_datetime(ts.begin, utc=True, errors="coerce"), pd.to_datetime(ts.end, utc=True, errors="coerce")
    ts = ts[ts.e.isna() | (ts.e >= pd.Timestamp(f"{FIRST_YEAR}-01-01", tz="UTC"))]
    q = ts[ts.parameter_code.eq("00060")]
    short = set(q.monitoring_location_id[(q.e - q.b) < pd.Timedelta(days=5 * 365 - 2)]) - set(
        q.monitoring_location_id[(q.e - q.b) >= pd.Timedelta(days=5 * 365 - 2)])
    tmp = set(ts.monitoring_location_id[ts.parameter_code.eq("00010")])
    stg = set(ts.monitoring_location_id[ts.parameter_code.eq("00065")]) - set(q.monitoring_location_id)
    ids = sorted(short | tmp | stg)
    if not ids:
        return [], []
    ml = netfetch.last_good(f"gn-usgs-sites-{netfetch.key(ids)}", lambda: [f for i in range(0, len(ids), 40) for f in _wd_items(
        n, "monitoring-locations", id=",".join(ids[i:i + 40]), limit=1000,
        properties="monitoring_location_name,site_type_code,drainage_area")], "USGS station list")
    g = gpd.GeoDataFrame.from_features(ml, crs=4326)
    g["id"] = [f["id"] for f in ml]
    g = g[g.site_type_code.str.startswith("ST", na=False) & _inside(g.geometry.x, g.geometry.y, a4)]
    d = f"{FLOW}/op_gn/{n.network}"
    os.makedirs(d, exist_ok=True)

    def series(sites, pc):
        """{id: DataFrame(date, v)} of the daily means since FIRST_YEAR, 8 stations a request, each kept as a file."""
        p = lambda i: f"{d}/{i}_{pc}.csv"
        old = [i for i in sites if not _fresh(p(i))]
        for k in range(0, len(old), 8):
            b = old[k:k + 8]
            def one(b=b):
                t = pd.DataFrame([f["properties"] for f in _wd_items(
                    n, "daily", monitoring_location_id=",".join(b), parameter_code=pc, statistic_id="00003",
                    time=f"{FIRST_YEAR}-01-01T00:00:00Z/..", properties="monitoring_location_id,time,value,time_series_id",
                    skipGeometry="true", limit=50000)], columns=["monitoring_location_id", "time", "value", "time_series_id"])
                for i in b:
                    u = t[t.monitoring_location_id == i]
                    if len(u):
                        u = u[u.time_series_id == u.groupby("time_series_id").size().idxmax()]
                    pd.DataFrame({"date": u.time, "v": pd.to_numeric(u.value, errors="coerce")}).dropna().to_csv(
                        p(i) + ".tmp", index=False)
                    os.replace(p(i) + ".tmp", p(i))
            try:
                netfetch.keep_old([p(i) for i in b], one, "USGS daily values")
            except RuntimeError:
                pass
        out = {}
        for i in sites:
            if os.path.exists(p(i)):
                t = pd.read_csv(p(i))
                t["date"] = pd.to_datetime(t["date"], utc=True).dt.tz_localize(None).dt.normalize() if len(t) else pd.to_datetime(t["date"])
                t = t[t.date.dt.month.between(7, 10) & (t.date.dt.year >= FIRST_YEAR)].sort_values("date")
                if len(t):
                    out[i] = t
        return out

    have = set(usgs.site_no) if usgs is not None and "site_no" in usgs else set()
    name = lambda i: i.removeprefix("USGS-") if i.removeprefix("USGS-") in have else "USGS " + i.removeprefix("USGS-")
    rows, daily = [], []
    gi = g.set_index("id")
    for i, t in series([i for i in short if i in gi.index], "00060").items():
        r = gi.loc[i]
        rows.append(dict(site=name(i), source="usgs_ogc", operator="USGS", name=str(r.monitoring_location_name).title(),
                         kind=_kind(r.monitoring_location_name), area_km2=pd.to_numeric(r.drainage_area, errors="coerce") * 2.58999,
                         comid=np.nan, live="{}", lat=r.geometry.y, lon=r.geometry.x))
        daily.append(t.rename(columns={"v": "cfs"}).assign(site=name(i))[["site", "date", "cfs"]])
    for sites, pc, out in ((tmp, "00010", temps), (stg, "00065", stages)):
        for i, t in series([i for i in sorted(sites) if i in gi.index], pc).items():
            out.append(t.assign(site=name(i)))
    print(f"USGS OGC: {len(short & set(gi.index))} short-record gauges, {len(tmp & set(gi.index))} temperature and "
          f"{len(stg & set(gi.index))} stage-only stations in the area; discharge for {len(daily)}")
    return rows, daily


def _one(n, s, site, var, daily, temps, stages):
    """One station's series into `daily` (discharge), `temps`, `stages`; 1 when it has a discharge record."""
    q = read_var(n, s, "q", var["q"]) if "q" in var and (n.series != "wdl_csv" or "StreamFlow" in s.ref) else None
    got = q is not None and len(q) > 0
    if got:
        daily.append(q.rename(columns={"v": "cfs"}).assign(site=site)[["site", "date", "cfs"]])
    elif "stage" in var and (n.series != "wdl_csv" or "StreamLevel" in s.ref):     # a stage-only gauge
        g = read_var(n, s, "stage", var["stage"])
        if len(g):
            stages.append(g.assign(site=site))
    if "temp" in var and (n.series != "wdl_csv" or "WaterTemp" in s.ref):
        tt = read_var(n, s, "temp", var["temp"])
        if len(tt):
            temps.append(tt.assign(site=site))
    return int(got)


# ---- everything ----
def _near(st, pts):
    """Boolean per station: within DUP_M of one of pts [(lat, lon)] (the stations of other sources already in hand)."""
    if not len(st) or not pts:
        return np.zeros(len(st), bool)
    pm = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS)
    om = gpd.GeoSeries(gpd.points_from_xy([x[1] for x in pts], [x[0] for x in pts]), crs=4326).to_crs(CRS)
    tr = shapely.STRtree(om.values)
    return np.array([len(tr.query(g, predicate="dwithin", distance=DUP_M)) > 0 for g in pm.values])


def records(a4, usgs, have=()):
    """opgauges.records(): ([station rows], [daily discharge frames]) for the stations of the table's networks inside
    the area (a4: outline in 4326) that aren't USGS gauges (usgs: 02b's gauge sites) nor stations of other sources
    already in hand (have: opgauges' rows so far, CDEC's and CWMS's: DWR's list names its CDEC id; any station within
    DUP_M of one is that station). Writes op_temp.csv.gz,
    op_stage.csv.gz and op_recent.csv.gz in _shared/flow."""
    import opgauges
    rows, daily, temps, stages, recent = [], [], [], [], []
    hads = None
    held = [(r["lat"], r["lon"]) for r in have]
    held_ids = {r["site"] for r in have}
    seen = list(held)
    for n in table().itertuples():
        if n.api == "ogc":
            try:
                r_, d_ = usgs_ogc(n, a4, usgs, temps, stages)
            except RuntimeError as e:
                print(f"NOTE USGS Water Data API: not read ({e})")
                continue
            rows += r_
            daily += d_
            continue
        try:
            st = STATIONS[n.api](n, a4)
        except RuntimeError as e:
            print(f"NOTE {n.operator}: stations not read ({e})")
            continue
        if not len(st):
            continue
        keep = opgauges._not_usgs(st, usgs)
        print(f"{n.operator}: {len(st)} stations in the area, {int((~keep).sum())} are USGS gauges (left out)")
        st = st[keep]
        if n.network == "hads":
            hads = (n, st)
            continue
        dup = _near(st, held) | np.array([f"CDEC {s.ref.get('cdec_id')}" in held_ids for s in st.itertuples()], bool)
        if dup.any():
            print(f"  {n.operator}: {int(dup.sum())} are stations of CDEC or CWMS already read (left out)")
        st = st[~dup]
        var = dict(x.split(":") for x in n.variables.split(";"))
        nq = 0
        for s in st.itertuples():
            site = f"{n.prefix} {s.id}"
            try:
                nq += _one(n, s, site, var, daily, temps, stages)
            except (RuntimeError, ValueError, KeyError) as e:       # one station's trouble doesn't stop the others
                print(f"NOTE {n.operator} {s.id}: {type(e).__name__}: {str(e)[:120]}")
                continue
            rows.append(dict(site=site, source=n.network, operator=s.operator, name=s.name, kind=s.kind,
                             area_km2=s.area_km2, comid=np.nan, live="{}", lat=s.lat, lon=s.lon))
        print(f"  {n.operator}: discharge series for {nq} of {len(st)} stations")
        seen += [(s.lat, s.lon) for s in st.itertuples()]
    if hads is not None:
        n, st = hads
        if len(st) and seen:                                       # a DCP of another network's station is that station
            dup = _near(st, seen)
            print(f"HADS: {len(st)} DCPs of other owners, {int(dup.sum())} are stations of another network (left out)")
            st = st[~dup]
        if len(st):
            rc = hads_recent(n, st).merge(st.assign(nesdis=st.id)[["nesdis", "name"]], on="nesdis")
            rc["site"] = "HADS " + rc.nesdis
            recent.append(rc[["site", "pe", "time", "value", "unit"]])
        for s in st.itertuples():
            rows.append(dict(site=f"HADS {s.id}", source="hads", operator=s.operator, name=s.name, kind=s.kind,
                             area_km2=np.nan, comid=np.nan, live="{}", lat=s.lat, lon=s.lon))
        print(f"  HADS: {len(st)} DCPs kept, readings for {len(recent[0].site.unique()) if recent else 0}")
    for name, parts in (("op_temp", temps), ("op_stage", stages)):
        pd.concat(parts, ignore_index=True)[["site", "date", "v"]].rename(columns={"v": "value"}).to_csv(
            f"{FLOW}/{name}.csv.gz", index=False) if parts else pd.DataFrame(columns=["site", "date", "value"]).to_csv(
            f"{FLOW}/{name}.csv.gz", index=False)
    (pd.concat(recent, ignore_index=True) if recent else pd.DataFrame(columns=["site", "pe", "time", "value", "unit"])
     ).to_csv(f"{FLOW}/op_recent.csv.gz", index=False)
    return rows, daily
