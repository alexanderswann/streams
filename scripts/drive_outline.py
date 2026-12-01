"""An area's outline from drive times: everything within MINUTES of its home, as one smooth polygon.

    ../.venv/bin/python drive_outline.py <grid.npz> <minutes> <out.geojson> [epsg] [home lon,lat] [oval]

The grid (npz: lats (m,), lons (n,), dur (m*n,) in minutes, row by row from the south-west; snap (m*n,) = metres from
the point to the road it was routed from) holds OSRM drive times from the home to points 0.1 deg x 0.125 deg apart
(lexington_va's, 2026-11-30: data/outlines/lexington_va_drive_grid.npz). A point more than SNAP_M from a road counts
as unreachable on its own; the outline then:
  - is the contour at MINUTES of the times, interpolated to 0.01 deg (a point off the roads takes its reachable
    neighbours' time, so a roadless ridge between two valleys within reach is inside),
  - keeps the one piece holding the home, with its holes filled (a mountain block circled by roads is in the map),
  - is closed and opened by SMOOTH_M (in the area's UTM zone): notches and spikes narrower than about twice that go,
  - is simplified to SIMPLIFY_M,
  - with "oval" (Lexington's, 2026-11-30, user: "make an oval that fits around the 2 hour shape and include everything
    within it"): is the smallest ellipse holding every piece within MINUTES (islands too, not only the home's piece),
    Khachiyan's minimum-volume enclosing ellipse of their outline points, drawn with OVAL_N points,
  - takes in whole every lake of LAKE_KM2 or more that its edge crosses with half or more of the lake inside, and leaves
    out the rest of such lakes (NHD HR LakePond / Reservoir, from the HU4 GeoPackages in data/raw/_national; a lake
    cut by the map's edge would be drawn in part, its outlet maybe outside). Lexington's 2 hours: Smith Mountain Lake
    (88 % inside), Claytor Lake (77 %) and Leesville Lake (61 %) taken in.
"""
import sys, numpy as np, shapely, geopandas as gpd
from scipy import ndimage
from shapely.geometry import Point

SNAP_M = 2000
SMOOTH_M = 6000
SIMPLIFY_M = 250
LAKE_KM2 = 0.08          # 8 ha, the size 03b's lake routing starts at
NATIONAL = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.dirname(
    __import__("os").path.abspath(__file__))), "data", "raw", "_national")


def lakes_whole(p, epsg):
    """p with each NHD lake its edge crosses taken in whole (half or more inside) or left out (less)."""
    import glob, pyogrio, pandas as pd
    bb = tuple(gpd.GeoSeries([p.buffer(5000)], crs=epsg).to_crs(4269).total_bounds)
    parts = []
    for f in sorted(glob.glob(f"{NATIONAL}/NHD_H_*_HU4_GPKG.gpkg")):
        lyr = next(l for l in pyogrio.list_layers(f)[:, 0] if l.lower() == "nhdwaterbody")
        w = gpd.read_file(f, layer=lyr, bbox=bb, columns=["gnis_name", "ftype", "areasqkm"])
        w.columns = [c.lower() if c != "geometry" else c for c in w.columns]
        parts.append(w[w.ftype.isin([390, 436]) & (w.areasqkm >= LAKE_KM2)].to_crs(epsg))
    w = pd.concat(parts, ignore_index=True)
    w = w[w.intersects(p.boundary)]
    for r in w.itertuples():
        share = r.geometry.intersection(p).area / r.geometry.area
        g = shapely.make_valid(r.geometry).buffer(50)
        p = p.union(g) if share >= 0.5 else p.difference(g)
        print(f"  {r.gnis_name if isinstance(r.gnis_name, str) and r.gnis_name else 'unnamed lake'} ({r.areasqkm:,.2f} km2): {share:.0%} inside, "
              f"{'taken in' if share >= 0.5 else 'left out'}")
    if p.geom_type != "Polygon":
        p = max(p.geoms, key=lambda q: q.area)
    return shapely.Polygon(p.exterior).simplify(20)


OVAL_N = 360


def min_ellipse(pts, tol=1e-7):
    """The minimum-area ellipse holding the points (Khachiyan): centre c and matrix A, x in it when (x-c)' A (x-c) <= 1."""
    P = np.asarray(pts, float)
    n, d = P.shape
    Q = np.vstack([P.T, np.ones(n)])
    u = np.full(n, 1 / n)
    while True:
        X = Q @ np.diag(u) @ Q.T
        M = np.einsum("ij,ji->i", Q.T @ np.linalg.inv(X), Q)
        j = int(np.argmax(M))
        step = (M[j] - d - 1) / ((d + 1) * (M[j] - 1))
        new = (1 - step) * u
        new[j] += step
        if np.linalg.norm(new - u) < tol:
            u = new
            break
        u = new
    c = P.T @ u
    A = np.linalg.inv(P.T @ np.diag(u) @ P - np.outer(c, c)) / d
    return c, A


def oval(pieces):
    """The smallest ellipse around the pieces (shapely polygons in metres), as a polygon of OVAL_N points."""
    hull = shapely.convex_hull(shapely.union_all(pieces))
    pts = np.asarray(hull.exterior.coords)[:-1]
    m = pts.mean(axis=0)
    c, A = min_ellipse((pts - m) / 1000)            # km about the middle: UTM metres are too big for the matrices
    c, A = c * 1000 + m, A / 1e6
    pts = pts
    w, v = np.linalg.eigh(A)
    t = np.linspace(0, 2 * np.pi, OVAL_N, endpoint=False)
    ring = c[:, None] + v @ np.vstack([np.cos(t) / np.sqrt(w[0]), np.sin(t) / np.sqrt(w[1])])
    e = shapely.Polygon(ring.T)
    # Khachiyan stops at a tolerance: widen by the little that may still lie outside
    far = max(shapely.distance(shapely.points(pts), e))
    return e if far == 0 else e.buffer(far + 1)


def outline(grid, minutes, epsg, home=None, make_oval=False):
    z = np.load(grid)
    lats, lons = z["lats"], z["lons"]
    dur = z["dur"].reshape(len(lats), len(lons)).astype(float)
    snap = z["snap"].reshape(dur.shape)
    bad = ~np.isfinite(dur) | (snap > SNAP_M)
    # an unreachable point takes the mean of its reachable neighbours (8 around it), repeated outward
    d = np.where(bad, np.nan, dur)
    for _ in range(4):
        nan = np.isnan(d)
        if not nan.any():
            break
        v = np.where(nan, 0, d)
        k = np.ones((3, 3))
        s = ndimage.convolve(v, k, mode="nearest")
        c = ndimage.convolve((~nan).astype(float), k, mode="nearest")
        d = np.where(nan & (c > 0), s / np.maximum(c, 1), d)
    d = np.where(np.isnan(d), 1e4, d)
    # 0.01 deg: bilinear between grid points
    fy, fx = 10, 12.5
    ny, nx = int((len(lats) - 1) * fy) + 1, int((len(lons) - 1) * fx) + 1
    yy, xx = np.meshgrid(np.linspace(0, len(lats) - 1, ny), np.linspace(0, len(lons) - 1, nx), indexing="ij")
    fine = ndimage.map_coordinates(d, [yy, xx], order=1)
    flat = np.linspace(lats[0], lats[-1], ny)
    flon = np.linspace(lons[0], lons[-1], nx)
    import rasterio.features, rasterio.transform
    dy, dx = flat[1] - flat[0], flon[1] - flon[0]
    tr = rasterio.transform.from_origin(flon[0] - dx / 2, flat[-1] + dy / 2, dx, dy)
    mask = (fine <= minutes)[::-1].astype("uint8")
    polys = [shapely.geometry.shape(g) for g, v in rasterio.features.shapes(mask, mask=mask.astype(bool), transform=tr) if v == 1]
    g = gpd.GeoSeries(polys, crs=4326).to_crs(epsg)
    if make_oval:
        return lakes_whole(oval(list(g.values)), epsg)
    if home is not None:
        hp = gpd.GeoSeries([Point(home)], crs=4326).to_crs(epsg).iloc[0]
        g = g[g.contains(hp)]
    else:
        g = g[g.area == g.area.max()]
    p = shapely.Polygon(g.iloc[0].exterior)                         # holes filled
    p = p.buffer(SMOOTH_M).buffer(-SMOOTH_M)                        # closed: notches go
    p = p.buffer(-SMOOTH_M).buffer(SMOOTH_M)                        # opened: spikes go
    if p.geom_type != "Polygon":                                    # opening may split off a thin piece
        p = max(p.geoms, key=lambda q: q.area)
    p = shapely.Polygon(p.exterior).simplify(SIMPLIFY_M)
    return lakes_whole(p, epsg)


if __name__ == "__main__":
    grid, minutes, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    epsg = int(sys.argv[4]) if len(sys.argv) > 4 else 26917
    home = tuple(map(float, sys.argv[5].split(","))) if len(sys.argv) > 5 else None
    make_oval = len(sys.argv) > 6 and sys.argv[6] == "oval"
    p = outline(grid, minutes, epsg, home, make_oval)
    s = gpd.GeoDataFrame(dict(minutes=[minutes], km2=[round(p.area / 1e6)]), geometry=[p], crs=epsg).to_crs(4326)
    s["geometry"] = s.geometry.set_precision(1e-5)
    s.to_file(out, driver="GeoJSON")
    print(f"{out}: {p.area / 1e6:,.0f} km2, {len(p.exterior.coords)} vertices")
