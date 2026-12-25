"""Water withdrawal, diversion and water-right layers and tables, read whole and stored (2026-12-10, gap #12 of the
agency-data inventory, family "rights").

diversions.py reads the states' rights points that feed the diversion rule (Oregon, California, Idaho, Washington, South
Carolina, SRBC ...). This module reads the rest of what state and basin agencies publish on withdrawals and diversions:
intake and withdrawal points, public-water-system intakes, measured-diversion sites, hydropower and snowmaking sources,
instream-flow rights and flow classes, flow-alteration categories, water-use reports' status, water-use tables. One
generic reader, driven by a table, scripts/rights_sources.csv (data, no code per source):

  row      the inventory row               slug     the stored file's name              state  the state whose maps it is for
  name     what the source is              by       who publishes it (credits.py)       kind   points, lines, polygons or table
  method   arcgis (REST layer or table), socrata (Open NY CSV), agol_csv (an ArcGIS Online CSV item), xlsx, kmz,
           zipshp (a zipped shapefile), dri_fields (DRI's field water-use zip), or needs_user (not read: robots.txt, a form or a key forbids a program; `note`
           says what the user does) -- the line stays in the catalogue so the gap is on record
  url      the layer / file               where    an ArcGIS where clause ('1=1' when empty)       terms  licence, access

A source is read for an area whose derive.states holds its state (a source in no map's state stays in the table,
catalogued; Alaska's reservations of water are arcgislayers.py's, row 712). For each one records() takes the area's
box (the service's own maxRecordCount per request: a few requests per source, never one per feature), keeps ALL attributes except columns that
name a person (owner, holder, applicant, client, contact, editor ...), clips to the area's outline and writes

  <area>/_shared/rights/<slug>.gpkg        the features in EPSG:4326 (arc_id = row number) -- a table with no
                                           coordinates (CT's diversion list, GA's permit list) is <slug>.csv.gz
  <area>/_shared/rights/<slug>_reaches.csv each feature joined to NHDPlus V2 (arc_id, comid, how, dist_m / overlap_m,
                                           share): a point to the nearest line within JOIN_M, a line or polygon to the
                                           lines it overlaps
  <area>/_shared/rights/catalogue.csv      one line per source: counts, fields kept and dropped, terms, status

Nothing here changes a score or the map: the sources are stored along the reaches. A source that can't be reached keeps
its last good copy (netfetch.last_good); with none it is left out with a NOTE.

  python3 rights.py <area> --states OR,WA (--bbox w,s,e,n | --outline f.geojson) --out dir [--rows 8515,11565]
runs it standalone (the tests); 02b_download_flow.py calls records() for the area being built.
"""
import os, re, io, csv, sys, json, time, argparse, zipfile, tempfile, datetime as dt
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
import xml.etree.ElementTree as ET
import numpy as np, pandas as pd, geopandas as gpd, shapely
import netfetch

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "rights_sources.csv")
JOIN_M = 150.0         # a point is on the NHDPlus line nearest to it within this
LINE_BUF_M = 30.0      # a line feature's reach: the NHDPlus lines within this of it ...
OVERLAP = 0.5          # ... with at least this share of their length (a polygon: inside it)
MAX_PAGES = 400
DRI_INBOX = userfiles.folder("OR", "dri-field-water-use")
# columns that name a person or a company that may be a person (water-right owners, permit holders, clients, editors)
PERSON = re.compile(r"(^|_)(owners?|own_?name|owner_?name|wrowner|contact\w*|applicants?|claimants?|persons?|e_?mail|phone|"
                    r"first_?name|last_?name|full_?name|name_?(first|last|company)|name_on_report|holders?|permit_?holder|"
                    r"permittee|client_?name|organization_?name|billing|created_?user|last_?edited_?user|editor|creator|"
                    r"created_?by|edited_?by|last_?modified_?by|username|user_?name|struct_?owner|land_?owner|"
                    r"hydro_?owner|pi_name|site_name|primary_facility_name|sub_facility_name|"
                    r"street|zip|\w*address\w*)(_|$)", re.I)
CATALOGUE_COLS = ["row", "slug", "state", "name", "kind", "method", "url", "status", "n_box", "n_kept", "n_fields",
                  "fields_dropped", "terms", "asof", "n_joined"]


def table():
    """The source table's rows (dicts); lines starting with # are comments."""
    with open(TABLE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


def sources_for(states, rows=None):
    """The table's sources an area with these states reads (the others are catalogued only)."""
    want = {str(r) for r in rows} if rows else None
    return [r for r in table() if r["state"] in states and (want is None or r["row"] in want)]


# ---------------------------------------------------------------- ArcGIS REST
def _ok(r):
    try:
        return r.ok and "error" not in r.json()
    except ValueError:
        return False


def _q(url, **p):
    return netfetch.fetch("GET", url, headers=netfetch.UA, timeout=180, ok=_ok, params=p).json()


def _esri_to_feature(f):
    g, a = f.get("geometry") or {}, f.get("attributes") or {}
    if "x" in g:
        geom = {"type": "Point", "coordinates": [g["x"], g["y"]]}
    elif "paths" in g:
        geom = {"type": "MultiLineString", "coordinates": g["paths"]}
    elif "rings" in g:
        polys = []
        for ring in g["rings"]:
            area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))
            if area < 0 or not polys:
                polys.append([ring])
            else:
                polys[-1].append(ring)
        geom = {"type": "MultiPolygon", "coordinates": polys}
    else:
        geom = None
    return {"type": "Feature", "properties": a, "geometry": geom}


def fetch_layer(url, bbox, where="1=1", is_table=False):
    """[GeoJSON features] of a layer inside bbox (w, s, e, n in 4326) -- of a table, every row (properties only) --
    paged at the service's own maxRecordCount; its objectIds in batches where the server can't page."""
    meta = _q(url, f="json")
    mrc = int(meta.get("maxRecordCount") or 1000)
    box = {} if is_table else dict(geometry=",".join(f"{v:.5f}" for v in bbox), geometryType="esriGeometryEnvelope",
                                   inSR=4326, spatialRel="esriSpatialRelIntersects")
    base = dict(outFields="*", returnGeometry="false" if is_table else "true", outSR=4326, **box)
    fmt = {"f": "geojson"}

    def page(**extra):
        nonlocal fmt
        try:
            js = _q(url + "/query", **base, **fmt, **extra)
        except RuntimeError:
            if fmt["f"] != "geojson":
                raise
            fmt = {"f": "json"}                     # a server without GeoJSON output: Esri JSON, converted here
            js = _q(url + "/query", **base, **fmt, **extra)
        if fmt["f"] == "json":
            return [_esri_to_feature(f) for f in js.get("features") or []], js
        return js.get("features") or [], js

    out = []
    if (meta.get("advancedQueryCapabilities") or {}).get("supportsPagination", True):
        for _ in range(MAX_PAGES):
            try:
                f, js = page(where=where, resultOffset=len(out), resultRecordCount=mrc)
            except RuntimeError:                      # a server that fails on a full page (OWRD's large polygons)
                if mrc <= 100:
                    raise
                mrc = max(100, mrc // 8)
                continue
            out += f
            if not f or not (js.get("exceededTransferLimit") or js.get("properties", {}).get("exceededTransferLimit")
                             or len(f) >= mrc):
                return out
        raise RuntimeError(f"{url}: more than {MAX_PAGES} pages")
    ids = _q(url + "/query", where=where, returnIdsOnly="true", f="json", **box).get("objectIds") or []
    for i in range(0, len(ids), mrc):
        f, _ = page(objectIds=",".join(map(str, ids[i:i + mrc])))
        out += f
    return out


# ---------------------------------------------------------------- files
def _get(url):
    return netfetch.fetch("GET", url, headers=netfetch.UA, timeout=300).content


def _xlsx_rows(data):
    """The rows of an .xlsx workbook's first sheet as dicts keyed by its header row (no openpyxl on the build machines:
    the sheet's XML is read directly). The header is the first row with at least 3 filled cells."""
    z = zipfile.ZipFile(io.BytesIO(data))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            strings.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    sheet = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml", n))[0]
    rows = []
    for row in ET.fromstring(z.read(sheet)).iter("{%s}row" % ns["m"]):
        cells = {}
        for c in row.findall("m:c", ns):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            v = c.find("m:v", ns)
            if c.get("t") == "inlineStr":
                val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
            elif v is None:
                continue
            elif c.get("t") == "s":
                val = strings[int(v.text)]
            else:
                val = v.text
            cells[col] = val
        if cells:
            rows.append(cells)
    head = max(range(min(15, len(rows))), key=lambda i: (len(rows[i]), -i))       # (title rows sit above it)
    names = {c: re.sub(r"\s+", " ", str(v)).strip() for c, v in rows[head].items()}
    return [{names[c]: v for c, v in r.items() if c in names} for r in rows[head + 1:]]


def _kml_points(data, bbox):
    """The points of a KMZ/KML (Esri 'Layer to KML': the attributes sit in an HTML table in each description), inside
    bbox, as GeoJSON features."""
    if data[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(data))
        inner = [n for n in z.namelist() if n.lower().endswith((".kml", ".kmz", ".zip"))]
        data = z.read(inner[0])
        if data[:2] == b"PK":                                        # a KMZ inside the zip
            z = zipfile.ZipFile(io.BytesIO(data))
            data = z.read(next(n for n in z.namelist() if n.lower().endswith(".kml")))
    out = []
    w, s, e, n = bbox
    for _, el in ET.iterparse(io.BytesIO(data)):
        if not el.tag.endswith("Placemark"):
            continue
        name = desc = coords = None
        for ch in el.iter():
            t = ch.tag.rsplit("}", 1)[-1]
            if t == "name":
                name = ch.text
            elif t == "description":
                desc = ch.text or ""
            elif t == "coordinates" and coords is None:
                coords = (ch.text or "").strip().split(",")
        el.clear()
        if not coords or len(coords) < 2:
            continue
        lon, lat = float(coords[0]), float(coords[1])
        if not (w <= lon <= e and s <= lat <= n):
            continue
        props = {"kml_name": name}
        for k, v in re.findall(r"<td>([^<]*)</td>\s*<td>([^<]*)</td>", desc or ""):
            if v.strip() not in ("&lt;Null&gt;", ""):
                props[k.strip()] = v.strip().replace("&amp;", "&")
        out.append({"type": "Feature", "properties": props, "geometry": {"type": "Point", "coordinates": [lon, lat]}})
    return out


def _zip_shapes(data, bbox):
    """The features of the first shapefile of a zip inside bbox (reprojected to 4326)."""
    with tempfile.TemporaryDirectory() as d:
        zipfile.ZipFile(io.BytesIO(data)).extractall(d)
        shp = sorted(os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".shp"))[0]
        g = gpd.read_file(shp)
    if g.crs is not None:
        g = g.to_crs(4326)
    g = g[g.geometry.notna()].cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
    return json.loads(g.to_json())["features"]


def _records_to_features(rows):
    """Table rows with latitude/longitude columns as point features (rows without coordinates stay properties only)."""
    cols = {c.lower(): c for c in (rows[0] if rows else {})}
    la = next((cols[c] for c in ("latitude", "lat", "point_y", "y", "facility_latitude", "facility lat") if c in cols), None)
    lo = next((cols[c] for c in ("longitude", "long", "lon", "point_x", "x", "facility_longitude", "facility long") if c in cols), None)
    out = []
    for r in rows:
        geom = None
        try:
            if la and lo and r.get(la) not in (None, "") and r.get(lo) not in (None, ""):
                geom = {"type": "Point", "coordinates": [float(r[lo]), float(r[la])]}
        except ValueError:
            pass
        out.append({"type": "Feature", "properties": r, "geometry": geom})
    return out


def _person(column):
    return PERSON.search(re.sub(r"\W+", "_", str(column)))       # ("Permit or Registration Holder" too)


def _blank(features):
    """The person columns' values emptied before anything is saved (the last good copy included); the columns are
    dropped, and named in the catalogue, by _frame()."""
    for f in features:
        for k in f["properties"]:
            if _person(k):
                f["properties"][k] = None
    return features


def _download(url, path, tries=40, hours=3.0):
    """A large file into `path`, taken up again from where it stopped (a Range request) when the connection drops or
    goes quiet for two minutes; RuntimeError after `tries` attempts or `hours`."""
    total, stop = None, time.time() + hours * 3600
    for _ in range(tries):
        have = os.path.getsize(path) if os.path.exists(path) else 0
        if total is not None and have >= total:
            return
        try:
            h = dict(netfetch.UA, **({"Range": f"bytes={have}-"} if have else {}))
            got = netfetch.request("GET", url, headers=h, timeout=120, stream=True)
            got.raise_for_status()
            if have and got.status_code != 206:          # no ranges: from the start again
                have = 0
            total = have + int(got.headers["Content-Length"])
            with open(path, "ab" if have else "wb") as f:
                for chunk in got.iter_content(1 << 20):
                    f.write(chunk)
                    if time.time() > stop:
                        raise RuntimeError(f"{url}: not downloaded within {hours:g} h")
        except (OSError, netfetch.requests.RequestException) as e:
            print(f"download interrupted ({str(e)[:100]}): taken up again")
            netfetch.wait(30, url)
    if total is None or os.path.getsize(path) < total:
        raise RuntimeError(f"{url}: not downloaded whole after {tries} tries")


def _dri_fields(url, bbox):
    """DRI's field-scale water use of a state (Zenodo): one zip of the field polygons and a CSV of monthly evapotranspiration
    and demand per field for each water year (1.6 GB, one download to a scratch file, deleted after). The fields inside
    bbox, each with its rows of the yearly CSVs as JSON in wu_<year> (the CSVs are read in pieces, only those fields kept)."""
    saved = os.path.join(DRI_INBOX, url.rsplit("/", 1)[-1])
    if not os.path.exists(saved) and os.environ.get("RIGHTS_BIG", "") != "1":   # (never 1.6 GB inside a map build)
        raise RuntimeError(f"not read: save {url} into {DRI_INBOX} (or run with RIGHTS_BIG=1)")
    with tempfile.TemporaryDirectory(dir=os.environ.get("RIGHTS_TMP")) as d:
        p = saved
        if not os.path.exists(saved):
            p = os.path.join(d, "fields.zip")
            _download(url, p)
        z = zipfile.ZipFile(p)                            # (a download cut short has no directory: fails here)
        shp = f"/vsizip/{p}/" + next(n for n in z.namelist() if n.endswith(".shp"))
        crs = gpd.read_file(shp, rows=1).crs
        area = gpd.GeoSeries([shapely.box(*bbox)], crs=4326).to_crs(crs)
        g = gpd.read_file(shp, bbox=tuple(area.total_bounds)).to_crs(4326)
        g = g[g.intersects(shapely.box(*bbox))].reset_index(drop=True)
        feats = json.loads(g.to_json())["features"]
        by = {f["properties"]["OPENET_ID"]: f["properties"] for f in feats}
        for n in sorted(x for x in z.namelist() if x.endswith(".csv")):
            year = re.search(r"_(20\d\d)_final", n)
            year = year.group(1) if year else os.path.splitext(n)[0]
            with z.open(n) as f:
                for part in pd.read_csv(f, chunksize=20000, low_memory=False):
                    for row in json.loads(part[part.OPENET_ID.isin(by)].to_json(orient="records")):
                        by[row["OPENET_ID"]][f"wu_{year}"] = json.dumps(row)
    return feats


def get_features(r, bbox):
    """The source's features (or rows) by its method, inside the area's box."""
    m, url = r["method"], r["url"]
    if m == "arcgis":
        return fetch_layer(url, bbox, r["where"] or "1=1", is_table=r["kind"] == "table")
    if m == "socrata":                                   # one CSV request of the whole dataset (Open NY: 25,816 rows)
        df = pd.read_csv(io.BytesIO(_get(url)), dtype=str, keep_default_na=False)
        return _records_to_features(df.to_dict("records"))
    if m == "agol_csv":
        df = pd.read_csv(io.BytesIO(_get(url)), dtype=str, keep_default_na=False)
        return _records_to_features(df.to_dict("records"))
    if m == "xlsx":
        return _records_to_features(_xlsx_rows(_get(url)))
    if m == "dri_fields":
        return _dri_fields(url, bbox)
    if m == "kmz":
        return _kml_points(_get(url), bbox)
    if m == "zipshp":
        return _zip_shapes(_get(url), bbox)
    raise RuntimeError(f"method {m}?")


# ---------------------------------------------------------------- frames
def _unique(cols):
    seen, names = set(), []
    for c in cols:                                       # (a GeoPackage's names are case-insensitive)
        n = str(c)
        while n.lower() in seen:
            n += "_"
        seen.add(n.lower())
        names.append(n)
    return names


def _frame(features):
    """(frame, dropped columns): features' properties with the person columns removed; geometry in 4326 where there is any."""
    props = pd.DataFrame([f["properties"] for f in features])
    dropped = [c for c in props.columns if _person(c)]
    props = props.drop(columns=dropped)
    props.columns = _unique(props.columns)
    geoms = [shapely.geometry.shape(f["geometry"]) if f.get("geometry") else None for f in features]
    if any(g is not None for g in geoms):
        g = gpd.GeoDataFrame(props, geometry=geoms, crs=4326)
        g = g[g.geometry.notna() & ~g.geometry.is_empty].reset_index(drop=True)
        g.insert(0, "arc_id", np.arange(len(g)))
        return g, dropped
    props.insert(0, "arc_id", np.arange(len(props)))
    return props, dropped


def _clip(g, outline):
    """The features inside the outline (4326): points kept whole, lines and polygons cut at it."""
    if not len(g):
        return g
    if g.geom_type.iloc[0].endswith("Point"):
        return g[shapely.contains(outline, g.geometry.values)].reset_index(drop=True)
    g = g[g.intersects(outline)]
    c = gpd.clip(g, outline, keep_geom_type=True)
    return c[~c.geometry.is_empty].reset_index(drop=True)


def join(g, v2):
    """g (rows in 4326, arc_id) joined to NHDPlus V2 `v2` (comid, gnis_name, in a metric CRS): arc_id, comid, gnis_name,
    how, dist_m / overlap_m, share. Points: the nearest line within JOIN_M; lines and polygons: the lines overlapped by at
    least OVERLAP of their length (within LINE_BUF_M of the line, or inside the polygon)."""
    cols = ["arc_id", "comid", "gnis_name", "how", "dist_m", "overlap_m", "share"]
    if not len(g) or v2 is None or not len(v2):
        return pd.DataFrame(columns=cols)
    v2 = v2.drop_duplicates("comid").reset_index(drop=True)
    m = g.to_crs(v2.crs)
    kind = m.geom_type.iloc[0]
    rows = []
    if kind.endswith("Point"):
        j, d = v2.sindex.nearest(m.geometry.values, return_distance=True, max_distance=JOIN_M)
        for a, b, dd in zip(j[0], j[1], d):
            rows.append(dict(arc_id=int(m.arc_id.iat[a]), comid=int(v2.comid.iat[b]), gnis_name=v2.gnis_name.iat[b],
                             how="nearest", dist_m=round(float(dd), 1), overlap_m=np.nan, share=np.nan))
    else:
        geom = m.geometry.buffer(LINE_BUF_M).values if kind.endswith("LineString") else m.geometry.values
        pairs = v2.sindex.query(geom, predicate="intersects")
        ln = v2.geometry.values[pairs[1]]
        inter = shapely.length(shapely.intersection(geom[pairs[0]], ln))
        whole = shapely.length(ln)
        share = np.divide(inter, whole, out=np.zeros(len(inter)), where=whole > 0)
        for a, b, o, s in zip(pairs[0], pairs[1], inter, share):
            if s >= OVERLAP:
                rows.append(dict(arc_id=int(m.arc_id.iat[a]), comid=int(v2.comid.iat[b]), gnis_name=v2.gnis_name.iat[b],
                                 how="overlap", dist_m=np.nan, overlap_m=round(float(o), 1), share=round(float(s), 2)))
    return pd.DataFrame(rows, columns=cols)


def read(area, outline, states, out_dir, rows=None, v2=None):
    """Reads every table source for the area's states into out_dir (see the module's text). outline: the area's outline
    (a shapely geometry in 4326); v2: NHDPlus V2 lines (or None: no join). Returns the catalogue (a DataFrame)."""
    os.makedirs(out_dir, exist_ok=True)
    bbox = outline.bounds
    cat = []
    for r in sources_for(states, rows):
        line = dict(row=r["row"], slug=r["slug"], state=r["state"], name=r["name"], kind=r["kind"], method=r["method"],
                    url=r["url"], terms=r["terms"], asof=f"{dt.date.today():%Y-%m-%d}", n_box=0, n_kept=0, n_fields=0,
                    fields_dropped="", n_joined=0)
        if r["method"] == "needs_user":
            line["status"] = "needs_user: " + r["note"]
            cat.append(line)
            continue
        try:
            feats = netfetch.last_good(f"rights-{r['slug']}-{netfetch.key(*bbox)}", lambda: _blank(get_features(r, bbox)),
                                       f"rights source {r['slug']}")
            line["n_box"] = len(feats)
            if not feats:
                line["status"] = "empty (nothing in the area's box)"
                cat.append(line)
                continue
            g, dropped = _frame(feats)
            line.update(fields_dropped="|".join(dropped), n_fields=len(g.columns) - 2)
            if isinstance(g, gpd.GeoDataFrame):
                n_all = len(g)
                g = _clip(g, outline)
                line["n_kept"] = len(g)
                if not len(g):
                    line["status"] = f"empty (all {n_all} with a place, none inside the outline)"
                    if r["method"] != "arcgis":           # a whole file read: its rows are kept all the same
                        _frame(feats)[0].drop(columns="geometry").to_csv(
                            os.path.join(out_dir, r["slug"] + ".csv.gz"), index=False)
                        line["status"] = f"read (none of its {n_all} places inside the outline; rows kept)"
                    cat.append(line)
                    continue
                g.to_file(os.path.join(out_dir, r["slug"] + ".gpkg"), driver="GPKG")
                if v2 is not None:
                    j = join(g, v2)
                    j.to_csv(os.path.join(out_dir, r["slug"] + "_reaches.csv"), index=False)
                    line["n_joined"] = j.arc_id.nunique()
            else:                                         # a table with no coordinates: kept whole (statewide)
                line["n_kept"] = len(g)
                g.to_csv(os.path.join(out_dir, r["slug"] + ".csv.gz"), index=False)
            line["status"] = "read"
        except RuntimeError as e:             # netfetch.FetchError / NetworkDown with no last good copy
            line["status"] = f"failed: {str(e)[:120]}"
            print(f"rights source {r['slug']}: none ({line['status']})")
        cat.append(line)
    cat = pd.DataFrame(cat, columns=CATALOGUE_COLS)
    cat.to_csv(os.path.join(out_dir, "catalogue.csv"), index=False)
    print(f"rights ({area}): " + ", ".join(f"{r.slug} {r.n_kept}" for r in cat.itertuples()))
    return cat


def records(area4326):
    """02b_download_flow.py: the table's sources for this area (config's AREA, AREA_STATES, SHARED), clipped to the area's
    outline file where it has one, else to area4326 (the boxes), joined to the NHDPlus V2 lines 02b has just made."""
    from config import AREA, AREAS, AREA_STATES, SHARED, ROOT, CRS
    outline = area4326
    f = AREAS[AREA].get("outline")
    if isinstance(f, str) and os.path.exists(os.path.join(ROOT, f)):
        outline = gpd.read_file(os.path.join(ROOT, f)).to_crs(4326).union_all()
    p = f"{SHARED}/flow/nhdplus_v2.gpkg"
    v2 = gpd.read_file(p, columns=["comid", "gnis_name"]).to_crs(CRS) if os.path.exists(p) else None
    return read(AREA, outline, AREA_STATES, f"{SHARED}/rights", v2=v2)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("area")
    ap.add_argument("--bbox", help="w,s,e,n in degrees (the outline when there is no --outline)")
    ap.add_argument("--outline", help="a GeoJSON outline")
    ap.add_argument("--states", required=True)
    ap.add_argument("--rows", help="inventory rows to read, comma separated")
    ap.add_argument("--v2", help="nhdplus_v2.gpkg for the join")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    nc = os.path.join(os.path.dirname(os.path.abspath(a.out)), "netcache")
    os.makedirs(nc, exist_ok=True)
    netfetch._dir = lambda: nc
    ol = (gpd.read_file(a.outline).to_crs(4326).union_all() if a.outline
          else shapely.box(*map(float, a.bbox.split(","))))
    v2 = gpd.read_file(a.v2, columns=["comid", "gnis_name"]) if a.v2 and os.path.exists(a.v2) else None
    if v2 is not None and v2.crs is not None and v2.crs.is_geographic:
        v2 = v2.to_crs(v2.estimate_utm_crs())
    read(a.area, ol, a.states.split(","), a.out, rows=a.rows.split(",") if a.rows else None, v2=v2)
