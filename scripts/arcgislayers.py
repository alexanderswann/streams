"""ArcGIS layers on flow, water rights and channels, read whole and stored (2026-12-10, the agency-data inventory's gap #12).

One generic reader for the inventory's "ArcGIS layer" rows (gauge-like points, instream-flow lines, flow classes,
channel inventories, water-availability polygons ...), driven by a table, scripts/arcgis_layers.csv (a data table, no
code per layer):

  row       the inventory row (data/inventory)       slug      the stored file's name
  state     the state whose maps the layer is for (a layer is read for an area whose derive.states holds it)
  name      what the layer is                         by        who publishes it (credits.py)
  service   the ArcGIS REST service URL, layer        kind      points, lines or polygons
  fields    "all" or the fields to keep, joined by |  terms     the licence / terms found, and whether automated access is allowed

For each layer whose state an area reaches, records() pages the layer inside the area's box (the service's own
maxRecordCount per request: a few requests per layer, never one per feature), keeps ALL its attributes (columns that
hold a person's name or contact, such as an owner, are dropped), clips to the area's outline and writes

  <area>/_shared/layers/<slug>.gpkg        the features in EPSG:4326, with arc_id (the row number, for the join)
  <area>/_shared/layers/catalogue.csv      one line per layer: counts, fields kept and dropped, terms, date
  <area>/_shared/layers/<slug>_reaches.csv each feature joined to NHDPlus V2 (arc_id, comid, how, dist_m / overlap_m,
                                           share): a point to the nearest line within JOIN_M, a line or polygon to the
                                           lines it overlaps (at least OVERLAP of the line's length within LINE_BUF_M of
                                           it, or inside the polygon)

Nothing here changes a score or the map: the layers are stored along the reaches for later use. A layer that can't be
reached keeps its last good copy (netfetch.last_good); one with no copy is left out with a NOTE. The credits come from
the same table (credits.py's _arcgis_layers()).

  python3 arcgislayers.py <area> --bbox w,s,e,n --states CA,OR [--outline f.geojson] [--rows 1545,1566] [--out dir]
runs it standalone (the tests); 02b_download_flow.py calls records() for the area being built.
"""
import os, re, csv, sys, json, argparse, datetime as dt
import numpy as np, pandas as pd, geopandas as gpd, shapely, shapely.geometry
import netfetch

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "arcgis_layers.csv")
JOIN_M = 150.0         # a point is on the NHDPlus line nearest to it within this
LINE_BUF_M = 30.0      # a line feature's reach: the NHDPlus lines within this of it ...
OVERLAP = 0.5          # ... with at least this share of their length (a polygon: inside it)
MAX_PAGES = 400        # a layer needing more pages than this is not read whole (a real layer is a few)
# fields that hold a person's name or contact (water-right owners, claimants, editors): never stored
PERSON = re.compile(r"(^|_)(owners?|own_?name|owner_?name|contact\w*|applicants?|claimants?|persons?|e_?mail|phone|"
                    r"first_?name|last_?name|full_?name|created_?user|last_?edited_?user|editor|creator|"
                    r"created_?by|edited_?by|username|user_?name)(_|$)", re.I)
CATALOGUE_COLS = ["row", "slug", "state", "name", "kind", "service", "layer", "status", "n_box", "n_kept", "n_fields",
                  "fields_dropped", "copyright", "terms", "asof", "n_joined"]


def table():
    """The layer table's rows (dicts); lines starting with # are comments."""
    with open(TABLE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


def layers_for(states, rows=None):
    """The table's layers an area with these states reads (a layer whose state is none of them is catalogued only)."""
    want = {str(r) for r in rows} if rows else None
    return [r for r in table() if r["state"] in states and (want is None or r["row"] in want)]


def _ok(r):
    try:
        return r.ok and "error" not in r.json()
    except ValueError:
        return False


def _q(url, method="GET", **p):
    """One request to an ArcGIS REST endpoint (an HTTP 200 carrying an "error" counts as failed and is tried again)."""
    kw = dict(data=p) if method == "POST" else dict(params=p)
    return netfetch.fetch(method, url, headers=netfetch.UA, timeout=180, ok=_ok, **kw).json()


def _esri_to_feature(f, gt):
    """An Esri JSON feature as a GeoJSON one (when a server can't answer f=geojson)."""
    g, a = f.get("geometry") or {}, f.get("attributes") or {}
    if "x" in g:
        geom = {"type": "Point", "coordinates": [g["x"], g["y"]]}
    elif "paths" in g:
        geom = {"type": "MultiLineString", "coordinates": g["paths"]}
    elif "rings" in g:
        # rings -> polygons: a clockwise ring starts a polygon, an anticlockwise one is a hole of the last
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


def fetch_webmap(url, title):
    """(meta, [GeoJSON features in 4326]) of a feature collection embedded in a web map's item data (url:
    .../sharing/rest/content/items/<id>/data), found by its title: the publisher's layer with no service of its own."""
    js = netfetch.fetch("GET", url, headers=netfetch.UA, timeout=180, params={"f": "json"}, ok=_ok).json()
    for layer in js.get("operationalLayers", []):
        if layer.get("title") != title or "featureCollection" not in layer:
            continue
        out, meta = [], {}
        for sub in layer["featureCollection"].get("layers", []):
            meta = {"geometryType": sub.get("layerDefinition", {}).get("geometryType")}
            for f in sub.get("featureSet", {}).get("features", []):
                g = f.get("geometry") or {}
                sr = (g.get("spatialReference") or {}).get("wkid") or 102100
                gj = _esri_to_feature(f, None)
                if gj["geometry"] and sr in (102100, 3857):
                    merc = shapely.geometry.shape(gj["geometry"])
                    gj["geometry"] = shapely.geometry.mapping(gpd.GeoSeries([merc], crs=3857).to_crs(4326).iat[0])
                out.append(gj)
        return meta, out
    raise RuntimeError(f"{url}: no feature collection titled {title!r}")


def fetch_layer(url, bbox):
    """(meta, [GeoJSON features]) of every feature of a layer inside bbox (w, s, e, n in 4326), paged at the layer's own
    maxRecordCount; its objectIds in batches where the server can't page."""
    if "/sharing/rest/content/items/" in url:
        base_url, title = url.rsplit("/", 1)
        meta, feats = fetch_webmap(base_url, title)
        box_g = shapely.box(*bbox)
        return meta, [f for f in feats if f["geometry"] and box_g.intersects(shapely.geometry.shape(f["geometry"]))]
    meta = _q(url, f="json")
    mrc = int(meta.get("maxRecordCount") or 1000)
    box = dict(geometry=",".join(f"{v:.5f}" for v in bbox), geometryType="esriGeometryEnvelope", inSR=4326,
               spatialRel="esriSpatialRelIntersects")
    base = dict(outFields="*", returnGeometry="true", outSR=4326, **box)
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
            return [_esri_to_feature(f, meta.get("geometryType")) for f in js.get("features") or []], js
        return js.get("features") or [], js

    out = []
    paging = (meta.get("advancedQueryCapabilities") or {}).get("supportsPagination", True)
    if paging:
        for i in range(MAX_PAGES):
            f, js = page(where="1=1", resultOffset=len(out), resultRecordCount=mrc)
            out += f
            if not f or not (js.get("exceededTransferLimit") or js.get("properties", {}).get("exceededTransferLimit")
                             or len(f) >= mrc):
                return meta, out
        raise RuntimeError(f"{url}: more than {MAX_PAGES} pages")
    ids = _q(url + "/query", where="1=1", returnIdsOnly="true", f="json", **box).get("objectIds") or []
    for i in range(0, len(ids), mrc):
        f, _ = page(objectIds=",".join(map(str, ids[i:i + mrc])))
        out += f
    return meta, out


def _gdf(features, keep):
    """The features as a frame in 4326: person fields dropped, `keep` ('all' or a | list) applied, columns made unique."""
    g = gpd.GeoDataFrame.from_features(features, crs=4326)
    g = g[g.geometry.notna() & ~g.geometry.is_empty].reset_index(drop=True)
    cols = [c for c in g.columns if c != "geometry"]
    dropped = [c for c in cols if PERSON.search(c)]
    if keep and keep != "all":
        want = {k.strip().lower() for k in keep.split("|")}
        dropped += [c for c in cols if c.lower() not in want and c not in dropped]
        dropped = [c for c in dropped if PERSON.search(c) or c.lower() not in want]
    g = g.drop(columns=dropped)
    seen, names = set(), []                              # (a GeoPackage's names are case-insensitive)
    for c in g.columns:
        n = c
        while n.lower() in seen:
            n += "_"
        seen.add(n.lower())
        names.append(n)
    g.columns = names
    g.insert(0, "arc_id", np.arange(len(g)))
    return g, dropped


def _clip(g, outline):
    """The features inside the outline (4326): points kept whole, lines and polygons cut at it."""
    if not len(g):
        return g
    kind = g.geom_type.iloc[0]
    if kind.endswith("Point"):
        return g[shapely.contains(outline, g.geometry.values)].reset_index(drop=True)
    outline = shapely.make_valid(outline)          # an outline with a self-touch (or_cascades') breaks the cut
    g = g.copy()
    g["geometry"] = shapely.make_valid(g.geometry.values)   # so does an invalid feature polygon
    g = g[g.intersects(outline)]
    c = gpd.clip(g, outline, keep_geom_type=True)
    return c[~c.geometry.is_empty].reset_index(drop=True)


def join(g, v2):
    """g (a layer in 4326, arc_id) joined to NHDPlus V2 `v2` (comid, gnis_name, in a metric CRS): DataFrame arc_id,
    comid, gnis_name, how, dist_m / overlap_m, share. Points: the nearest line within JOIN_M; lines and polygons: the
    lines overlapped by at least OVERLAP of their length (within LINE_BUF_M of the line, or inside the polygon)."""
    if not len(g) or v2 is None or not len(v2):
        return pd.DataFrame(columns=["arc_id", "comid", "gnis_name", "how", "dist_m", "overlap_m", "share"])
    v2 = v2.drop_duplicates("comid").reset_index(drop=True)
    m = g.to_crs(v2.crs)
    kind = m.geom_type.iloc[0]
    rows = []
    if kind.endswith("Point"):
        i, j, d = None, None, None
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
    return pd.DataFrame(rows, columns=["arc_id", "comid", "gnis_name", "how", "dist_m", "overlap_m", "share"])


def read(area, outline, states, out_dir, rows=None, v2=None):
    """Reads every table layer for the area's states into out_dir (see the module's text). outline: the area's outline
    (a shapely geometry in 4326); v2: NHDPlus V2 lines (or None: no join). Returns the catalogue (a DataFrame)."""
    os.makedirs(out_dir, exist_ok=True)
    bbox = outline.bounds
    cat = []
    for r in layers_for(states, rows):
        url = f"{r['service'].rstrip('/')}/{r['layer']}"
        line = dict(row=r["row"], slug=r["slug"], state=r["state"], name=r["name"], kind=r["kind"], service=r["service"],
                    layer=r["layer"], terms=r["terms"], asof=f"{dt.date.today():%Y-%m-%d}", n_box=0, n_kept=0, n_fields=0,
                    fields_dropped="", copyright="", n_joined=0)
        try:
            meta, feats = netfetch.last_good(f"arcgis-{r['slug']}-{netfetch.key(*bbox)}", lambda: fetch_layer(url, bbox),
                                             f"ArcGIS layer {r['slug']}")
            meta = meta or {}
            line.update(n_box=len(feats), copyright=(meta.get("copyrightText") or "")[:200].replace("\n", " "))
            if meta.get("geometryType") and not str(meta["geometryType"]).lower().endswith(
                    {"points": "point", "lines": "polyline", "polygons": "polygon"}[r["kind"]]):
                print(f"NOTE {r['slug']}: table says {r['kind']}, layer is {meta['geometryType']}")
            if not feats:
                line["status"] = "empty (no features in the area's box)"
                cat.append(line)
                continue
            g, dropped = _gdf(feats, r["fields"])
            n_all = len(g)
            g = _clip(g, outline)
            line.update(n_kept=len(g), n_fields=len(g.columns) - 2, fields_dropped="|".join(dropped))
            if not len(g):
                line["status"] = f"empty (all {n_all} inside the box, none inside the outline)"
                cat.append(line)
                continue
            g.to_file(os.path.join(out_dir, r["slug"] + ".gpkg"), driver="GPKG")
            line["status"] = "read"
            if v2 is not None:
                j = join(g, v2)
                j.to_csv(os.path.join(out_dir, r["slug"] + "_reaches.csv"), index=False)
                line["n_joined"] = j.arc_id.nunique()
        except RuntimeError as e:             # netfetch.FetchError / NetworkDown with no last good copy
            line["status"] = f"failed: {str(e)[:120]}"
            print(f"ArcGIS layer {r['slug']}: none ({line['status']})")
        cat.append(line)
    cat = pd.DataFrame(cat, columns=CATALOGUE_COLS)
    cat.to_csv(os.path.join(out_dir, "catalogue.csv"), index=False)
    print(f"ArcGIS layers ({area}): " + ", ".join(f"{r.slug} {r.n_kept}" for r in cat.itertuples()))
    return cat


def records(area4326):
    """02b_download_flow.py: the table's layers for this area (config's AREA, AREA_STATES, SHARED), clipped to the area's
    outline file where it has one, else to area4326 (the boxes), joined to the NHDPlus V2 lines 02b has just made."""
    from config import AREA, AREAS, AREA_STATES, SHARED, ROOT, CRS
    outline = area4326
    f = AREAS[AREA].get("outline")
    if isinstance(f, str) and os.path.exists(os.path.join(ROOT, f)):
        outline = gpd.read_file(os.path.join(ROOT, f)).to_crs(4326).union_all()
    p = f"{SHARED}/flow/nhdplus_v2.gpkg"
    v2 = gpd.read_file(p, columns=["comid", "gnis_name"]).to_crs(CRS) if os.path.exists(p) else None
    import flowfiles                  # the same gap's sources published as files (BPA)
    flowfiles.records(AREA, outline, AREA_STATES, SHARED, v2)
    return read(AREA, outline, AREA_STATES, f"{SHARED}/layers", v2=v2)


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
    nc = os.path.join(os.path.dirname(os.path.abspath(a.out)), "netcache")      # (no config here: copies beside the layers)
    os.makedirs(nc, exist_ok=True)
    netfetch._dir = lambda: nc
    ol = (gpd.read_file(a.outline).to_crs(4326).union_all() if a.outline
          else shapely.box(*map(float, a.bbox.split(","))))
    v2 = gpd.read_file(a.v2, columns=["comid", "gnis_name"]) if a.v2 and os.path.exists(a.v2) else None
    read(a.area, ol, a.states.split(","), a.out, rows=a.rows.split(",") if a.rows else None, v2=v2)
