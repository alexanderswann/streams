"""Gauges and dam releases run by others than USGS (2026-12-10, the agency-data inventory's gap #12).

Until now every gauge on the maps was a USGS gauge, plus two CDEC stations on Piru Creek written into 11_context.py by
hand. The sources below are each a published, documented service (the probes and choices: the routing session's
g12/CHOICES.md, copied into the commit message); TVA and Duke Energy publish no feed (their lake pages read
undocumented app endpoints) and are not used.

  - USACE CWMS Data API (cwms-data.usace.army.mil; public domain, no key, answers any web site): the Corps' water
    management data at its projects, including the dams it reports for others (Duke's Jocassee and Keowee, USBR's
    Shasta). Per project inside the area: its release (Flow-Out) and its tailwater flow, stage and water temperature
    series, found once from the catalog. The release's summers since FIRST_YEAR (July-October, daily means) are kept
    as the project's record.
  - CDEC (California DWR; cdec.water.ca.gov): the stations operators other than USGS run (PG&E, SCE, the water
    agencies, DWR), listed by the State Water Board's California Stream Gages inventory (StreamGages_v3c, a published
    FeatureServer: operator, status, drainage, NHDPlus V2 line), which replaces the hand list. Their daily mean flow
    (sensor 41) or a dam's outflow (sensor 23) since FIRST_YEAR is the record. CDEC answers no other web site, so a
    page shows the build's reading.
  - NWPS (NOAA's National Water Prediction Service, api.water.noaa.gov; public domain, answers any web site): the
    river gauges the Weather Service reads, of which those that are not USGS gauges are added to the gauges layer. It
    keeps 30 days of readings, so they have no record and feed no rule.

A station within DUP_M of a USGS gauge with about its drainage is that gauge (CDEC and CWMS re-publish many USGS
gauges) and is left out. Records:   _shared/flow/op_sites.gpkg + op_daily.csv.gz (02b_download_flow.py, records())
                                    and the latest readings for the gauges layer (11_context.py, latest()).
flowlib.creek_gauges reads the records with the USGS ones: a release or a river station with FIRST_YEAR summers is a
gauge on its creek like any other (a dam's release below it: its tailwater's measured summer flow).
"""
import os, re, json, time, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch
from config import CRS, SHARED, has

FLOW = f"{SHARED}/flow"
CWMS = "https://cwms-data.usace.army.mil/cwms-data"
CWMS_HDR = {"Accept": "application/json;version=2"}
NWPS = "https://api.water.noaa.gov/nwps/v1"
CDEC = "https://cdec.water.ca.gov/dynamicapp/req"
# cdec.water.ca.gov/robots.txt is "Disallow: /"; the user allowed reading CDEC all the same (2026-12-15). Its CSV/JSON
# data servlets are its public data service; requests are few (8 stations each) and kept CACHE_DAYS.
CAGAGES = ("https://gispublic.waterboards.ca.gov/portalserver/rest/services/Hosted/"
           "California_Stream_Gages_(View1)/FeatureServer/0/query")
FIRST_YEAR = 2011          # the summers flowlib.gauge_summers reads (its first_year)
DUP_M = 300.0              # a station this near a USGS gauge ...
DUP_RATIO = 1.25           # ... whose drainage is within this factor (or either unknown) is that gauge
CACHE_DAYS = 7             # a station's daily record is fetched again after this (as 02b's USGS records)
# CWMS series by parameter (the Location.Parameter.Type.Interval.Duration.Version names): the coarsest interval first
INTERVALS = ("~1Day", "1Day", "1Hour", "30Minutes", "15Minutes", "0")          # 0: at no fixed interval
# (the districts name a dam's release differently: Flow-Out at most, Flow-Res Out in Sacramento District)
CWMS_PARAMS = {"q": ("Flow-Out", "Flow-Res Out", "Flow-Outflow", "Flow-Release"), "tq": ("Flow-TW",),
               "th": ("Stage-TW",), "tw": ("Temp-Water-TW",)}
PICK_TRIES = 8             # a project's series asked for a reading, at most
SAME_DAM_M = 1000.0        # a CWMS project and a CDEC dam station this near are one dam: the longer record is kept


def _get(url, what, **kw):
    """One download with netfetch's tries; the answer (FetchError / NetworkDown when none comes)."""
    return netfetch.fetch("GET", url, headers={**netfetch.UA, **kw.pop("headers", {})}, timeout=120, **kw)


def _inside(lon, lat, area4326):
    pts = shapely.points(np.asarray(lon, float), np.asarray(lat, float))
    return shapely.contains(area4326, pts) if len(pts) else np.zeros(0, bool)


def _ranked(names, loc, params):
    """The series of `loc` for any of `params` (CWMS names), the coarsest interval first, a revised series before a raw
    one; no forecasts."""
    out = []
    for n in names:
        p = n.split(".")
        if len(p) != 6 or p[0] != loc or p[1] not in params or p[3] not in INTERVALS or "FCST" in p[5].upper():
            continue
        out.append((INTERVALS.index(p[3]), "RAW" in p[5].upper(), n))
    return [n for _, _, n in sorted(out)]


def _pick(names, loc, params, office=None):
    """The first of _ranked's series, or None. With `office`: the first that has a reading of the last 3 days. The
    catalog also lists series whose values the service doesn't give out (2026-12-25: every daily and hourly release of
    the Corps' Willamette dams comes back empty, only the one at no fixed interval answers, so or_cascades showed none
    of its six dams); when none answers, the first all the same (its summers may still be there)."""
    r = _ranked(names, loc, params)
    if office:
        for n in r[:PICK_TRIES]:
            try:
                if _cwms_latest(office, n):
                    return n
            except netfetch.NetworkDown:
                break
            except RuntimeError:
                continue
    return r[0] if r else None


# ---- USACE CWMS ----
def _cwms_names(off, loc):
    """The names of a project's series, from the service's catalog."""
    return netfetch.last_good(f"cwms-cat-{off}-{netfetch.key(loc)}", lambda: [x["name"] for x in _get(
        f"{CWMS}/catalog/TIMESERIES", "CWMS", headers=CWMS_HDR,
        params={"office": off, "like": re.escape(loc) + r"\..*", "page-size": 1000}).json()["entries"]],
        "USACE CWMS series")


def cwms_projects(area4326):
    """The CWMS projects (dams) inside the area: [{office, loc, name, lat, lon, series: {q, tq, th, tw}}]."""
    js = netfetch.last_good("cwms-projects", lambda: _get(
        f"{CWMS}/catalog/LOCATIONS", "CWMS", headers=CWMS_HDR,
        params={"location-kind-like": "PROJECT", "page-size": 5000}).json()["entries"], "USACE CWMS projects")
    pj = [e for e in js if e.get("latitude") is not None and e.get("longitude") is not None]
    keep = _inside([e["longitude"] for e in pj], [e["latitude"] for e in pj], area4326)
    out = []
    for e in (e for e, k in zip(pj, keep) if k):
        loc, off = e["name"], e["office"]
        try:
            cat = _cwms_names(off, loc)
        except RuntimeError:
            continue
        ser = {k: _pick(cat, loc, p, off) for k, p in CWMS_PARAMS.items()}
        if any(ser.values()):
            out.append(dict(office=off, loc=loc, name=e.get("public-name") or e.get("long-name") or loc,
                            lat=float(e["latitude"]), lon=float(e["longitude"]), series=ser))
    return out


def _cwms_summer(off, name, year):
    """Daily mean values (UTC days) of one CWMS series over July-October of `year`: DataFrame date, cfs."""
    vals, page = [], None
    while True:
        p = {"name": name, "office": off, "begin": f"{year}-07-01T00:00:00Z", "end": f"{year}-11-01T00:00:00Z",
             "unit": "EN", "page-size": 50000}
        if page:
            p["page"] = page
        js = _get(f"{CWMS}/timeseries", "CWMS", headers=CWMS_HDR, params=p).json()
        vals += [v[:2] for v in js.get("values") or [] if v[1] is not None]
        page = js.get("next-page")
        if not page:
            break
    t = pd.DataFrame(vals, columns=["ms", "cfs"])
    t["date"] = pd.to_datetime(t.ms, unit="ms").dt.normalize()
    return t[t.cfs >= 0].groupby("date", as_index=False).cfs.mean()


def cwms_daily(p):
    """A project's release record: its summers since FIRST_YEAR, each fetched once (a finished summer doesn't change;
    the current one only after October). Kept per summer in _shared/flow/op_cwms/."""
    ser = p["series"]["q"]
    if not ser:
        return pd.DataFrame(columns=["date", "cfs"])
    d = f"{FLOW}/op_cwms"
    os.makedirs(d, exist_ok=True)
    today = dt.date.today()
    last = today.year if today.month >= 11 else today.year - 1
    parts = []
    for y in range(FIRST_YEAR, last + 1):
        f = f"{d}/{p['office']}_{netfetch.key(ser)}_{y}.csv"
        if not os.path.exists(f):
            def one(y=y, f=f):
                t = _cwms_summer(p["office"], ser, y)
                t.to_csv(f + ".tmp", index=False)
                os.replace(f + ".tmp", f)
            try:
                netfetch.keep_old(f, one, "USACE CWMS releases")
            except RuntimeError:
                continue
        parts.append(pd.read_csv(f, parse_dates=["date"]))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["date", "cfs"])


# ---- CDEC (California) ----
def cdec_stations(area4326):
    """The active CDEC stations measuring flow inside the area, from the State Water Board's gauge inventory:
    [{id, name, operator, kind, area_km2, comid, lat, lon}]. kind: release (a dam), canal, or river."""
    w, s, e, n = area4326.bounds
    js = netfetch.last_good(f"cagages-{netfetch.key(w, s, e, n)}", lambda: _get(CAGAGES, "Water Board", params=dict(
        where="datasource='CDEC' AND gage_status LIKE 'Active%' AND flow_yn='Y'", geometry=f"{w},{s},{e},{n}",
        geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects", outSR=4326,
        outFields="siteid,sitename,operator,streamtype,infrastructure,totdasqkm,comid_medres", f="json")).json()[
        "features"], "California Stream Gages inventory")
    out = []
    for f in js:
        a, g = f["attributes"], f.get("geometry") or {}
        if g.get("x") is None or not _inside([g["x"]], [g["y"]], area4326)[0]:
            continue
        nm = (a.get("sitename") or "").strip()
        st = a.get("streamtype") or ""
        kind = ("canal" if "Canal" in st else
                "release" if a.get("infrastructure") == "Y" or re.search(r"\bDAM\b|RELEASE|OUTFLOW", nm, re.I) else "river")
        out.append(dict(id=a["siteid"].strip().upper(), name=nm.title(), operator=(a.get("operator") or "").strip(),
                        kind=kind, area_km2=a.get("totdasqkm"), comid=a.get("comid_medres"), lat=g["y"], lon=g["x"]))
    return out


def cdec_daily(ids):
    """{id: DataFrame date, cfs}: each station's daily mean flow (sensor 41), else its daily outflow (23), since
    FIRST_YEAR; 8 stations a request, each kept as _shared/flow/op_cdec/<id>.csv and fetched again after CACHE_DAYS."""
    d = f"{FLOW}/op_cdec"
    os.makedirs(d, exist_ok=True)
    path = lambda i: f"{d}/{i}.csv"
    old = [i for i in ids if not (os.path.exists(path(i)) and os.environ.get("REFRESH") != "1"
                                  and time.time() - os.path.getmtime(path(i)) < CACHE_DAYS * 86400)]
    for k in range(0, len(old), 8):
        b = old[k:k + 8]
        def batch(b=b):
            r = _get(f"{CDEC}/CSVDataServlet", "CDEC", params=dict(Stations=",".join(b), SensorNums="41,23", dur_code="D",
                     Start=f"{FIRST_YEAR}-01-01", End=dt.date.today().isoformat()))
            from io import StringIO
            t = pd.read_csv(StringIO(r.text), dtype=str) if r.text.strip() else pd.DataFrame(
                columns=["STATION_ID", "SENSOR_NUMBER", "DATE TIME", "VALUE"])
            t["cfs"] = pd.to_numeric(t.get("VALUE"), errors="coerce")
            t = t[t.cfs.notna() & (t.cfs > -9000)]
            for i in b:
                u = t[t.STATION_ID == i]
                u = u[u.SENSOR_NUMBER == ("41" if (u.SENSOR_NUMBER == "41").any() else "23")]
                out = pd.DataFrame({"date": pd.to_datetime(u["DATE TIME"].str[:8], format="%Y%m%d"),
                                    "cfs": u.cfs.clip(lower=0)})
                out.sort_values("date").to_csv(path(i) + ".tmp", index=False)
                os.replace(path(i) + ".tmp", path(i))
        try:
            netfetch.keep_old([path(i) for i in b], batch, "CDEC daily flows")
        except RuntimeError:
            pass
    return {i: pd.read_csv(path(i), parse_dates=["date"]) for i in ids if os.path.exists(path(i))}


# ---- one table ----
def _not_usgs(st, usgs):
    """Boolean per station row (lat, lon, area_km2): no USGS gauge (usgs: GeoDataFrame in CRS with area_km2) within
    DUP_M with about its drainage."""
    if not len(st) or usgs is None or not len(usgs):
        return np.ones(len(st), bool)
    p = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS)
    ua = pd.to_numeric(usgs.get("area_km2"), errors="coerce").to_numpy() if "area_km2" in usgs else np.full(len(usgs), np.nan)
    tree = shapely.STRtree(usgs.geometry.values)
    out = np.ones(len(st), bool)
    for i, (g, a) in enumerate(zip(p.values, pd.to_numeric(st.area_km2, errors="coerce"))):
        for j in tree.query(g, predicate="dwithin", distance=DUP_M):
            if np.isnan(a) or np.isnan(ua[j]) or max(a, ua[j]) <= DUP_RATIO * min(a, ua[j]):
                out[i] = False
                break
    return out


def records(area_m, usgs):
    """02b_download_flow.py: the stations of CWMS and CDEC inside the area (area_m: its outline in CRS) that aren't
    USGS gauges (usgs: 02b's gauge sites, CRS, with area_km2), with their records, into op_sites.gpkg and
    op_daily.csv.gz. A source that can't be reached and has no earlier copy is left out with a NOTE."""
    a4 = gpd.GeoSeries([area_m], crs=CRS).to_crs(4326).iat[0]
    rows, daily = [], []
    try:
        pj = cwms_projects(a4)
    except RuntimeError:
        pj = []
    for p in pj:
        rec = cwms_daily(p)
        rows.append(dict(site=f"USACE {p['office']} {p['loc']}", source="cwms", operator="USACE",
                         name=f"{p['name']} (release)" if p["series"]["q"] else p["name"], kind="release",
                         area_km2=np.nan, comid=np.nan, live=json.dumps({"k": "cwms", "o": p["office"], **{
                             k: v for k, v in p["series"].items() if v}}), lat=p["lat"], lon=p["lon"]))
        daily.append(rec.assign(site=rows[-1]["site"]))
    if has("cdec"):
        try:
            cs = cdec_stations(a4)
        except RuntimeError:
            cs = []
        dv = cdec_daily([c["id"] for c in cs])
        for c in cs:
            rows.append(dict(site=f"CDEC {c['id']}", source="cdec", operator=c["operator"], name=c["name"],
                             kind=c["kind"], area_km2=c["area_km2"], comid=c["comid"], live=json.dumps({"k": "cdec"}),
                             lat=c["lat"], lon=c["lon"]))
            if c["id"] in dv:
                daily.append(dv[c["id"]].assign(site=rows[-1]["site"]))
    # the state, utility and agency networks of gauge_networks.csv (gaugenets.py, 2026-12-10); their temperature and stage go
    # into tables of their own
    import gaugenets
    _r, _d = gaugenets.records(a4, usgs, rows)
    rows, daily = rows + _r, daily + _d
    # Reclamation's stations and dam releases (RISE API; add12.py, 2026-12-10): a dam also in CWMS is kept once below
    import add12
    rr, rd = add12.rise_stations(a4)
    rows += rr
    daily += rd
    st = pd.DataFrame(rows, columns=["site", "source", "operator", "name", "kind", "area_km2", "comid", "live", "lat", "lon"])
    keep = _not_usgs(st, usgs)
    print(f"stations of other operators: {len(st)} ({st.source.value_counts().to_dict()}), {int((~keep).sum())} of them "
          f"USGS gauges re-published (left out)")
    st = st[keep]
    # one dam reported by both (Sacramento District's CWMS series are CDEC's): the station with the longer record
    n0 = pd.Series({d.site.iat[0]: len(d) for d in daily if len(d)}, dtype=float)
    rel = st[st.kind.eq("release")]
    if len(rel) > 1:
        pm = gpd.GeoSeries(gpd.points_from_xy(rel.lon, rel.lat), crs=4326).to_crs(CRS).values
        cnt = rel.site.map(n0).fillna(0).to_numpy()
        drop = set()
        for i in range(len(rel)):
            for j in range(i + 1, len(rel)):
                if rel.source.iat[i] != rel.source.iat[j] and shapely.distance(pm[i], pm[j]) <= SAME_DAM_M:
                    drop.add(rel.site.iat[j] if cnt[i] >= cnt[j] else rel.site.iat[i])
        st = st[~st.site.isin(drop)]
    dv = (pd.concat(daily, ignore_index=True) if daily else pd.DataFrame(columns=["site", "date", "cfs"]))
    dv = dv[dv.site.isin(set(st.site))][["site", "date", "cfs"]]
    n = dv.groupby("site").size()
    st = st.assign(count_nu=st.site.map(n).fillna(0).astype(int),
                   begin_date=st.site.map(dv.groupby("site").date.min()).astype(str).str[:10],
                   end_date=st.site.map(dv.groupby("site").date.max()).astype(str).str[:10])
    g = gpd.GeoDataFrame(st.drop(columns=["lat", "lon"]), geometry=gpd.points_from_xy(st.lon, st.lat), crs=4326)
    g.to_file(f"{FLOW}/op_sites.gpkg")
    dv.to_csv(f"{FLOW}/op_daily.csv.gz", index=False)
    print("  with a daily record:", int((g.count_nu > 0).sum()), "| by kind:", g.kind.value_counts().to_dict())
    return g


def load_daily():
    """op_daily.csv.gz as (site_no, date, cfs), the shape of gauges_daily.csv.gz (empty when there is none)."""
    p = f"{FLOW}/op_daily.csv.gz"
    if not os.path.exists(p):
        return pd.DataFrame(columns=["site_no", "date", "cfs"])
    return pd.read_csv(p, parse_dates=["date"]).rename(columns={"site": "site_no"})


def load_sites():
    """op_sites.gpkg in CRS, or None."""
    p = f"{FLOW}/op_sites.gpkg"
    return gpd.read_file(p).to_crs(CRS) if os.path.exists(p) else None


# ---- latest readings (11_context.py's gauges layer) ----
def _cdec_latest(ids):
    """{id: (cfs, Pacific clock time)}: each station's newest hourly flow (20) or outflow (23) of the last 3 days."""
    if not ids:
        return {}
    today = dt.date.today()
    js = netfetch.last_good(f"cdec-latest-{netfetch.key(sorted(ids))}", lambda: _get(
        f"{CDEC}/JSONDataServlet", "CDEC", params=dict(Stations=",".join(sorted(ids)), SensorNums="20,23", dur_code="H",
        Start=(today - dt.timedelta(days=3)).isoformat(), End=(today + dt.timedelta(days=1)).isoformat())).json(),
        "CDEC gauges")
    out = {}
    for x in js:
        v = x.get("value")
        if v is None or v <= -9000:
            continue
        k = x.get("stationId")
        t = pd.to_datetime(x["date"], errors="coerce")
        if pd.notna(t) and (k not in out or t >= out[k][2]):
            out[k] = (float(v), f"{t:%Y-%m-%d %H:%M}", t)
    return out


def _cwms_latest(off, name):
    """(value, UTC time 'YYYY-MM-DDTHH:MM:SSZ') of a CWMS series' newest value in the last 3 days, or None."""
    js = _get(f"{CWMS}/timeseries", "CWMS", headers=CWMS_HDR,
              params={"name": name, "office": off, "begin": "PT-72H", "unit": "EN", "page-size": 1000}).json()
    v = [x for x in js.get("values") or [] if x[1] is not None]
    if not v:
        return None
    return float(v[-1][1]), dt.datetime.fromtimestamp(v[-1][0] / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def nwps_gauges(area4326, usgs4326):
    """The NWPS river gauges inside the area that aren't USGS gauges (usgs4326: points of the area's USGS gauges and
    the stations above): [{lid, name, lat, lon, stage, cfs, time}]. A gauge within DUP_M of one of those is that gauge;
    one further off is looked up once (its usgsId, kept with the last good copies) and left out when it has one."""
    w, s, e, n = area4326.bounds
    js = netfetch.last_good(f"nwps-{netfetch.key(w, s, e, n)}", lambda: _get(f"{NWPS}/gauges", "NWPS", params={
        "bbox.xmin": w, "bbox.ymin": s, "bbox.xmax": e, "bbox.ymax": n, "srid": "EPSG_4326"}).json()["gauges"],
        "NWS river gauges")
    js = [g for g in js if g.get("latitude") is not None]
    inside = _inside([g["longitude"] for g in js], [g["latitude"] for g in js], area4326)
    js = [g for g, k in zip(js, inside) if k]
    if not js:
        return []
    p = gpd.GeoSeries(gpd.points_from_xy([g["longitude"] for g in js], [g["latitude"] for g in js]), crs=4326).to_crs(CRS)
    near = np.zeros(len(js), bool)
    if usgs4326 is not None and len(usgs4326):
        tree = shapely.STRtree(gpd.GeoSeries(usgs4326, crs=4326).to_crs(CRS).values)
        near = np.array([len(tree.query(g, predicate="dwithin", distance=DUP_M)) > 0 for g in p.values])
    out = []
    for g, nr in zip(js, near):
        if nr:
            continue
        lid = g["lid"]
        try:
            det = netfetch.last_good(f"nwps-gauge-{lid}", lambda: {k: v for k, v in _get(
                f"{NWPS}/gauges/{lid}", "NWPS").json().items() if k in ("usgsId", "dataAttribution", "reachId")},
                "NWS gauge details")
        except RuntimeError:
            continue
        if (det.get("usgsId") or "").strip():
            continue
        ob = (g.get("status") or {}).get("observed") or {}
        stage, q = ob.get("primary"), ob.get("secondary")
        if (stage is None or stage == -999) and (q is None or q == -999):
            continue
        att = ", ".join(a.get("title") or a.get("text") or "" for a in (det.get("dataAttribution") or [])
                        if isinstance(a, dict)).strip(", ")
        # (SHEF's physical element: HP is a lake's or pool's elevation, the others a river's stage)
        lake = str((g.get("pedts") or {}).get("observed") or "").upper().startswith("HP")
        out.append(dict(lid=lid, name=g["name"], lat=g["latitude"], lon=g["longitude"], operator=att, lake=lake,
                        stage=None if stage in (None, -999) else float(stage),
                        cfs=None if q in (None, -999) else round(1000 * float(q), 1), time=ob.get("validTime")))
    return out


def latest(area_m, usgs4326):
    """The rows the gauges layer adds for other operators' stations (op_sites.gpkg and NWPS), with their newest
    readings: site, name, cfs, stage_ft, time, status ('no history'), url, live (how a page reads it: CWMS, NWPS;
    {} for CDEC, which answers no other web site), operator, geometry (4326)."""
    a4 = gpd.GeoSeries([area_m], crs=CRS).to_crs(4326).iat[0]
    op = load_sites()
    rows = []
    if op is not None and len(op):
        op = op.to_crs(4326)
        try:
            cd = _cdec_latest([s.removeprefix("CDEC ") for s in op.site if s.startswith("CDEC ")])
        except RuntimeError:
            cd = {}
        for r in op.itertuples():
            lv = json.loads(r.live) if isinstance(r.live, str) else {}
            cfs, t, stage = None, None, None
            if r.source == "cdec":
                cfs, t = cd.get(r.site.removeprefix("CDEC "), (None, None, None))[:2]
                url = f"https://cdec.water.ca.gov/dynamicapp/staMeta?station_id={r.site.removeprefix('CDEC ')}"
            else:
                loc = r.site.split()[-1]
                for k in ("q", "tq"):
                    if lv.get(k) and cfs is None:
                        try:
                            x = netfetch.last_good(f"cwms-latest-{netfetch.key(lv[k])}",
                                                   lambda k=k: _cwms_latest(lv["o"], lv[k]), "USACE CWMS readings")
                            if not x and r.source == "cwms":       # picked before 2026-12-25: one that answers now?
                                n = _pick(_cwms_names(lv["o"], loc), loc, CWMS_PARAMS[k], lv["o"])
                                x = _cwms_latest(lv["o"], n) if n and n != lv[k] else None
                                if x:
                                    lv[k] = n
                        except RuntimeError:
                            x = None
                        if x:
                            cfs, t = x
                url = f"{CWMS}/timeseries?office={lv.get('o')}&name={lv.get('q') or lv.get('tq') or ''}"
            if cfs is None:
                continue
            rows.append(dict(site=r.site, name=f"{r.name} ({r.operator})" if r.operator else r.name, cfs=round(cfs, 1),
                             stage_ft=stage, time=t, status="no history", url=url,
                             live=json.dumps(lv) if r.source == "cwms" else "{}", operator=r.operator, geometry=r.geometry))
    known = list(usgs4326) + ([g for g in op.geometry] if op is not None and len(op) else [])
    try:
        nw = nwps_gauges(a4, known)
    except RuntimeError:
        nw = []
    for g in nw:
        rows.append(dict(site=f"NWS {g['lid']}", name=g["name"] + (f" ({g['operator']})" if g["operator"] else " (NWS)"),
                         cfs=g["cfs"] if g["cfs"] is not None else np.nan, stage_ft=g["stage"], time=g["time"],
                         level="lake" if g["lake"] else "river",
                         status="no history", url=f"https://water.noaa.gov/gauges/{g['lid']}",
                         live=json.dumps({"k": "nws", "l": g["lid"]}), operator=g["operator"],
                         geometry=shapely.Point(g["lon"], g["lat"])))
    return gpd.GeoDataFrame(rows, columns=["site", "name", "cfs", "stage_ft", "level", "time", "status", "url", "live",
                                           "operator", "geometry"], geometry="geometry", crs=4326)
