"""How the project's big grids are compressed on disk (smaller storage, stages 1 and 2; 2026-12-16).

Every option here is lossless: a grid written with them reads back to the same cells, bit for bit (NaN included).
Only the bytes on disk change. Measured on 2048 x 2048 windows of every map's files (in memory, 2026-12-16):

  grid             dtype     before (deflate or none)   zstd 9 + floating-point predictor (3)   read time
  dem_cond         float64   1.00                       0.66-0.73                               about 2x faster
  dem_filled       float32   1.00                       0.69                                    about 3x faster
  hike_minutes     float32   1.00                       0.75-0.84                               about 3x faster
  dem_10m          float32   1.00                       0.68                                    about 3x faster
  dem_tiles        float32   1.00 (stored as served)    0.53 (30 whole tiles)                   faster
  area_km2, flowdir, fill_depth: no gain (the predictor makes area_km2 twice as big), so they stay as they are.

dem_cond stays float64 and every float32 grid stays float32: FLAT_EPS (03_hydrology, 03b_stitch) is 1e-9 m, far
below float32's steps, and float32 rounding has already moved scores once (the edge-float32 patch, 2026-12-01).

A GDAL build without ZSTD (an older Linux wheel) falls back to deflate with the same predictor: still lossless, in
other bytes (tools/worker/compare_builds.py counts the same cells as the same content).
"""
import os

_ZSTD = None


def zstd_ok():
    """True when this GDAL writes ZSTD-compressed GeoTIFFs (checked once, in memory)."""
    global _ZSTD
    if _ZSTD is None:
        try:
            import numpy as np
            from rasterio.io import MemoryFile
            with MemoryFile() as mf:
                with mf.open(driver="GTiff", width=1, height=1, count=1, dtype="float32", compress="zstd",
                             predictor=3) as d:
                    d.write(np.zeros((1, 1, 1), "float32"))
            _ZSTD = True
        except Exception:  # noqa: BLE001 (any failure means: not available here)
            _ZSTD = False
    return _ZSTD


def smooth_float(dtype="float32"):
    """Creation options for a smooth float grid (elevations, minutes of walking): ZSTD level 9 with the floating-point
    predictor, tiled. For an integer grid, or a float grid of mostly blanks and steps, keep what the writer used."""
    import numpy as np
    if np.dtype(dtype).kind != "f":
        raise ValueError(f"smooth_float is for float grids, not {dtype}")
    if zstd_ok():
        return dict(compress="zstd", zstd_level=9, predictor=3, tiled=True)
    return dict(compress="deflate", predictor=3, tiled=True)


def write_downloaded_tiff(content, path):
    """Store a GeoTIFF a server sent (bytes) at path, compressed with smooth_float, through path + '.tmp'.
    The stored file's cells, georeference and nodata are checked against the download before it replaces path."""
    import numpy as np
    from rasterio.io import MemoryFile
    import rasterio
    with MemoryFile(content) as mf, mf.open() as s:
        a, prof, tags = s.read(), s.profile.copy(), s.tags()
    if a.dtype.kind != "f":
        with open(path + ".tmp", "wb") as f:
            f.write(content)
        os.replace(path + ".tmp", path)
        return
    for k in ("predictor", "blockxsize", "blockysize", "tiled", "compress", "interleave"):
        prof.pop(k, None)        # a served TIFF is often striped: its strip size is not a tile size
    prof.update(driver="GTiff", **smooth_float(a.dtype))
    with rasterio.open(path + ".tmp", "w", **prof) as d:
        d.write(a)
        if tags:
            d.update_tags(**tags)
    with rasterio.open(path + ".tmp") as d:
        b = d.read()
        same = (d.crs == prof.get("crs") and d.transform == prof.get("transform") and d.nodata == prof.get("nodata")
                and np.array_equal(a, b, equal_nan=True))
    if not same:
        os.remove(path + ".tmp")
        raise RuntimeError(f"{path}: the compressed copy does not read back as the download")
    os.replace(path + ".tmp", path)
