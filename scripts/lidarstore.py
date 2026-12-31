"""Lidar (bare earth) near 2 m, kept one file per lidar tile, for 05e_trace_lines.py.

Three sources, one catalogue (catalog()):
  - USGS 3DEP's 1 m DEM (the TNM Access API), read at its 2 m overview: first wherever it has ground, its surveys
    newest first;
  - where it has none (no tile, or a gap in its tiles), the gap fill, newest survey first:
    - USGS's "original product resolution" (OPR) DEMs: surveys at their own cell size (0.5-1 m), among them ones not yet
      in the 1 m product (VA_Central_D24, OR_Western_D23, Plumas in 2026);
    - NOAA Digital Coast's DEMs (its STAC index in the noaa-nos-coastal-lidar-pds bucket; state surveys such as North
      Carolina's post-Helene QL1 of 2025).
  - last, for reaches still without ground: a 2 m ground grid made here from a public point cloud (USGS's
    usgs-lidar-public EPT surveys, their ground class only) with PDAL (the user's "Yes, download + PDAL", 2026-12-01:
    the Smokies park survey of 2011 has no DEM, 209 reaches); add_point_clouds().
Gap fill only, the user's choice of 2026-12-01: where both had ground, a newer survey traced no better line (Smokies with
NC's 2025 survey 0.43 m above the floor either way, Lexington with VA_Central 0.22 m either way;
lidar-newer-surveys-ab.md in the overview's notes), and newest-wins would download and trace those reaches again.
A tile is read at its overview nearest 2 m (never coarser than 2.05 m), its heights turned into metres (US survey
feet in North Carolina's and Connecticut's tiles), in its own horizontal CRS; a tile in another CRS than the area's is
reprojected when read.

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
import os, re, json, struct, time, threading
import userfiles       # the folder of files the user fetched by hand (USER_FETCHED)
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif,.zip")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "4")
# a read that stalls is given up and retried (2026-12-16: a network drop must not hold a build slot): connect within 30 s;
# under 1 kB/s for 60 s ends the request; no request lasts over 10 minutes
os.environ.setdefault("GDAL_HTTP_CONNECTTIMEOUT", "30")
os.environ.setdefault("GDAL_HTTP_LOW_SPEED_LIMIT", "1000")
os.environ.setdefault("GDAL_HTTP_LOW_SPEED_TIME", "60")
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "600")
os.environ.setdefault("GDAL_HTTP_MULTIRANGE", "YES")
os.environ.setdefault("GDAL_HTTP_MERGE_CONSECUTIVE_RANGES", "YES")
os.environ.setdefault("VSI_CACHE", "FALSE")
os.environ.setdefault("GDAL_CACHEMAX", "256")     # MB per process (GDAL's default is 5 % of the RAM, in each worker)
import numpy as np, rasterio, shapely
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import Window
from rasterio import features
from shapely.geometry import box

NODATA = -9999.0
BLOCK = 512
STORE = os.environ.get("LIDAR_STORE", "/Volumes/Extreme/Claude/Fishing/downloads/lidar_tiles_2m")
# point clouds: a fixed grid of 1024 m tiles in Web Mercator (the EPT surveys' own CRS), 2 m cells, 128 m blocks
PDAL = os.environ.get("PDAL_BIN", "/Users/mac/miniconda3/envs/fishing-pdal/bin/pdal")   # conda env fishing-pdal, 2.10.2
EPT_ROOT = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public"
PC_TILE, PC_RES, PC_BLOCK = 1024, 2, 64
# DOGAMI's lidar (Oregon, 2026-12-10): its bare-earth mosaic of 262 surveys, read survey by survey (exportImage locked
# to one source raster), at 2 m on a grid of 2048 m tiles in Web Mercator (128 m blocks), heights in feet
DOGAMI = "https://gis.dogami.oregon.gov/arcgis/rest/services/lidar/DIGITAL_TERRAIN_MODEL_MOSAIC/ImageServer"
DG_TILE = 2048
DG_BOX = (-124.8, 41.9, -116.4, 46.35)
# files the user fetched by hand where a source is behind a form, key or bot block (playbook: needs_user):
# <USER_FETCHED>/<state>/<source>_lidar*/<project>_<year>/*.tif|*.img, bare-earth rasters in any CRS
USER_FETCHED = userfiles.ROOT
# ArcGIS ImageServers of bare-earth lidar DEMs, read like DOGAMI's mosaic (exportImage on the 2048 m grid) where a service's own
# footprints hold ground: key -> (service URL, collection year, heights to metres, name). Added 2026-12-10 (elevation rows
# v2): DWR's Oroville 2015 and State Water Project 2016 DEMs (feet), DGGS's Homer 2019 DTM (the Kenai's south edge, metres).
AGS_SOURCES = {
    "dwr_oroville_2015": ("https://gis.water.ca.gov/arcgisimg/rest/services/elevation/Oroville_DEM_2015/ImageServer", 2015, 0.3048,
                          "DWR Oroville 2015 (Towill, three surveys)"),
    "dwr_swp_2016": ("https://gis.water.ca.gov/arcgisimg/rest/services/elevation/swp_2016_lidar/ImageServer", 2016, 0.3048,
                     "DWR State Water Project 2016 (Towill)"),
    "dggs_homer_2019": ("https://maps.dggs.alaska.gov/arcgis/rest/services/elevation/homer_2019_dtm/ImageServer", 2019, 1.0,
                        "DGGS Homer 2019 lidar DTM"),
}
# PASDA's public download directories (no login), read inside the build (2026-12-10): key -> settings. "zip_img": a directory of
# zipped tiled bare-earth DEMs, each read in place (/vsizip//vsicurl/, no copy); "las": a directory of classified LAS tiles, each
# downloaded once, its ground gridded to a 2 m DEM kept in STORE/_src/<key>/, the LAS deleted. Footprints from the tile names.
PASDA = {
    "psu_stone_valley_2020": dict(kind="zip_img", date="2020-03-22", crs=6564, size=900.0, name="Stone Valley Experimental Forest 2020 (leaf-off, QL0)",
                                  url="https://www.pasda.psu.edu/download/stonevalley/SVF_2020_QSI_Acquisition/LeafOffLiDAR/be_raster/DEM/"),
    "philly_2025": dict(kind="zip_tif", date="2025-04-15", crs=2272, size=2740.0, name="Philadelphia city lidar 2025 (3 ft DEM)",
                        url="https://www.pasda.psu.edu/download/phillyLiDAR/2025/DEM/tiles/"),
    "psu_campus_2025": dict(kind="las", date="2025-04-01", crs=6563, size=2500.0, name="Penn State University Park campus 2025",
                            url="https://www.pasda.psu.edu/download/psu_opp/2025Orthophotos/LIDAR/ClassifiedTiles/"),
}
# OpenTopography's public bulk buckets (no key, no login): registered datasets, read inside the build (2026-12-16).
# OT_RASTER: community datasets' bare-earth rasters (dataspace/<id>/raster/*DTM* or *DEM*, metres), id -> survey date.
# OT_LAZ: ground-classified LAZ tiles (pc-bulk/<name>/, footprints from <name>_TileIndex.zip), each downloaded once, its
# ground gridded to 2 m like PASDA's LAS; name -> (survey date, EPSG, its units: heights and grid in US survey feet).
OT_HOST = "https://opentopography.s3.sdsc.edu"
OT_RASTER = {"OTDS.042026.6346.1": "2017-04-05", "OTDS.062026.6346.1": "2018-10-09", "OTDS.042023.6346.1": "2021-12-13",
             "OTDS.062026.6346.3": "2024-08-07", "OTDS.062026.6346.2": "2026-04-23"}     # VT StREAM Lab, Stroubles Creek
OT_LAZ = {"CA20_AppFire": ("2020-09-02", 2230), "CA21_AppFire": ("2021-04-19", 2230), "CA22_AppFire": ("2022-09-15", 2230)}
UAV_BUCKET = "https://vtopendata-prd.s3.us-east-2.amazonaws.com"       # VCGI's open data: UVM's post-flood drone lidar DEMs
UAV_PREFIX = "Elevation/Flooding/Lidar/"
_ZF_FIXED = {}                    # url -> heights to metres, where a source states it (its CRS says feet for metre heights)      # the mosaic's extent (lon, lat): a map outside it never asks
MAX_CELL_M = 3.0         # a gap-fill tile coarser than this (after its overviews) is no lidar ground: never read
MIN_FREE_GB = 22         # stop downloading when the store's drive (or the main disk) would fall under this


# LIDAR_STORE_ONLY=1 (2026-12-16, the user: "publish first, lidar later"): only the lidar the store already holds is read.
# The catalogue keeps the tiles held there, no block is downloaded or gridded, lake windows not kept are not read, and
# a reach traced before keeps its line (an older survey in the store must not replace a newer one's trace).
STORE_ONLY = os.environ.get("LIDAR_STORE_ONLY", "") == "1"


def reach_m(cat, crs, lines):
    """Metres of each line (crs) lying on blocks the store holds: what a store-only build can read at all."""
    from rasterio.warp import transform_bounds
    here = rasterio.crs.CRS.from_epsg(crs)
    tiles = cat.tiles.to_crs(crs)
    lines = np.asarray(lines, dtype=object)
    used = np.unique(shapely.STRtree(tiles.geometry.values).query(lines, predicate="intersects")[1]) if len(lines) else []

    def of_tile(k):                                 # one open a tile: its blocks' boxes in crs
        url = tiles.url.values[k]
        p = path_of(url)
        if os.path.exists(p):
            try:
                with rasterio.open(p) as s:
                    scrs, T, W, H = s.crs, s.transform, s.width, s.height
                    blocks = [tuple(map(int, b.split("_"))) for b in s.tags().get("BLOCKS", "").split(",") if b]
            except rasterio.errors.RasterioIOError:
                return []
        else:
            blocks = []
        if not blocks:
            return [tiles.geometry.values[k]] if url.startswith("file://") else []
        bs, out_ = _bs(url), []
        for x, y in blocks:
            x0, y1 = T * (x * bs, y * bs)
            x1, y0 = T * (min(W, (x + 1) * bs), min(H, (y + 1) * bs))
            b = (x0, y0, x1, y1)
            out_.append(box(*(transform_bounds(scrs, here, *b) if scrs != here else b)))
        return out_
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        boxes = [b for part in ex.map(of_tile, used) for b in part]
    out = np.zeros(len(lines))
    if not boxes or not len(lines):
        return out
    boxes = np.asarray(boxes, dtype=object)
    li, bi = shapely.STRtree(boxes).query(lines, predicate="intersects")
    order = np.argsort(li, kind="stable")
    li, bi = li[order], bi[order]
    for i, start, n in zip(*np.unique(li, return_index=True, return_counts=True)):
        out[i] = lines[i].intersection(shapely.union_all(boxes[bi[start:start + n]])).length
    return out


def store_ok():
    """The store's folder, made if its drive is there; None when the drive is gone (unplugged): then nothing is
    written anywhere else."""
    if os.path.isdir(STORE):
        return STORE
    parent = os.path.dirname(STORE)
    while parent and not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    if STORE_ONLY or parent in ("", "/", "/Volumes"):   # the drive itself is gone: never make its path on the main disk
        return None
    os.makedirs(STORE, exist_ok=True)
    return STORE


def free_gb():
    # macOS: purgeable space (iCloud copies, caches) counts, as Finder shows it (diskfree.py; the user, 2026-12-02)
    import diskfree
    out = []
    for p in (STORE, "/"):
        try:
            out.append(diskfree.free_gb(p))
        except OSError:
            pass
    return min(out) if out else 0.0


def path_of(url):
    if "/1m/Projects/" in url:
        proj = url.split("/1m/Projects/")[1].split("/")[0]
    elif "/OPR/Projects/" in url:                  # OPR/<work unit>
        proj = "OPR/" + url.split("/OPR/Projects/")[1].split("/")[1]
    elif url.startswith("ept://"):                 # PC/<survey>/<ix>_<iy>.tif: a ground grid made here
        proj = "PC/" + url[6:].split("/")[0]
    elif url.startswith("dogami://"):              # DOGAMI/<raster id>_<survey>/<ix>_<iy>.tif
        proj = "DOGAMI/" + url[9:].split("/")[0]
    elif url.startswith("agsimg://"):              # AGS/<key>/<ix>_<iy>.tif
        proj = "AGS/" + url[9:].split("/")[0]
    elif url.startswith("lasdem://"):              # PASDA/<key> or OT/<name>: a DEM gridded from LAS/LAZ (_src_path)
        key = url[9:].split("/")[0]
        proj = ("OT/" if key in OT_LAZ else "PASDA/") + key
    elif url.startswith(OT_HOST + "/dataspace/"):
        proj = "OT/" + url[len(OT_HOST):].split("/")[2]
    elif "pasda.psu.edu/download/phillyLiDAR/" in url:
        proj = "PASDA/philly_2025"
    elif "pasda.psu.edu/download/stonevalley/" in url:
        proj = "PASDA/psu_stone_valley_2020"
    elif url.startswith("file://"):                # USER/<source>_<project>: a download the user made by hand
        proj = "USER/" + "_".join(url[7:].split("/")[-3:-1])
    elif "noaa-nos-coastal-lidar-pds" in url and "/dem/" in url:
        proj = "NOAA/" + url.split("/dem/")[1].split("/")[0]
    else:
        proj = "other"
    bn = os.path.basename(url)
    return f"{STORE}/{proj}/{bn[:-4] + '.tif' if bn.endswith('.zip') else bn}"


def is_1m(url):
    return "/1m/Projects/" in url


def is_pc(url):
    return url.startswith("ept://")


def is_dg(url):
    """A tile on the 2048 m grid made here from an ArcGIS ImageServer: DOGAMI's mosaic (dogami://) or a registered one (agsimg://)."""
    return url.startswith(("dogami://", "agsimg://"))


def is_grid(url):
    """A tile on a grid made here (Web Mercator, 2 m): a point cloud's ground, or a survey of DOGAMI's mosaic."""
    return is_pc(url) or is_dg(url)


def _bs(url):
    return PC_BLOCK if is_grid(url) else BLOCK


def _pc_grid(url):
    """(survey, ix, iy, transform) of a grid tile (a point cloud's or DOGAMI's)."""
    name, cell = url.split("://", 1)[1].split("/")
    ix, iy = (int(v) for v in cell[:-4].split("_"))
    t = DG_TILE if is_dg(url) else PC_TILE
    return name, ix, iy, from_origin(ix * t, (iy + 1) * t, PC_RES, PC_RES)


_FT = {"metre": 1.0, "meter": 1.0, "metres": 1.0, "us survey foot": 1200 / 3937, "foot": 0.3048, "foot_us": 1200 / 3937,
       "international foot": 0.3048}


def _unit_m(name):
    return _FT.get(str(name).lower().strip(), None)


def _in_units(crs, m, y=None):
    """m metres in a tile's horizontal units: degrees for a tile in latitude and longitude (y: its latitude there,
    for the shorter degree of longitude), else feet or metres."""
    if crs is not None and crs.is_geographic:
        lat = min(abs(y), 89.0) if y is not None else 60.0
        return m / (111_000.0 * np.cos(np.radians(lat)))
    return m / (_unit_m(crs.linear_units) or 1.0) if crs is not None else m


def _src_info(s):
    """(overview level or None, heights to metres factor) of an open tile: the coarsest overview whose cell is at most
    2.05 m (the 1 m product's 2 m overview: level 0), and the vertical unit from the tile's compound CRS (else its
    horizontal unit)."""
    from pyproj import CRS as PCRS
    hu = 111_000.0 if s.crs.is_geographic else (_unit_m(s.crs.linear_units) or 1.0)
    cell = abs(s.res[0]) * hu
    level, best = None, cell
    for k, f in enumerate(s.overviews(1)):
        if cell * f <= 2.05:
            level, best = k, cell * f
    zf = 1.0 if s.crs.is_geographic else hu       # heights in metres unless the CRS says otherwise (never per degree)
    with rasterio.Env(GTIFF_REPORT_COMPD_CS="YES"):
        try:
            with rasterio.open(s.name) as s2:
                c = PCRS.from_wkt(s2.crs.to_wkt())
                for sub in (c.sub_crs_list or []):
                    for a in sub.axis_info:
                        if a.direction == "up" or "height" in a.name.lower():
                            zf = _unit_m(a.unit_name) or zf
        except Exception:                          # noqa: BLE001  no compound CRS: the horizontal unit
            pass
    return level, zf, best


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


def _src_path(url):
    """A tile's source for rasterio: a file the user fetched (file://, USER_FETCHED below), a DEM gridded from a LAS
    tile (lasdem://, made on first use), a tile inside a zip on PASDA, or a remote file."""
    if url.startswith("file://"):
        return url[7:]
    if url.startswith("lasdem://"):
        return _las_dem(url)
    if url.endswith(".zip"):
        return "/vsizip//vsicurl/" + url + "/" + os.path.basename(url)[:-4] + (".tif" if "/phillyLiDAR/" in url else ".img")
    return "/vsicurl/" + url


def _las_grid(key, name):
    """(CRS, transform, cells) of a PASDA LAS or OpenTopography LAZ tile's 2 m grid (in the file's feet). PASDA's tile
    names are <ymax/100><xmin/100>, 2,500 ft squares; an OpenTopography tile carries its index bounds: <stem>@x0_y0_x1_y1."""
    st = name[:-4]
    if key in OT_LAZ:
        x0, y0, x1, y1 = (float(v) for v in st.split("@")[1].split("_"))
        n = int(np.ceil(max(x1 - x0, y1 - y0) / 6.56168))
        return rasterio.crs.CRS.from_epsg(OT_LAZ[key][1]), from_origin(x0, y1, 6.56168, 6.56168), n
    c = PASDA[key]
    ymax, xmin = int(st[:4]) * 100.0, int(st[4:]) * 100.0
    n = int(round(c["size"] / 6.56168))
    return rasterio.crs.CRS.from_epsg(c["crs"]), from_origin(xmin, ymax, 6.56168, 6.56168), n


# PDAL's readers.ept / readers.copc / readers.las read S3 through arbiter, which takes no network timeout, and a
# pipeline hung at ~0 % CPU with no connection open until the old 3600 s cap (or_cascades on the laptop, 2026-12-19: 41
# killed by a watchdog, 64 tiles failed in a round). A normal tile is gridded in 1-25 s (logs, 2 to 24 tile files a
# round in 10-46 s on 6 threads), so the caps below are 10-25 times that; a pipeline over its cap is killed with its
# children and tried once more, then fails the tile (its next round tries it again).
PDAL_CAP_PC_S = int(os.environ.get("PDAL_CAP_PC_S", "600"))          # one EPT / NOAA point-cloud tile's pipeline
PDAL_CAP_NOAA_S = int(os.environ.get("PDAL_CAP_NOAA_S", "900"))      # a NOAA tile reads several files, some whole
PDAL_CAP_LAS_S = int(os.environ.get("PDAL_CAP_LAS_S", "1800"))       # a whole LAS file gridded (local reads)


def run_pdal(pipe, cap, tries=3):
    """(returncode, stdout + stderr text) of `pdal pipeline` on this pipeline: at most `cap` seconds a try, a try over it
    killed (the process group) and made once more (returncode 124); up to `tries` tries in all when S3 "could not read"
    a file, as before."""
    import subprocess, signal
    timeouts, out = 0, ""
    for k in range(tries):
        pr = subprocess.Popen([PDAL, "pipeline", "--stdin"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            o, e = pr.communicate(json.dumps(pipe), timeout=cap)
            out = (e or "") + (o or "")
            if pr.returncode == 0 or "could not read" not in out.lower() or k == tries - 1:
                return pr.returncode, out
            time.sleep(5 * (k + 1))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(pr.pid, signal.SIGKILL)
            except OSError:
                pass
            pr.communicate()
            timeouts += 1
            out = f"pdal timed out after {cap} s (no answer from the reader)"
            if timeouts >= 2:
                return 124, out + " twice"
    return 124, out


def _las_dem(url):
    """Path of a LAS tile's gridded DEM (STORE/_src/<key>/<name>.tif), made on first use: the LAS downloaded (resumable), its
    ground class (2) gridded by PDAL at 2 m (inverse distance, 4 cells), the LAS deleted. A failure leaves nothing behind."""
    import subprocess, tempfile
    key, name = url[9:].split("/")
    out = f"{STORE}/_src/{key}/{name}"
    if os.path.exists(out):
        return out
    if STORE_ONLY or os.environ.get("NET_FAIL", "") == "1" or free_gb() < MIN_FREE_GB or not pdal_ok():
        raise rasterio.errors.RasterioIOError(f"{key}/{name} not gridded and cannot be now (offline, disk, or no PDAL)")
    if key in OT_LAZ:
        epsg, fn = OT_LAZ[key][1], name[:-4].split("@")[0] + ".laz"
        src = f"{OT_HOST}/pc-bulk/{key}/{fn}"
    else:
        epsg, fn = PASDA[key]["crs"], name[:-4] + ".las"
        src = PASDA[key]["url"] + fn
    crs, T, n = _las_grid(key, name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lasdem", dir=os.path.dirname(out)) as td:
        las = f"{td}/{fn}"
        for k in range(4):
            r = subprocess.run(["curl", "-s", "-f", "-m", "3600", "--connect-timeout", "30", "--speed-limit", "1000", "--speed-time", "120", "-C", "-", "-o", las, src], capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(15 * (k + 1))
        else:
            raise rasterio.errors.RasterioIOError(f"{key}/{name}: download failed")
        x0, y1 = T * (0, 0)
        pipe = [{"type": "readers.las", "filename": las, "override_srs": f"EPSG:{epsg}"},
                {"type": "filters.range", "limits": "Classification[2:2]"},
                {"type": "writers.gdal", "filename": f"{td}/g.tif", "resolution": 6.56168, "output_type": "idw", "window_size": 4,
                 "data_type": "float32", "nodata": NODATA, "bounds": f"([{x0},{x0 + n * 6.56168}],[{y1 - n * 6.56168},{y1}])",
                 "gdalopts": "COMPRESS=DEFLATE,TILED=YES"}]
        rc, txt = run_pdal(pipe, PDAL_CAP_LAS_S, tries=1)
        if rc != 0 or not os.path.exists(f"{td}/g.tif"):
            raise rasterio.errors.RasterioIOError(f"{key}/{name}: pdal {txt.strip()[-120:]}")
        os.replace(f"{td}/g.tif", out)
    return out


def _open_remote(url, level):
    return rasterio.open(_src_path(url), **({} if level is None else dict(overview_level=level)))


def _remote_meta(url):
    """(crs, transform, width, height, nodata, overview level, heights to metres) of the tile's grid nearest 2 m (read
    from its header once). The 1 m product: its 2 m overview, in metres."""
    with _meta_lock:
        if url in _meta:
            return _meta[url]
    if url.startswith("lasdem://"):                # a 2 m grid in feet, known from the tile name: nothing is downloaded to plan
        key, name = url[9:].split("/")
        crs, T, n_ = _las_grid(key, name)
        m = (crs, T, n_, n_, -9999.0, None, 1200 / 3937, 2.0)
        with _meta_lock:
            _meta[url] = m
        return m
    if is_1m(url):
        level, zf, cell = 0, 1.0, 2.0
    else:
        with rasterio.open(_src_path(url)) as s:
            level, zf, cell = _src_info(s)
        zf = _ZF_FIXED.get(url, zf)
    with _open_remote(url, level) as s:
        m = (s.crs, s.transform, s.width, s.height, s.nodata, level, zf, cell)
    with _meta_lock:
        _meta[url] = m
    return m


def tile_meta(url, tile_bounds_crs=None):
    """The 2 m grid of a tile: from its file when held, else from USGS's header (one small read)."""
    p = path_of(url)
    if not is_pc(url) and os.path.exists(p):       # (a point cloud's grid is given by its name)
        with rasterio.open(p) as s:
            return s.crs, s.transform, s.width, s.height, s.nodata
    if is_grid(url):
        n = (DG_TILE if is_dg(url) else PC_TILE) // PC_RES
        return rasterio.crs.CRS.from_epsg(3857), _pc_grid(url)[3], n, n, NODATA
    return _remote_meta(url)[:5]


def blocks_for(meta, bounds_src, pad=8.0, bs=BLOCK):
    """The blocks of a tile's 2 m grid that a window (in the tile's CRS) touches, with pad m around it."""
    crs, T, W, H, _ = meta
    x0, y0, x1, y1 = bounds_src
    # 8 m in the tile's units: before 2026-12-02 a tile in degrees took 8 degrees, so every window asked for the
    # whole tile (feather_yuba: 23,384 blocks into one file, held in memory, 22 GB)
    pad = _in_units(crs, pad, (y0 + y1) / 2)
    c0, r0 = ~T * (x0 - pad, y1 + pad)
    c1, r1 = ~T * (x1 + pad, y0 - pad)
    c0, c1 = max(0, int(np.floor(min(c0, c1)))), min(W - 1, int(np.floor(max(c0, c1))))
    r0, r1 = max(0, int(np.floor(min(r0, r1)))), min(H - 1, int(np.floor(max(r0, r1))))
    if c1 < c0 or r1 < r0:
        return set()
    return {(bx, by) for bx in range(c0 // bs, c1 // bs + 1) for by in range(r0 // bs, r1 // bs + 1)}


def _cands(units, bx):
    """The surveys a window may read, in catalogue order: the 1 m product's over the window's centre; the gap fill's
    anywhere over the window (their work units' outlines can stop short of their own tiles)."""
    hit = units.intersects(bx.centroid)
    if "src" in units.columns:
        hit |= (units["src"] != "1m") & units.intersects(bx)
    return units[hit]


def surveys_for(cat_tiles, cat_units, bx):
    """[(work unit row, tiles)] covering a window's centre, in catalogue order: the first, and the next ones while the
    tiles so far leave part of the window uncovered (as Lidar.read tries them). A 1 m product tile is filled with
    ground; an OPR or NOAA tile's footprint may hold data only in part (a river survey's corridor, a survey's edge), so
    behind those the next survey is planned too, for Lidar.read to fall back on."""
    out, cover, spare = [], None, False
    for _, u in _cands(cat_units, bx).iterrows():
        t = cat_tiles[(cat_tiles["project"] == u["tiles_as"]) & cat_tiles.intersects(bx)]
        if not len(t):
            continue
        out.append((u, t))
        if spare:
            break
        g = shapely.union_all(t.geometry.values)
        cover = g if cover is None else cover.union(g)
        if cover.buffer(1e-6).contains(bx):
            if all(str(v.get("src", "1m")) == "1m" for v, _ in out):
                break
            spare = True
    return out


def newest(cat, crs, boxes, points=None):
    """[(work unit, source)] of the first survey (catalogue order: the 1 m product, then the gap fill) with tiles over
    each box's centre, or over its point (a reach's midpoint: years_behind and the currency check judge by it), ("", ""
    where none). A river survey's outline is a narrow strip: the centre of a long or bent reach's box can lie outside
    it with the reach itself inside (or_cascades 2026-12-21: 35 reaches stayed on the 2014-16 DOGAMI and Metro surveys
    under the 2023-25 Santiam and Willamette topobathy surveys, 21 mi, because only the centre was asked)."""
    tiles = cat.tiles.to_crs(crs)
    units = cat.units.to_crs(crs)
    units = units[units.tiles_as.isin(set(tiles["project"]))].reset_index(drop=True)
    ttree, utree = shapely.STRtree(tiles.geometry.values), shapely.STRtree(units.geometry.values)
    tproj = tiles["project"].values
    out = []
    for n_, b in enumerate(boxes):
        bx = box(*b)
        here = set(tproj[ttree.query(bx, predicate="intersects")])
        hit = ""
        ks = set(utree.query(bx.centroid, predicate="intersects"))
        if points is not None:
            ks |= set(utree.query(points[n_], predicate="intersects"))
        for k in sorted(ks):                                                   # units in catalogue order
            if units.tiles_as.iat[k] in here:
                hit = k
                break
        out.append(("", "") if hit == "" else (str(units.workunit.iat[hit]), str(units.src.iat[hit])))
    return out


def plan(cat, crs, windows):
    """{url: blocks} the windows need first (windows: (x0, y0, x1, y1) in crs): the newest survey over each and one spare,
    by their outlines. Where neither has ground, Down goes on from there."""
    from rasterio.warp import transform_bounds
    tiles = cat.tiles.to_crs(crs)
    units = cat.units.to_crs(crs)
    units = units[units.tiles_as.isin(set(tiles["project"]))].reset_index(drop=True)
    from concurrent.futures import ThreadPoolExecutor
    wins = {}                                                   # url -> the windows it serves
    # surveys_for(), window by window, on spatial indexes (the whole tables filtered for each window took an hour on
    # Lexington's 100k windows)
    ttree, utree = shapely.STRtree(tiles.geometry.values), shapely.STRtree(units.geometry.values)
    tgeom, tproj, turl = tiles.geometry.values, tiles["project"].values, tiles.url.values
    uas = units.tiles_as.values
    usrc = units["src"].astype(str).values if "src" in units.columns else np.array(["1m"] * len(units), dtype=object)
    for w in windows:
        bx = box(*w)
        ti = np.sort(ttree.query(bx, predicate="intersects"))
        uk = set(utree.query(bx.centroid, predicate="intersects").tolist())
        uk |= {k for k in utree.query(bx, predicate="intersects").tolist() if usrc[k] != "1m"}
        cover, spare, srcs = None, False, []
        for k in sorted(uk):                                    # catalogue order
            tk = ti[tproj[ti] == uas[k]]
            if not len(tk):
                continue
            srcs.append(usrc[k])
            for url in turl[tk]:
                wins.setdefault(url, []).append(w)
            if spare:
                break
            g = shapely.union_all(tgeom[tk])
            cover = g if cover is None else cover.union(g)
            if cover.buffer(1e-6).contains(bx):
                if all(v == "1m" for v in srcs):
                    break
                spare = True

    def meta_of(url):
        try:
            if not is_1m(url) and not is_grid(url) and not os.path.exists(path_of(url)) and \
                    _remote_meta(url)[7] > MAX_CELL_M:
                return url, None                                # a coarse mosaic (NOAA's 5 m sea-level DEMs), not lidar
            return url, tile_meta(url)
        except rasterio.errors.RasterioIOError:
            return url, None                                    # header not readable now (offline): nothing planned
    with ThreadPoolExecutor(16) as ex:                          # headers of tiles not held yet: 16 at once
        metas = dict(ex.map(meta_of, sorted(wins)))
    here = rasterio.crs.CRS.from_epsg(crs)
    need = {}
    for url, ws in wins.items():
        meta = metas.get(url)
        if meta is None:
            continue
        for w in ws:
            sb = transform_bounds(here, meta[0], *w) if meta[0] != here else w
            need.setdefault(url, set()).update(blocks_for(meta, sb, bs=_bs(url)))
    return need


class Down:
    """Further down the list of surveys, for windows the ones planned first (plan()) left without ground (05e's reaches
    with no lidar, 2026-12-29). plan() takes the first survey over a window and one spare behind it, by their outlines;
    in the Oregon Cascades both were empty at 20 of 80 places, and the third, with ground, was never fetched (Canyon
    Creek and the Oak Grove Fork by the Clackamas: DOGAMI's 2020 surveys, which begin 1 mile and more away, before the
    flight of 2013 that is there).

    down = Down(cat, crs, windows, shapes); then, until it gives nothing: need = down.next(); fetch need. next() reads
    from the store what each window's surveys hold, in catalogue order as Lidar.read does, and gives {url: blocks} of the
    first one not held for each window that still has a gap over GAP of its shape. One survey a window at a time: a
    window is done with the first that fills it, and one full from the start asks for nothing. What a fetch didn't bring
    counts as no ground there. filled: the windows' numbers that are full now."""
    GAP = 0.015          # a little under Lidar.read's 2 %, which measures the same ground on 1 m cells

    def __init__(self, cat, crs, windows, shapes):
        self.li, self.crs = Lidar(cat, crs), crs
        self.windows, self.filled = list(windows), set()
        self._open = {}                             # window -> [its bare cells, its surveys still to read, asked?]
        ttree = shapely.STRtree(self.li.tiles.geometry.values)
        proj, url = self.li.tiles["project"].values, self.li.tiles.url.values
        utree, units = shapely.STRtree(self.li.units.geometry.values), self.li.units
        src = units["src"].astype(str).values if "src" in units.columns else np.array(["1m"] * len(units), dtype=object)
        for k, (w, g) in enumerate(zip(self.windows, shapes)):
            bx = box(*w)
            here = np.sort(ttree.query(bx, predicate="intersects"))
            uk = set(utree.query(bx.centroid, predicate="intersects").tolist())            # (_cands' rule)
            uk |= {u for u in utree.query(bx, predicate="intersects").tolist() if src[u] != "1m"}
            todo = [list(url[here[proj[here] == units.tiles_as.values[u]]]) for u in sorted(uk)]
            x0, y0, x1, y1 = self._grid(w)
            bare = features.geometry_mask([g], out_shape=(int((y1 - y0) / 2), int((x1 - x0) / 2)),
                                          transform=from_origin(x0, y1, 2, 2), invert=True)
            self._open[k] = [bare, int(bare.sum()), [t for t in todo if t], False]

    @staticmethod
    def _grid(w):
        return (float(np.floor(w[0] / 2) * 2), float(np.floor(w[1] / 2) * 2),
                float(np.ceil(w[2] / 2) * 2), float(np.ceil(w[3] / 2) * 2))

    def _blocks(self, urls, w):
        """{url: the blocks of it the window touches}, without the tiles whose header can't be read or that are coarse."""
        from rasterio.warp import transform_bounds
        here, out = rasterio.crs.CRS.from_epsg(self.crs), {}
        for u in urls:
            try:
                if not is_1m(u) and not is_grid(u) and not os.path.exists(path_of(u)) and _remote_meta(u)[7] > MAX_CELL_M:
                    continue
                meta = tile_meta(u)
            except rasterio.errors.RasterioIOError:
                continue
            b = blocks_for(meta, transform_bounds(here, meta[0], *w) if meta[0] != here else w, bs=_bs(u))
            if b:
                out[u] = b
        return out

    def next(self):
        need, hold = {}, {}
        for k in list(self._open):
            bare, n, todo, asked = self._open[k]
            w = self.windows[k]
            while todo and n and bare.sum() > self.GAP * n:
                if not asked:
                    want = self._blocks(todo[0], w)
                    for u in want:
                        if u not in hold:
                            hold[u] = held(u)
                    miss = {u: b - hold[u] for u, b in want.items() if b - hold[u]}
                    if miss:
                        for u, b in miss.items():
                            need.setdefault(u, set()).update(b)
                        self._open[k][3] = True
                        break
                asked = self._open[k][3] = False
                for u in todo.pop(0):
                    bare &= np.isnan(self.li._read_2m(u, *self._grid(w)))
            else:
                if not n or bare.sum() <= self.GAP * n:
                    self.filled.add(k)
                del self._open[k]
        self.li.close()                             # (a tile fetched after this is a new file)
        return need


def fetch(url, blocks, progress=None):
    """Download the blocks the tile's file doesn't hold yet and write the file anew (temporary name, then renamed).
    Returns the number of blocks downloaded."""
    have = held(url)
    miss = sorted(set(blocks) - have)
    if not miss or STORE_ONLY:
        return 0
    if is_grid(url):
        n_ = (_fetch_dg if is_dg(url) else _fetch_noaa_pc if _pc_grid(url)[0].startswith("noaa-") else _fetch_pc)(url, have, miss)
        for _ in range(n_ if progress is not None else 0):
            progress()
        return n_
    p = path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    got = set()
    level, zf = _remote_meta(url)[5:7]
    tmp = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp.tif"
    # each block written to the new file as it comes (none held in memory: a tile can have hundreds)
    with _open_remote(url, level) as s:
        crs, T, W, H, nd = s.crs, s.transform, s.width, s.height, s.nodata
        prof = dict(driver="GTiff", dtype="float32", count=1, width=W, height=H, crs=crs, transform=T, nodata=NODATA,
                    tiled=True, blockxsize=BLOCK, blockysize=BLOCK, compress="deflate", predictor=3, zlevel=6,
                    sparse_ok=True, bigtiff="IF_SAFER")
        try:
            with rasterio.open(tmp, "w", **prof) as d:
                if have:
                    with rasterio.open(p) as old:
                        for bx_, by_ in sorted(have):
                            win = Window(bx_ * BLOCK, by_ * BLOCK, min(BLOCK, W - bx_ * BLOCK), min(BLOCK, H - by_ * BLOCK))
                            d.write(old.read(1, window=win), 1, window=win)
                for bx_, by_ in miss:
                    win = Window(bx_ * BLOCK, by_ * BLOCK, min(BLOCK, W - bx_ * BLOCK), min(BLOCK, H - by_ * BLOCK))
                    a = s.read(1, window=win).astype(np.float32)
                    bad = (a < -1000) | ((a == nd) if nd is not None else False)
                    a = np.round(a * zf, 2) if zf != 1.0 else np.round(a, 2)             # cm: the trace's own precision, and it packs better
                    a[bad] = NODATA
                    d.write(a, 1, window=win)
                    got.add((bx_, by_))
                    if progress is not None:
                        progress()
                d.update_tags(BLOCKS=",".join(f"{x}_{y}" for x, y in sorted(have | got)), SOURCE=url,
                              MADE=time.strftime("%Y-%m-%d %H:%M"))
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    os.replace(tmp, p)
    return len(got)


def _write_tile(p, prof, have, got, bs, url):
    """The tile's file anew: its held blocks and the new ones (temporary name, then renamed)."""
    W, H = prof["width"], prof["height"]
    tmp = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp.tif"
    with rasterio.open(tmp, "w", **prof) as d:
        if have:
            with rasterio.open(p) as old:
                for bx_, by_ in sorted(have):
                    win = Window(bx_ * bs, by_ * bs, min(bs, W - bx_ * bs), min(bs, H - by_ * bs))
                    d.write(old.read(1, window=win), 1, window=win)
        for (bx_, by_), a in got.items():
            d.write(a, 1, window=Window(bx_ * bs, by_ * bs, a.shape[1], a.shape[0]))
        d.update_tags(BLOCKS=",".join(f"{x}_{y}" for x, y in sorted(set(have) | set(got))), SOURCE=url,
                      MADE=time.strftime("%Y-%m-%d %H:%M"))
    os.replace(tmp, p)


def _fetch_pc(url, have, miss):
    """A point-cloud tile's missing blocks: the survey's ground points (class 2) inside them, streamed from its EPT
    (only the octree nodes over those blocks), gridded at 2 m by PDAL (inverse-distance, holes up to 4 cells filled)."""
    import subprocess, tempfile
    name, ix, iy, T = _pc_grid(url)
    n = PC_TILE // PC_RES
    polys = []
    for bx_, by_ in miss:
        x0, y1 = T * (bx_ * PC_BLOCK, by_ * PC_BLOCK)
        polys.append(box(x0, y1 - PC_BLOCK * PC_RES, x0 + PC_BLOCK * PC_RES, y1))
    poly = shapely.union_all(polys).buffer(PC_RES * 4, join_style=2)       # points just outside fill edge cells
    x0, y1 = T * (0, 0)
    with tempfile.TemporaryDirectory(prefix="pcgrid") as td:
        out = f"{td}/g.tif"
        pipe = [{"type": "readers.ept", "filename": f"{EPT_ROOT}/{name}/ept.json", "polygon": f"{poly.wkt}/EPSG:3857",
                 "threads": 4},
                {"type": "filters.range", "limits": "Classification[2:2]"},
                {"type": "writers.gdal", "filename": out, "resolution": PC_RES, "output_type": "idw", "window_size": 4,
                 "bounds": f"([{x0},{x0 + PC_TILE - 0.001}],[{y1 - PC_TILE},{y1 - 0.001}])", "data_type": "float32",
                 "nodata": NODATA}]
        # S3 drops a read now and then ("Could not read from ..."): tried again twice; a hung reader: once more
        # Blocks without ground end well too, as a grid of no data: any other end is a failed read, never "no ground"
        rc, txt = run_pdal(pipe, PDAL_CAP_PC_S)
        if rc != 0 or not os.path.exists(out):
            raise RuntimeError(f"pdal: {txt.strip()[-160:]}")
        g = np.full((n, n), NODATA, np.float32)
        with rasterio.open(out) as s:
            a = s.read(1).astype(np.float32)
        g[:a.shape[0], :a.shape[1]] = a[:n, :n]
    g[g < -1000] = NODATA
    g = np.where(g == NODATA, g, np.round(g, 2))
    got = {(bx_, by_): g[by_ * PC_BLOCK:(by_ + 1) * PC_BLOCK, bx_ * PC_BLOCK:(bx_ + 1) * PC_BLOCK] for bx_, by_ in miss}
    p = path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    prof = dict(driver="GTiff", dtype="float32", count=1, width=n, height=n, crs=rasterio.crs.CRS.from_epsg(3857),
                transform=T, nodata=NODATA, tiled=True, blockxsize=PC_BLOCK, blockysize=PC_BLOCK, compress="deflate",
                predictor=3, zlevel=6, sparse_ok=True)
    _write_tile(p, prof, have, got, PC_BLOCK, url)
    return len(got)


def _fetch_dg(url, have, miss):
    """A DOGAMI tile's missing blocks: one export of the box they span, locked to the tile's survey (its source raster
    in the mosaic), at 2 m, feet to metres; cells the survey doesn't cover stay no data."""
    import netfetch
    from rasterio.io import MemoryFile
    name, ix, iy, T = _pc_grid(url)
    if url.startswith("agsimg://"):                # a registered service: no source raster to lock, its own heights unit
        service, _y, zf_, _nm = AGS_SOURCES[name]
        rule = None
    else:
        service, zf_ = DOGAMI, 0.3048
        oid = int(name.split("_", 1)[0])
        rule = json.dumps({"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": [oid]})
    n = DG_TILE // PC_RES
    c0, c1 = min(b[0] for b in miss) * PC_BLOCK, (max(b[0] for b in miss) + 1) * PC_BLOCK
    r0, r1 = min(b[1] for b in miss) * PC_BLOCK, (max(b[1] for b in miss) + 1) * PC_BLOCK
    x0, y1 = T * (c0, r0)
    x1, y0 = T * (c1, r1)
    prm = dict(bbox=f"{x0},{y0},{x1},{y1}", bboxSR=3857, imageSR=3857, size=f"{c1 - c0},{r1 - r0}", format="tiff",
               pixelType="F32", noData=NODATA, noDataInterpretation="esriNoDataMatchAny",
               interpolation="RSP_BilinearInterpolation", f="image")
    if rule:
        prm["mosaicRule"] = rule
    r = netfetch.get(f"{service}/exportImage", timeout=300, params=prm)
    r.raise_for_status()
    if not r.content[:4] in (b"II*\x00", b"MM\x00*"):
        raise RuntimeError(f"DOGAMI exportImage: no image ({r.text[:120]})")
    with MemoryFile(r.content) as mf, mf.open() as src:
        a = src.read(1).astype(np.float32)
    g = np.full((n, n), NODATA, np.float32)
    h_, w_ = min(a.shape[0], r1 - r0), min(a.shape[1], c1 - c0)
    part = a[:h_, :w_]
    part = np.where((part <= -1000) | (part == NODATA) | ~np.isfinite(part), NODATA, np.round(part * zf_, 2))
    g[r0:r0 + h_, c0:c0 + w_] = part
    got = {(bx_, by_): g[by_ * PC_BLOCK:(by_ + 1) * PC_BLOCK, bx_ * PC_BLOCK:(bx_ + 1) * PC_BLOCK] for bx_, by_ in miss}
    p = path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    prof = dict(driver="GTiff", dtype="float32", count=1, width=n, height=n, crs=rasterio.crs.CRS.from_epsg(3857),
                transform=T, nodata=NODATA, tiled=True, blockxsize=PC_BLOCK, blockysize=PC_BLOCK, compress="deflate",
                predictor=3, zlevel=6, sparse_ok=True)
    _write_tile(p, prof, have, got, PC_BLOCK, url)
    return len(got)


def _ags_footprint(key):
    """The union of a registered ImageServer's own catalogue footprints in EPSG:3857 (a service's bounding box can span a
    state: SWP 2016 runs along an aqueduct), kept beside the store."""
    import netfetch
    from shapely.geometry import Polygon
    home = f"{STORE}/_index/ags" if store_ok() else None
    p = f"{home}/{key}.json" if home else None
    if p and os.path.exists(p) and time.time() - os.path.getmtime(p) < REFRESH_DAYS * 86400:
        try:
            return shapely.from_wkb(bytes.fromhex(json.load(open(p))["wkb"]))
        except (ValueError, KeyError):
            pass
    service = AGS_SOURCES[key][0]
    polys, off = [], 0
    while True:
        r = netfetch.get(f"{service}/query", timeout=300, params=dict(where="1=1", outFields="OBJECTID", returnGeometry="true",
                                                                       outSR=3857, f="json", resultOffset=off, resultRecordCount=500))
        r.raise_for_status()
        j = r.json()
        if "error" in j:
            raise RuntimeError(f"{key} query: {j['error']}")
        for f in j.get("features", []):
            polys += [Polygon(rg) for rg in f["geometry"]["rings"]]
        if not j.get("exceededTransferLimit"):
            break
        off += 500
    fp = shapely.make_valid(shapely.union_all(polys))
    if p:
        os.makedirs(home, exist_ok=True)
        with open(f"{p}.{os.getpid()}.tmp", "w") as f:
            json.dump(dict(wkb=shapely.to_wkb(fp).hex()), f)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
    return fp


def _ags_tiles(bounds_ll):
    """Tile rows (2048 m grid cells under a registered service's footprints) over the box."""
    from pyproj import Transformer
    w, s, e, n = bounds_ll
    to_m = Transformer.from_crs(4326, 3857, always_xy=True)
    to_ll = Transformer.from_crs(3857, 4326, always_xy=True)
    bx = box(*to_m.transform_bounds(w, s, e, n))
    out = []
    for key, (service, year, zf, name) in AGS_SOURCES.items():
        fp = _ags_footprint(key).intersection(bx)
        if fp.is_empty:
            continue
        b = fp.bounds
        for ix in range(int(b[0] // DG_TILE), int(b[2] // DG_TILE) + 1):
            for iy in range(int(b[1] // DG_TILE), int(b[3] // DG_TILE) + 1):
                tb = box(ix * DG_TILE, iy * DG_TILE, (ix + 1) * DG_TILE, (iy + 1) * DG_TILE)
                if not fp.intersects(tb):
                    continue
                lw, ls_, le, ln = to_ll.transform_bounds(*tb.bounds)
                out.append(dict(title=f"{name} {ix}_{iy}", url=f"agsimg://{key}/{ix}_{iy}.tif",
                                bbox=dict(minX=lw, minY=ls_, maxX=le, maxY=ln), pub=None, project=f"AGS:{key}", survey=key,
                                src="ags", date=f"{year}-07-01"))
    return out


def _pasda_list(url):
    """[(file name, size)] of an IIS directory listing on PASDA."""
    import netfetch
    t = netfetch.get(url, timeout=120).text
    return [(n, int(sz)) for sz, n in re.findall(r'(\d+) <A HREF="[^"]*/([^"/]+)">', t)]


def _pasda_tiles(bounds_ll):
    """Tile rows of PASDA's registered download directories over the box, footprints from the tile names."""
    from pyproj import Transformer
    w, s, e, n = bounds_ll
    out = []
    for key, c in PASDA.items():
        to_ll = Transformer.from_crs(c["crs"], 4326, always_xy=True)
        for fn, _sz in _pasda_list(c["url"]):
            if c["kind"] == "zip_tif":              # <x/100>E<y>N.zip: a 2,640 ft tile whose left edge is within 100 ft of x
                m = re.match(r"(\d+)E(\d+)N\.zip$", fn)
                if not m:
                    continue
                x0, y0 = float(m.group(1)) * 100.0, float(m.group(2))
                url = c["url"] + fn
            elif c["kind"] == "zip_img":
                m = re.search(r"_(\d+)e_(\d+)n\.zip$", fn)
                if not m:
                    continue
                x0, y0 = float(m.group(1)), float(m.group(2)) - c["size"]
                url = c["url"] + fn
            else:
                m = re.match(r"(\d{4})(\d{5})\.las$", fn)
                if not m:
                    continue
                x0, y0 = int(m.group(2)) * 100.0, int(m.group(1)) * 100.0 - c["size"]
                url = f"lasdem://{key}/{fn[:-4]}.tif"
            lw, ls_, le, ln = to_ll.transform_bounds(x0, y0, x0 + c["size"], y0 + c["size"])
            if lw > e or le < w or ls_ > n or ln < s:
                continue
            out.append(dict(title=f"{c['name']} {fn}", url=url, bbox=dict(minX=lw, minY=ls_, maxX=le, maxY=ln), pub=None,
                            project=f"PASDA:{key}", survey=key, src="pasda", date=c["date"]))
    return out


def _ot_tiles(bounds_ll, cache):
    """Tile rows of the registered OpenTopography datasets over the box: the community rasters (their own footprints) and
    the LAZ tiles (footprints from each dataset's tile index, kept beside the store)."""
    import netfetch, zipfile, tempfile
    import geopandas as gpd
    from pyproj import Transformer
    from rasterio.warp import transform_bounds
    w, s, e, n = bounds_ll
    out = []

    def row(title, url, b, key, date, **kw):
        if not (b[0] > e or b[2] < w or b[1] > n or b[3] < s):
            out.append(dict(title=title, url=url, bbox=dict(minX=b[0], minY=b[1], maxX=b[2], maxY=b[3]), pub=None,
                            project=f"OT:{key}", survey=f"OT:{key}", src="ot", date=date, **kw))

    for ds, date in OT_RASTER.items():
        keys = [k for k in s3_keys(f"{OT_HOST}/dataspace", f"{ds}/raster/")
                if k.lower().endswith(".tif") and re.search(r"(DTM|DEM)_", os.path.basename(k))]
        if not keys:
            raise RuntimeError(f"OpenTopography {ds}: no bare-earth raster listed")
        for k in keys:
            url = f"{OT_HOST}/dataspace/{k}"
            with rasterio.open("/vsicurl/" + url) as r_:
                b = transform_bounds(r_.crs, 4326, *r_.bounds)
            row(f"OpenTopography {ds} {os.path.basename(k)}", url, b, ds, date, zf=1.0)

    for key, (date, epsg) in OT_LAZ.items():
        idx = f"{cache}/ot_{key}_TileIndex.zip"
        if not os.path.exists(idx):
            r = netfetch.get(f"{OT_HOST}/pc-bulk/{key}/{key}_TileIndex.zip", timeout=300)
            r.raise_for_status()
            with open(f"{idx}.{os.getpid()}.tmp", "wb") as f:
                f.write(r.content)
            os.replace(f"{idx}.{os.getpid()}.tmp", idx)
        with tempfile.TemporaryDirectory() as td:
            zipfile.ZipFile(idx).extractall(td)
            shp = next(f"{td}/{f}" for f in os.listdir(td) if f.endswith(".shp"))
            t = gpd.read_file(shp)
        to_ll = Transformer.from_crs(epsg, 4326, always_xy=True)
        for a in t.itertuples():
            url = f"lasdem://{key}/{a.file_name[:-4]}@{a.min_x:.0f}_{a.min_y:.0f}_{a.max_x:.0f}_{a.max_y:.0f}.tif"
            row(f"OpenTopography {key} {a.file_name}", url, to_ll.transform_bounds(a.min_x, a.min_y, a.max_x, a.max_y), key, date)
    return out


def _uav_tiles(bounds_ll):
    """UVM's post-flood drone lidar DEMs on VCGI's open-data bucket (cloud-optimized GeoTIFFs of 2023-24 flights, metres,
    NAVD88: the names say so; their CRS is in feet), one row per top-level *_DEM_* file over the box, dated by the
    YYYYMMDD in the name."""
    from rasterio.warp import transform_bounds
    w, s, e, n = bounds_ll
    out = []
    for k in s3_keys(UAV_BUCKET, UAV_PREFIX):
        nm = k[len(UAV_PREFIX):]
        if "/" in nm or not nm.lower().endswith(".tif") or "_DEM_" not in nm:
            continue
        m = re.search(r"_(20\d\d)(\d\d)(\d\d)?_", nm) or re.search(r"_(20\d\d)(\d\d)_", nm)
        if not m:
            continue
        url = f"{UAV_BUCKET}/{k}"
        try:
            with rasterio.open("/vsicurl/" + url) as r_:
                bb = transform_bounds(r_.crs, 4326, *r_.bounds)
        except rasterio.errors.RasterioIOError:
            continue
        if bb[0] > e or bb[2] < w or bb[1] > n or bb[3] < s:
            continue
        d = f"{m.group(1)}-{m.group(2)}-{m.group(3) or '15'}"
        out.append(dict(title=nm, url=url, bbox=dict(minX=bb[0], minY=bb[1], maxX=bb[2], maxY=bb[3]), pub=None,
                        project=f"UAV:{nm[:-4]}", survey=f"UAV:{nm[:-4]}", src="uav", date=d, zf=1.0))
    return out


def ensure_overviews(path):
    """Overviews on a bare-earth raster that has none (a 10 cm DEM read for 2 m cells would be stored at 10 cm): internal,
    averaged, levels 2..256, built once; a file that can't be opened for writing keeps working, only slowly."""
    try:
        with rasterio.open(path) as s_:
            if s_.overviews(1):
                return False
            cell = abs(s_.res[0]) * (111_000.0 if s_.crs.is_geographic else (_unit_m(s_.crs.linear_units) or 1.0))
        if cell >= 1.5:
            return False
        with rasterio.open(path, "r+") as s_:
            s_.build_overviews([2, 4, 8, 16, 32, 64, 128, 256], Resampling.average)
        return True
    except (rasterio.errors.RasterioIOError, OSError):
        return False


def _dogami_tiles(bounds_ll):
    """DOGAMI's surveys over the box, as tile rows on its grid (each survey's footprint, clipped to the box): one per
    survey and 2048 m tile, dated by the survey's year (its ZOrder). [] for a box outside Oregon."""
    import netfetch
    from shapely.geometry import Polygon
    from pyproj import Transformer
    w, s, e, n = bounds_ll
    if e < DG_BOX[0] or w > DG_BOX[2] or n < DG_BOX[1] or s > DG_BOX[3]:
        return []
    r = netfetch.get(f"{DOGAMI}/query", timeout=300, params=dict(
        where="Category = 1 AND Name NOT LIKE 'Ov%' AND ZOrder < 2050", geometry=f"{w},{s},{e},{n}",
        geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
        outFields="OBJECTID,Name,ZOrder", returnGeometry="true", outSR=3857, f="json"))
    r.raise_for_status()
    j = r.json()
    if "error" in j:
        raise RuntimeError(f"DOGAMI query: {j['error']}")
    to_ll = Transformer.from_crs(3857, 4326, always_xy=True)
    to_m = Transformer.from_crs(4326, 3857, always_xy=True)
    bx = box(*to_m.transform_bounds(w, s, e, n))
    out = []
    for f in j.get("features", []):
        a = f["attributes"]
        rings = f["geometry"]["rings"]
        fp = shapely.make_valid(shapely.union_all([Polygon(rg) for rg in rings])).intersection(bx)
        if fp.is_empty:
            continue
        nm = f"{a['OBJECTID']}_{a['Name']}"
        b = fp.bounds
        for ix in range(int(b[0] // DG_TILE), int(b[2] // DG_TILE) + 1):
            for iy in range(int(b[1] // DG_TILE), int(b[3] // DG_TILE) + 1):
                tb = box(ix * DG_TILE, iy * DG_TILE, (ix + 1) * DG_TILE, (iy + 1) * DG_TILE)
                if not fp.intersects(tb):
                    continue
                lw, ls_, le, ln = to_ll.transform_bounds(*tb.bounds)
                out.append(dict(title=f"{a['Name']} {ix}_{iy}", url=f"dogami://{nm}/{ix}_{iy}.tif",
                                bbox=dict(minX=lw, minY=ls_, maxX=le, maxY=ln), pub=None, project=f"DG:{nm}",
                                survey=a["Name"], src="dogami", date=f"{int(a['ZOrder'])}-07-01"))
    return out


def user_fetched_tiles(bounds_ll):
    """Catalogue rows for the bare-earth rasters the user dropped in USER_FETCHED (any <source>_lidar* folder, a project
    folder named <project>_<year> under it): one row per file over the box, its footprint from the raster's header, dated by
    the year in its project folder. [] when there are none."""
    import glob
    from rasterio.warp import transform_bounds
    w, s, e, n = bounds_ll
    out = []
    for f in sorted(glob.glob(f"{USER_FETCHED}/*/*lidar*/**/*", recursive=True)):
        if not f.lower().endswith((".tif", ".tiff", ".img")) or os.path.basename(f).startswith("."):
            continue
        parts = f[len(USER_FETCHED) + 1:].split("/")
        proj = next((q for q in reversed(parts[2:-1]) if re.search(r"(19|20)\d\d", q)), None)
        if proj is None:
            continue                                # a project folder needs its year in the name
        try:
            with rasterio.open(f) as r_:
                if r_.crs is None:
                    continue
                bb = transform_bounds(r_.crs, 4326, *r_.bounds)
        except rasterio.errors.RasterioIOError:
            continue
        if bb[0] > e or bb[2] < w or bb[1] > n or bb[3] < s:
            continue
        ensure_overviews(f)
        yr = re.findall(r"(?:19|20)\d\d", proj)[-1]
        out.append(dict(title=os.path.basename(f), url="file://" + f, bbox=dict(minX=bb[0], minY=bb[1], maxX=bb[2], maxY=bb[3]),
                        pub=None, project=f"USER:{parts[1]}:{proj}", survey=f"{parts[1]}:{proj}", src="user", date=f"{yr}-07-01"))
    return out


def pdal_ok():
    import shutil
    return os.path.exists(PDAL) or shutil.which(PDAL) is not None


def ept_index(cache):
    """USGS's public point-cloud surveys (usgs-lidar-public: name, conforming bounds in EPSG:3857, points), read once a
    month from each survey's ept.json; kept beside the store (shared by every area), else in the area's cache."""
    import re, netfetch
    from concurrent.futures import ThreadPoolExecutor
    home = f"{STORE}/_index" if store_ok() else cache
    os.makedirs(home, exist_ok=True)
    p = f"{home}/ept_index.json"
    if os.path.exists(p) and (STORE_ONLY or time.time() - os.path.getmtime(p) < REFRESH_DAYS * 86400):
        return json.load(open(p))
    if STORE_ONLY:
        return []

    def refresh():
        names, tok = [], None
        while True:
            r = netfetch.get(EPT_ROOT, params={"list-type": 2, "delimiter": "/",
                                               **({"continuation-token": tok} if tok else {})}, timeout=120)
            r.raise_for_status()
            names += re.findall(r"<Prefix>([^<]+)/</Prefix>", r.text)
            m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", r.text)
            if not m:
                break
            tok = m.group(1)

        def one(nm):
            try:
                r = netfetch.get(f"{EPT_ROOT}/{nm}/ept.json", timeout=60)
                if not r.ok:
                    return None
                j = r.json()
                if str(j.get("srs", {}).get("horizontal")) != "3857":
                    return None
                b = j.get("boundsConforming") or j["bounds"]
                return dict(name=nm, bounds=[b[0], b[1], b[3], b[4]], points=j.get("points"))
            except Exception:                      # noqa: BLE001  a survey without a readable ept.json: not offered
                return None
        with ThreadPoolExecutor(16) as ex:
            idx = [x for x in ex.map(one, names) if x]
        with open(f"{p}.{os.getpid()}.tmp", "w") as f:
            json.dump(idx, f)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
        return idx
    js = netfetch.keep_old(p, refresh, "USGS point-cloud index")
    return json.load(open(p)) if js is None else js


EPT_NODE_M = 2048        # a survey's points are looked up in its octree down to nodes this size (or smaller)
EPT_PAR = 8              # index pages and coarse nodes asked at once
PC_PAD = 16.0            # m (EPSG:3857) around a grid tile: a ground point within 2 cells of a cell fills it, and holes
#                          are filled from 4 cells around: a point farther out than this never reaches the tile
_ept, _ept_lock = {}, threading.RLock()


def _tile_box(ix, iy):
    """A grid tile's box (EPSG:3857) with everything that can put ground into it."""
    return ix * PC_TILE - PC_PAD, iy * PC_TILE - PC_PAD, (ix + 1) * PC_TILE + PC_PAD, (iy + 1) * PC_TILE + PC_PAD


def _par(fn, xs):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(EPT_PAR) as ex:
        return list(ex.map(fn, xs))


class _Octree:
    """What is known of a USGS survey's EPT octree, kept beside the store (_index/ept_hier/<survey>.json; a published
    survey doesn't change) and read further only where a tile asks for it:
      nodes  {(depth, x, y, z): points}, down to the first depth whose nodes are EPT_NODE_M or smaller; -1 = the node has
             points and its page of the hierarchy is not read (or its request failed: asked again the next time)
      none   {(ix, iy): 0 or 1}: grid tiles under no node of that depth, looked up in the coarser nodes' own points:
             0 = no ground point there, 1 = there is one. A tile not in it is not known, never "none"."""

    def __init__(self, name):
        self.name, self.file = name, f"{STORE}/_index/ept_hier/{name}.json" if store_ok() else None
        self.nodes, self.none, self.cols, self.dirty = {}, {}, {}, False
        j = self._kept()
        if j is None:
            import netfetch
            e = netfetch.fetch("GET", f"{EPT_ROOT}/{name}/ept.json", timeout=60).json()
            j = dict(x0=e["bounds"][0], y0=e["bounds"][1], span=e["bounds"][3] - e["bounds"][0], nodes={"0-0-0-0": -1})
        self.x0, self.y0, self.span = j["x0"], j["y0"], j["span"]
        self.deep = 0
        while self.span / 2 ** self.deep > EPT_NODE_M:
            self.deep += 1
        self._add(j)

    def _kept(self):
        try:
            with open(self.file) as f:
                j = json.load(f)
            return j if all(k in j for k in ("x0", "y0", "span", "nodes")) else None
        except (TypeError, ValueError, OSError):    # none yet, or a damaged copy: read again
            return None

    def _add(self, j):
        for k, v in j["nodes"].items():
            k = tuple(int(i) for i in k.split("-"))
            if k[0] <= self.deep and (v != -1 or k not in self.nodes):
                self.nodes[k] = v
                self.cols.setdefault((k[0], k[1], k[2]), set()).add(k[3])
        for k, v in j.get("none", {}).items():
            self.none[tuple(int(i) for i in k.split("_"))] = v

    def save(self):
        if not self.dirty or self.file is None:
            return
        j = self._kept()                            # (what another build wrote meanwhile is kept too)
        if j is not None and (j["x0"], j["y0"], j["span"]) == (self.x0, self.y0, self.span):
            self._add(j)
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        tmp = f"{self.file}.{os.getpid()}.tmp"
        with open(tmp, "w") as f:
            json.dump(dict(x0=self.x0, y0=self.y0, span=self.span, nodes={"-".join(map(str, k)): v for k, v in self.nodes.items()},
                           none={f"{x}_{y}": v for (x, y), v in self.none.items()}), f)
        os.replace(tmp, self.file)
        self.dirty = False

    def over(self, bx, d):
        """The nodes of a depth over a box, whatever their height."""
        s = self.span / 2 ** d
        return [(d, x, y, z) for x in range(int((bx[0] - self.x0) // s), int((bx[2] - self.x0) // s) + 1)
                for y in range(int((bx[1] - self.y0) // s), int((bx[3] - self.y0) // s) + 1)
                for z in self.cols.get((d, x, y), ())]

    def walk(self, boxes):
        """Read the hierarchy's pages over the boxes, EPT_PAR at a time. A page that can't be read stays -1."""
        import netfetch
        failed, n = set(), 0

        def page(k):
            try:
                j = netfetch.fetch("GET", f"{EPT_ROOT}/{self.name}/ept-hierarchy/{'-'.join(map(str, k))}.json", timeout=60).json()
                return j if j.get("-".join(map(str, k)), -1) != -1 else None
            except Exception:                       # noqa: BLE001  not read now: what lies under it is not known
                return None
        while True:
            ask = sorted({k for b in boxes for d in range(self.deep) for k in self.over(b, d)
                          if self.nodes[k] == -1} - failed)
            if not ask:
                return n, len(failed)
            for k, j in zip(ask, _par(page, ask)):
                if j is None:
                    failed.add(k)
                else:
                    self._add(dict(nodes=j))
                    self.dirty = True
                    n += 1

    def coarse(self, tiles):
        """The tiles under no node of the last depth: whether the coarser nodes over them hold a ground point there. A
        node keeps the points its children have no room for or too few of (a survey's thin edge), so a missing child
        alone proves nothing: the coarser nodes' points are read (few files: 827 for the 17,582 tiles so proven in 56 surveys)."""
        import netfetch, tempfile
        keys = {t: [k for d in range(self.deep) for k in self.over(_tile_box(*t), d)] for t in tiles}
        keys = {t: ks for t, ks in keys.items() if all(self.nodes[k] != -1 for k in ks)}     # (else: not known)
        files = sorted({k for ks in keys.values() for k in ks if self.nodes[k] > 0})
        if not keys or (files and not pdal_ok()):
            return 0
        with tempfile.TemporaryDirectory(prefix="eptcoarse") as td:
            def get(k):
                p = f"{td}/{'-'.join(map(str, k))}.laz"
                try:
                    r = netfetch.fetch("GET", f"{EPT_ROOT}/{self.name}/ept-data/{'-'.join(map(str, k))}.laz", timeout=120)
                    if r.content[:4] != b"LASF":
                        return None
                    with open(p, "wb") as f:
                        f.write(r.content)
                    return p
                except Exception:                   # noqa: BLE001  not read now: the tiles under it are not known
                    return None
            got = dict(zip(files, _par(get, files)))
            keys = {t: ks for t, ks in keys.items() if all(got.get(k, "") is not None for k in ks)}
            xy = _ground_xy([p for p in got.values() if p], td)
        if xy is None:
            return len(files)
        # the tiles each ground point reaches (up to four, near a corner)
        hit = {(int(a), int(b)) for dx in (-PC_PAD, PC_PAD) for dy in (-PC_PAD, PC_PAD)
               for a, b in np.unique(np.floor((xy + (dx, dy)) / PC_TILE).astype(np.int64), axis=0)} if len(xy) else set()
        for t in keys:
            self.none[t] = int(t in hit)
        self.dirty = bool(keys) or self.dirty
        return len(files)


def _ground_xy(files, td):
    """x, y of the ground points (class 2) in LAZ files on disk, read by PDAL into one plain LAS; None when it fails."""
    if not files:
        return np.empty((0, 2))
    if len(files) > 64:
        parts = [_ground_xy(files[k:k + 64], td) for k in range(0, len(files), 64)]
        return None if any(p is None for p in parts) else np.concatenate(parts)
    out = f"{td}/ground.las"
    rc, _ = run_pdal([{"type": "readers.las", "filename": f} for f in files]
                     + [{"type": "filters.range", "limits": "Classification[2:2]"},
                        {"type": "writers.las", "filename": out, "minor_version": 2, "dataformat_id": 0,
                         "scale_x": 0.01, "scale_y": 0.01, "offset_x": "auto", "offset_y": "auto"}], PDAL_CAP_PC_S)
    if rc != 0 or not os.path.exists(out):
        return None
    with open(out, "rb") as f:
        h = f.read(227)
    at, rec, n = struct.unpack("<I", h[96:100])[0], struct.unpack("<H", h[105:107])[0], struct.unpack("<I", h[107:111])[0]
    if n == 0:
        return np.empty((0, 2))
    sx, sy, _, ox, oy, _ = struct.unpack("<6d", h[131:179])
    a = np.fromfile(out, dtype=np.dtype(dict(names=["x", "y"], formats=["<i4", "<i4"], offsets=[0, 4], itemsize=rec)),
                    count=n, offset=at)
    return np.column_stack([a["x"] * sx + ox, a["y"] * sy + oy])


def ept_tiles(name, tiles):
    """{(ix, iy): whether the grid tile may hold ground} of a USGS survey: False only when its octree proves there is no
    ground point (a survey's bounding box can hold large stretches it never flew: or_cascades, 2026-12-03, 561,000 blocks
    gridded in 78 min for 98 reaches); anything not known is True, and gridded.
    Pages are read only over the tiles asked, EPT_PAR at a time: a whole walk is 2,282 pages for AK_Kenai_2008."""
    t0 = time.time()
    with _ept_lock:
        try:
            if name not in _ept:
                _ept[name] = _Octree(name)
            o = _ept[name]
        except Exception:                           # noqa: BLE001  its ept.json not read now: every tile is tried
            return {t: True for t in tiles}
        ask = [t for t in tiles if t not in o.none]
        try:
            pages, failed = o.walk([_tile_box(*t) for t in ask])
            ask = [t for t in ask if not o.over(_tile_box(*t), o.deep)]
            nodes = o.coarse(ask) if ask else 0
            if pages or failed or nodes:
                print(f"  {name}: {pages} index pages and {nodes} coarse nodes read ({time.time() - t0:.0f} s)"
                      + (f"; {failed} pages not read, the tiles under them are gridded" if failed else ""), flush=True)
        finally:
            try:
                o.save()
            except OSError:                         # the drive gone or full: known for this run only
                pass
        return {t: o.none.get(t, 1) == 1 for t in tiles}


NOAA_PC = "laz"            # NOAA Digital Coast's point clouds: laz/<vertical datum>/<id>/ (COPC or plain LAZ tiles)
_pc_tiles, _pc_tiles_lock = {}, threading.Lock()


def _title_dates(idx):
    """NOAA's collections with a date their own title contradicts, dated by the title (mid-year): the catalogue takes the
    dates from the points' GPS times, and where those count seconds of a week it says September 14-20, 2011 (the
    billionth GPS second) whatever the year flown (178 of 751 collections; 19 more say 1970-1980 or 2038-2049)."""
    for e in idx:
        t = str(e.get("title") or "")
        for part in (t.split(":")[0], t):
            ys = [int(y) for y in re.findall(r"\b(19[89]\d|20[0-4]\d)\b", part)]
            if ys:
                if not min(ys) - 1 <= int((e.get("date") or "0")[:4]) <= max(ys) + 1:
                    e["date"] = f"{max(ys)}-07-01"
                break
    return idx


def noaa_pc_index(cache):
    """NOAA Digital Coast's point-cloud collections (laz/stac/catalog.json: 722 on 2026-12-10), like ept_index: name
    "noaa-<datum>-<id>", bounds in EPSG:3857, date (the collection's end), title; kept beside the store, refreshed
    monthly, a refresh that fails keeping the last whole copy. Collections on the same flights as a DEM the catalogue
    holds are still listed: a window is gridded from a point cloud only where no DEM gives ground (or, see
    add_point_clouds, where the point cloud is the newer survey)."""
    import netfetch
    from concurrent.futures import ThreadPoolExecutor
    from pyproj import Transformer
    home = f"{STORE}/_index" if store_ok() else cache
    os.makedirs(home, exist_ok=True)
    p = f"{home}/noaa_pc_index.json"
    if os.path.exists(p) and (STORE_ONLY or time.time() - os.path.getmtime(p) < REFRESH_DAYS * 86400):
        try:
            return _title_dates(json.load(open(p)))
        except ValueError:
            pass
    if STORE_ONLY:
        return []

    def refresh():
        r = netfetch.fetch("GET", f"{NOAA}/{NOAA_PC}/stac/catalog.json", timeout=120)
        links = sorted({l["href"] for l in r.json().get("links", []) if "/stac/collection.json" in l.get("href", "")})
        to_m = Transformer.from_crs(4326, 3857, always_xy=True)

        def one(h):
            try:
                rr = netfetch.fetch("GET", h, timeout=60, ok=lambda r_: r_.status_code in (200, 403, 404))
                if rr.status_code != 200:
                    return h, None
                j = rr.json()
                m = re.search(r"/laz/([^/]+)/(\d+)/", h)
                b = j["extent"]["spatial"]["bbox"][0]
                end = (j["extent"].get("temporal", {}).get("interval") or [[None, None]])[0][1]
                x0, y0 = to_m.transform(max(b[0], -179.9), max(b[1], -85)); x1, y1 = to_m.transform(min(b[2], 179.9), min(b[3], 85))
                return h, dict(name=f"noaa-{m.group(1)}-{m.group(2)}", datum=m.group(1), id=m.group(2), title=j.get("title"),
                               bounds=[x0, y0, x1, y1], date=(end or "")[:10] or None, points=None)
            except (ValueError, KeyError, IndexError, AttributeError, TypeError):
                return h, None
        import re as _re
        with ThreadPoolExecutor(16) as ex:
            got = list(ex.map(one, links))
        idx = [c for _, c in got if c]
        with open(f"{p}.{os.getpid()}.tmp", "w") as f:
            json.dump(idx, f)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
        return idx
    import re
    try:
        js = netfetch.keep_old(p, refresh, "NOAA point-cloud index")
        return _title_dates(json.load(open(p)) if js is None else js)
    except Exception:                              # noqa: BLE001  never fetched: no NOAA point clouds this build
        return []


def noaa_pc_tiles(name, cache=None):
    """[(url, srs, minx, miny, maxx, maxy in EPSG:3857)] of a NOAA point-cloud collection, from its tile index
    (tileindex_*.zip beside the tiles), kept beside the store; None when it could not be read now (asked again the next
    time: until 2026-12-25 a failed read counted as a collection without tiles for the build, and so did every
    collection of 1,000 or more tiles, whose index lies past the first page of the bucket's listing)."""
    import netfetch, zipfile, io, tempfile, re
    with _pc_tiles_lock:
        if name in _pc_tiles:
            return _pc_tiles[name]
    _, datum, cid = name.split("-", 2)
    home = f"{STORE}/_index/noaa_pc" if store_ok() else None
    p = f"{home}/{name}.json" if home else None
    out = None
    if p and os.path.exists(p):
        try:
            out = json.load(open(p))
        except ValueError:
            out = None
    if out is None:
        try:
            r = netfetch.fetch("GET", f"{NOAA}/", timeout=60, params={"list-type": 2, "prefix": f"{NOAA_PC}/{datum}/{cid}/tileindex"})
            ks = re.findall(r"<Key>([^<]+)</Key>", r.text)              # (all 751 collections have one, 2026-12-25)
            z = netfetch.fetch("GET", f"{NOAA}/{next(k for k in ks if k.endswith('.zip'))}", timeout=300)
            import geopandas as gpd
            with tempfile.TemporaryDirectory(prefix="tix") as td:
                zipfile.ZipFile(io.BytesIO(z.content)).extractall(td)
                shp = next(f for f in os.listdir(td) if f.endswith(".shp"))
                g = gpd.read_file(f"{td}/{shp}")
            srs = g["srs"].astype(str).values if "srs" in g.columns else [str(g.crs)] * len(g)
            m = g.to_crs(3857)
            out = [[u, sr, *map(float, b)] for u, sr, b in zip(g["url"], srs, m.geometry.bounds.values)]
            if p:
                os.makedirs(home, exist_ok=True)
                with open(f"{p}.{os.getpid()}.tmp", "w") as f:
                    json.dump(out, f)
                os.replace(f"{p}.{os.getpid()}.tmp", p)
        except Exception:                          # noqa: BLE001  not read now
            return None
    with _pc_tiles_lock:
        _pc_tiles[name] = out
    return out


_noaa_boxes = {}         # collection -> (its tile list, the boxes as an array)


def noaa_near(name, *boxes):
    """For each box (EPSG:3857), whether a tile of a NOAA collection touches it; None when its index could not be read."""
    tl = noaa_pc_tiles(name)
    if tl is None:
        return None
    if _noaa_boxes.get(name, (None,))[0] is not tl:
        _noaa_boxes[name] = (tl, np.array([r[2:6] for r in tl], float).reshape(-1, 4))
    b = _noaa_boxes[name][1]
    return [bool(((b[:, 0] <= x1) & (b[:, 2] >= x0) & (b[:, 1] <= y1) & (b[:, 3] >= y0)).any()) for x0, y0, x1, y1 in boxes]


def noaa_tiles(name, tiles):
    """{(ix, iy): whether the grid tile may hold points} of a NOAA collection, as ept_tiles; None when its tile index
    could not be read. The index's boxes are the files' own headers (the same to the last digit in 821 files of 7
    collections, 2026-12-25), so no header is read."""
    tiles = list(tiles)
    near = noaa_near(name, *[_tile_box(*t) for t in tiles])
    return None if near is None else dict(zip(tiles, near))


def pc_tiles(name, tiles):
    """{(ix, iy): False where the survey certainly has no ground, True where it may have} or None: not known at all."""
    return (noaa_tiles if name.startswith("noaa-") else ept_tiles)(name, tiles)


def _fetch_noaa_pc(url, have, miss):
    """A NOAA point-cloud tile's missing blocks, like _fetch_pc: the ground points (class 2) of the collection's tiles over
    the blocks (COPC tiles read by polygon, plain LAZ tiles read whole), reprojected to EPSG:3857, gridded at 2 m by PDAL."""
    import subprocess, tempfile
    from pyproj import Transformer
    from shapely.ops import transform as sh_transform
    name, ix, iy, T = _pc_grid(url)
    n = PC_TILE // PC_RES
    polys = []
    for bx_, by_ in miss:
        x0, y1 = T * (bx_ * PC_BLOCK, by_ * PC_BLOCK)
        polys.append(box(x0, y1 - PC_BLOCK * PC_RES, x0 + PC_BLOCK * PC_RES, y1))
    poly = shapely.union_all(polys).buffer(PC_RES * 4, join_style=2)
    pb = poly.bounds
    tl = noaa_pc_tiles(name)
    if tl is None:                                 # (never written down as blocks without ground)
        raise RuntimeError(f"{name}: its tile index could not be read")
    tl = [t for t in tl if not (t[4] < pb[0] or t[2] > pb[2] or t[5] < pb[1] or t[3] > pb[3])]
    x0, y1 = T * (0, 0)
    g = np.full((n, n), NODATA, np.float32)
    if tl:
        with tempfile.TemporaryDirectory(prefix="pcgrid") as td:
            out = f"{td}/g.tif"
            stages = []
            for k, (u, sr, *_b) in enumerate(tl):
                to_f = Transformer.from_crs(3857, sr, always_xy=True).transform
                pf = sh_transform(to_f, poly)
                rd = "readers.copc" if u.endswith(".copc.laz") else "readers.las"
                st = {"type": rd, "filename": u, "tag": f"r{k}", "override_srs": sr}
                if rd == "readers.copc":
                    st["polygon"] = pf.wkt
                stages.append((st, pf.wkt))
            pipe = []
            for st, wkt in stages:
                pipe.append(st)
                if st["type"] == "readers.las":
                    pipe.append({"type": "filters.crop", "polygon": wkt, "inputs": [st["tag"]], "tag": st["tag"] + "c"})
            ins = [(st["tag"] + "c") if st["type"] == "readers.las" else st["tag"] for st, _ in stages]
            pipe += [{"type": "filters.merge", "inputs": ins},
                     {"type": "filters.range", "limits": "Classification[2:2]"},
                     {"type": "filters.reprojection", "out_srs": "EPSG:3857"},
                     {"type": "writers.gdal", "filename": out, "resolution": PC_RES, "output_type": "idw", "window_size": 4,
                      "bounds": f"([{x0},{x0 + PC_TILE - 0.001}],[{y1 - PC_TILE},{y1 - 0.001}])", "data_type": "float32",
                      "nodata": NODATA}]
            rc, txt = run_pdal(pipe, PDAL_CAP_NOAA_S)
            if rc != 0 or not os.path.exists(out):    # (as in _fetch_pc: a failed read is never "no ground")
                raise RuntimeError(f"pdal: {txt.strip()[-160:]}")
            with rasterio.open(out) as s_:
                a = s_.read(1).astype(np.float32)
            g[:a.shape[0], :a.shape[1]] = a[:n, :n]
    g[g < -1000] = NODATA
    g = np.where(g == NODATA, g, np.round(g, 2))
    got = {(bx_, by_): g[by_ * PC_BLOCK:(by_ + 1) * PC_BLOCK, bx_ * PC_BLOCK:(bx_ + 1) * PC_BLOCK] for bx_, by_ in miss}
    p = path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    prof = dict(driver="GTiff", dtype="float32", count=1, width=n, height=n, crs=rasterio.crs.CRS.from_epsg(3857),
                transform=T, nodata=NODATA, tiled=True, blockxsize=PC_BLOCK, blockysize=PC_BLOCK, compress="deflate",
                predictor=3, zlevel=6, sparse_ok=True)
    _write_tile(p, prof, have, got, PC_BLOCK, url)
    return len(got)


def _ground(url):
    """{block: whether it holds ground} of the blocks a point cloud's grid tile holds: gridded, with or without ground."""
    try:
        with rasterio.open(path_of(url)) as s:
            hv = [tuple(map(int, b.split("_"))) for b in s.tags().get("BLOCKS", "").split(",") if b]
            a = s.read(1) != NODATA
    except rasterio.errors.RasterioIOError:
        return {}
    return {(x, y): bool(a[y * PC_BLOCK:(y + 1) * PC_BLOCK, x * PC_BLOCK:(x + 1) * PC_BLOCK].any()) for x, y in hv}


def _pc_year(e):
    d = e.get("date") or _name_date(e["name"])
    try:
        return int(str(d)[:4])
    except (TypeError, ValueError):
        return 0


PC_NEWER_BY = 2     # years: a point cloud this much newer than the DEM a reach was read from is newer flight, not a copy


def add_point_clouds(cat, crs, windows, cache, newer_than=None):
    """For windows no DEM gives ground: the point-cloud tiles over them, from the newest survey whose blocks there
    aren't known to be empty (one survey a window per call: call again for the windows still without ground), each
    survey a unit after every DEM survey in the catalogue. (catalogue, {url: blocks} to make)

    newer_than (a year per window): the "newest point cloud over a reach" pass (2026-12-10): only surveys PC_NEWER_BY or
    more years newer than the DEM read there, ranked among the DEM surveys by year so Lidar.read takes them first.
    cat.pc_unit_of {window index: "PC:<survey>@<year>"} records which windows got one; cat.pc_unread the windows for
    which a newer survey's index could not be read (they went on to the next survey: to be tried again next build)."""
    import pandas as pd, geopandas as gpd
    from rasterio.warp import transform_bounds
    idx = ept_index(cache) + noaa_pc_index(cache)
    cat.pc_unit_of, cat.pc_unread = {}, set()
    need, rows = {}, {}
    if not idx or not windows:
        return cat, {}
    here = rasterio.crs.CRS.from_epsg(crs)
    merc = rasterio.crs.CRS.from_epsg(3857)
    eb = [box(*e["bounds"]) for e in idx]
    tree = shapely.STRtree(eb)
    grounds = {}                                    # grid tile -> {block held: whether it holds ground}

    def ground(url):
        if url not in grounds:
            grounds[url] = _ground(url) if os.path.exists(path_of(url)) else {}
        return grounds[url]
    todo, mbs, pick = {}, {}, {}                    # window -> its surveys still to look at, newest first; its survey
    for wi, w in enumerate(windows):
        mbs[wi] = transform_bounds(here, merc, *w)
        hits = sorted(tree.query(box(*mbs[wi]), predicate="intersects"),
                      key=lambda k: (idx[k].get("date") or _name_date(idx[k]["name"], "1900-01-01"), -k), reverse=True)
        todo[wi] = [k for k in hits if newer_than is None or _pc_year(idx[k]) >= newer_than[wi] + PC_NEWER_BY]
    # every window's next survey at once, so that each survey's index is asked for all its tiles in one go
    while todo:
        now, ask = {}, {}
        for wi in list(todo):
            if not todo[wi]:
                del todo[wi]
                continue
            nm, mb, mine = idx[todo[wi][0]]["name"], mbs[wi], {}
            for ix in range(int(mb[0] // PC_TILE), int(mb[2] // PC_TILE) + 1):
                for iy in range(int(mb[1] // PC_TILE), int(mb[3] // PC_TILE) + 1):
                    url = f"ept://{nm}/{ix}_{iy}.tif"
                    b = blocks_for(tile_meta(url), mb, bs=PC_BLOCK)
                    if STORE_ONLY:          # only blocks on disk count: a tile without them must not hide an older survey
                        b &= set(ground(url))
                    if b:
                        mine[url] = (b, (nm, ix, iy))
                        # (blocks held were gridded already: no index is read for them, and none ever in store-only)
                        if not b <= set(ground(url)):
                            ask.setdefault(nm, set()).add((ix, iy))
            now[wi] = mine
        may = {nm: pc_tiles(nm, ts) for nm, ts in sorted(ask.items())}
        for wi, mine in now.items():
            k = todo[wi].pop(0)
            m = may.get(idx[k]["name"], {})
            if m is None:                           # its tile index could not be read: not "no points there"
                cat.pc_unread.add(wi)
                m = {}
                mine = {u: v for u, v in mine.items() if v[0] <= set(ground(u))}
            mine = {u: (b, r) for u, (b, r) in mine.items() if m.get(r[1:], True)}
            nm, mb = idx[k]["name"], mbs[wi]        # (NOAA's index is finer than a grid tile: held against the window too)
            if m and nm.startswith("noaa-") and noaa_near(nm, (mb[0] - PC_PAD, mb[1] - PC_PAD, mb[2] + PC_PAD, mb[3] + PC_PAD)) == [False]:
                continue
            if any(ground(u).get(x, True) for u, (b, _) in mine.items() for x in b):       # (a block not held: may have)
                pick[wi] = (k, mine)                # one survey a window per call
                del todo[wi]
            # else: no points there, or gridded before with no ground: the next survey
    for wi in sorted(pick):
        k, mine = pick[wi]
        for u, (b, r) in mine.items():
            need.setdefault(u, set()).update(b)
            rows[u] = r
        cat.pc_unit_of[wi] = f"PC:{idx[k]['name']}@{_pc_year(idx[k])}"
    if not rows:
        return cat, {}
    dates = {e["name"]: e.get("date") for e in idx}
    t = pd.DataFrame([dict(title=u[6:], url=u, pub=None, project=f"PC:{nm}", survey=nm, src="pc",
                           date=dates.get(nm) or _name_date(nm)) for u, (nm, ix, iy) in rows.items()])
    geo = gpd.GeoSeries([box(ix * PC_TILE, iy * PC_TILE, (ix + 1) * PC_TILE, (iy + 1) * PC_TILE)
                         for nm, ix, iy in rows.values()], crs=3857).to_crs(4326)
    t = gpd.GeoDataFrame(t, geometry=geo.values, crs=4326)
    t["bbox"] = [dict(minX=g.bounds[0], minY=g.bounds[1], maxX=g.bounds[2], maxY=g.bounds[3]) for g in t.geometry]
    tiles = gpd.GeoDataFrame(pd.concat([cat.tiles, t], ignore_index=True), geometry="geometry", crs=4326)
    u = t.dissolve("project", aggfunc={"date": "max", "src": "first"}).reset_index().rename(columns={"date": "rank_date"})
    u["workunit"] = u["project"]
    u["tiles_as"] = u["project"]
    units = gpd.GeoDataFrame(pd.concat([cat.units, u[["workunit", "tiles_as", "src", "rank_date", "geometry"]]],
                                       ignore_index=True), geometry="geometry", crs=4326)
    cat.tiles, cat.units = tiles, units             # (point clouds last: appended after every DEM survey)
    if newer_than is not None:                      # newest first among them all: a newer point cloud is read first
        y = pd.to_datetime(units["rank_date"].astype(str).str[:10], errors="coerce").dt.year.fillna(1900).astype(int)
        pri = units["src"].map({"1m": 0, "opr": 1, "noaa": 2, "dogami": 3, "user": 3, "ags": 3, "uav": -1, "pasda": 3, "ot": 3, "pc": 5}).fillna(4)
        order = pd.DataFrame(dict(y=y.values, p=pri.values)).sort_values(["y", "p"], ascending=[False, True]).index
        cat.units = units.iloc[order].reset_index(drop=True)
    return cat, need


class Lidar:
    """Windows on the area's 1 m grid, read only from the store: a block not held reads as no data."""

    def __init__(self, cat, crs):
        self.crs = rasterio.crs.CRS.from_epsg(crs)
        self.tiles = cat.tiles.to_crs(crs)
        self.units = cat.units.to_crs(crs)
        self.units = self.units[self.units.tiles_as.isin(set(self.tiles["project"]))].reset_index(drop=True)
        self._open = {}

    def close(self):
        for s in self._open.values():
            if s is not None:
                s.close()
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
            e = _in_units(src.crs, 8.0, (sb[1] + sb[3]) / 2)                             # 8 m, in the tile's units
            sx0, sy0, sx1, sy1 = max(sb[0] - e, l), max(sb[1] - e, b), min(sb[2] + e, r), min(sb[3] + e, t)
            if sx1 - sx0 < 2 * res or sy1 - sy0 < 2 * res:
                return a
            win = rasterio.windows.from_bounds(sx0, sy0, sx1, sy1, src.transform).round_offsets().round_lengths()
            arr = src.read(1, window=win).astype(np.float32)
            arr[arr < -1000] = NODATA
            dst = np.full((H, W), NODATA, np.float32)
            kw = dict(src_transform=src.window_transform(win), src_crs=src.crs, dst_transform=from_origin(x0, y1, res, res),
                      dst_crs=self.crs, src_nodata=NODATA, dst_nodata=NODATA)
            reproject(arr, dst, resampling=Resampling.bilinear, **kw)
            if (dst == NODATA).any():
                # bilinear leaves the half cell along the tile's edge empty (it needs the next tile's cells): a seam of
                # no data between two tiles of a survey, which no path crosses. Those cells from the nearest cell.
                near = np.full((H, W), NODATA, np.float32)
                reproject(arr, near, resampling=Resampling.nearest, **kw)
                dst = np.where(dst == NODATA, near, dst)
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
        no gap over max_gap inside geom; failing that, from the surveys together (newest first) when they leave no
        such gap, named after the one that gave most of the ground inside geom; (None, transform, None) when they
        don't either."""
        x0, y0, x1, y1 = (float(np.floor(bounds[0])), float(np.floor(bounds[1])),
                          float(np.ceil(bounds[2])), float(np.ceil(bounds[3])))
        T = from_origin(x0, y1, 1.0, 1.0)
        bx = box(x0, y0, x1, y1)
        m = None
        if geom is not None:
            m = features.geometry_mask([geom], out_shape=(int(y1 - y0), int(x1 - x0)), transform=T, invert=True)
        mos, gave = None, {}                        # the surveys together; the cells of geom each one filled first
        for _, u in _cands(self.units, bx).iterrows():
            t = self.tiles[(self.tiles["project"] == u["tiles_as"]) & self.tiles.intersects(bx)]
            if not len(t):
                continue
            a = None
            for url in t.url:
                part = self._read_tile(url, x0, y0, x1, y1)
                a = part if a is None else np.where(np.isnan(a), part, a)
            mm = m if m is not None else np.ones(a.shape, bool)
            wu = str(u["workunit"])
            gave[wu] = gave.get(wu, 0) + int(((np.isnan(mos) if mos is not None else True) & ~np.isnan(a) & mm).sum())
            mos = a if mos is None else np.where(np.isnan(mos), a, mos)
            if mm.any() and np.isnan(a[mm]).mean() > max_gap:
                continue
            return self._fill(a, mm, m), T, wu
        # no one survey covers the window (a reach across two surveys' edge): the surveys together, newest first, each
        # filling only where the ones before it have no ground (their heights agree within about 0.2 m). The name was the
        # first survey's read until 2026-12-29, whatever it gave: Oregon creeks named flights that begin miles away
        if mos is not None:
            mm = m if m is not None else np.ones(mos.shape, bool)
            if not (mm.any() and np.isnan(mos[mm]).mean() > max_gap):
                return self._fill(mos, mm, m), T, max(gave, key=gave.get)       # (a tie: the newer)
        return None, T, None

    @staticmethod
    def _fill(a, mm, m):
        hole = np.isnan(a) & mm
        if hole.any() and (~np.isnan(a)).any():
            # small holes (voids a survey left, under the max_gap share) from the nearest ground, as the 1 m
            # product's own voids are filled: a path never stops at one
            import scipy.ndimage as ndi
            _, (ri, ci) = ndi.distance_transform_edt(np.isnan(a), return_indices=True)
            a = np.where(hole, a[ri, ci], a)
        if m is not None:
            a = np.where(m, a, np.nan)
        return a


OPR_DATASET = "Original Product Resolution (OPR) Digital Elevation Model (DEM)"
NOAA = "https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com"
REFRESH_DAYS = 30
AGAIN_S = 60             # the wait before a source of the tile lists that failed is asked once more


def _name_date(name, fallback=None):
    """A survey's year from its name (..._2015, ..._D24, ..._B22 -> mid-year), else the fallback date."""
    import re
    m = re.search(r"_((?:19|20)\d\d)(?:_|$)", name) or re.search(r"_[A-Z]((?:1|2)\d)(?:_|$)", name)
    if not m:
        return fallback
    y = m.group(1)
    return f"{y if len(y) == 4 else '20' + y}-07-01"


def _opr_tiles(bounds_ll):
    import lakelidar
    out = []
    for x in lakelidar.tnm_items(OPR_DATASET, bounds_ll):
        u = x.get("downloadURL", "")
        if not u.endswith(".tif") or "/OPR/Projects/" not in u:
            continue
        proj, wu = u.split("/OPR/Projects/")[1].split("/")[:2]
        out.append(dict(title=x["title"], url=u, bbox=x["boundingBox"], pub=x.get("publicationDate"),
                        project=wu, survey=proj, src="opr", date=_name_date(wu, _name_date(proj, x.get("publicationDate")))))
    return out


def s3_keys(bucket, prefix, stop=None, timeout=120, **more):
    """Every key of an S3 bucket under `prefix`, page by page: one answer names 1,000 at most, and what came after them
    was never seen (NOAA's Kachemak Bay 2023 survey and Los Angeles' of 2015: the file that lists their tiles is named
    after 1,000 others). stop(key): no further page once a key meets it."""
    import netfetch, html
    keys, tok = [], None
    while True:
        r = netfetch.get(bucket.rstrip("/") + "/", timeout=timeout, params={
            "list-type": 2, "prefix": prefix, **more, **({"continuation-token": tok} if tok else {})})
        r.raise_for_status()
        new = [html.unescape(k) for k in re.findall(r"<Key>([^<]+)</Key>", r.text)]
        keys += new
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", r.text)
        if not m or (stop and any(map(stop, new))):
            return keys
        tok = html.unescape(m.group(1))


def _noaa_tiles(bounds_ll, cache):
    """NOAA's DEM tiles over the box, from each dataset's STAC (collections listed once a month for all of NOAA's
    DEMs, kept in noaa_collections.json; items read only for the collections over the box)."""
    import re, netfetch
    from concurrent.futures import ThreadPoolExecutor
    w, s, e, n = bounds_ll
    pc = f"{cache}/noaa_collections.json"
    cols = None
    if os.path.exists(pc) and time.time() - os.path.getmtime(pc) < REFRESH_DAYS * 86400:
        j = json.load(open(pc))
        # a whole list only (dict with every dataset the bucket listed accounted for); the old plain list could be
        # partial: a collection whose request failed was dropped (w_nc 2026-12: 76 of 498, NC_postHelene_2025 missing)
        if isinstance(j, dict) and j.get("listed") == len(j.get("cols", [])) + len(j.get("no_stac", [])):
            cols = j["cols"]
    if cols is None:
        names, tok = [], None
        while True:
            r = netfetch.get(NOAA + "/", params={"list-type": 2, "prefix": "dem/", "delimiter": "/",
                                                  **({"continuation-token": tok} if tok else {})}, timeout=120)
            r.raise_for_status()
            names += re.findall(r"<Prefix>dem/([^<]+)/</Prefix>", r.text)
            m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", r.text)
            if not m:
                break
            tok = m.group(1)

        def col(nm):
            """(name, collection or None): None only for a dataset that has no STAC (404, or a collection without the
            fields read); a request that fails (after netfetch's tries) raises, so the whole refresh fails."""
            r = netfetch.fetch("GET", f"{NOAA}/dem/{nm}/stac/collection.json", timeout=60,
                               ok=lambda r_: r_.status_code in (200, 403, 404))
            if r.status_code != 200:
                return nm, None
            try:
                j = r.json()
                return nm, dict(name=nm, title=j.get("title"), bbox=j["extent"]["spatial"]["bbox"][0],
                                end=(j["extent"].get("temporal", {}).get("interval") or [[None, None]])[0][1])
            except (ValueError, KeyError, IndexError, TypeError):
                return nm, None
        def tried(nm):
            try:
                return col(nm)
            except Exception as ex_:               # noqa: BLE001  asked again below; the last failure is raised there
                return nm, ex_
        got, ask = [], names
        for pause, at_once in ((0, 12), (20, 6), (90, 3)):      # those that failed asked again, slower: one dropped request
            time.sleep(pause)                      # of 525 left the whole list out (kenai 2026-12-25: 974 reaches without
            with ThreadPoolExecutor(at_once) as ex:             # NOAA's 2018-24 surveys, 8 h of 2008's point cloud instead)
                res = list(ex.map(tried, ask))
            got += [r_ for r_ in res if not isinstance(r_[1], Exception)]
            bad_ = [r_ for r_ in res if isinstance(r_[1], Exception)]
            ask = [nm for nm, _ in bad_]
            if not ask or len(ask) > len(names) / 2:            # (most failed: the server is out)
                break
        if ask:
            raise bad_[0][1]
        cols = [c for _, c in got if c]
        no_stac = [nm for nm, c in got if c is None]
        with open(f"{pc}.{os.getpid()}.tmp", "w") as f:
            json.dump(dict(listed=len(names), cols=cols, no_stac=no_stac), f)
        os.replace(f"{pc}.{os.getpid()}.tmp", pc)
    out = []
    for c in cols:
        b = c["bbox"]
        if b[0] > e or b[2] < w or b[1] > n or b[3] < s:
            continue
        items = lambda k: k.endswith(".ndjson")         # the items file (noaa_items_m<id>.ndjson), asked by its name:
        ls_ = lambda pre: [k for k in s3_keys(NOAA, f"dem/{c['name']}/stac/{pre}", stop=items, timeout=60, delimiter="/")
                           if items(k)]
        nd = ls_("noaa_items") or ls_("")               # a big survey has thousands of files before it
        if not nd:
            print(f"NOTE: NOAA's {c['name']} is over the box and has no list of its tiles: not used", flush=True)
            continue
        r = netfetch.get(f"{NOAA}/{nd[0]}", timeout=600)
        r.raise_for_status()
        for line in r.text.splitlines():
            if not line.strip():
                continue
            it = json.loads(line)
            ib = it.get("bbox")
            href = (it.get("assets", {}).get("data") or {}).get("href", "")
            if not ib or not href.endswith(".tif") or ib[0] > e or ib[2] < w or ib[1] > n or ib[3] < s:
                continue
            pr = it.get("properties", {})
            d = (pr.get("end_datetime") or pr.get("datetime") or c.get("end") or "")[:10] or None
            out.append(dict(title=it.get("id"), url=href,
                            bbox=dict(minX=ib[0], minY=ib[1], maxX=ib[2], maxY=ib[3]), pub=pr.get("created"),
                            project=c["name"], survey=c["name"], src="noaa", date=d))
    return out


def noaa_list_whole(cache):
    """Whether the area's NOAA collection list is a whole one (every dataset the bucket listed accounted for); a
    tile list built on a partial one is made again (w_nc 2026-12: 76 of 498 collections)."""
    pc = f"{cache}/noaa_collections.json"
    try:
        j = json.load(open(pc))
    except (OSError, ValueError):
        return False
    return isinstance(j, dict) and j.get("listed") == len(j.get("cols", [])) + len(j.get("no_stac", []))


def _drop_coarse(c, cache):
    """The catalogue without OPR and NOAA surveys coarser than MAX_CELL_M (NOAA's 5 m sea-level mosaics): one tile's
    header each, kept in survey_cells.json. Until 2026-12-10 they stayed in and were skipped only after taking one of a
    window's two planned surveys. A header not readable now (offline): the survey stays (plan() still skips it)."""
    p = f"{cache}/survey_cells.json"
    try:
        cells = json.load(open(p))
    except (OSError, ValueError):
        cells = {}
    new = False
    for pr in sorted(set(c.tiles.loc[c.tiles["src"].isin(["opr", "noaa"]), "project"].dropna())):
        if pr in cells:
            continue
        url = c.tiles.loc[c.tiles["project"] == pr, "url"].iat[0]
        try:
            cells[pr] = float(_remote_meta(url)[7])
            new = True
        except Exception:                          # noqa: BLE001  not now: tried next build
            pass
    if new:
        with open(f"{p}.{os.getpid()}.tmp", "w") as f:
            json.dump(cells, f)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
    coarse = {pr for pr, v in cells.items() if v > MAX_CELL_M}
    if coarse:
        c.tiles = c.tiles[~c.tiles["project"].isin(coarse)].reset_index(drop=True)
        c.units = c.units[~c.units["tiles_as"].isin(coarse)].reset_index(drop=True)
    return c


def unit_years(cat):
    """{work unit: year} of the catalogue's surveys (their rank date)."""
    import pandas as pd
    y = pd.to_datetime(cat.units["rank_date"].astype(str).str[:10], errors="coerce").dt.year
    return {str(w): int(v) for w, v in zip(cat.units["workunit"], y) if v == v}


def unlisted_newer(old, new, years, listed):
    """Whether a line's own survey has gone from the lists while the newest one listed there is no newer: the line stays
    (a list cut short, or a survey its server withdrew, never sends a creek back to older ground). old, new: work units;
    years: unit_years(cat); listed: the catalogue's work units."""
    if not old or old in listed:
        return False
    y = _name_date(old)
    return y is not None and int(y[:4]) >= years.get(new, 0)


def years_behind(cat, crs, lines, read):
    """Per reach: how many years older the survey it was read from (read: work unit, "" for none) is than the newest
    survey over its midpoint (a survey whose outline and tiles both reach it); 0 where none newer, NaN unknown."""
    tiles = cat.tiles.to_crs(crs)
    units = cat.units.to_crs(crs)
    units = units[units.tiles_as.isin(set(tiles["project"]))].reset_index(drop=True)
    yr = unit_years(cat)
    uy = np.array([yr.get(str(w), np.nan) for w in units["workunit"]], float)
    ttree, utree = shapely.STRtree(tiles.geometry.values), shapely.STRtree(units.geometry.values)
    tproj, uas = tiles["project"].values, units.tiles_as.values
    mid = shapely.line_interpolate_point(np.asarray(lines, dtype=object), 0.5, normalized=True)
    out = np.full(len(mid), np.nan)
    for i, p in enumerate(mid):
        if read[i] and "@" in read[i]:                          # read from a point cloud: its year is in the name
            yr.setdefault(read[i], int(read[i].rsplit("@", 1)[1]))
        if not read[i] or read[i] not in yr:
            continue
        here = set(tproj[ttree.query(p, predicate="intersects")])
        ks = [k for k in utree.query(p, predicate="intersects") if uas[k] in here and uy[k] == uy[k]]
        newest = max((uy[k] for k in ks), default=yr[read[i]])
        out[i] = max(0.0, newest - yr[read[i]])
    return out


CHECK_HOURS = 12      # the sources' counts are asked at most this often a map (a kept list younger than REFRESH_DAYS)


def source_counts(bounds_ll):
    """How much each source lists over the box, from one small request each (no tile list read): {"opr": USGS OPR
    products in the box, "noaa": datasets in NOAA's bucket, "dogami": DOGAMI surveys over the box}. A source that
    doesn't answer is left out."""
    import netfetch, re, lakelidar
    w, s, e, n = bounds_ll
    out = {}
    try:
        out["opr"] = int(lakelidar._get(lakelidar.TNM, datasets=OPR_DATASET, bbox=f"{w},{s},{e},{n}", max=1,
                                        outputFormat="JSON").get("total"))
    except Exception:                              # noqa: BLE001
        pass
    try:
        names, tok = 0, None
        while True:
            r = netfetch.get(NOAA + "/", params={"list-type": 2, "prefix": "dem/", "delimiter": "/",
                                                  **({"continuation-token": tok} if tok else {})}, timeout=60)
            r.raise_for_status()
            names += len(re.findall(r"<Prefix>dem/([^<]+)/</Prefix>", r.text))
            m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", r.text)
            if not m:
                break
            tok = m.group(1)
        out["noaa"] = names
    except Exception:                              # noqa: BLE001
        pass
    if not (e < DG_BOX[0] or w > DG_BOX[2] or n < DG_BOX[1] or s > DG_BOX[3]):
        try:
            r = netfetch.get(f"{DOGAMI}/query", timeout=60, params=dict(
                where="Category = 1 AND Name NOT LIKE 'Ov%' AND ZOrder < 2050", geometry=f"{w},{s},{e},{n}",
                geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
                returnCountOnly="true", f="json"))
            r.raise_for_status()
            out["dogami"] = int(r.json()["count"])
        except Exception:                          # noqa: BLE001
            pass
    return out


def readers():
    """What lidar_more.json is made from in this code: the sources registered here, as one short hash. A source added
    to the code makes every kept list again (2026-12-25: Penn State's 2025 survey, registered on Dec 10, was missing
    from central_pa's list kept from that morning, and 63 mi of its creeks stayed on a 2019 survey). A change of how a
    source is read that finds more of it goes in here as well."""
    import hashlib
    return hashlib.sha1(json.dumps([sorted(AGS_SOURCES.items()), sorted(PASDA.items()), sorted(OT_RASTER.items()),
                                    sorted(OT_LAZ.items()), DOGAMI, UAV_PREFIX, "s3_keys: whole listings"], default=str).encode()).hexdigest()[:12]


def _opr_held(p):
    """How many OPR tiles a kept lidar_more.json holds."""
    try:
        return sum(r.get("src") == "opr" for r in json.load(open(p)))
    except (OSError, ValueError, AttributeError):
        return 0


def more_fresh(bounds_ll, cache, p):
    """Whether the kept lidar_more.json still lists what its sources list now (2026-12-21: a kept list hid a survey
    published inside its 30 days for up to 30 days). The counts of its sources when it was made are kept beside it
    (lidar_more_counts.json); asked again at most every CHECK_HOURS, a source that doesn't answer or an offline build
    leaves the list as it is. A list with no counts kept (made before this) is made again once it is a day old, and
    one made before a source was added to this code (readers()) at the next build with a network.
    (fresh, note or None)"""
    pc = f"{cache}/lidar_more_counts.json"
    try:
        meta = json.load(open(pc))
    except (OSError, ValueError):
        meta = None
    if meta is None:
        if time.time() - os.path.getmtime(p) < 86400:
            return True, None
        if not source_counts(bounds_ll):
            return True, None                      # (no source answers: the list as it is)
        return False, "OPR and NOAA lidar lists: no source counts kept, made again"
    held, said = _opr_held(p), int((meta.get("counts") or {}).get("opr") or 0)
    if held < 0.98 * said:                         # (a list cut short, from before tnm_items: 500 of 40,183)
        return False, f"USGS OPR tile list cut short ({held:,} of {said:,} tiles): made again"
    if time.time() - meta.get("checked", 0) < CHECK_HOURS * 3600 and meta.get("readers") == readers():
        return True, None
    now = source_counts(bounds_ll)
    if not now:
        return True, None                          # (nothing answered: offline, or every source down)
    if meta.get("readers") != readers():
        return False, "lidar lists: sources were added to the code since the list was made: made again"
    moved = {k: (meta.get("counts", {}).get(k), v) for k, v in now.items()
             if k in meta.get("counts", {}) and meta["counts"][k] != v}
    if moved:
        return False, "lidar lists changed at their sources (" + ", ".join(f"{k} {a} -> {b}" for k, (a, b) in moved.items()) + "): made again"
    meta["checked"] = time.time()
    try:
        with open(f"{pc}.{os.getpid()}.tmp", "w") as f:
            json.dump(meta, f)
        os.replace(f"{pc}.{os.getpid()}.tmp", pc)
    except OSError:
        pass
    return True, None


def more_tiles(bounds_ll, cache):
    """OPR and NOAA tiles over the box (lidar_more.json, kept while its sources list what they did when it was made,
    and at most REFRESH_DAYS; a refresh that fails keeps the last copy). (rows, note or None)"""
    import netfetch
    p = f"{cache}/lidar_more.json"
    why = None
    if os.path.exists(p) and STORE_ONLY:
        return json.load(open(p)), None
    if (os.path.exists(p) and time.time() - os.path.getmtime(p) < REFRESH_DAYS * 86400
            and os.environ.get("REFRESH") != "1" and noaa_list_whole(cache)):
        fresh, why = more_fresh(bounds_ll, cache, p)
        if fresh:
            return json.load(open(p)), None
    notes = [why] if why else []

    def refresh():
        srcs = (("opr", "USGS OPR tile list", lambda: _opr_tiles(bounds_ll)),
                ("noaa", "NOAA Digital Coast index", lambda: _noaa_tiles(bounds_ll, cache)),
                ("dogami", "DOGAMI lidar mosaic", lambda: _dogami_tiles(bounds_ll)),
                ("ags", "registered ImageServers (DWR, DGGS)", lambda: _ags_tiles(bounds_ll)),
                ("uav", "UVM drone lidar DEMs (VCGI)", lambda: _uav_tiles(bounds_ll)),
                ("pasda", "PASDA lidar (Stone Valley, Penn State campus)", lambda: _pasda_tiles(bounds_ll)),
                ("ot", "OpenTopography (Apple Fire, StREAM Lab)", lambda: _ot_tiles(bounds_ll, cache)))
        rows, failed, ask = [], [], srcs
        for again in (0, 1):                       # a source that failed is asked once more, after the others
            failed, left_ = [], []
            for src, what, f in ask:
                try:
                    rows += f()
                except Exception as ex:            # noqa: BLE001  one source down: the other still read
                    failed.append(f"{what} not read ({type(ex).__name__}: {str(ex)[:60]})")
                    left_.append((src, what, f))
            ask = left_
            if not ask or len(ask) > 2 or again:   # (more than two failed: the network is out)
                break
            time.sleep(AGAIN_S)
        notes.extend(failed)
        if len(failed) > 2 and os.path.exists(p):
            raise RuntimeError("; ".join(failed))  # the network is out: the last copy stays
        if failed and os.path.exists(p):           # one or two sources down: their rows of the last copy, the others' new
            try:                                   # ones (one silent server hid every other's new surveys, 2026-12-26)
                was = [r_ for r_ in json.load(open(p)) if r_.get("src") in {src for src, _, _ in ask}]
            except (OSError, ValueError):
                was = []
            rows += was
            notes.append(f"{len(was)} tiles of the last copy kept for " + ", ".join(what for _, what, _ in ask))
        with open(f"{p}.{os.getpid()}.tmp", "w") as f_:
            json.dump(rows, f_)
        os.replace(f"{p}.{os.getpid()}.tmp", p)
        if not failed:                             # what the sources list now, for more_fresh
            try:
                with open(f"{cache}/lidar_more_counts.json", "w") as f_:
                    json.dump(dict(counts=source_counts(bounds_ll), readers=readers(), checked=time.time(),
                                   made=time.time()), f_)
            except OSError:
                pass
        if failed:                                 # a partial list: tried again on the next build
            old = time.time() - (REFRESH_DAYS + 1) * 86400
            os.utime(p, (old, old))
        return rows
    try:
        rows = netfetch.keep_old(p, refresh, "OPR and NOAA lidar lists")
    except Exception:                              # noqa: BLE001  never fetched: the 1 m product alone
        return [], "; ".join(notes) or "OPR and NOAA lidar lists not fetched"
    if rows is None:
        rows = json.load(open(p))
        notes.append("OPR and NOAA lists not refreshed: the last copy used")
    return rows, ("; ".join(notes) or None)


def _add_more(c, rows):
    """The catalogue with OPR and NOAA tiles and their surveys added, all surveys ranked newest first."""
    import pandas as pd, geopandas as gpd
    tiles, units = c.tiles.copy(), c.units.copy()
    tiles["src"] = "1m"
    names1 = set(tiles["project"].dropna())
    if "project" in units.columns:
        names1 |= set(units.loc[units.tiles_as.isin(names1), "project"].dropna())
    if rows:
        t = pd.DataFrame(rows)
        # a survey already in the 1 m product is read there (OPR holds the same surveys, at their own cell size)
        t = t[~((t.src == "opr") & (t["project"].isin(names1) | t.survey.isin(names1)))]
        # a NOAA survey ranked by the year in its name when it has one, as an OPR survey is: its STAC end date can be
        # a reprocessing date (OLC_lanecnty_2015_8870 says 2026-10-30, and came before OR_Western_D23's 2023 survey)
        t["date"] = [_name_date(str(s_), d_) if sr_ == "noaa" else d_ for s_, sr_, d_ in zip(t.survey, t.src, t.date)]
        # NOAA's sea-level-rise viewer DEMs (SLR_*) are mosaics of older surveys, dated by the mosaic, not a flight
        # (CT's says 2023 and came before RI's 2022 survey on ne_ct): ranked last, a gap's fill only
        t.loc[(t.src == "noaa") & t.survey.astype(str).str.startswith("SLR_"), "date"] = "1900-01-01"
        t = gpd.GeoDataFrame(t, geometry=[box(b["minX"], b["minY"], b["maxX"], b["maxY"]) for b in t.bbox], crs=4326)
        tiles = gpd.GeoDataFrame(pd.concat([tiles, t], ignore_index=True), geometry="geometry", crs=4326)
    have = set(tiles["project"].dropna())
    if "project" in units.columns:
        units["tiles_as"] = [wk if wk in have else pr for wk, pr in zip(units["workunit"], units["project"])]
    units["src"] = units["tiles_as"].map(tiles.drop_duplicates("project").set_index("project")["src"]).fillna("1m")
    if "end" in units.columns:
        units["rank_date"] = units["end"]
    else:                                          # no work-unit index: the year in the survey's name, else publication
        units["rank_date"] = [_name_date(str(k), str(p)[:10] if p is not None else None)
                              for k, p in zip(units["tiles_as"], units.get("pub", [None] * len(units)))]
    # every tile project a survey: an OPR or NOAA one, and a 1 m product project whose name matches no work unit
    # (lexington_va 2026-12: VA_FEMA-NRCS_SouthCentral_2017_D17's 229 tiles were never read, and their OPR copy was
    # dropped as already in the 1 m product), dated by the year in its name, else its tiles' publication
    extra = sorted(set(tiles["project"].dropna()) - set(units["tiles_as"]))
    if extra:
        t = tiles[tiles["project"].isin(extra)].copy()
        if "date" not in t.columns:
            t["date"] = None
        t["date"] = [d_ if isinstance(d_, str) and d_ else _name_date(str(p_), str(pb_)[:10] if pb_ is not None else None)
                     for d_, p_, pb_ in zip(t["date"], t["project"], t.get("pub", [None] * len(t)))]
        u = t.dissolve("project", aggfunc={"date": "max", "src": "first"}).reset_index()
        u = u.rename(columns={"date": "rank_date"})
        u["workunit"] = u["project"]
        u["tiles_as"] = u["project"]
        units = gpd.GeoDataFrame(pd.concat([units, u[["workunit", "tiles_as", "src", "rank_date", "geometry"]]],
                                           ignore_index=True), geometry="geometry", crs=4326)
    d = pd.to_datetime(units["rank_date"].astype(str).str[:10], errors="coerce")
    # newest survey first, whatever its source; on the same year the 1 m product, then OPR, then NOAA (the user's
    # default 2026-12-03: newest, finest survey first; until 2026-12-10 the 1 m product came first and OPR and NOAA
    # surveys only filled its gaps, so a 2023-25 survey never replaced a 2014-17 one: w_nc, lexington_va, ne_ct, smokies)
    units["_y"] = d.dt.year.fillna(1900).astype(int)
    units["_pri"] = units["src"].map({"1m": 0, "opr": 1, "noaa": 2, "dogami": 3, "user": 3, "ags": 3, "uav": -1, "pasda": 3, "ot": 3}).fillna(4)
    units["_d"] = d.fillna(pd.Timestamp("1900-01-01"))
    units = units.sort_values(["_y", "_pri", "_d"], ascending=[False, True, False]).drop(
        columns=["_y", "_pri", "_d"]).reset_index(drop=True)
    c.tiles, c.units = tiles, units
    return c


def catalog(bounds_ll, cache):
    """_catalog(), with LIDAR_STORE_ONLY=1 cut to the tiles the store holds (and the user's own downloads)."""
    c, note = _catalog(bounds_ll, cache)
    if STORE_ONLY:
        here = np.array([u.startswith("file://") or os.path.exists(path_of(u)) for u in c.tiles.url], bool)
        c.tiles = c.tiles[here].reset_index(drop=True)
        msg = f"LIDAR_STORE_ONLY: {int(here.sum())} of {len(here)} listed tiles are in {STORE}; nothing downloaded"
        note = f"{note}; {msg}" if note else msg
    return c, note


def _catalog(bounds_ll, cache):
    """lakelidar.catalog(), or when USGS's work-unit index can't be read (it answered every query with an error on
    2026-12-01) and no catalogue is kept, one from the tile list alone: each project a survey covering its tiles,
    newest publication first. Kept apart (lidar_tiles_only.json), so 05d_lakes.py never reads it. (catalog, note)"""
    import pandas as pd, geopandas as gpd, lakelidar
    os.makedirs(cache, exist_ok=True)             # a new area's first build has no cache folder yet
    more, why_more = more_tiles(bounds_ll, cache) if os.environ.get("LIDAR_MORE", "1") == "1" else ([], None)
    more = list(more) + user_fetched_tiles(bounds_ll)
    for r_ in more:
        if r_.get("zf") is not None:
            _ZF_FIXED[r_["url"]] = float(r_["zf"])
    try:
        return _drop_coarse(_add_more(lakelidar.catalog(bounds_ll, cache), more), cache), why_more
    except Exception as ex:                       # noqa: BLE001
        why = f"{type(ex).__name__}: {str(ex)[:80]}"
    p = f"{cache}/lidar_tiles_only.json"
    items = None
    try:
        items = lakelidar.tnm_items("Digital Elevation Model (DEM) 1 meter", bounds_ll)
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
    # (no 1 m tiles at all, as over the Oregon Cascades in 2026: an empty catalogue, the gap fill added below)
    t = pd.DataFrame(js, columns=["title", "url", "bbox", "pub"])
    t["project"] = t["url"].str.extract(r"/1m/Projects/([^/]+)/")[0]
    tiles = gpd.GeoDataFrame(t, geometry=[box(b["minX"], b["minY"], b["maxX"], b["maxY"]) for b in t.bbox], crs=4326)
    if len(tiles):
        u = tiles.dissolve("project", aggfunc={"pub": "max"}).reset_index()
    else:
        u = gpd.GeoDataFrame(dict(project=[], pub=[]), geometry=[], crs=4326)
    u["workunit"] = u["project"]
    u["tiles_as"] = u["project"]
    u = u.sort_values("pub", ascending=False).reset_index(drop=True)

    class Cat:
        pass
    c = Cat()
    c.tiles, c.units = tiles, gpd.GeoDataFrame(u, geometry="geometry", crs=4326)
    why = (f"the work-unit index failed ({why}): surveys ranked by the year in their names" if len(tiles) else
           "no USGS 1 m DEM tiles here: the gap fill alone")
    return _drop_coarse(_add_more(c, more), cache), "; ".join(x for x in (why, why_more) if x)
