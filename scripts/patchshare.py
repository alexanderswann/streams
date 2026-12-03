"""How much of a reach's drainage lies inside a patch or catchment polygon (11_context.py's designations read as an
area, "broad": EBTJV / Trout Unlimited brook trout patches, Vermont's wild trout catchments, CT's broodstock areas).

A patch's designation speaks for the patch's own streams. A river that flows through a patch on its way from far
outside isn't one of them: Otter Creek near Leicester (1,233 km2 there, 476 sq mi) runs through a 286 km2 EBTJV patch
of "brook trout only" and read it, and its fish score, popup and calendar called a warm valley river full of browns,
bass and pike a brook-trout-only stream (the user, 2026-12-02). So a reach reads a broad designation only where most
of its drainage lies inside that polygon (11_context.py's PATCH_SHARE).

inside_km2(region, polys, reaches): on the box's D8 directions (03b_stitch.py's flowdir.tif), each polygon's cells
are counted down the paths that stay inside it, and a reach's figure is the count at its lowest cell inside the
polygon. Paths that leave a polygon and come back in, and the part of a polygon in another box, aren't counted: the
figure is a floor, and 11_context.py falls back to the polygon's whole area where the polygon reaches past the box."""
import numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from rasterio import features
import numba
from config import RES, derived_dir
from crossbox import D8


def _next(fdir):
    """Downstream neighbour of every cell (flat index); off-grid cells, sinks and flats point at themselves."""
    H, W = fdir.shape
    idx = np.arange(H * W, dtype=np.int64)
    rr, cc = np.divmod(idx, W)
    f = fdir.ravel()
    for code, (dr, dc) in D8.items():
        k = f == code
        rr[k] += dr
        cc[k] += dc
    off = (rr < 0) | (rr >= H) | (cc < 0) | (cc >= W)
    return np.where(off, idx, rr * W + cc)


@numba.njit(cache=True)
def _acc_inside(nxt, lab):
    """Cells counted down the D8 paths, each path only while it stays in the same label (lab >= 0); 0 outside."""
    n = nxt.size
    indeg = np.zeros(n, np.int32)
    for i in range(n):
        j = nxt[i]
        if lab[i] >= 0 and j != i and lab[j] == lab[i]:
            indeg[j] += 1
    acc = np.zeros(n, np.int32)
    stack = np.empty(n, np.int64)
    top = 0
    for i in range(n):
        if lab[i] >= 0:
            acc[i] = 1
            if indeg[i] == 0:
                stack[top] = i
                top += 1
    while top > 0:
        top -= 1
        i = stack[top]
        j = nxt[i]
        if j != i and lab[j] == lab[i]:
            acc[j] += acc[i]
            indeg[j] -= 1
            if indeg[j] == 0:
                stack[top] = j
                top += 1
    return acc


def inside_km2(region, polys, reaches, key="sid"):
    """polys: GeoDataFrame (area CRS) of broad polygons, its index the polygon id; reaches: GeoDataFrame with key and
    geometry. Returns a DataFrame key, poly, inside_km2 (cells of the polygon draining to the reach's lowest cell
    inside it, down paths that stay inside), past_box (the polygon reaches past this box's grid), for every reach with
    a cell inside a polygon."""
    with rasterio.open(f"{derived_dir(region)}/flowdir.tif") as src:
        fdir, T, shape = src.read(1), src.transform, src.shape
        box = shapely.box(*src.bounds)
    if polys.crs is not None and src.crs is not None and polys.crs != src.crs:
        polys, reaches = polys.to_crs(src.crs), reaches.to_crs(src.crs)
    nxt = _next(fdir)
    del fdir
    H, W = shape
    # points along each reach, one per cell length, as flat cell indices
    pts, keys = [], []
    for k_, g_ in zip(reaches[key], reaches.geometry):
        if g_ is None or g_.is_empty:
            continue
        d_ = np.arange(0.0, g_.length + RES / 2, RES / 2)
        p_ = shapely.line_interpolate_point(g_, d_)
        pts.append(np.c_[shapely.get_x(p_), shapely.get_y(p_)])
        keys.append(np.full(len(d_), k_, dtype=object))
    if not pts:
        return pd.DataFrame(columns=[key, "poly", "inside_km2", "past_box"])
    xy, kk = np.vstack(pts), np.concatenate(keys)
    rows, cols = rasterio.transform.rowcol(T, xy[:, 0], xy[:, 1])
    rows, cols = np.asarray(rows), np.asarray(cols)
    ok = (rows >= 0) & (rows < H) & (cols >= 0) & (cols < W)
    cell, kk = rows[ok] * W + cols[ok], kk[ok]
    out = []
    # polygons that overlap one another go in separate layers: a cell holds one label per layer
    left = polys[polys.intersects(box)]
    while len(left):
        layer, rest, taken = [], [], None
        for i_, g_ in zip(left.index, left.geometry):
            if taken is not None and taken.intersects(g_) and taken.intersection(g_).area > RES * RES:
                rest.append(i_)
            else:
                layer.append(i_)
                taken = g_ if taken is None else taken.union(g_)
        ids = np.asarray(layer)
        lab = features.rasterize(((left.geometry[i_], n_) for n_, i_ in enumerate(ids)), out_shape=shape,
                                 transform=T, fill=-1, dtype="int32").ravel()
        acc = _acc_inside(nxt, lab)
        lc = lab[cell]
        m_ = lc >= 0
        if m_.any():
            df = pd.DataFrame({key: kk[m_], "poly": ids[lc[m_]], "n": acc[cell[m_]]})
            df = df.groupby([key, "poly"], as_index=False).n.max()
            df["inside_km2"] = df.n * RES * RES / 1e6
            df["past_box"] = [not box.contains(polys.geometry[p_]) for p_ in df.poly]
            out.append(df.drop(columns="n"))
        left = left.loc[rest]
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=[key, "poly", "inside_km2", "past_box"])
