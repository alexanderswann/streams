"""Field observations and models of stream flow permanence, read and stored (2026-12-10, the agency-data inventory's gap #12).

Stored along the NHDPlus V2 lines, not scored: no flow rule, score or map layer reads them. permanence_check.py measures
them against NHD's class and the pipeline's flow class (validation evidence). One module, driven by the table
scripts/permanence_sets.csv (row, state, slug, name, by, format, url, fields (JSON), maps, status, blocker, terms):

  shp_zip     a zip holding a point shapefile (USGS data releases on ScienceBase, whose robots.txt blocks every bot:
              url "sb:<item id>#<file regex>" is never fetched; the user saves the file into the inbox folder)
  zip_csv     a CSV inside a zip (url "<zip url>#<path in the zip>"), with lon/lat columns
  arcgis      a FeatureServer layer queried once for the area's box, paged at the service's own maxRecordCount
  site_files  one daily CSV per site with its coordinates (UVM's river sites): the yearly summary
  weirs_zip   daily flow per weir with no published positions (Coweeta): the yearly summary, not joined to a line
  wide_zip    a zip with a daily-discharge CSV (one column per gauge) and a gauge shapefile (Kings River): summarised to
              one row per gauge and year, over the dry months (the zero-flow days decide the state)
  series_csv  a long CSV of sub-daily or daily flow at sites with coordinates: the same yearly summary
  prob_3dhp   USGS's probability of at least one dry day a year per 3DHP flowline, joined to the NHDPlus lines by the
              3DHP service's geometry (one paged box query for the work units the tables cover)
  lookup      USGS's survival-regression look-up tables (probability of 1 and 30 zero-flow days by drainage area, one table
              per modelling unit = NHDPlus region), applied to each NHDPlus line's drainage area
  catalogue   not read: the table's status and blocker say why (needs_user, open, catalogued)

Every observation is normalised to {flowing, discontinuous, dry, unknown} (state) beside the source's own text
(raw_state) and kind (observed = a dated wet/dry reading, measured = a dated discharge, summary = a year's dry months at a
gauge, duration_class = a field determination of flow duration, classified = the class of a line). All source fields
are kept as raw_<name> columns; fields that name a person (observers, creators, editors) are dropped. Each is joined to
the nearest NHDPlus V2 line within JOIN_M (comid, dist_m). Written, per area, to
  <area>/_shared/flow/permanence_<slug>.csv.gz   (probability sets: permanence_prob_<slug>.csv.gz, keyed by comid)
  <area>/_shared/flow/permanence_catalogue.csv   (every table row for the area: status, counts, blocker, terms)
Sources are downloaded once (data/raw/_national/permanence/, kept as the last good copy: netfetch.keep_old), each host's
robots.txt is read once and obeyed (a Disallow
on the path, in any group for '*', means the row is needs_user). REFRESH=1 downloads again.

  python3 permanence.py --area or_cascades --states OR+WA [--rows 57,84] [--outline f.geojson] [--flow dir]
runs one area standalone (tests); 02b_download_flow.py calls fetch() for the area being built.
"""
import os, io, re, csv, json, gzip, time, zipfile, argparse, datetime as dt
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
from urllib.parse import urlsplit
from urllib import robotparser
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "permanence_sets.csv")
JOIN_M = 60.0               # an observation joins the NHDPlus line nearest to it within this
PAGE_PAUSE = 0.5            # s between two pages of one service
WBD_HUC4 = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/2/query"
STATES = ("flowing", "discontinuous", "dry", "unknown")
CAT_COLS = ["row", "slug", "state", "name", "format", "status", "n_source", "n_area", "n_joined", "asof", "blocker", "terms"]
_robots = {}


def table():
    with open(TABLE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _national():
    try:
        from config import NATIONAL
    except (Exception, SystemExit):                     # standalone with no AREA env
        NATIONAL = os.path.join(os.path.dirname(HERE), "data", "raw", "_national")
    d = os.path.join(NATIONAL, "permanence")
    os.makedirs(d, exist_ok=True)
    return d


# ---- robots.txt: read once per host, obeyed ----
def star_groups(text):
    """The rules of every group that names '*', each as its own list: Python's parser keeps only the first, which would
    let a CDN's added "Allow: /" group hide the site's own "Disallow: /" (ScienceBase's robots.txt)."""
    groups, agents, rules = [], [], []
    for line in text.splitlines() + ["user-agent: end"]:
        k, _, v = line.split("#")[0].partition(":")
        k, v = k.strip().lower(), v.strip()
        if k == "user-agent":
            if rules:
                if "*" in agents:
                    groups.append(rules)
                agents, rules = [], []
            agents.append(v)
        elif k in ("allow", "disallow") and agents:
            rules.append((k, v))
    return groups


def _blocked(rules, path):
    """Longest matching rule of one group decides ('*' and '$' as in RFC 9309)."""
    best = (-1, False)
    for k, v in rules:
        if v and re.match(re.escape(v).replace(r"\*", ".*").replace(r"\$", "$"), path):
            best = max(best, (len(v), k == "disallow"), key=lambda t: (t[0], not t[1]))
    return best[1]


def robots_ok(url):
    """(allowed, note): the host's robots.txt groups for '*' against the path; a Disallow in any of them blocks it. A
    host with no robots.txt (404, 403, an error page) is allowed (RFC 9309)."""
    p = urlsplit(url)
    host = p.netloc
    if host not in _robots:
        try:
            r = netfetch.get(f"{p.scheme}://{host}/robots.txt", headers=netfetch.UA, timeout=30)
            if r.status_code == 200 and "user-agent" in r.text.lower():
                _robots[host] = (star_groups(r.text), "robots.txt read")
            else:
                _robots[host] = ([], f"no robots.txt (HTTP {r.status_code})")
        except Exception as e:                          # not read: nothing is fetched from this host this run
            return False, f"{host}: robots.txt not read ({str(e)[:50]})"
        time.sleep(0.5)
    groups, note = _robots[host]
    path = (p.path or "/") + (f"?{p.query}" if p.query else "")
    ok = not any(_blocked(g, path) for g in groups)
    return ok, f"{host}: {note}" + ("" if ok else "; path disallowed")


def _guard(url):
    ok, note = robots_ok(url)
    if not ok:
        raise PermissionError(f"robots.txt disallows {url[:100]} ({note})")


# ---- downloads ----
def inbox(state, slug):
    root = os.environ.get("FISHING_INBOX") or userfiles.ROOT
    return os.path.join(root, state, slug)


def by_hand(url, state, slug):
    """A 'sb:<item id>#<file regex>' row: ScienceBase's robots.txt blocks every bot, so nothing is requested from it. The
    user saves the file from the item's page into the inbox folder; it is read from there."""
    item, _, rx = url[3:].partition("#")
    d = inbox(state, slug)
    if not os.path.isdir(d) and os.path.isdir(inbox("sciencebase", item)):       # (tools/sciencebase/get.py saves an item by its number)
        d = inbox("sciencebase", item)
    fs = sorted(f for f in (os.listdir(d) if os.path.isdir(d) else []) if re.fullmatch(rx or ".*", f))
    if not fs:
        raise PermissionError(f"needs_user: save {rx.replace(chr(92), '') or 'the files'} from "
                              f"https://www.sciencebase.gov/catalog/item/{item} into {d}/")
    return os.path.join(d, fs[0])


def download(slug, url, state="us"):
    """The source file of a row, downloaded once to data/raw/_national/permanence/ (one streamed GET), kept."""
    if url.startswith("sb:"):
        return by_hand(url, state, slug)
    furl = url.split("#")[0]
    name = os.path.basename(urlsplit(furl).path)
    path = os.path.join(_national(), f"{slug}__{re.sub(r'[^A-Za-z0-9._-]', '_', name)}")
    if os.path.exists(path) and os.environ.get("REFRESH") != "1":
        return path

    def get():
        _guard(furl)
        r = netfetch.get(furl, headers=netfetch.UA, timeout=180, stream=True)
        if not r.ok:
            raise netfetch.FetchError(f"HTTP {r.status_code} from {furl[:80]}")
        with open(path + ".part", "wb") as f:
            for b in r.iter_content(1 << 22):
                f.write(b)
        os.replace(path + ".part", path)
    netfetch.keep_old(path, get, f"permanence source {slug}")
    return path


def get_json(url, params=None, what="service"):
    _guard(url)
    r = netfetch.fetch("GET", url, params=params, headers=netfetch.UA, timeout=120, ok=lambda r: r.ok)
    j = r.json()
    if "error" in j:
        raise RuntimeError(f"{what}: {j['error']}")
    return j


# ---- normalising ----
def _first_xy(g):
    if g is None or g.is_empty:
        return (np.nan, np.nan)
    c = g.centroid if g.geom_type not in ("Point", "MultiPoint") else (g if g.geom_type == "Point" else g.geoms[0])
    return (c.x, c.y)


def to_iso(s):
    """Dates as ISO text: epoch milliseconds (ArcGIS), or any text pandas reads."""
    s = pd.Series(s)
    num = pd.to_numeric(s, errors="coerce")
    d = pd.to_datetime(num.where(num.abs() > 1e11), unit="ms", errors="coerce")
    d = d.fillna(pd.to_datetime(s.where(num.isna() | (num.abs() <= 1e11)).astype("string"), errors="coerce", format="mixed"))
    return d.dt.strftime("%Y-%m-%d").fillna("")


def normalise(df, spec, row, slug):
    """Raw rows (with lon, lat) -> the observation table: state beside the raw text, all source fields as raw_*."""
    out = pd.DataFrame({"row": row, "slug": slug, "lon": df["lon"].values, "lat": df["lat"].values})
    if spec.get("date") and spec["date"] not in df:
        print(f"NOTE: permanence source {slug}: no column {spec['date']}, so its rows have no date (columns: {', '.join(map(str, df.columns))[:200]})")
    out["date"] = to_iso(df[spec["date"]]).values if spec.get("date") in df else ""
    st = spec.get("state")
    raw_state = pd.Series("", index=df.index)
    state = pd.Series("unknown", index=df.index)
    value = pd.Series(np.nan, index=df.index)
    if isinstance(st, dict) and "map" in st:
        raw_state = df[st["col"]].astype("string").fillna("")
        key = raw_state.str.strip().str.lower().str.replace(r"\.0$", "", regex=True)
        m = {str(k).lower(): v for k, v in st["map"].items()}
        state = key.map(lambda k: next((v for kk, v in m.items() if k == kk or (kk and len(kk) > 1 and k.startswith(kk))), "unknown"))
    elif isinstance(st, dict) and "cfs" in st:
        value = pd.to_numeric(df[st["cfs"]], errors="coerce")
        raw_state = value.astype("string").fillna("")
        state = pd.Series(np.where(value.isna(), "unknown", np.where(value <= 0, "dry", "flowing")), index=df.index)
    if spec.get("value") and spec["value"] in df and value.isna().all():
        value = pd.to_numeric(df[spec["value"]], errors="coerce")
    out["state"] = state.values
    out["raw_state"] = raw_state.values
    out["kind"] = spec.get("kind", "observed")
    out["value"] = value.values
    out["src_id"] = df[spec["id"]].astype("string").values if spec.get("id") in df else ""
    drop = set(spec.get("drop", [])) | {spec.get("lon"), spec.get("lat"), "geometry"}
    for c in df.columns:
        if c in drop or c in ("lon", "lat") or c == "geometry":
            continue
        out["raw_" + str(c)] = df[c].values
    return out


# ---- readers (return a DataFrame with lon, lat and the source's columns, for the box of the area) ----
def _in(df, poly):
    if not len(df):
        return df
    pts = gpd.points_from_xy(df["lon"], df["lat"])
    return df[shapely.contains_xy(poly, df["lon"].values, df["lat"].values)].copy() if len(pts) else df


def read_shp_zip(path, poly, spec):
    with zipfile.ZipFile(path) as z:                       # (some releases put the shapefile in a folder)
        shp = next(n for n in z.namelist() if n.lower().endswith(".shp"))
    g = gpd.read_file(f"/vsizip/{path}/{shp}")
    if g.crs is None:
        g = g.set_crs(4326)
    g = g.to_crs(4326)
    xy = np.array([_first_xy(x) for x in g.geometry])
    df = pd.DataFrame(g.drop(columns="geometry"))
    df["lon"], df["lat"] = xy[:, 0], xy[:, 1]
    return df


def read_zip_csv(path, poly, spec):
    inner = spec["_inner"]
    with zipfile.ZipFile(path) as z, z.open(inner) as f:
        df = pd.read_csv(f, low_memory=False)
    df["lon"] = pd.to_numeric(df[spec["lon"]], errors="coerce")
    df["lat"] = pd.to_numeric(df[spec["lat"]], errors="coerce")
    return df


def read_arcgis(url, poly, spec):
    """The layer's features in the area's box, paged at the service's maxRecordCount, as rows with lon/lat (WGS84)."""
    meta = get_json(url, {"f": "json"}, "layer")
    mrc = int(meta.get("maxRecordCount") or 1000)
    w, s, e, n = poly.bounds
    base = {"f": "json", "where": "1=1", "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "outFields": "*", "outSR": 4326, "returnGeometry": "true",
            "orderByFields": meta.get("objectIdField") or "OBJECTID", "resultRecordCount": mrc}
    rows, off = [], 0
    while True:
        j = get_json(url + "/query", {**base, "resultOffset": off}, "layer query")
        fs = j.get("features", [])
        for f in fs:
            g = f.get("geometry") or {}
            if "points" in g and g["points"]:
                x, y = g["points"][0][:2]
            elif "x" in g:
                x, y = g["x"], g["y"]
            else:
                x = y = np.nan
            rows.append({**f["attributes"], "lon": x, "lat": y})
        off += len(fs)
        if not fs or not j.get("exceededTransferLimit"):
            break
        time.sleep(PAGE_PAUSE)
    df = pd.DataFrame(rows)
    if "lon" in spec and spec["lon"] in df:             # services whose own lon/lat columns are better than the shape
        df["lon"], df["lat"] = pd.to_numeric(df[spec["lon"]], errors="coerce"), pd.to_numeric(df[spec["lat"]], errors="coerce")
    return df


def _window_state(n_days, n_zero):
    if n_days == 0:
        return "unknown"
    z = n_zero / n_days
    return "dry" if z >= 0.9 else ("discontinuous" if n_zero else "flowing")


def summarise_daily(daily, site_xy, spec, unit=1.0):
    """daily: (site, date, flow) -> one row per site and year: the window's days, zero days, minimum and median flow."""
    m0, m1 = spec.get("window", [7, 10])
    d = daily[(daily.date.dt.month >= m0) & (daily.date.dt.month <= m1)].dropna(subset=["flow"])
    rows = []
    for (site, yr), g in d.groupby(["site", d.date.dt.year]):
        z = int((g.flow <= 0).sum())
        rows.append({"site": site, "year": int(yr), "date": f"{g.date.max():%Y-%m-%d}", "n_days": len(g), "n_zero_days": z,
                     "min_flow": float(g.flow.min() * unit), "median_flow": float(g.flow.median() * unit),
                     "state": _window_state(len(g), z)})
    s = pd.DataFrame(rows)
    return s.merge(site_xy, on="site", how="left") if len(s) else s


def read_wide_zip(path, poly, spec):
    with zipfile.ZipFile(path) as z:
        with z.open(spec["csv"]) as f:
            w = pd.read_csv(f)
        dd = tempfile_dir(z, os.path.dirname(spec["sites_shp"]))
    g = gpd.read_file(os.path.join(dd, os.path.basename(spec["sites_shp"])))
    g = g.to_crs(4326)
    sites = pd.DataFrame({"site": g[spec["site_id_col"]].astype(str).values, "lon": g.geometry.x.values, "lat": g.geometry.y.values})
    w["date"] = pd.to_datetime(w[spec["date_col"]], errors="coerce", format="mixed")
    parts = []
    for c in w.columns:
        if c.endswith(spec["site_suffix"]):
            v = pd.to_numeric(w[c], errors="coerce").where(~pd.to_numeric(w[c], errors="coerce").isin(spec.get("missing", [])))
            parts.append(pd.DataFrame({"site": c[:-len(spec["site_suffix"])], "date": w["date"], "flow": v}))
    s = summarise_daily(pd.concat(parts), sites, spec, spec.get("unit_to_cfs", 1.0))
    s["state_source"] = "zero days in the dry months"
    return s


def tempfile_dir(z, prefix):
    import tempfile
    d = tempfile.mkdtemp(prefix="perm_")
    for n in z.namelist():
        if n.startswith(prefix + "/") and not n.endswith("/"):
            with z.open(n) as src, open(os.path.join(d, os.path.basename(n)), "wb") as dst:
                dst.write(src.read())
    return d


def read_weirs_zip(path, poly, spec):
    """Daily flow per weir (one CSV each) published without the weirs' positions (Coweeta): read when the area meets the
    laboratory's published bounding box, summarised per weir and year, kept without coordinates (no line to join)."""
    if not poly.intersects(shapely.box(*spec["bbox"])):
        return pd.DataFrame()
    parts = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            m = re.fullmatch(spec["files"], n)
            if m:
                t = pd.read_csv(z.open(n))
                date = pd.to_datetime(dict(year=t.YEAR, month=t.MO, day=t.DAY), errors="coerce")
                parts.append(pd.DataFrame({"site": m.group(1), "date": date, "flow": pd.to_numeric(t[spec["value_col"]], errors="coerce")}))
    daily = pd.concat(parts)
    sites = pd.DataFrame({"site": sorted(daily.site.unique()), "lon": np.nan, "lat": np.nan})
    return summarise_daily(daily, sites, spec)


def read_site_files(slug, url, poly, spec):
    """One daily CSV per site, each with its own lat/lon columns (UVM's river sites): the yearly dry-month summary."""
    parts, sites = [], []
    for name in spec["files"]:
        t = pd.read_csv(download(f"{slug}_{name}", f"{url}/{name}.csv"))
        lon, lat = float(t[spec["lon"]].iloc[0]), float(t[spec["lat"]].iloc[0])
        if not shapely.contains_xy(poly, lon, lat):
            continue
        sites.append({"site": name, "lon": lon, "lat": lat})
        parts.append(pd.DataFrame({"site": name, "date": pd.to_datetime(t[spec["date_col"]], errors="coerce", format="mixed"),
                                   "flow": pd.to_numeric(t[spec["value_col"]], errors="coerce")}))
        time.sleep(spec.get("pause_s", 0))
    return summarise_daily(pd.concat(parts), pd.DataFrame(sites), spec) if parts else pd.DataFrame()


def read_series_csv(path, poly, spec):
    use = [spec["time_col"], spec["value_col"], spec["site_col"], spec["name_col"], spec["lon"], spec["lat"]]
    parts = []
    for ch in pd.read_csv(path, usecols=use, chunksize=1_000_000):
        ch = ch[shapely.contains_xy(poly, pd.to_numeric(ch[spec["lon"]], errors="coerce").values,
                                    pd.to_numeric(ch[spec["lat"]], errors="coerce").values)]
        if len(ch):
            parts.append(ch)
    if not parts:
        return pd.DataFrame()
    t = pd.concat(parts)
    t["date"] = pd.to_datetime(t[spec["time_col"]], errors="coerce", utc=True).dt.tz_localize(None).dt.normalize()
    t["flow"] = pd.to_numeric(t[spec["value_col"]], errors="coerce")
    t["site"] = t[spec["site_col"]].astype(str)
    daily = t.groupby(["site", "date"], as_index=False).flow.mean()
    sites = t.groupby("site", as_index=False).agg(site_name=(spec["name_col"], "first"), lon=(spec["lon"], "first"), lat=(spec["lat"], "first"))
    return summarise_daily(daily, sites, spec)


# ---- probability sets ----
def read_lookup(row, area_poly, v2, flow_dir, spec):
    """USGS's look-up tables for the NHDPlus region(s) of the area, applied to each line's drainage area (totdasqkm).
    The tables (km.table_<unit>_<n>day.txt, ScienceBase: the user's download) are read from the inbox."""
    d = inbox("us", row["slug"])
    unit_files = {}                                      # modelling unit -> {n: path}
    for d, name in [(x, f) for x in (*(inbox("sciencebase", i) for i in spec["sets"]), d) if os.path.isdir(x) for f in os.listdir(x)]:
        m = re.match(r"km\.table_(.+)_(\d+)day\.txt", name)
        if m and int(m.group(2)) in spec["n"]:
            u = "05 & 06" if re.fullmatch(r"05\D+06", m.group(1)) else m.group(1)     # (saved with or without its spaces)
            unit_files.setdefault(u, {})[int(m.group(2))] = os.path.join(d, name)
    if not unit_files:
        raise PermissionError(f"needs_user: save the 1-day and 30-day km.table_*.txt files of items {', '.join(spec['sets'])} "
                              f"(children of https://www.sciencebase.gov/catalog/item/{row['url'][3:]}) into {d}/")
    huc2 = area_huc2(area_poly)
    units = sorted(u for u in unit_files if any(h in unit_units(u) for h in huc2))
    tabs = {}
    for u in units:
        for n, p in unit_files[u].items():
            tabs[(u, n)] = pd.read_csv(p, sep=r"\s+", engine="python", skiprows=1, header=None, quotechar='"',
                                       names=["j", "area_km2", "prob", "se", "lo", "hi"])
    return tabs, huc2, units


def unit_units(u):
    """The HUC2 regions a modelling unit holds (the unit codes are NHDPlus V2's regions; 03N/03S/03W split region 03 by
    subregion: 0301-0306, 0307-0310, 0311-0318 -- the split is an ASSUMPTION, see CHOICES)."""
    if u == "05 & 06":
        return {"05", "06"}
    if u in ("03N", "03S", "03W"):
        return {"03" + {"N": "N", "S": "S", "W": "W"}[u[-1]]}
    if u in ("10L", "10U"):
        return {"10"}
    return {u}


def huc_to_unit_tag(huc4):
    h2 = huc4[:2]
    if h2 != "03":
        return h2
    sub = int(huc4[2:4])
    return "03N" if sub <= 6 else ("03S" if sub <= 10 else "03W")


def area_huc2(poly):
    """The HUC (2-digit, 03 as N/S/W) regions of the area's box: the Watershed Boundary Dataset's HUC4s on it, one query."""
    w, s, e, n = poly.bounds
    key = f"permanence-huc4-{netfetch.key([round(v, 3) for v in (w, s, e, n)])}"

    def get():
        j = get_json(WBD_HUC4, {"f": "json", "where": "1=1", "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope",
                                "inSR": 4326, "outFields": "huc4", "returnGeometry": "false"}, "WBD HUC4")
        return [f["attributes"]["huc4"] for f in j["features"]]
    codes = netfetch.last_good(key, get, "HUC4 codes")
    return sorted({huc_to_unit_tag(c) for c in codes})


def lookup_prob(tab, area_km2):
    a = np.asarray(area_km2, float)
    idx = np.searchsorted(tab.area_km2.values, a, side="right")        # [area_(j-1), area_j): the j-th probability
    idx = np.clip(idx, 0, len(tab) - 1)
    return tab.prob.values[idx], tab.lo.values[idx], tab.hi.values[idx]


# ---- joining ----
def join_v2(obs, v2):
    """Nearest NHDPlus V2 line within JOIN_M (comid, dist_m); v2 in the area's metric CRS."""
    if not len(obs):
        return obs.assign(comid=pd.array([], dtype="Int64"), dist_m=[])
    obs = obs.reset_index(drop=True)
    g = gpd.GeoDataFrame(obs, geometry=gpd.points_from_xy(obs.lon, obs.lat), crs=4326).to_crs(v2.crs)
    j = gpd.sjoin_nearest(g, v2[["comid", "geometry"]], how="left", max_distance=JOIN_M, distance_col="dist_m")
    j = j[~j.index.duplicated(keep="first")]
    out = pd.DataFrame(j.drop(columns=["geometry", "index_right"], errors="ignore"))
    out["comid"] = out["comid"].astype("Int64")
    out["dist_m"] = out["dist_m"].round(1)
    return out


def _write(df, path):
    tmp = path + ".tmp"
    df.to_csv(tmp, index=False, compression="gzip")
    os.replace(tmp, path)


# ---- the 3DHP probabilities ----
def _box(b):
    return {"f": "json", "geometry": ",".join(f"{v:.4f}" for v in b), "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects"}


def read_prob3dhp(path, poly, v2, spec):
    """3DHP flowlines of the work units the tables cover, with their probability, each placed on the NHDPlus line its
    midpoint lies on (within JOIN_M). The service cannot filter a box by work unit (the query fails), so: the box of
    each elevation-derived work unit on the area (layer 92), one line of it to learn its workunitid, and for a unit in the
    tables its box paged at the service's 2,500."""
    with zipfile.ZipFile(path) as z:
        tabs = {re.search(r"(\d+)\.csv", n).group(1): pd.read_csv(z.open(n)) for n in z.namelist() if re.search(r"PoF_\d+\.csv", n)}
    svc, units = spec["service"], spec["service"].rsplit("/", 1)[0] + "/92"
    j = get_json(units + "/query", {**_box(poly.bounds), "where": "1=1", "outFields": "edh_wu_name", "returnGeometry": "true",
                                    "outSR": 4326, "geometryPrecision": 3, "maxAllowableOffset": 0.01}, "3DHP work units")
    boxes = {}
    for f in j.get("features", []):
        pts = np.array([p for r in f["geometry"]["rings"] for p in r])
        b = boxes.setdefault(f["attributes"]["edh_wu_name"], [np.inf, np.inf, -np.inf, -np.inf])
        b[:] = [min(b[0], pts[:, 0].min()), min(b[1], pts[:, 1].min()), max(b[2], pts[:, 0].max()), max(b[3], pts[:, 1].max())]
    rows, seen, total = [], set(), 0
    for name, b in boxes.items():
        g = shapely.box(*b).intersection(poly)
        if g.is_empty:
            continue
        c = g.representative_point()
        probe = get_json(svc + "/query", {**_box((c.x - 0.01, c.y - 0.01, c.x + 0.01, c.y + 0.01)), "where": "1=1", "outFields": "workunitid",
                                          "returnGeometry": "false", "resultRecordCount": 50}, "3DHP probe").get("features", [])
        ids = {str(f["attributes"]["workunitid"]) for f in probe} & set(tabs)
        if not ids:
            continue
        print(f"3DHP work unit {name}: {sorted(ids)}", flush=True)
        off = 0
        while True:
            r = get_json(svc + "/query", {**_box(g.bounds), "where": "1=1", "outFields": "id3dhp,workunitid,lengthkm,featuretypelabel",
                                          "outSR": 4326, "returnGeometry": "true", "geometryPrecision": 5, "orderByFields": "OBJECTID",
                                          "resultOffset": off, "resultRecordCount": 2500}, "3DHP lines")
            fs = r.get("features", [])
            for f in fs:
                a = f["attributes"]
                a = {**a, "workunitid": str(a["workunitid"])}
                if a["workunitid"] not in tabs or a["id3dhp"] in seen:
                    continue
                seen.add(a["id3dhp"])
                mid = shapely.LineString(max(f["geometry"]["paths"], key=len)).interpolate(0.5, normalized=True)
                rows.append({**a, "lon": mid.x, "lat": mid.y})
            off += len(fs)
            total += len(fs)
            if not fs or not r.get("exceededTransferLimit"):
                break
            time.sleep(PAGE_PAUSE)
    if not rows:
        return None, total, 0
    d = pd.DataFrame(rows)
    d = d[shapely.contains_xy(poly, d.lon.values, d.lat.values)]
    pr = pd.concat([t.assign(workunitid=k) for k, t in tabs.items()])
    d = d.merge(pr, left_on=["id3dhp", "workunitid"], right_on=["flowlineid3dhp", "workunitid"], how="left")
    d = join_v2(d, v2)
    return d, total, int(len(d))


# ---- one area ----
def fetch(area4326, flow_dir, v2_path, states, rows=None, area_name=""):
    """Read every table row that applies to the area and store it (see the module text). Returns the catalogue."""
    poly = area4326
    v2 = gpd.read_file(v2_path) if v2_path and os.path.exists(v2_path) else None
    os.makedirs(flow_dir, exist_ok=True)
    want = {str(r) for r in rows} if rows else None
    cat = []
    for r in table():
        ids = r["row"].split("|")
        if want and not (set(ids) & want):
            continue
        sts = r["state"].split("|")
        if "US" not in sts and not (set(sts) & set(states)):
            continue
        c = {k: r.get(k, "") for k in ("row", "slug", "state", "name", "format", "status", "blocker", "terms")}
        c.update(n_source="", n_area="", n_joined="", asof=dt.date.today().isoformat())
        spec = json.loads(r["fields"]) if r["fields"] else {}
        out = os.path.join(flow_dir, f"permanence_{r['slug']}.csv.gz")
        if r["format"] == "catalogue":
            cat.append(c)
            continue
        try:
            if r["format"] == "prob_3dhp":
                path = download(r["slug"], r["url"])
                d, n_src, n_area = read_prob3dhp(path, poly, v2, spec) if v2 is not None else (None, 0, 0)
                if d is not None and len(d):
                    _write(d.assign(row=r["row"], slug=r["slug"]), os.path.join(flow_dir, f"permanence_prob_{r['slug']}.csv.gz"))
                c.update(n_source=n_src, n_area=n_area, n_joined=int(d.comid.notna().sum()) if d is not None and len(d) else 0)
                c["status"] = "read" if n_src else "no_overlap"
            elif r["format"] == "lookup":
                tabs, huc2, units = read_lookup(r, poly, v2, flow_dir, spec)
                if v2 is not None and units:
                    for (u, n), t in tabs.items():
                        p, lo, hi = lookup_prob(t, v2["totdasqkm"].fillna(0).values)
                        pd.DataFrame({"comid": v2["comid"].astype("int64").values, "unit": u, "n_zero_days": n, "area_km2": v2["totdasqkm"].values,
                                      "prob": p, "prob_lo95": lo, "prob_hi95": hi}).to_csv(
                            os.path.join(flow_dir, f"permanence_prob_{r['slug']}_{u.replace(' ', '')}_{n}d.csv.gz"), index=False, compression="gzip")
                c.update(n_source=sum(len(t) for t in tabs.values()), n_area=len(v2) if v2 is not None else "", n_joined=len(v2) if v2 is not None else "",
                         status="read", blocker=f"HUC2 of the area's lines: {','.join(huc2)}; units {','.join(units)}")
            else:
                path = None if r["format"] in ("arcgis", "site_files") else download(r["slug"], r["url"], r["state"].split("|")[0].lower())
                if r["format"] == "shp_zip":
                    raw = read_shp_zip(path, poly, spec)
                elif r["format"] == "zip_csv":
                    spec = {**spec, "_inner": r["url"].partition("#")[2]}
                    raw = read_zip_csv(path, poly, spec)
                elif r["format"] == "arcgis":
                    _guard(r["url"])
                    raw = read_arcgis(r["url"], poly, spec)
                elif r["format"] == "wide_zip":
                    raw = read_wide_zip(path, poly, spec)
                elif r["format"] == "site_files":
                    raw = read_site_files(r["slug"], r["url"], poly, spec)
                elif r["format"] == "weirs_zip":
                    raw = read_weirs_zip(path, poly, spec)
                elif r["format"] == "series_csv":
                    raw = read_series_csv(path, poly, spec)
                else:
                    raise ValueError(r["format"])
                c["n_source"] = len(raw)
                raw = _in(raw, poly) if len(raw) and r["format"] not in ("series_csv", "site_files", "weirs_zip") else raw
                c["n_area"] = len(raw)
                if r["format"] in ("wide_zip", "series_csv", "site_files", "weirs_zip") and len(raw):
                    st = raw["state"]
                    rr = raw.drop(columns=["state"]).rename(columns={"min_flow": "min_flow_in_dry_months", "median_flow": "median_flow_in_dry_months"})
                    sp = {"date": "date", "state": {"col": "_st", "map": {s: s for s in STATES}}, "id": "site", "kind": spec.get("kind", "summary"), "drop": ["_st"],
                          "value": "min_flow_in_dry_months"}
                    rr["_st"] = st.values
                    obs = normalise(rr, sp, r["row"], r["slug"])
                else:
                    obs = normalise(raw, spec, r["row"], r["slug"]) if len(raw) else pd.DataFrame()
                if len(obs):
                    obs = join_v2(obs, v2) if v2 is not None else obs.assign(comid=pd.array([None] * len(obs), dtype="Int64"), dist_m=np.nan)
                    _write(obs, out)
                c["n_joined"] = int(obs.comid.notna().sum()) if len(obs) else 0
                c.update(status="read" if len(obs) else "no_overlap", blocker=spec.get("note_blocker", ""))
        except PermissionError as e:
            c.update(status="needs_user", blocker=str(e))
            print("NOTE permanence", r["slug"], c["blocker"], flush=True)
        except Exception as e:                           # a source that fails leaves the rest of the step to run
            c.update(status="failed", blocker=f"{type(e).__name__}: {str(e)[:200]}")
            print("NOTE permanence", r["slug"], c["blocker"], flush=True)
        cat.append(c)
        print(f"permanence {r['slug']}: {c['status']} source {c['n_source']} area {c['n_area']} joined {c['n_joined']}", flush=True)
    cat = pd.DataFrame(cat)
    for k in CAT_COLS:
        if k not in cat:
            cat[k] = ""
    cat[CAT_COLS].to_csv(os.path.join(flow_dir, "permanence_catalogue.csv"), index=False)
    return cat


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", required=True)
    ap.add_argument("--states", required=True, help="states the area reaches, e.g. OR+WA")
    ap.add_argument("--rows", default="")
    ap.add_argument("--root", default=os.path.dirname(HERE))
    a = ap.parse_args()
    gj = gpd.read_file(os.path.join(a.root, "data", "outlines", f"{a.area}.geojson")).to_crs(4326)
    flow = os.path.join(a.root, "data", "raw", a.area, "_shared", "flow")
    fetch(gj.union_all().buffer(0.02), flow, os.path.join(flow, "nhdplus_v2.gpkg"), a.states.split("+"),
          [x for x in a.rows.split(",") if x] or None, a.area)
