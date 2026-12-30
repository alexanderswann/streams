"""Shared helpers for the map layer downloads (02e_access.py; 02d_trails.py has its own copies): Overpass and ArcGIS
queries, a relief test, and matching OSM lines to official lines."""
import functools
import os, re, time, requests, numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from scipy.ndimage import maximum_filter, minimum_filter
from config import EPSG, raw_dir
import netfetch

UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}


def overpass(q):
    """An Overpass query's elements: the public mirrors in turn for up to ~25 min; an answer the server cut short
    (a timed-out query) is not taken (netfetch.overpass)."""
    return netfetch.overpass(q)


def valid_polygons(g):
    """g with its invalid polygons made valid, every other row as it came. The agencies' layers hold some (CDFW's Wild
    Trout Water "Fall River Complex": nested shells, which stopped 11_context.py's overlays on the shasta_lassen map,
    2026-12-02: "TopologyException: side location conflict"). The "structure" repair reads a shell inside another
    as their union and drops what collapses to lines, so a polygon stays a polygon covering the area its rings drew.
    Used where the ArcGIS layers are read: esri() here, 11_context.py's esri() and troutdata.fetch()."""
    if not len(g):
        return g
    bad = (g.geom_type.isin(["Polygon", "MultiPolygon"]) & ~g.is_valid).to_numpy()
    if bad.any():
        g = g.copy()
        g.loc[bad, "geometry"] = shapely.make_valid(g.geometry.values[bad], method="structure", keep_collapsed=False)
    return g


@functools.lru_cache(maxsize=None)
def _emptied(url):
    """Whether the layer has no feature at all, anywhere: its agency has emptied it (or is filling it again). False
    where the count can't be read. Asked once a run, and only of a layer that answered with nothing."""
    try:
        return netfetch.get(f"{url}/query", headers=UA, timeout=60, params=dict(where="1=1", returnCountOnly="true", f="json")).json().get("count") == 0
    except Exception:                  # noqa: BLE001 (refused, down, no such answer: nothing is known)
        return False


def _around(ask, off, n, url, most=5):
    """The n features from off of a layer whose server answers any page with one of them in it with an error: asked for in
    ever smaller pages, down to the record it can't write out, which is left out and said (2026-12-30: one road of 6 feet
    among the Pennsylvania Game Commission's 3,924 closed ones, and the whole layer was missing on Central PA).
    -> (features, where to go on), or None: more than `most` such records, or a server that answers nothing."""
    feats, bad, at, end, size = [], [], off, off + n, max(n // 2, 1)
    while at < end:
        try:
            js = ask(at, size)
        except (requests.RequestException, ValueError):
            js = {}
        if "features" in js:
            batch = js["features"]
            feats += batch
            if not netfetch.more(js, len(batch), size):
                at = max(end, at + len(batch))          # (the last of them: the next page is empty, and ends the layer)
                break
            at, size = at + len(batch), min(size * 2, max(end - at - len(batch), 1))
        elif size > 1:
            size //= 2
        else:
            bad.append(at)
            at += 1
            if len(bad) > most:
                return None
        netfetch.wait(1, url)
    if bad:
        netfetch.note(f"{re.sub(r'.*/services/', '', url)}: its server fails on {len(bad)} of its records (number "
                      f"{', '.join(str(b + 1) for b in bad)}): left out, the others are read")
    return feats, at


def _lines(js):
    """An answer in Esri's JSON (f=json) with its lines as GeoJSON features; anything else in it, an error too, as it came."""
    if "features" not in js:
        return js
    geom = lambda g: {"type": "MultiLineString", "coordinates": [[p[:2] for p in q] for q in g["paths"] if len(q) > 1]} if g and g.get("paths") else None
    return {**js, "features": [{"type": "Feature", "properties": f.get("attributes") or {}, "geometry": geom(f.get("geometry"))} for f in js["features"]]}


def esri(url, bbox, fields, where="1=1", file_as=None, pause=0, may_empty=False, ua=None, fmt="geojson"):
    """All features of an ArcGIS layer in a lon/lat box (EPSG:4326 out), paging through the server's record limit.
    A layer that can't be read is its last good copy (netfetch.py: a dated NOTE); one never read stops the step.
    The copy is kept under the box asked for. A box that moves with the data (05d_lakes.py asks PAD-US over the lakes'
    own extent, which a lake changed at the edge moves) gives `file_as`, a name of its own: the copy is kept under
    that name with its box, and offline a copy fetched for another box is cut to this one (the features that meet it,
    as the server answers), with a NOTE when it doesn't cover all of it. `pause`: seconds between pages (the agency
    barrier and waterfall layers are read 1 s apart, the overview's rule of 2026-12-10 for shared public services).
    A layer emptied at its source is a failure too, not a box with nothing in it (2026-12-29: the Park Service's
    points of interest, 0 in the whole country); `may_empty` for a list of what holds now, as closures, which may be.
    fmt "json": a layer of lines whose server fails on every GeoJSON question (Vermont's roads, 2026-12-30), read in Esri's own form."""
    def fetch():
        feats, off, page, short = [], 0, 1000, False

        def ask(at, n):
            r = netfetch.get(f"{url}/query", headers=ua or UA, timeout=300, params=dict(
                where=where, geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope", inSR=4326,
                spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=4326, f=fmt,
                resultOffset=at, resultRecordCount=n))
            return r.json() if fmt == "geojson" else _lines(r.json())
        while True:
            js = {}
            for attempt in range(4):
                try:
                    js = ask(off, page)
                    if "features" in js:
                        break
                except (requests.RequestException, ValueError):
                    js = {}
                page = max(page // 4, 25)       # a page too big for the server (an error page or a time-out) is asked
                if attempt < 3:                 # for again smaller: DCNR's lake depth bands, 979 polygons of ~85 KB
                    netfetch.wait(10 * (attempt + 1), url)    # each, fail 1,000 at a time and answer 200 (2026-12-03)
            if "features" not in js:    # a server that is down is not a layer with nothing in the box: stop, don't return less
                got = _around(ask, off, page, url) if "error" in js else None
                if got is None:
                    raise netfetch.FetchError(f"{url}: no usable answer after 4 tries ({str(js)[:200]})")   # a network failure (netretry.sh)
                feats += [f for f in got[0] if f.get("geometry")]
                off, page, short = got[1], 250, True
                continue
            batch = js["features"]
            feats += [f for f in batch if f.get("geometry")]
            if not netfetch.more(js, len(batch), page):
                break
            short = short or len(batch) < page
            off += len(batch)
            if pause:
                netfetch.wait(pause, url)
        if not feats and not may_empty and _emptied(url):
            raise netfetch.FetchError(f"{url}: emptied at its source, it holds no feature anywhere now")
        return netfetch.once(feats) if short else feats
    what, bb = re.sub(r".*/services/|/(?:Feature|Map)Server", "", url), [float(v) for v in bbox]
    exact = f"esri-{netfetch.key(url, bb, fields, where)}"
    if file_as is None:
        feats = netfetch.last_good(exact, fetch, what)
    else:          # (a copy kept before 2026-11-23 is under the exact box's name: a list of features)
        got = netfetch.last_good(f"esri-{netfetch.key(url, fields, where, file_as)}",
                                 lambda: dict(bbox=bb, features=fetch()), what, also=[exact])
        feats = got if isinstance(got, list) else got["features"]
        if isinstance(got, dict) and got["bbox"] != bb:
            env = shapely.box(*bb)
            feats = [f for f in feats if shapely.geometry.shape(f["geometry"]).intersects(env)]
            if not shapely.box(*got["bbox"]).covers(env):
                netfetch.note(f"{what}: its last good copy was fetched for a smaller box; what lies outside it is missing")
    g = valid_polygons(gpd.GeoDataFrame.from_features(feats, crs=4326)) if feats else gpd.GeoDataFrame(geometry=[], crs=4326)
    # the fields named as they were asked for: a server that changes a field's case (the Forest Service's wilderness
    # layer began answering "wildernessname" for WILDERNESSNAME, 2026-12-17) would otherwise give a second column that a
    # GeoPackage, whose field names ignore case, can't hold beside the first (shasta_lassen's 02d_trails stopped on it)
    asked = {f.strip().lower(): f.strip() for f in str(fields).split(",") if f.strip() and f.strip() != "*"}
    return g.rename(columns={c: asked[c.lower()] for c in g.columns
                             if c != "geometry" and c.lower() in asked and c != asked[c.lower()]})


EXTENT_TOL_DEG = 1e-7       # 0.4 in: a box reprojected to degrees on another machine differs in a last digit


def covers(ext, env, tol=EXTENT_TOL_DEG):
    """A saved copy's box [w, s, e, n] holds this box (degrees), give or take tol: the same box reprojected on the
    Linux build machine and on the Mac differs in a last digit, and a copy made on one is still the copy for the other
    (2026-12-02: the Mac's offline rebuild of the laptop's s_sierra_test refetched wilderness.gpkg, and stopped)."""
    return (ext[0] <= env[0] + tol and ext[1] <= env[1] + tol and ext[2] >= env[2] - tol and ext[3] >= env[3] - tol)


def wilderness_path():
    """The Forest Service's wilderness areas over all study areas (data/raw/<area>/_shared/wilderness.gpkg, the area's UTM CRS),
    downloaded when missing or when the study areas have outgrown the box it was downloaded for. Shared by
    02d_trails.py, 02e_access.py, 08_hike.py and 11_context.py, so whichever runs first fetches it.
    In the Adirondacks (source nys_forest_preserve) the state's Forest Preserve units classed Wilderness, Primitive or
    Canoe Area are added (NYSDEC's lands layer): the State Land Master Plan keeps bicycles out of them as out of a
    federal wilderness, which is what the layer stands for in these scripts.
    The other agencies' wilderness (National Park Service, BLM, Fish and Wildlife Service: Sequoia-Kings Canyon, Lassen,
    Shenandoah, California's BLM wildernesses) comes from the national wilderness layer (wilderness.net's, 2026-12-10,
    inventory row 545): bicycles are kept out of every federal wilderness, not only the Forest Service's. The extent
    file carries a version, so a copy made before the other agencies were added is fetched again once."""
    import json
    from config import REGIONS, CRS, SHARED, has
    path = f"{SHARED}/wilderness.gpkg"
    b = np.array([v["bbox"] for v in REGIONS.values()])
    env = gpd.GeoSeries([shapely.box(b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max())],
                        crs=CRS).to_crs(4326).total_bounds
    ext_path = path + ".extent.json"   # the box it was downloaded for
    ext = json.load(open(ext_path)) if os.path.exists(ext_path) else None
    VER = 2                            # 2: with the NPS, BLM and FWS wilderness (2026-12-10)
    if isinstance(ext, dict):
        ext, ver = ext.get("box"), ext.get("v", 1)
    else:
        ver = 1
    if not os.path.exists(path) or ext is None or ver < VER or not covers(ext, env):
        # through esri(): an answer without "features" (an error body sent as HTTP 200: the laptop's n_georgia build
        # stopped on one, 2026-12-03, KeyError 'features') is a failure, retried, then the last good copy with a NOTE
        w = esri("https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_Wilderness_01/MapServer/0", env,
                 "WILDERNESSNAME").to_crs(CRS)
        if has("nys_forest_preserve"):
            ny = esri("https://services6.arcgis.com/DZHaqZm9cxOD4CWM/ArcGIS/rest/services/NYS_DEC_Lands/FeatureServer/0",
                      env, "FACILITY,CLASS", where="CLASS IN ('WILDERNESS','PRIMITIVE','CANOE AREA')")
            if len(ny):
                ny = ny.to_crs(CRS)
                ny["geometry"] = shapely.make_valid(ny.geometry.values)
                ny = ny.dissolve(by="FACILITY", as_index=False)
                ny = gpd.GeoDataFrame(dict(WILDERNESSNAME=ny.FACILITY.str.replace("Primtive", "Primitive")),
                                      geometry=ny.geometry.values, crs=CRS)
                w = gpd.GeoDataFrame(pd.concat([w, ny], ignore_index=True), crs=CRS)
        o = esri("https://services1.arcgis.com/ERdCHt0sNM6dENSD/arcgis/rest/services/Wilderness_Areas_in_the_United_States/FeatureServer/0",
                 env, "NAME,Agency", where="Agency IN ('NPS','BLM','FWS')")
        if len(o):
            o = o.to_crs(CRS)
            o = gpd.GeoDataFrame(dict(WILDERNESSNAME=o.NAME), geometry=shapely.make_valid(o.geometry.values), crs=CRS)
            w = gpd.GeoDataFrame(pd.concat([w, o], ignore_index=True), crs=CRS)
        w.to_file(path + ".tmp.gpkg", driver="GPKG")
        os.replace(path + ".tmp.gpkg", path)
        json.dump(dict(box=[float(v) for v in env], v=VER), open(ext_path, "w"))
    return path


def relief_at(points_utm, regions, root, radius_cells=10, block=5):
    """Relief (max - min elevation) within ~1 km of each point, from 50 m blocks of every region's DEM; NaN outside."""
    out = np.full(len(points_utm), np.nan)
    x, y = points_utm.x.values, points_utm.y.values
    for key in regions:
        p = f"{raw_dir(key)}/dem_10m.tif"
        if not os.path.exists(p):
            continue
        with rasterio.open(p) as src:
            z, T = src.read(1).astype("float32"), src.transform
        z[z < -100] = np.nan
        h, w = z.shape[0] // block * block, z.shape[1] // block * block
        blk = z[:h, :w].reshape(h // block, block, w // block, block)
        hi = maximum_filter(np.nan_to_num(np.nanmax(blk, axis=(1, 3)), nan=-1e4), size=2 * radius_cells + 1)
        lo = minimum_filter(np.nan_to_num(np.nanmin(blk, axis=(1, 3)), nan=1e4), size=2 * radius_cells + 1)
        rel = hi - lo
        cols, rows = ~T * (x, y)
        rows, cols = (rows // block).astype(int), (cols // block).astype(int)
        inside = (rows >= 0) & (rows < rel.shape[0]) & (cols >= 0) & (cols < rel.shape[1]) & np.isnan(out)
        out[inside] = rel[rows[inside], cols[inside]]
    return out


def follow(lines, ref, match_m=25, share_min=0.6, step=25):
    """For each line (projected), the index of the ref line it mostly follows (within match_m over share_min of its
    length), else -1. Uses points every `step` m along each line."""
    if not len(ref) or not len(lines):
        return np.full(len(lines), -1)
    tree = shapely.STRtree(ref.geometry.values)
    pts, owner = [], []
    for i, ln in enumerate(lines.geometry.values):
        n = max(2, int(ln.length // step) + 1)
        pts.append(shapely.line_interpolate_point(ln, np.linspace(0, ln.length, n)))
        owner.append(np.full(n, i))
    pts, owner = np.concatenate(pts), np.concatenate(owner)
    hit_pt, hit_ref = tree.query_nearest(pts, max_distance=match_m, all_matches=False)
    share = np.bincount(owner[hit_pt], minlength=len(lines)) / np.bincount(owner, minlength=len(lines))
    best = np.full(len(lines), -1)
    if len(hit_pt):
        pairs = pd.DataFrame({"line": owner[hit_pt], "ref": hit_ref})
        top = pairs.groupby(["line", "ref"]).size().reset_index().sort_values(0).drop_duplicates("line", keep="last")
        best[top.line.values] = top.ref.values
    best[share < share_min] = -1
    return best
