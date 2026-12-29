"""Flow statistics, model output, data releases and forecasts, read and stored (2026-12-10, the agency-data inventory's gap #12).

The inventory's rows on statistics, models and archives had no reader: "store; little or no map display" was the reason
given, and the project's rule since is that every source is read and stored along the reaches and gauges whether or not the
map shows it. This module reads them, driven by a table (scripts/flow_stats.csv: row, state, slug, kind, scope, name, by,
url, arg, terms), one reader per kind:

  per area, written to <area>/_shared/flow/stats/ (every table keeps all the source's fields):
    gagestats    USGS GageStats: every station in the area's box (continuous, partial-record, discontinued) with ALL its
                 statistics (low-flow, flow-duration, peak-flow, base-flow, probabilities ...): one request to
                 stations/Bounds. gagestats_sites.csv.gz (+ comid, usgs_site flag), gagestats_stats.csv.gz
    streamcat    EPA StreamCat baseflow index, runoff, dam density and storage, canal density per COMID (cat and ws), in
                 batches of BATCH_SC COMIDs. streamcat.csv.gz
    arc_comid    ArcGIS layers keyed by COMID (USFS VIC modeled flow metrics; Georgia's clip of them): the area's box, paged
                 at the layer's maxRecordCount, kept for the COMIDs of the area's NHDPlus network. <slug>.csv.gz
    arc_points / arc_lines   ArcGIS layers with no COMID (Maryland gauges, CEC hydro plants; SRBC's DrainLine): clipped to the
                 box, joined to the nearest NHDPlus line within JOIN_M (points) or the lines they overlap (lines).
    ffm          TNC / UC Davis functional flow metrics (observed at gauges, predicted per COMID), 200 COMIDs a request.
    github_rdata SCCWRP's flow metrics: the repository's CSV and (through R, where Rscript exists) the .RData tables.
    awdb, nwrfc, cnrfc   the forecast centers' forecast points inside the area (found from NWS's gauge list: rfc and a
                 forecast series), their seasonal volume forecasts (NRCS AWDB, NWRFC) and daily ensemble forecasts (CNRFC).
  national, kept in data/raw/_national/flowstats/<slug>/ with catalogue_national.csv, read once:
    zenodo, dir_listing   data releases: the file list with sizes, and every file up to CAP_MB. Tables with coordinates or a USGS site number are also written as a subset for each area
                 (archive_<slug>_<file>.csv.gz, joined to the nearest NHDPlus line within JOIN_M).
    odrm, socrata, dart   the Delaware River Master's 30-day series, NYC DEP's reservoir operations, DART's Bonneville days.
    nwm_meta     the National Water Model's arrays (layout, chunk sizes): the data are read only where a zstd reader and
                 HDF5/zarr readers exist (not in the project's venv: see CHOICES).

Nothing here changes a score or the map. ScienceBase (its robots.txt disallows every agent) and Dryad (file downloads answer 401) are not
read. A source that can't be reached keeps its last good copy (netfetch). Credits: the
same table (credits.py _flow_stats()).   python3 flowstats.py <area> --bbox w,s,e,n [--outline f.geojson] [--only slug,..]
runs it standalone (the tests); 02b_download_flow.py calls records().
"""
import os, re, io, csv, sys, json, gzip, time, shutil, zipfile, argparse, subprocess, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "flow_stats.csv")
UA = netfetch.UA
JOIN_M = 150.0          # a point is on the NHDPlus line nearest to it within this
LINE_BUF_M = 30.0       # a line feature's reach: the NHDPlus lines within this of it, at least OVERLAP of their length
OVERLAP = 0.5
BATCH_SC = 300          # COMIDs per StreamCat request
BATCH_FFM = 150         # COMIDs per functional-flow-metrics request (the server refuses addresses over 2,048 characters)
CAP_MB = 100            # a data release's file is stored up to this size
CAP_ITEM_MB = 500       # ... and an item's files up to this in all
MAX_PAGES = 400
MAX_FILES = 80          # files read of one downloads directory per area
ZENODO_DELAY = 10       # s between requests to zenodo.org (its robots.txt's Crawl-delay)
MAX_POINTS = 25         # forecast points read per area and forecast center
GS = "https://streamstats.usgs.gov/gagestatsservices"
SC = "https://api.epa.gov/StreamCat/streams/metrics"
FFM = "https://flow-api.codefornature.org/v2/ffm/"
AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1"
NWPS = "https://api.water.noaa.gov/nwps/v1"
PERSON = re.compile(r"(^|_)(owners?|own_?name|contact\w*|applicants?|persons?|e_?mail|phone|first_?name|last_?name|"
                    r"created_?user|last_?edited_?user|editor|creator|created_?by|edited_?by|user_?name)(_|$)", re.I)
CAT_COLS = ["row", "slug", "kind", "status", "n_box", "n_kept", "n_joined", "files", "note", "asof"]


def table():
    with open(TABLE, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(ln for ln in f if not ln.startswith("#"))]


def _states_ok(r, states):
    return r["state"] == "US" or bool(set(r["state"].split("|")) & set(states))


def _get(url, tries=3, **kw):
    kw.setdefault("timeout", 120)
    kw["headers"] = {**UA, **kw.get("headers", {})}
    return netfetch.fetch("GET", url, tries=tries, **kw)


def _json(url, **kw):
    return _get(url, **kw).json()


def _write(df, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path + ".tmp", index=False, compression="gzip" if path.endswith(".gz") else None)
    os.replace(path + ".tmp", path)


def _drop_people(df):
    keep = [c for c in df.columns if not PERSON.search(str(c))]
    return df[keep]


# ---- the area's NHDPlus V2 network and its joins ----
def _v2(path):
    from config import CRS
    return gpd.read_file(path, columns=["comid", "gnis_name"]).to_crs(CRS) if os.path.exists(path) else None


def join_points(g, v2):
    """g (points, EPSG:4326, arc_id) -> arc_id, comid, dist_m of the nearest NHDPlus line within JOIN_M."""
    if v2 is None or not len(g):
        return pd.DataFrame(columns=["arc_id", "comid", "dist_m"])
    m = g.to_crs(v2.crs)
    j, d = v2.sindex.nearest(m.geometry.values, return_distance=True, max_distance=JOIN_M)
    return pd.DataFrame(dict(arc_id=m.arc_id.values[j[0]].astype(int), comid=v2.comid.values[j[1]].astype("int64"),
                             dist_m=np.round(d, 1)))


def join_lines(g, v2):
    """g (lines) -> arc_id, comid, overlap_m, share: the NHDPlus lines with at least OVERLAP of their length within
    LINE_BUF_M of the line."""
    if v2 is None or not len(g):
        return pd.DataFrame(columns=["arc_id", "comid", "overlap_m", "share"])
    m = g.to_crs(v2.crs)
    buf = m.geometry.buffer(LINE_BUF_M).values
    pr = v2.sindex.query(buf, predicate="intersects")
    ln = v2.geometry.values[pr[1]]
    inter = shapely.length(shapely.intersection(buf[pr[0]], ln))
    whole = shapely.length(ln)
    share = np.divide(inter, whole, out=np.zeros(len(inter)), where=whole > 0)
    k = share >= OVERLAP
    return pd.DataFrame(dict(arc_id=m.arc_id.values[pr[0][k]].astype(int), comid=v2.comid.values[pr[1][k]].astype("int64"),
                             overlap_m=np.round(inter[k], 1), share=np.round(share[k], 2)))


# ---- ArcGIS layers (Esri JSON, paged at the layer's own maxRecordCount) ----
def _esri_geom(g, gt):
    if g is None:
        return None
    if "x" in g:
        return shapely.Point(g["x"], g["y"]) if g.get("x") is not None else None
    if "paths" in g:
        ls = [shapely.LineString(p) for p in g["paths"] if len(p) > 1]
        return None if not ls else ls[0] if len(ls) == 1 else shapely.MultiLineString(ls)
    return None


def arc_layer(url, bbox, where="1=1", geom=True):
    """(meta, GeoDataFrame in 4326 with arc_id; a plain DataFrame when geom is False) of the layer's features inside bbox
    (w, s, e, n)."""
    meta = _json(url, params={"f": "json"})
    if meta.get("error"):
        raise RuntimeError(f"{url}: {meta['error']}")
    mrc = int(meta.get("maxRecordCount") or 1000)
    box = dict(geometry=",".join(f"{v:.5f}" for v in bbox), geometryType="esriGeometryEnvelope", inSR=4326,
               spatialRel="esriSpatialRelIntersects")
    base = dict(where=where, outFields="*", returnGeometry=str(geom).lower(), outSR=4326, f="json", **box)
    feats = []
    if (meta.get("advancedQueryCapabilities") or {}).get("supportsPagination", True):
        for _ in range(MAX_PAGES):
            js = _json(url + "/query", params=dict(base, resultOffset=len(feats), resultRecordCount=mrc))
            if js.get("error"):
                raise RuntimeError(f"{url}: {js['error']}")
            f = js.get("features") or []
            feats += f
            if not f or not (js.get("exceededTransferLimit") or len(f) >= mrc):
                break
    else:
        ids = _json(url + "/query", params=dict(where=where, returnIdsOnly="true", f="json", **box)).get("objectIds") or []
        for i in range(0, len(ids), mrc):
            feats += _json(url + "/query", params=dict(base, objectIds=",".join(map(str, ids[i:i + mrc])))).get("features") or []
    rows = [dict(f.get("attributes") or {}) for f in feats]
    if not geom:
        g = pd.DataFrame(rows)
    else:
        g = gpd.GeoDataFrame(pd.DataFrame(rows), geometry=[_esri_geom(f.get("geometry"), None) for f in feats], crs=4326)
    g.insert(0, "arc_id", np.arange(len(g)))
    return meta, g


def _cached_layer(slug, url, bbox, where="1=1", geom=True):
    """arc_layer through netfetch.last_good (the last good copy when the service can't be reached)."""
    def one():
        meta, g = arc_layer(url, bbox, where, geom)
        a = g.drop(columns="geometry") if geom else g
        return dict(meta={k: meta.get(k) for k in ("name", "geometryType", "copyrightText", "maxRecordCount")},
                    attrs=json.loads(a.to_json(orient="records", date_format="iso")),
                    wkt=[x.wkt if x is not None else None for x in g.geometry] if geom else None)
    js = netfetch.last_good(f"flowstats-{slug}-{netfetch.key(*bbox, where, geom)}", one, f"flow statistics layer {slug}")
    g = pd.DataFrame(js["attrs"])
    if js["wkt"] is not None:
        g = gpd.GeoDataFrame(g, geometry=gpd.GeoSeries.from_wkt(js["wkt"], crs=4326), crs=4326)
    return js["meta"], g


def read_arc(r, ctx):
    """arc_comid, arc_points, arc_lines: the layer in the area's box, joined to the network."""
    arg = r["arg"].split("|")
    layer, where = arg[0], (arg[1] if len(arg) > 1 else "1=1")
    url = f"{r['url'].rstrip('/')}/{layer}"
    meta, g = _cached_layer(r["slug"], url, ctx["bbox"], where, geom=r["kind"] != "arc_comid")
    line = dict(n_box=len(g))
    if not len(g):
        return dict(line, status="read", note="no features in the area's box")
    if r["kind"] != "arc_comid":
        g = g[g.geometry.notna()]
        g = g[g.intersects(ctx["outline"])].copy()
    ccol = next((c for c in g.columns if c.lower() == "comid"), None)
    out = _drop_people(pd.DataFrame(g.drop(columns="geometry") if r["kind"] != "arc_comid" else g))
    v2 = ctx["v2"]
    if r["kind"] == "arc_comid":
        if ccol is None:
            return dict(line, status="open", note="layer has no COMID column")
        out = out[out[ccol].astype("int64").isin(set(v2.comid.astype("int64")))] if v2 is not None else out.iloc[0:0]
        out = out.rename(columns={ccol: "comid"}).drop(columns=["arc_id"])
        n_j = len(out)
    else:
        if r["kind"] == "arc_points":
            j = join_points(g, v2)
            xy = g.geometry
            out["lon"], out["lat"] = xy.x.values, xy.y.values
        else:
            j = join_lines(g, v2)
            out["length_in_area_m"] = g.to_crs(3857).geometry.length.round(0).values
        out = out.merge(j, on="arc_id", how="left")
        n_j = out.arc_id[out.comid.notna()].nunique() if "comid" in out else 0
    f = f"{ctx['out']}/{r['slug']}.csv.gz"
    _write(out, f)
    return dict(line, status="read", n_kept=len(out), n_joined=n_j, files=os.path.basename(f),
                note=(meta.get("copyrightText") or "")[:150].replace("\n", " "))


# ---- GageStats ----
GS_NAMES = {"regressiontypes": ("id", "code", "name", "description"), "units": ("id", "abbreviation"),
            "citations": ("id", "title", "citationURL")}
GS_NAMES_DAYS = 30


def gagestats_names():
    """{table: {id: row}} of GageStats' own lists (GS_NAMES): stations/Bounds gives a statistic's name, unit and citation by
    their ids only."""
    def ask():
        out = {}
        for t, cols in GS_NAMES.items():
            out[t] = [{c: x.get(c) for c in cols} for x in _json(f"{GS}/{t}", timeout=120)]
            time.sleep(1)
        if not all(out.values()):
            raise ValueError("GageStats' lists of names came back empty")
        return out
    got = netfetch.fresh_copy("gagestats-names", GS_NAMES_DAYS) or netfetch.last_good(
        "gagestats-names", ask, "USGS GageStats' lists of names")
    return {t: {x["id"]: x for x in rows} for t, rows in got.items()}


def gagestats_rows(stations, names):
    """One row per statistic of the answer of stations/Bounds, named by gagestats_names(). A statistic without a name says
    nothing (all 92,232 kept had none until 2026-12-29: the reader looked for the names inside the answer, which holds
    only their ids, and didn't keep those); an id the lists don't know keeps its number, and is counted by the reader."""
    kind, unit, cite = (names[t] for t in ("regressiontypes", "units", "citations"))
    rows = []
    for x in stations:
        for t in x.get("statistics") or []:
            g, k, c = t.get("statisticGroupType") or {}, kind.get(t.get("regressionTypeID"), {}), cite.get(t.get("citationID"), {})
            rows.append(dict(station_id=x["id"], code=x["code"], group=g.get("code"), group_name=g.get("name"),
                             stat_id=t.get("regressionTypeID"), stat=k.get("code"), stat_name=k.get("name"),
                             stat_desc=k.get("description"), value=t.get("value"), unit_id=t.get("unitTypeID"),
                             unit=unit.get(t.get("unitTypeID"), {}).get("abbreviation"), years_of_record=t.get("yearsofRecord"),
                             preferred=t.get("isPreferred"), comments=t.get("comments"), citation=c.get("title"),
                             citation_url=c.get("citationURL")))
    return pd.DataFrame(rows, columns=GS_COLS)


GS_COLS = ["station_id", "code", "group", "group_name", "stat_id", "stat", "stat_name", "stat_desc", "value", "unit_id", "unit",
           "years_of_record", "preferred", "comments", "citation", "citation_url"]


def read_gagestats(r, ctx):
    w, s, e, n = ctx["bbox"]
    js = netfetch.last_good(f"gagestats-{netfetch.key(w, s, e, n)}", lambda: _json(
        f"{GS}/stations/Bounds", params=dict(xmin=w, xmax=e, ymin=s, ymax=n, includeStats="true"), timeout=300),
        "USGS GageStats")
    st = []
    for x in js:
        lon, lat = (x.get("location") or {}).get("coordinates", [None, None])[:2]
        st.append(dict(station_id=x["id"], code=x["code"], name=x["name"], lon=lon, lat=lat, agency_id=x.get("agencyID"),
                       is_regulated=x.get("isRegulated"), station_type=(x.get("stationType") or {}).get("code"),
                       region_id=x.get("regionID"), drainage_sqmi=next((
                           c.get("value") for c in x.get("characteristics") or []
                           if (c.get("variableType") or {}).get("code") == "DRNAREA" and c.get("unitTypeID") == 35), None)))
    if not st:
        return dict(n_box=0, status="read", note="no GageStats station in the box")
    stats = gagestats_rows(js, gagestats_names() if any(x.get("statistics") for x in js) else dict.fromkeys(GS_NAMES, {}))
    unnamed = int((stats.stat.isna() | stats.unit.isna()).sum())
    if unnamed > 0.05 * len(stats):
        raise ValueError(f"{unnamed:,} of {len(stats):,} GageStats statistics have no name or unit")
    sd = pd.DataFrame(st)
    sd.insert(0, "arc_id", np.arange(len(sd)))
    g = gpd.GeoDataFrame(sd, geometry=gpd.points_from_xy(sd.lon, sd.lat), crs=4326)
    g = g[g.intersects(ctx["outline"])]
    sd = sd[sd.station_id.isin(g.station_id)].merge(join_points(g, ctx["v2"]), on="arc_id", how="left").drop(columns="arc_id")
    gauges = ctx["gauge_sites"]
    sd["usgs_gauge_in_flow_tables"] = sd.code.isin(gauges) & (sd.agency_id == 1)
    stats = stats[stats.station_id.isin(sd.station_id)]
    _write(sd, f"{ctx['out']}/gagestats_sites.csv.gz")
    _write(stats, f"{ctx['out']}/gagestats_stats.csv.gz")
    return dict(n_box=len(st), n_kept=len(sd), n_joined=int(sd.comid.notna().sum()),
                files="gagestats_sites.csv.gz, gagestats_stats.csv.gz",
                note=f"{len(stats)} statistics{f' ({unnamed} without a name)' if unnamed else ''}; "
                     f"{int(sd.usgs_gauge_in_flow_tables.sum())} stations are gauges 02b reads")


# ---- StreamCat ----
def read_streamcat(r, ctx):
    ids = sorted({int(c) for c in ctx["v2"].comid}) if ctx["v2"] is not None else []
    names = ",".join(r["arg"].split("|"))
    parts = []
    for i in range(0, len(ids), BATCH_SC):
        ch = ids[i:i + BATCH_SC]
        try:
            js = netfetch.last_good(f"streamcat-{netfetch.key(names, ch[0], ch[-1], len(ch))}", lambda ch=ch: _json(
                SC, params=dict(name=names, areaOfInterest="cat,ws", comid=",".join(map(str, ch)))).get("items") or [],
                "EPA StreamCat")
        except RuntimeError as e:
            print(f"StreamCat batch {i // BATCH_SC}: {str(e)[:100]}")
            continue
        parts += js
        time.sleep(0.2)
    if not parts:
        return dict(n_box=len(ids), status="open", note="no StreamCat answer")
    df = pd.DataFrame(parts)
    _write(df, f"{ctx['out']}/streamcat.csv.gz")
    return dict(n_box=len(ids), n_kept=len(df), n_joined=len(df), files="streamcat.csv.gz",
                note=f"{len(df.columns) - 1} metric columns")


# ---- functional flow metrics (California) ----
def read_ffm(r, ctx):
    ids = sorted({int(c) for c in ctx["v2"].comid}) if ctx["v2"] is not None else []
    parts = []
    for i in range(0, len(ids), BATCH_FFM):
        ch = ids[i:i + BATCH_FFM]
        try:
            txt = netfetch.last_good(f"ffm-{netfetch.key(ch[0], ch[-1], len(ch))}", lambda ch=ch: _get(
                FFM, params=dict(comids=",".join(map(str, ch)))).text, "TNC functional flow metrics")
        except RuntimeError as e:
            print(f"FFM batch {i // BATCH_FFM}: {str(e)[:100]}")
            if not parts and i >= 2 * BATCH_FFM:
                break
            continue
        if txt.count("\n") > 1:
            parts.append(pd.read_csv(io.StringIO(txt)))
        time.sleep(0.3)
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if not len(df):
        return dict(n_box=len(ids), status="read", note="no functional-flow metrics for the area's COMIDs")
    _write(df, f"{ctx['out']}/ffm.csv.gz")
    return dict(n_box=len(ids), n_kept=len(df), n_joined=df.comid.nunique(), files="ffm.csv.gz",
                note="source: " + ", ".join(f"{k} {v}" for k, v in df.source.value_counts().items()))


# ---- SCCWRP (GitHub repository: a CSV and R data files) ----
def _download(url, path, what, cap_mb=None):
    """Streams url to path (a few tries); False when it's over cap_mb (not downloaded)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    def one():
        resp = netfetch.request("GET", url, stream=True, timeout=120, headers=UA)
        if not resp.ok:
            raise RuntimeError(f"HTTP {resp.status_code}")
        if cap_mb and int(resp.headers.get("Content-Length") or 0) > cap_mb * 1e6:
            resp.close()
            return False
        with open(path + ".tmp", "wb") as f:
            for c in resp.iter_content(1 << 20):
                f.write(c)
        os.replace(path + ".tmp", path)
        return True
    if os.path.exists(path):
        return True
    last = None
    for k in range(3):
        try:
            return one()
        except Exception as e:      # noqa: BLE001
            last = e
            time.sleep(3 * (k + 1))
    raise RuntimeError(f"{what}: {str(last)[:120]}")


def _rdata_tables(path, outdir):
    """The data frames of an .RData file as CSVs (through Rscript); [] when R isn't there."""
    rs = shutil.which("Rscript")
    if not rs:
        return []
    os.makedirs(outdir, exist_ok=True)
    code = ('e<-new.env();load(commandArgs(TRUE)[1],e);for(n in ls(e)){x<-get(n,e);'
            'if(is.data.frame(x))write.csv(x,file.path(commandArgs(TRUE)[2],paste0(n,".csv")),row.names=FALSE)}')
    try:
        subprocess.run([rs, "-e", code, path, outdir], check=True, capture_output=True, timeout=600)
    except Exception:      # noqa: BLE001
        return []
    return sorted(os.listdir(outdir))


def read_github_rdata(r, ctx):
    repo = re.sub(r"^https://github.com/", "", r["url"]).strip("/")
    comids = set(ctx["v2"].comid.astype("int64")) if ctx["v2"] is not None else set()
    got, notes, n_kept = [], [], 0
    for rel in r["arg"].split("|"):
        raw = f"https://raw.githubusercontent.com/{repo}/master/{rel}"
        loc = f"{ctx['nat']}/{r['slug']}/{os.path.basename(rel)}"
        try:
            _download(raw, loc, "SCCWRP flowmetrics")
        except RuntimeError as e:
            notes.append(f"{rel}: {str(e)[:60]}")
            continue
        tabs = []
        if rel.endswith(".csv"):
            tabs = [(os.path.basename(rel)[:-4], pd.read_csv(loc, low_memory=False))]
        else:
            d = f"{ctx['nat']}/{r['slug']}/{os.path.basename(rel)}_csv"
            fs = _rdata_tables(loc, d)
            if not fs:
                notes.append(f"{rel}: stored, not converted (no Rscript)")
            tabs = [(f[:-4], pd.read_csv(os.path.join(d, f), low_memory=False)) for f in fs]
        for nm, t in tabs:
            cc = next((c for c in t.columns if str(c).lower() in ("comid", "feature_id", "x.comid")), None)
            if cc is not None and comids:
                t = t[pd.to_numeric(t[cc], errors="coerce").isin(comids)]
            elif cc is None:
                notes.append(f"{nm}: no COMID column, kept whole" if len(t) < 5000 else f"{nm}: no COMID column, not subset")
                if len(t) >= 5000:
                    continue
            f = f"{ctx['out']}/{r['slug']}_{nm}.csv.gz"
            _write(t, f)
            got.append(os.path.basename(f))
            n_kept += len(t)
    st = "read" if got else "open"
    return dict(n_box=n_kept, n_kept=n_kept, files=", ".join(got), status=st, note="; ".join(notes)[:300])


# ---- forecast points (found from NWS's gauge list) ----
def _forecast_lids(ctx, rfc):
    w, s, e, n = ctx["bbox"]
    js = netfetch.last_good(f"nwps-fcst-{netfetch.key(w, s, e, n)}", lambda: _json(f"{NWPS}/gauges", params={
        "bbox.xmin": w, "bbox.ymin": s, "bbox.xmax": e, "bbox.ymax": n, "srid": "EPSG_4326"}).get("gauges") or [],
        "NWS river gauges (forecast points)")
    out = []
    for g in js:
        if (g.get("rfc") or {}).get("abbreviation") != rfc or g.get("latitude") is None:
            continue
        if not str((g.get("pedts") or {}).get("forecast") or "").strip():
            continue
        if shapely.Point(g["longitude"], g["latitude"]).intersects(ctx["outline"]):
            out.append((g["lid"], g["name"], g["longitude"], g["latitude"]))
    return out


def _text(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("&nbsp;", " ")).strip()


def read_nwrfc(r, ctx):
    pts = _forecast_lids(ctx, "NWRFC")
    rows = []
    for lid, name, lon, lat in pts[:MAX_POINTS]:
        try:
            h = netfetch.last_good(f"nwrfc-ws-{lid}", lambda lid=lid: _get(
                f"{r['url']}?id={lid}").text, "NWRFC water supply forecasts")
        except RuntimeError:
            continue
        h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
        for tb in re.findall(r"<table.*?</table>", h, flags=re.S):
            if "KAF" not in tb and "Forecast" not in tb:
                continue
            for tr in re.findall(r"<tr.*?</tr>", tb, flags=re.S):
                cells = [_text(c) for c in re.findall(r"<t[dh].*?</t[dh]>", tr, flags=re.S)]
                if len(cells) >= 3 and re.match(r"^[A-Z]{3}-[A-Z]{3}$", cells[0]):
                    rows.append(dict(lid=lid, name=name, lon=lon, lat=lat, period=cells[0],
                                     **{f"c{i}": c for i, c in enumerate(cells[1:], 1)}))
        time.sleep(0.5)
    if not rows:
        return dict(n_box=len(pts), status="read", note=f"{len(pts)} NWRFC forecast points in the box, no seasonal volume table (off season)")
    _write(pd.DataFrame(rows), f"{ctx['out']}/nwrfc_ws.csv.gz")
    return dict(n_box=len(pts), n_kept=len(rows), files="nwrfc_ws.csv.gz",
                note="columns c1.. are the page's table cells in page order (90/50/%avg/10 %, KAF)")


def read_cnrfc(r, ctx):
    pts = _forecast_lids(ctx, "CNRFC")
    rows = []
    for lid, name, lon, lat in pts[:MAX_POINTS]:
        try:
            txt = netfetch.last_good(f"cnrfc-hefs-{lid}", lambda lid=lid: _get(f"{r['url']}{lid}_hefs_csv_daily.csv",
                                     ok=lambda a: a.status_code in (200, 404)).text,   # 404: a point with no HEFS file
                                     "CNRFC HEFS forecasts")
        except RuntimeError:
            continue
        if not txt.startswith("GMT,"):
            continue
        d = pd.read_csv(io.StringIO(txt), header=None, skiprows=2, low_memory=False)
        v = d.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
        q = v.quantile([0.1, 0.5, 0.9], axis=1).T
        rows.append(pd.DataFrame(dict(lid=lid, name=name, lon=lon, lat=lat, gmt=d.iloc[:, 0], members=v.notna().sum(axis=1),
                                      q10=q[0.1].values, q50=q[0.5].values, q90=q[0.9].values, max=v.max(axis=1).values,
                                      min=v.min(axis=1).values)))
        time.sleep(0.5)
    if not rows:
        return dict(n_box=len(pts), status="read", note=f"{len(pts)} CNRFC forecast points in the box, none with a HEFS csv")
    out = pd.concat(rows, ignore_index=True)
    _write(out, f"{ctx['out']}/cnrfc_hefs.csv.gz")
    return dict(n_box=len(pts), n_kept=out.lid.nunique(), files="cnrfc_hefs.csv.gz",
                note="the day's ensemble (members' min, 10, 50, 90 %, max), units as the file's second header row (kcfs)")


def read_awdb(r, ctx):
    w, s, e, n = ctx["bbox"]
    sts = []
    for st in ctx["states"]:
        try:
            sts += netfetch.last_good(f"awdb-st-{st}", lambda st=st: _json(f"{AWDB}/stations", params=dict(
                stateCds=st, networkCds="USGS,BOR,COE,CDEC,OTHER", activeOnly="true", returnForecastPointMetadata="true")),
                "NRCS AWDB stations")
        except RuntimeError:
            continue
    fc = [x for x in sts if x.get("forecastPoint") or x.get("forecastPoints")]
    fc = [x for x in fc if w <= x.get("longitude", 999) <= e and s <= x.get("latitude", 999) <= n
          and shapely.Point(x["longitude"], x["latitude"]).intersects(ctx["outline"])]
    if not fc:
        return dict(n_box=0, status="read", note="no NRCS forecast point in the area")
    trip = ",".join(x["stationTriplet"] for x in fc[:MAX_POINTS * 2])
    begin = f"{dt.date.today().year - 1}-10-01"
    js = netfetch.last_good(f"awdb-fc-{netfetch.key(trip, begin)}", lambda: _json(
        f"{AWDB}/forecasts", params=dict(stationTriplets=trip, beginPublicationDate=begin)), "NRCS AWDB forecasts")
    rows = []
    for x in js:                                             # station -> data[] -> forecastValues {exceedance %: value}
        for f in x.get("data") or []:
            rows.append(dict(station=x.get("stationTriplet"), point=x.get("forecastPointName"),
                             period="..".join(f.get("forecastPeriod") or []),
                             **{k: v for k, v in f.items() if not isinstance(v, (dict, list))},
                             **{f"p{k}": v for k, v in (f.get("forecastValues") or {}).items()}))
    st = pd.DataFrame(fc)
    st = st[[c for c in st.columns if not isinstance(st[c].iloc[0], (dict, list))]]
    _write(st, f"{ctx['out']}/awdb_forecast_points.csv.gz")
    if rows:
        _write(pd.DataFrame(rows), f"{ctx['out']}/awdb_forecasts.csv.gz")
    return dict(n_box=len(fc), n_kept=len(rows), files="awdb_forecast_points.csv.gz" + (", awdb_forecasts.csv.gz" if rows else ""),
                status="read", note=f"{len(fc)} forecast points; {len(rows)} forecast values since {begin}")


# ---- national data releases ----
def _fetch_files(slug, files, ctx, cat):
    """files: [{name, url, size}]. Downloads those up to CAP_MB (an item up to CAP_ITEM_MB), lists a big zip's members,
    returns the catalogue lines (one per file) and the stored paths."""
    d = f"{ctx['nat']}/{slug}"
    stems = {os.path.splitext(f["name"])[0] for f in files if f["name"].lower().endswith(".csv")}
    total, lines, stored = 0, [], []
    for f in files:
        name, size = f["name"], f.get("size") or 0
        path = f"{d}/{name}"
        ln = dict(slug=slug, file=name, size_mb=round(size / 1e6, 2), status="", note="")
        if name.lower().endswith(".xlsx") and os.path.splitext(name)[0] in stems:
            ln.update(status="skipped", note="the same table as the .csv beside it")
        elif size > CAP_MB * 1e6 or total + size > CAP_ITEM_MB * 1e6:
            ln.update(status="not_stored", note=f"{size / 1e6:.0f} MB, over the {CAP_MB} MB file cap or the item's {CAP_ITEM_MB} MB")
        else:
            try:
                if "zenodo.org" in f["url"] and not os.path.exists(path):
                    time.sleep(ZENODO_DELAY)
                ok = _download(f["url"], path, slug)
                ln.update(status="stored" if ok else "not_stored")
                total += size
                stored.append(path)
                if name.lower().endswith(".zip") and size <= CAP_MB * 1e6:
                    try:
                        z = zipfile.ZipFile(path)
                        for i in z.infolist():
                            if not i.is_dir() and i.file_size <= CAP_MB * 1e6 and re.search(r"\.(csv|txt|tsv|dbf)$", i.filename, re.I):
                                t = f"{d}/{name[:-4]}/{os.path.basename(i.filename)}"
                                os.makedirs(os.path.dirname(t), exist_ok=True)
                                if not os.path.exists(t):
                                    open(t, "wb").write(z.read(i))
                                stored.append(t)
                        ln["note"] = f"zip of {len(z.infolist())} members"
                    except zipfile.BadZipFile:
                        ln["note"] = "not a readable zip"
            except RuntimeError as e:
                ln.update(status="failed", note=str(e)[:100])
        lines.append(ln)
    return lines, stored


def read_zenodo(r, ctx):
    rec = r["arg"]
    h = netfetch.last_good(f"zenodo-{rec}", lambda: _get(f"https://zenodo.org/records/{rec}").text, "Zenodo record")
    time.sleep(ZENODO_DELAY)
    names = list(dict.fromkeys(re.findall(r'href="/records/%s/files/([^"?]+)\?download=1"' % rec, h)))
    files = []
    for nme in names:
        url = f"https://zenodo.org/records/{rec}/files/{nme}?download=1"
        try:
            hd = netfetch.request("GET", url, headers={**UA, "Range": "bytes=0-0"}, stream=True, timeout=60)
            cr = hd.headers.get("Content-Range", "")
            hd.close()
            size = int(cr.split("/")[-1]) if "/" in cr else int(hd.headers.get("Content-Length") or 0)
        except Exception:      # noqa: BLE001
            size = 0
        files.append(dict(name=nme, url=url, size=size))
        time.sleep(ZENODO_DELAY)
    return _release(r, ctx, files, f"Zenodo record {rec}", "CC BY 4.0 (the record's licence)")


def read_dir(r, ctx):
    base = r["url"]
    h = netfetch.last_good(f"dir-{netfetch.key(base)}", lambda: _get(base).text, "USGS downloads directory")
    names = [x for x in dict.fromkeys(re.findall(r'href="([^"?/][^"?]*)"', h)) if re.search(r"\.(txt|csv|xlsx?|zip|xml)$", x, re.I)]
    if r["arg"] == "gauges":            # a file per gauge: only the area's gauges' (the whole directory is hundreds)
        names = [x for x in names if (m := re.match(r"Sta_(\d+)_", x)) and m.group(1).zfill(8) in ctx["gauge_sites"]]
    files = []
    for nme in names[:MAX_FILES]:
        try:
            hd = netfetch.request("HEAD", base + nme, headers=UA, timeout=60, allow_redirects=True)
            size = int(hd.headers.get("Content-Length") or 0)
        except Exception:      # noqa: BLE001
            size = 0
        files.append(dict(name=nme, url=base + nme, size=size))
    if not files:
        return dict(n_box=0, status="read", note="no file for a gauge of this area in the directory")
    return _release(r, ctx, files, "downloads directory", "USGS publication data")


def _release(r, ctx, files, title, rights):
    lines, stored = _fetch_files(r["slug"], files, ctx, None)
    d = f"{ctx['nat']}/{r['slug']}"
    os.makedirs(d, exist_ok=True)
    pd.DataFrame(lines).to_csv(f"{d}/files.csv", index=False)
    json.dump(dict(title=title, rights=rights, url=r["url"], asof=f"{dt.date.today():%Y-%m-%d}"), open(f"{d}/item.json", "w"))
    n_st = sum(1 for x in lines if x["status"] == "stored")
    big = [x for x in lines if x["status"] == "not_stored"]
    return dict(national=True, n_box=len(files), n_kept=n_st, files=f"{d}/files.csv",
                status="read" if n_st or not files else "needs_user",
                note=f"{n_st} of {len(files)} files stored ({sum(x['size_mb'] for x in lines if x['status'] == 'stored'):.1f} MB)"
                     + (f"; not stored: {', '.join(x['file'] + ' ' + str(x['size_mb']) + ' MB' for x in big)}" if big else ""),
                stored=stored)


def subset_release(slug, stored, ctx):
    """Tables of a release with coordinates (or a site number the area's gauges / the coordinate subsets name): the rows of
    this area, written beside the area's other tables. Returns the files written."""
    out, site_ids = [], set(ctx["gauge_sites"])
    tabs = []
    for p in stored:
        if not re.search(r"\.(csv|txt|tsv)$", p, re.I) or os.path.getsize(p) > 150e6:
            continue
        try:
            head = open(p, errors="ignore").read(4000)
            sep = max(["\t", ",", ";", "|"], key=lambda s: head.count(s))
            skip = 0
            lines = head.splitlines()
            for k, ln in enumerate(lines[:40]):                 # USGS tables: a few comment lines, then the header
                if ln.count(sep) >= 2:
                    skip = k
                    break
            df = pd.read_csv(p, sep=sep, skiprows=skip, low_memory=False, encoding_errors="ignore", on_bad_lines="skip")
        except Exception:      # noqa: BLE001
            continue
        tabs.append((p, df))
    lat = re.compile(r"^(dec_?)?lat(itude)?(_?(dd|dec|va|wgs84))?$", re.I)
    lon = re.compile(r"^(dec_?)?lon(g|gitude)?(_?(dd|dec|va|wgs84))?$", re.I)
    siteid = re.compile(r"^(site_?(no|id|number|code)?|staid|station_?(no|id|nr)?|gage_?(no|id)?|gauge_?(no|id)?|usgs_?(id|site))$", re.I)
    done = set()
    for p, df in tabs:
        la = next((c for c in df.columns if lat.match(str(c).strip())), None)
        lo = next((c for c in df.columns if lon.match(str(c).strip())), None)
        if la is None or lo is None:
            continue
        x, y = pd.to_numeric(df[lo], errors="coerce"), pd.to_numeric(df[la], errors="coerce")
        if (x > 0).mean() > 0.5:                              # a longitude given without its sign
            x = -x.abs()
        k = shapely.contains_xy(ctx["outline"], x.fillna(999).values, y.fillna(999).values)
        if not k.any():
            continue
        sub = df[k].copy()
        pts = gpd.GeoDataFrame(sub.assign(arc_id=np.arange(len(sub))), geometry=gpd.points_from_xy(x[k], y[k]), crs=4326)
        j = join_points(pts, ctx["v2"])
        sub = sub.assign(arc_id=np.arange(len(sub))).merge(j, on="arc_id", how="left").drop(columns="arc_id")
        f = f"{ctx['out']}/archive_{slug}_{re.sub(r'[^A-Za-z0-9]+', '_', os.path.splitext(os.path.basename(p))[0])}.csv.gz"
        _write(sub, f)
        out.append(os.path.basename(f))
        done.add(p)
        sc = next((c for c in sub.columns if siteid.match(str(c).strip())), None)
        if sc is not None:
            site_ids |= {str(v).strip().zfill(8) for v in sub[sc].dropna()}
    if site_ids:
        for p, df in tabs:
            if p in done:
                continue
            sc = next((c for c in df.columns if siteid.match(str(c).strip())), None)
            if sc is None:
                continue
            keys = df[sc].astype(str).str.strip().str.zfill(8)
            k = keys.isin(site_ids)
            if k.any():
                f = f"{ctx['out']}/archive_{slug}_{re.sub(r'[^A-Za-z0-9]+', '_', os.path.splitext(os.path.basename(p))[0])}.csv.gz"
                _write(df[k], f)
                out.append(os.path.basename(f))
    return out


# ---- national series ----
def read_odrm(r, ctx):
    d = f"{ctx['nat']}/{r['slug']}"
    h = netfetch.last_good("odrm-page", lambda: _get(r["url"]).text, "Delaware River Master data page")
    urls = [u.replace(" ", "%20") for u in dict.fromkeys(re.findall(r'href="([^"]*data-downloads/30day/[^"]*\.zip)"', h))]
    rows = []
    for u in urls:
        nm = os.path.basename(u)[:-4].replace("%20", " ")
        p = f"{d}/{nm}.zip"
        try:
            _download(u, p, "ODRM")
            z = zipfile.ZipFile(p)
            for m in z.namelist():
                t = pd.read_csv(io.BytesIO(z.read(m)))
                unit = t.columns[1] if len(t.columns) > 1 else ""
                t = t.rename(columns={t.columns[0]: "date", t.columns[1]: "value"}) if len(t.columns) > 1 else t
                rows.append(t.assign(series=nm, unit=unit))
        except Exception as e:      # noqa: BLE001
            print(f"ODRM {nm}: {str(e)[:60]}")
        time.sleep(0.3)
    if not rows:
        return dict(national=True, status="open", note="no series file read")
    out = pd.concat(rows, ignore_index=True)
    _write(out, f"{d}/odrm_30day.csv.gz")
    return dict(national=True, n_box=len(urls), n_kept=len(out), files=f"{d}/odrm_30day.csv.gz",
                note=f"{out.series.nunique()} series, {out.date.min()} to {out.date.max()}")


def read_socrata(r, ctx):
    d = f"{ctx['nat']}/{r['slug']}"
    base = f"https://data.cityofnewyork.us/resource/{r['arg']}.json"
    total = int(_json(base, params={"$select": "count(*)"})[0]["count"])
    f = f"{d}/{r['slug']}.csv.gz"
    parts, off = [], 0
    while off < total and len(parts) < 30:
        parts.append(pd.DataFrame(netfetch.last_good(f"socrata-{r['arg']}-{off}", lambda off=off: _json(base, params={
            "$limit": 50000, "$offset": off, "$order": ":id"}, timeout=300), "NYC reservoir operations")))
        off += 50000
        time.sleep(1.0)
    out = pd.concat(parts, ignore_index=True)
    _write(out, f)
    return dict(national=True, n_box=total, n_kept=len(out), files=f,
                note=f"{len(out)} of {total} rows; " + ("complete" if len(out) >= total else "capped at 1.5 million rows"))


def read_dart(r, ctx):
    d = f"{ctx['nat']}/{r['slug']}"
    y1, y2 = 2011, dt.date.today().year
    txt = netfetch.last_good(f"dart-{r['arg']}-{y1}-{y2}", lambda: _get(
        "https://www.cbr.washington.edu/dart/cs/php/rpt/river_daily.php", params=dict(
            sc=1, outputFormat="csv", year=y2, proj=r["arg"], span="yes", startdate="01/01", enddate="12/31", syear=y1, eyear=y2),
        timeout=300).text, "Columbia River DART")
    t = pd.read_csv(io.StringIO(txt))
    _write(t, f"{d}/{r['slug']}.csv.gz")
    return dict(national=True, n_box=len(t), n_kept=len(t), files=f"{d}/{r['slug']}.csv.gz",
                note=f"{t.Date.min()} to {t.Date.max()}; columns: " + ", ".join(t.columns[2:6]))


def read_nwm_meta(r, ctx):
    """The National Water Model's arrays on AWS: layout and chunk sizes (no reader for their data in the venv)."""
    b = "https://noaa-nwm-retrospective-3-0-pds.s3.amazonaws.com"
    rows = []
    for dom in ("CONUS", "Alaska"):
        m = netfetch.last_good(f"nwm-zmeta-{dom}", lambda dom=dom: _json(f"{b}/{dom}/zarr/chrtout.zarr/.zmetadata"), f"NWM {dom}")["metadata"]
        a = m["streamflow/.zarray"]
        sz = None
        try:
            hd = netfetch.request("HEAD", f"{b}/{dom}/zarr/chrtout.zarr/streamflow/0.0", headers=UA, timeout=60)
            sz = int(hd.headers.get("Content-Length") or 0)
        except Exception:      # noqa: BLE001
            pass
        n_t, n_f = a["shape"]
        ct, cf = a["chunks"]
        rows.append(dict(source=f"NWM v3.0 retrospective {dom}", array="chrtout.zarr/streamflow", shape=f"{n_t} h x {n_f} reaches",
                         chunks=f"{ct} h x {cf} reaches", compressor=(a.get("compressor") or {}).get("id"), dtype=a["dtype"],
                         chunk_mb=round((sz or 0) / 1e6, 2), time_chunks=-(-n_t // ct),
                         summer_chunks_per_year=int(np.ceil(123 * 24 / ct)) + 1,
                         mb_per_reach_group_per_summer_year=round((sz or 0) / 1e6 * (np.ceil(123 * 24 / ct) + 1), 1)))
    try:
        top = _get("https://noaa-nwm-pds.s3.amazonaws.com/", params={"list-type": 2, "prefix": "nwm.", "delimiter": "/", "max-keys": 5}).text
        rows.append(dict(source="NWM v3 operational", array="nwm.<date>/analysis_assim/*.channel_rt*.nc",
                         shape="netCDF4 (HDF5) per cycle, all CONUS reaches", compressor="netCDF4 deflate",
                         dtype=";".join(re.findall(r"<Prefix>(nwm\.\d+/)</Prefix>", top))))
    except RuntimeError:
        pass
    pd.DataFrame(rows).to_csv(f"{ctx['nat']}/nwm_catalogue.csv", index=False)
    return dict(national=True, status="needs_user", n_box=len(rows), files=f"{ctx['nat']}/nwm_catalogue.csv",
                note="layout recorded; the chunks are zstd-compressed zarr and the operational files netCDF4: no reader in the venv")


READERS = dict(gagestats=read_gagestats, streamcat=read_streamcat, arc_comid=read_arc, arc_points=read_arc, arc_lines=read_arc,
               ffm=read_ffm, github_rdata=read_github_rdata, awdb=read_awdb, nwrfc=read_nwrfc, cnrfc=read_cnrfc,
               zenodo=read_zenodo, dir_listing=read_dir, odrm=read_odrm,
               socrata=read_socrata, dart=read_dart, nwm_meta=read_nwm_meta)


def read(area, outline, states, out_dir, nat_dir, v2, gauge_sites=(), only=None):
    """Reads every table row for the area into out_dir (area rows and the national ones, whose files stay in nat_dir),
    writes out_dir/catalogue.csv and returns it. outline: shapely geometry in 4326; v2: NHDPlus V2 lines or None."""
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(nat_dir, exist_ok=True)
    ctx = dict(bbox=outline.bounds, outline=outline, v2=v2, out=out_dir, nat=nat_dir, states=list(states),
               gauge_sites={str(s).zfill(8) for s in gauge_sites})
    cat, done_kind = [], {}
    for r in table():
        if only and r["slug"] not in only and r["row"] not in only:
            continue
        if not r["kind"] or not _states_ok(r, states) and r["scope"] == "area":
            continue
        key = (r["slug"], r["kind"])
        if key in done_kind:                       # two rows, one table (functional flow metrics): one read
            cat.append(dict(done_kind[key], row=r["row"]))
            continue
        line = dict(row=r["row"], slug=r["slug"], kind=r["kind"], asof=f"{dt.date.today():%Y-%m-%d}", status="", n_box=0,
                    n_kept=0, n_joined=0, files="", note="")
        try:
            res = READERS[r["kind"]](r, ctx) or {}
            stored = res.pop("stored", None)
            res.pop("national", None)
            line.update(res)
            if stored:
                sub = subset_release(r["slug"], stored, ctx)
                if sub:
                    line["n_joined"] = len(sub)
                    line["note"] += f"; area tables: {', '.join(sub)}"
        except Exception as e:      # noqa: BLE001  (netfetch's errors are RuntimeErrors; a changed answer is a KeyError ...)
            line.update(status="failed", note=f"{type(e).__name__}: {str(e)[:150]}")
            print(f"flowstats {r['slug']}: {line['note']}")
        line["status"] = line["status"] or "read"
        cat.append(line)
        done_kind[key] = line
    cat = pd.DataFrame(cat, columns=CAT_COLS)
    if only and os.path.exists(f"{out_dir}/catalogue.csv"):          # a run of some sources keeps the others' lines
        before = pd.read_csv(f"{out_dir}/catalogue.csv", dtype={"row": str}, keep_default_na=False)
        cat = pd.concat([before[~before.row.isin(cat.row)], cat], ignore_index=True)
    cat.to_csv(f"{out_dir}/catalogue.csv", index=False)
    print(f"flow statistics ({area}): " + ", ".join(f"{x.slug} {x.n_kept}" for x in cat.itertuples()))
    return cat


def records(area4326):
    """02b_download_flow.py: the table's sources for this area (config's AREA, AREA_STATES, SHARED, NATIONAL), clipped to the
    area's outline file where it has one, else to area4326, joined to the NHDPlus V2 lines 02b has just made."""
    from config import AREA, AREAS, AREA_STATES, SHARED, NATIONAL, ROOT
    outline = area4326
    f = AREAS[AREA].get("outline")
    if isinstance(f, str) and os.path.exists(os.path.join(ROOT, f)):
        outline = gpd.read_file(os.path.join(ROOT, f)).to_crs(4326).union_all()
    gs = f"{SHARED}/flow/gauge_sites.gpkg"
    sites = gpd.read_file(gs).site_no.tolist() if os.path.exists(gs) else []
    return read(AREA, outline, AREA_STATES, f"{SHARED}/flow/stats", f"{NATIONAL}/flowstats", _v2(f"{SHARED}/flow/nhdplus_v2.gpkg"), sites)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("area")
    ap.add_argument("--bbox", required=True)
    ap.add_argument("--states", default="")
    ap.add_argument("--outline")
    ap.add_argument("--v2")
    ap.add_argument("--gauges", help="gauge_sites.gpkg of the area (its USGS site numbers)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--nat", required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    bb = [float(x) for x in a.bbox.split(",")]
    ol = gpd.read_file(a.outline).to_crs(4326).union_all() if a.outline else shapely.box(*bb)
    sites = gpd.read_file(a.gauges).site_no.tolist() if a.gauges and os.path.exists(a.gauges) else []
    read(a.area, ol, [s for s in a.states.split(",") if s], a.out, a.nat, _v2(a.v2) if a.v2 else None, sites,
         only=[x for x in a.only.split(",") if x] or None)
