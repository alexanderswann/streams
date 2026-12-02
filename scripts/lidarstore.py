"""3DEP lidar (bare earth) at 2 m, kept one file per lidar tile, for 05e_trace_lines.py.

The store (LIDAR_STORE, by default /Volumes/Extreme/Claude/Fishing/downloads/lidar_tiles_2m, on the external drive) holds,
for each 1 m DEM tile of USGS's that a build needed, one GeoTIFF of the tile's own 2 m overview (the mean of each 2 x 2
block of cells: the same lines as 1 m at a quarter of the download; lidar-lines report §3), in the tile's own CRS. Only
the 512 x 512 blocks (1 km) some creek's corridor touches are downloaded, each once: the others stay empty in the file
(a sparse GeoTIFF: no bytes on disk). A tile file is written whole to a temporary name and renamed, so a build that stops
or a second build at the same time never leaves a broken tile; the blocks it holds are listed in its BLOCKS tag.

Until 2026-12-01 the prototype kept each reach's window as its own small file: on the exFAT drive each took a whole
1 MB cluster, so 1-2 GB of lidar a map took 55-79 GB of the drive.

  plan(cat, crs, windows)      -> {url: set of (bx, by)}: the blocks the windows (x0, y0, x1, y1 in crs) need, from the
                                  newest survey covering each window's centre (and the next one where its tiles leave
                                  part of the window uncovered)
  fetch(url, blocks)           -> download the missing blocks into the tile's file
  Lidar(cat, crs).read(bounds, geom) -> (array on the 1 m grid of crs, NaN for no data, transform, work unit), read only
                                  from the store (never the network)
"""
import os, json, time, threading
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "4")
os.environ.setdefault("GDAL_HTTP_MULTIRANGE", "YES")
os.environ.setdefault("GDAL_HTTP_MERGE_CONSECUTIVE_RANGES", "YES")
os.environ.setdefault("VSI_CACHE", "FALSE")
import numpy as np, rasterio, shapely
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import Window
from rasterio import features
from shapely.geometry import box

NODATA = -9999.0
BLOCK = 512
STORE = os.environ.get("LIDAR_STORE", "/Volumes/Extreme/Claude/Fishing/downloads/lidar_tiles_2m")
MIN_FREE_GB = 22         # stop downloading when the store's drive (or the main disk) would fall under this


def store_ok():
    """The store's folder, made if its drive is there; None when the drive is gone (unplugged): then nothing is
    written anywhere else."""
    if os.path.isdir(STORE):
        return STORE
    parent = os.path.dirname(STORE)
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    if parent in ("", "/", "/Volumes"):          # the drive itself is gone: never make its path on the main disk
        return None
    os.makedirs(STORE, exist_ok=True)
    return STORE


def free_gb():
    import shutil
    out = []
    for p in (STORE, "/"):
        try:
            out.append(shutil.disk_usage(p).free / 1e9)
        except OSError:
            pass
    return min(out) if out else 0.0


def path_of(url):
    proj = url.split("/1m/Projects/")[1].split("/")[0] if "/1m/Projects/" in url else "other"
    return f"{STORE}/{proj}/{os.path.basename(url)}"


def held(url):
    """The blocks the tile's file holds."""
    p = path_of(url)
    if not os.path.exists(p):
        return set()
    try:
        with rasterio.open(p) as s:
            return {tuple(map(int, b.split("_"))) for b in s.tags().get("BLOCKS", "").split(",") if b}
    except rasterio.errors.RasterioIOError:
        return set()


_meta = {}
_meta_lock = threading.Lock()


def _remote_meta(url):
    """(crs, transform, width, height, nodata) of the tile's 2 m overview (read from its header once)."""
    with _meta_lock:
        if url in _meta:
            return _meta[url]
    with rasterio.open("/vsicurl/" + url, overview_level=0) as s:
        m = (s.crs, s.transform, s.width, s.height, s.nodata)
    with _meta_lock:
        _meta[url] = m
    return m


def tile_meta(url, tile_bounds_crs=None):
    """The 2 m grid of a tile: from its file when held, else from USGS's header (one small read)."""
    p = path_of(url)
    if os.path.exists(p):
        with rasterio.open(p) as s:
            return s.crs, s.transform, s.width, s.height, s.nodata
    return _remote_meta(url)


def blocks_for(meta, bounds_src, pad=8.0):
    """The blocks of a tile's 2 m grid that a window (in the tile's CRS) touches, with pad m around it."""
    crs, T, W, H, _ = meta
    x0, y0, x1, y1 = bounds_src
    c0, r0 = ~T * (x0 - pad, y1 + pad)
    c1, r1 = ~T * (x1 + pad, y0 - pad)
    c0, c1 = max(0, int(np.floor(min(c0, c1)))), min(W - 1, int(np.floor(max(c0, c1))))
    r0, r1 = max(0, int(np.floor(min(r0, r1)))), min(H - 1, int(np.floor(max(r0, r1))))
    if c1 < c0 or r1 < r0:
        return set()
    return {(bx, by) for bx in range(c0 // BLOCK, c1 // BLOCK + 1) for by in range(r0 // BLOCK, r1 // BLOCK + 1)}


def surveys_for(cat_tiles, cat_units, bx):
    """[(work unit row, tiles)] covering a window's centre, newest first: the first, and the next ones while the
    tiles so far leave part of the window uncovered (as Lidar.read tries them)."""
    c = bx.centroid
    out, cover = [], None
    for _, u in cat_units[cat_units.intersects(c)].iterrows():
        t = cat_tiles[(cat_tiles["project"] == u["tiles_as"]) & cat_tiles.intersects(bx)]
        if not len(t):
            continue
        out.append((u, t))
        g = shapely.union_all(t.geometry.values)
        cover = g if cover is None else cover.union(g)
        if cover.buffer(1e-6).contains(bx):
            break
    return out


def plan(cat, crs, windows):
    """{url: blocks} the windows need (windows: (x0, y0, x1, y1) in crs)."""
    from rasterio.warp import transform_bounds
    tiles = cat.tiles.to_crs(crs)
    units = cat.units.to_crs(crs)
    units = units[units.tiles_as.isin(set(tiles["project"]))].reset_index(drop=True)
    need = {}
    for w in windows:
        bx = box(*w)
        for u, t in surveys_for(tiles, units, bx):
            for url in t.url:
                try:
                    meta = tile_meta(url)
                except rasterio.errors.RasterioIOError:
                    continue                                    # header not readable now (offline): nothing planned
                sb = transform_bounds(rasterio.crs.CRS.from_epsg(crs), meta[0], *w) if meta[0] != \
                    rasterio.crs.CRS.from_epsg(crs) else w
                need.setdefault(url, set()).update(blocks_for(meta, sb))
    return need


def fetch(url, blocks):
    """Download the blocks the tile's file doesn't hold yet and write the file anew (temporary name, then renamed).
    Returns the number of blocks downloaded."""
    have = held(url)
    miss = sorted(set(blocks) - have)
    if not miss:
        return 0
    p = path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    got = {}
    with rasterio.open("/vsicurl/" + url, overview_level=0) as s:
        crs, T, W, H, nd = s.crs, s.transform, s.width, s.height, s.nodata
        for bx_, by_ in miss:
            win = Window(bx_ * BLOCK, by_ * BLOCK, min(BLOCK, W - bx_ * BLOCK), min(BLOCK, H - by_ * BLOCK))
            a = s.read(1, window=win).astype(np.float32)
            bad = (a < -1000) | ((a == nd) if nd is not None else False)
            a = np.round(a, 2)                     # cm: the trace's own precision, and it packs better
            a[bad] = NODATA
            got[(bx_, by_)] = a
    prof = dict(driver="GTiff", dtype="float32", count=1, width=W, height=H, crs=crs, transform=T, nodata=NODATA,
                tiled=True, blockxsize=BLOCK, blockysize=BLOCK, compress="deflate", predictor=3, zlevel=6,
                sparse_ok=True, bigtiff="IF_SAFER")
    tmp = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp.tif"
    with rasterio.open(tmp, "w", **prof) as d:
        if have:
            with rasterio.open(p) as old:
                for bx_, by_ in sorted(have):
                    win = Window(bx_ * BLOCK, by_ * BLOCK, min(BLOCK, W - bx_ * BLOCK), min(BLOCK, H - by_ * BLOCK))
                    d.write(old.read(1, window=win), 1, window=win)
        for (bx_, by_), a in got.items():
            win = Window(bx_ * BLOCK, by_ * BLOCK, a.shape[1], a.shape[0])
            d.write(a, 1, window=win)
        d.update_tags(BLOCKS=",".join(f"{x}_{y}" for x, y in sorted(have | set(got))), SOURCE=url,
                      MADE=time.strftime("%Y-%m-%d %H:%M"))
    os.replace(tmp, p)
    return len(got)


class Lidar:
    """Windows on the area's 1 m grid, read only from the store: a block not held reads as no data."""

    def __init__(self, cat, crs):
        self.crs = rasterio.crs.CRS.from_epsg(crs)
        self.tiles = cat.tiles.to_crs(crs)
        self.units = cat.units.to_crs(crs)
        self.units = self.units[self.units.tiles_as.isin(set(self.tiles["project"]))].reset_index(drop=True)
        self._open = {}

    def _ds(self, url):
        if url not in self._open:
            p = path_of(url)
            self._open[url] = rasterio.open(p) if os.path.exists(p) else None
        return self._open[url]

    def _read_tile(self, url, x0, y0, x1, y1):
        """The tile's part of a window, on the 1 m grid (each 2 m cell repeated 2 x 2)."""
        X0, Y1 = np.floor(x0 / 2) * 2, np.ceil(y1 / 2) * 2
        X1, Y0 = np.ceil(x1 / 2) * 2, np.floor(y0 / 2) * 2
        b = self._read_2m(url, X0, Y0, X1, Y1)
        a = np.repeat(np.repeat(b, 2, axis=0), 2, axis=1)
        r0, c0 = int(Y1 - y1), int(x0 - X0)
        return a[r0:r0 + int(y1 - y0), c0:c0 + int(x1 - x0)].copy()

    def _read_2m(self, url, x0, y0, x1, y1, res=2):
        H, W = int(round((y1 - y0) / res)), int(round((x1 - x0) / res))
        a = np.full((H, W), np.nan, np.float32)
        src = self._ds(url)
        if src is None:
            return a
        if src.crs != self.crs:
            # a tile in another UTM zone: its window read and reprojected onto this area's grid
            from rasterio.warp import reproject, transform_bounds
            sb = transform_bounds(self.crs, src.crs, x0, y0, x1, y1)
            l, b, r, t = src.bounds
            sx0, sy0, sx1, sy1 = max(sb[0] - 8, l), max(sb[1] - 8, b), min(sb[2] + 8, r), min(sb[3] + 8, t)
            if sx1 - sx0 < 2 * res or sy1 - sy0 < 2 * res:
                return a
            win = rasterio.windows.from_bounds(sx0, sy0, sx1, sy1, src.transform).round_offsets().round_lengths()
            arr = src.read(1, window=win).astype(np.float32)
            arr[arr < -1000] = NODATA
            dst = np.full((H, W), NODATA, np.float32)
            reproject(arr, dst, src_transform=src.window_transform(win), src_crs=src.crs,
                      dst_transform=from_origin(x0, y1, res, res), dst_crs=self.crs, resampling=Resampling.bilinear,
                      src_nodata=NODATA, dst_nodata=NODATA)
            dst[dst == NODATA] = np.nan
            return dst
        l, b, r, t = src.bounds
        ix0, iy0, ix1, iy1 = max(x0, l), max(y0, b), min(x1, r), min(y1, t)
        ix0, iy1 = np.ceil(ix0 / res) * res, np.floor(iy1 / res) * res
        ix1, iy0 = np.floor(ix1 / res) * res, np.ceil(iy0 / res) * res
        if ix1 - ix0 < res or iy1 - iy0 < res:
            return a
        win = rasterio.windows.from_bounds(ix0, iy0, ix1, iy1, src.transform)
        h_, w_ = int(round((iy1 - iy0) / res)), int(round((ix1 - ix0) / res))
        part = src.read(1, window=win, out_shape=(h_, w_), resampling=Resampling.bilinear).astype(np.float32)
        r0, c0 = int(round((y1 - iy1) / res)), int(round((ix0 - x0) / res))
        a[r0:r0 + h_, c0:c0 + w_] = part[:H - r0, :W - c0]
        a[(a < -1000) | (a == NODATA)] = np.nan
        return a

    def read(self, bounds, geom=None, max_gap=0.02):
        """(array, transform, work unit) from the newest survey whose tiles cover the window's centre and that has
        no gap over max_gap inside geom; (None, transform, None) when none has."""
        x0, y0, x1, y1 = (float(np.floor(bounds[0])), float(np.floor(bounds[1])),
                          float(np.ceil(bounds[2])), float(np.ceil(bounds[3])))
        T = from_origin(x0, y1, 1.0, 1.0)
        bx = box(x0, y0, x1, y1)
        m = None
        if geom is not None:
            m = features.geometry_mask([geom], out_shape=(int(y1 - y0), int(x1 - x0)), transform=T, invert=True)
        for _, u in self.units[self.units.intersects(bx.centroid)].iterrows():
            t = self.tiles[(self.tiles["project"] == u["tiles_as"]) & self.tiles.intersects(bx)]
            if not len(t):
                continue
            a = None
            for url in t.url:
                part = self._read_tile(url, x0, y0, x1, y1)
                a = part if a is None else np.where(np.isnan(a), part, a)
            mm = m if m is not None else np.ones(a.shape, bool)
            if mm.any() and np.isnan(a[mm]).mean() > max_gap:
                continue
            if geom is not None:
                a = np.where(m, a, np.nan)
            return a, T, str(u["workunit"])
        return None, T, None


def catalog(bounds_ll, cache):
    """lakelidar.catalog(), or when USGS's work-unit index can't be read (it answered every query with an error on
    2026-12-01) and no catalogue is kept, one from the tile list alone: each project a survey covering its tiles,
    newest publication first. Kept apart (lidar_tiles_only.json), so 05d_lakes.py never reads it. (catalog, note)"""
    import pandas as pd, geopandas as gpd, lakelidar
    os.makedirs(cache, exist_ok=True)             # a new area's first build has no cache folder yet
    try:
        return lakelidar.catalog(bounds_ll, cache), None
    except Exception as ex:                       # noqa: BLE001
        why = f"{type(ex).__name__}: {str(ex)[:80]}"
    p = f"{cache}/lidar_tiles_only.json"
    items = None
    try:
        w, s, e, n = bounds_ll
        items, off = [], 0
        while True:
            d = lakelidar._get(lakelidar.TNM, datasets="Digital Elevation Model (DEM) 1 meter",
                               bbox=f"{w},{s},{e},{n}", max=500, offset=off, outputFormat="JSON")
            items += d.get("items", [])
            off += 500
            if off >= d.get("total", 0):
                break
        js = [dict(title=x["title"], url=x["downloadURL"], bbox=x["boundingBox"], pub=x.get("publicationDate"))
              for x in items if x.get("downloadURL", "").endswith(".tif")]
        os.makedirs(cache, exist_ok=True)
        with open(f"{p}.{os.getpid()}.tmp", "w") as f:
            json.dump(js, f)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
    except Exception:                             # noqa: BLE001
        if not os.path.exists(p):
            raise
        js = json.load(open(p))
    t = pd.DataFrame(js)
    t["project"] = t.url.str.extract(r"/1m/Projects/([^/]+)/")[0]
    tiles = gpd.GeoDataFrame(t, geometry=[box(b["minX"], b["minY"], b["maxX"], b["maxY"]) for b in t.bbox], crs=4326)
    u = tiles.dissolve("project", aggfunc={"pub": "max"}).reset_index()
    u["workunit"] = u["project"]
    u["tiles_as"] = u["project"]
    u = u.sort_values("pub", ascending=False).reset_index(drop=True)

    class Cat:
        pass
    c = Cat()
    c.tiles, c.units = tiles, gpd.GeoDataFrame(u, geometry="geometry", crs=4326)
    return c, f"the work-unit index failed ({why}): surveys ranked by tile publication date"
