"""Where the terrain routing (03b's final flowdir) takes a creek's water off NHD HR's channel: a census for one area.

For every NHD HR stream line (StreamRiver 460, ArtificialPath 558, Connector 334) in each box, the D8 path is walked
from the first point of the line that drains A_MIN or more; the walk is "on" while a cell lies within NEAR cells of
the line itself or of a line NHD's network (NHDFlow) sends its water to within DOWN_KM; a departure is the last "on"
cell before OFF_MIN cells in a row that aren't. Each departure is then followed on (up to REJOIN_STEPS cells) to where
it comes back within NEAR cells of NHD's network downstream of the line within 40 km (a detour), or of a line whose
own way down meets it within 10 km (an arm or a neighbour), or nowhere (diverted). Departures are deduplicated by
cell. Read-only: reads the root's derived rasters, the national NHD HU4 files and the box's OSM roads.

python departures.py <root> <area> <out.csv>"""
import sys, os, time
import numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio, rasterio.features, pyogrio
from scipy import ndimage
from numba import njit

A_MIN = 0.25          # km2: walks start where the line drains this much
NEAR = 6              # cells (60 m): on NHD's network
OFF_MIN = 10          # cells off in a row (100 m) make a departure
DOWN_KM = 3.0         # the network a line's water may take within its walk
REJOIN_STEPS = 4000   # cells followed on from a departure
EXTRA = 200           # cells walked past the line's own length
STEP_M = 10.0

CODES = np.array([64, 128, 1, 2, 4, 8, 16, 32])
DRl = np.zeros(256, np.int64); DCl = np.zeros(256, np.int64)
for code, (dr, dc) in zip(CODES, ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))):
    DRl[code], DCl[code] = dr, dc


@njit(cache=False)
def is_on(near, poly, r, c, mark, pmark, stamp):
    n = near[r, c]
    if n >= 0 and mark[n] == stamp:
        return True
    p = poly[r, c]
    return p >= 0 and pmark[p] == stamp


@njit(cache=False)
def walk(fd, near, poly, start_r, start_c, maxsteps, mark, pmark, stamp, DR, DC, off_min):
    """-> (kind, dep_r, dep_c, steps): kind 0 = stayed on, 1 = departure, 2 = path ended (pit, flat, edge)"""
    H, W = fd.shape
    r, c = start_r, start_c
    lr, lc = r, c
    off = 0
    for s in range(maxsteps):
        k = fd[r, c]
        if k == 0 or (DR[k] == 0 and DC[k] == 0):
            return 2, lr, lc, s
        r2, c2 = r + DR[k], c + DC[k]
        if r2 < 0 or r2 >= H or c2 < 0 or c2 >= W or fd[r2, c2] == 0:
            return 2, lr, lc, s
        r, c = r2, c2
        if is_on(near, poly, r, c, mark, pmark, stamp):
            off = 0
            lr, lc = r, c
        else:
            off += 1
            if off >= off_min:
                return 1, lr, lc, s
    return 0, lr, lc, maxsteps


@njit(cache=False)
def follow(fd, near, poly, r, c, maxsteps, mark, pmark, stamp, DR, DC, on_min):
    """From a departure: steps until on_min cells in a row are on the marked network again; -> (kind, steps, r, c,
    line); kind 1 = back on, 2 = ended, 0 = not within maxsteps. steps counts diagonal steps as 1.414."""
    H, W = fd.shape
    on = 0
    length = 0.0
    for s in range(maxsteps):
        k = fd[r, c]
        if k == 0 or (DR[k] == 0 and DC[k] == 0):
            return 2, length, r, c, -1
        r2, c2 = r + DR[k], c + DC[k]
        if r2 < 0 or r2 >= H or c2 < 0 or c2 >= W or fd[r2, c2] == 0:
            return 2, length, r, c, -1
        length += 1.4142 if (DR[k] != 0 and DC[k] != 0) else 1.0
        r, c = r2, c2
        if is_on(near, poly, r, c, mark, pmark, stamp):
            on += 1
            if on >= on_min:
                n = near[r, c]
                return 1, length, r, c, n
        else:
            on = 0
    return 0, length, r, c, -1


def load_config(root, area):
    os.environ["AREA"] = area
    sys.path.insert(0, f"{root}/scripts")
    import importlib, config
    importlib.reload(config)
    return config


def nhd_area(cfg, bounds):
    """HR flowlines of the area's HU4s within bounds (area CRS), with NHDFlow's network."""
    hu4 = sorted({h for v in cfg.REGIONS.values() for h in v["hu4"]})
    W, S, E, N = gpd.GeoSeries([shapely.box(*bounds)], crs=cfg.CRS).to_crs(4269).total_bounds
    parts, flows = [], []
    for hu in hu4:
        g = f"{cfg.NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
        d = pyogrio.read_dataframe(g, layer="NHDFlowline", bbox=(W, S, E, N),
                                   columns=["permanent_identifier", "gnis_name", "ftype", "fcode", "flowdir"])
        d.columns = [c.lower() if c != "geometry" else c for c in d.columns]
        parts.append(d.to_crs(cfg.CRS))
        f = pyogrio.read_dataframe(g, layer="NHDFlow", read_geometry=False)
        f.columns = [c.lower() for c in f.columns]
        flows.append(f[["from_permanent_identifier", "to_permanent_identifier"]])
    hr = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=cfg.CRS)
    hr = hr.drop_duplicates("permanent_identifier")
    hr = hr[hr.ftype.isin([460, 558, 334, 336])].reset_index(drop=True)
    hr["geometry"] = [shapely.line_merge(shapely.force_2d(g)) for g in hr.geometry]
    hr = hr[hr.geometry.geom_type == "LineString"].reset_index(drop=True)
    fl = pd.concat(flows, ignore_index=True).drop_duplicates()
    idx = {p: i for i, p in enumerate(hr.permanent_identifier)}
    succ = [[] for _ in range(len(hr))]
    for a, b in zip(fl.from_permanent_identifier, fl.to_permanent_identifier):
        ia, ib = idx.get(a), idx.get(b)
        if ia is not None and ib is not None and ia != ib:
            succ[ia].append(ib)
    return hr, succ


def downstream(i, succ, length_km, km):
    out, fr, seen = [i], [(i, 0.0)], {i}
    while fr:
        k, d = fr.pop()
        for j in succ[k]:
            if j not in seen and d < km:
                seen.add(j); out.append(j); fr.append((j, d + length_km[j]))
    return out


def upstream_km(succ, length_km):
    n = len(succ)
    indeg = np.zeros(n, int)
    for s in succ:
        for j in s:
            indeg[j] += 1
    up = length_km.copy()
    todo = [i for i in range(n) if indeg[i] == 0]
    while todo:
        i = todo.pop()
        for j in succ[i]:
            up[j] += up[i]
            indeg[j] -= 1
            if indeg[j] == 0:
                todo.append(j)
    return up


def net_dist(i, j, succ, length_km, pos_i_km, pos_j_km, km=40.0):
    """network distance (km) from position pos_i on line i down to position pos_j on line j, or None."""
    if i == j:
        return pos_j_km - pos_i_km if pos_j_km >= pos_i_km else None
    best, fr = {i: length_km[i] - pos_i_km}, [i]
    while fr:
        k = fr.pop()
        for s in succ[k]:
            d = best[k] + (pos_j_km if s == j else length_km[s])
            if s == j:
                if j not in best or d < best[j]:
                    best[j] = d
                continue
            if d < km and (s not in best or d < best[s]):
                best[s] = d; fr.append(s)
    return best.get(j)


def water_polys(cfg, bounds):
    """NHD's wide-river, canal, rapids, dam and spillway areas and its lakes, ponds, reservoirs and estuaries."""
    hu4 = sorted({h for v in cfg.REGIONS.values() for h in v["hu4"]})
    W, S, E, N = gpd.GeoSeries([shapely.box(*bounds)], crs=cfg.CRS).to_crs(4269).total_bounds
    parts = []
    for hu in hu4:
        g = f"{cfg.NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
        for lyr, ft in (("NHDArea", [460, 336, 431, 343, 455]), ("NHDWaterbody", [390, 436, 493])):
            d = pyogrio.read_dataframe(g, layer=lyr, bbox=(W, S, E, N), columns=["permanent_identifier", "ftype"])
            d.columns = [c.lower() if c != "geometry" else c for c in d.columns]
            parts.append(d[d.ftype.isin(ft)].to_crs(cfg.CRS))
    w = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=cfg.CRS)
    w = w.drop_duplicates("permanent_identifier").reset_index(drop=True)
    w["geometry"] = w.geometry.force_2d().make_valid()
    return w


def main(root, area, out):
    t0 = time.time()
    cfg = load_config(root, area)
    boxes = {r: v["bbox"] for r, v in cfg.REGIONS.items()}
    x0, y0 = min(b[0] for b in boxes.values()), min(b[1] for b in boxes.values())
    x1, y1 = max(b[2] for b in boxes.values()), max(b[3] for b in boxes.values())
    hr, succ = nhd_area(cfg, (x0 - 5000, y0 - 5000, x1 + 5000, y1 + 5000))
    wp = water_polys(cfg, (x0 - 5000, y0 - 5000, x1 + 5000, y1 + 5000))
    length_km = hr.length.values / 1000
    up_km = upstream_km(succ, length_km)
    hr["up_km"] = up_km
    nL, nP = len(hr), len(wp)
    # lines -> the water polygons they run in
    j = gpd.sjoin(hr[["geometry"]], wp[["geometry"]], predicate="intersects")
    line_polys = [[] for _ in range(nL)]
    for a, b in zip(j.index, j.index_right):
        line_polys[a].append(b)
    print(f"{area}: {nL} NHD lines, {nP} water polygons, {time.time() - t0:.0f}s", flush=True)
    rows = []
    mark = np.zeros(nL, np.int64); pmark = np.zeros(max(nP, 1), np.int64)
    stamp = 0
    walkable = hr.ftype.isin([460, 558, 334]).values

    def set_marks(ids, st):
        mark[ids] = st
        for k in ids:
            for q in line_polys[k]:
                pmark[q] = st

    for reg, b in boxes.items():
        der = f"{root}/data/derived/{area}/{reg}"
        with rasterio.open(f"{der}/flowdir.tif") as s_:
            fd = s_.read(1); T = s_.transform
        H, W = fd.shape
        with rasterio.open(f"{der}/area_km2.tif") as s_:
            acc = s_.read(1)
        inv = ~T
        bx = shapely.box(*b)
        sel = np.flatnonzero(hr.intersects(bx.buffer(100)).values)
        # water polygons as a raster of their index
        wsel = wp[wp.intersects(bx)]
        poly = np.full((H, W), -1, np.int32)
        if len(wsel):
            poly = rasterio.features.rasterize(((g, int(k)) for k, g in zip(wsel.index, wsel.geometry)),
                                               out_shape=(H, W), transform=T, fill=-1, dtype="int32")
        # rasterize lines (bigger lines last, so they win shared cells)
        lid = np.full((H, W), -1, np.int32)
        order = sel[np.argsort(up_km[sel])]
        for i in order:
            g = hr.geometry.iat[i]
            p = shapely.line_interpolate_point(g, np.arange(0.0, g.length + 2.5, 2.5).clip(max=g.length))
            cc, rr = inv * (shapely.get_x(p), shapely.get_y(p))
            rr, cc = np.floor(rr).astype(int), np.floor(cc).astype(int)
            ok = (rr >= 0) & (rr < H) & (cc >= 0) & (cc < W)
            lid[rr[ok], cc[ok]] = i
        ind = ndimage.distance_transform_edt(lid < 0, return_distances=False, return_indices=True)
        ir, ic = ind[0], ind[1]
        del ind
        rr_, cc_ = np.indices((H, W), dtype=np.int32)
        d2 = (rr_ - ir).astype(np.int64) ** 2 + (cc_ - ic).astype(np.int64) ** 2
        near = np.where(d2 <= NEAR * NEAR, lid[ir, ic], -1).astype(np.int32)
        del ir, ic, rr_, cc_, d2
        n_walk = n_dep = 0
        for i in sel:
            if not walkable[i]:
                continue
            g = hr.geometry.iat[i]
            if g.length < 20:
                continue
            p = shapely.line_interpolate_point(g, np.arange(0.0, g.length, 10.0))
            cc, rr = inv * (shapely.get_x(p), shapely.get_y(p))
            rr, cc = np.floor(rr).astype(int), np.floor(cc).astype(int)
            ok = (rr >= 1) & (rr < H - 1) & (cc >= 1) & (cc < W - 1)
            if not ok.any():
                continue
            st = None
            for k in np.flatnonzero(ok):
                w = acc[rr[k] - 1:rr[k] + 2, cc[k] - 1:cc[k] + 2]
                m = np.unravel_index(np.argmax(w), w.shape)
                if w[m] >= A_MIN:
                    st = (rr[k] - 1 + m[0], cc[k] - 1 + m[1], k)
                    break
            if st is None:
                continue
            stamp += 1
            allowed = downstream(i, succ, length_km, DOWN_KM)
            set_marks(allowed, stamp)
            maxsteps = int((g.length - st[2] * 10.0) / STEP_M * 1.5) + EXTRA
            kind, dr_, dc_, steps = walk(fd, near, poly, st[0], st[1], maxsteps, mark, pmark, stamp, DRl, DCl, OFF_MIN)
            n_walk += 1
            if kind != 1:
                continue
            n_dep += 1
            stamp += 1
            far = downstream(i, succ, length_km, 40.0)
            set_marks(far, stamp)
            kind2, flen, er, ec, eline = follow(fd, near, poly, dr_, dc_, REJOIN_STEPS, mark, pmark, stamp, DRl, DCl, 3)
            relation = "back on the line's way down" if kind2 == 1 else ("path ended" if kind2 == 2 else "not back within 40 km")
            other = -1
            if kind2 != 1:
                stamp += 1
                farset = set(far)
                others = [k for k in range(nL) if k not in farset]
                set_marks(others, stamp)
                k3, flen3, er3, ec3, l3 = follow(fd, near, poly, dr_, dc_, REJOIN_STEPS, mark, pmark, stamp, DRl, DCl, 3)
                if k3 == 1:
                    other = l3; er, ec = er3, ec3; flen = flen3
                    relation = "onto another NHD line"
            dx, dy = T * (dc_ + 0.5, dr_ + 0.5)
            ex, ey = T * (ec + 0.5, er + 0.5)
            rows.append(dict(area=area, region=reg, line=int(i), pid=hr.permanent_identifier.iat[i],
                             name=hr.gnis_name.iat[i], ftype=int(hr.ftype.iat[i]), up_km=round(float(up_km[i]), 1),
                             dep_r=int(dr_), dep_c=int(dc_), dep_x=round(dx, 1), dep_y=round(dy, 1),
                             dep_km2=round(float(acc[dr_, dc_]), 3), relation=relation,
                             off_m=round(flen * STEP_M), back_x=round(ex, 1), back_y=round(ey, 1),
                             back_line=int(eline if kind2 == 1 else other)))
        print(f"  {reg}: {len(sel)} lines, {n_walk} walks, {n_dep} departures, {time.time() - t0:.0f}s", flush=True)
        del fd, acc, lid, near, poly
    t = pd.DataFrame(rows)
    if len(t):
        t = t.sort_values("dep_km2", ascending=False).drop_duplicates(["region", "dep_r", "dep_c"]).reset_index(drop=True)
        byp, back_name = [], []
        for _, r in t.iterrows():
            i = r.line
            g = hr.geometry.iat[i]
            pi = g.project(shapely.Point(r.dep_x, r.dep_y)) / 1000
            j = r.back_line
            if j < 0:
                byp.append(np.nan); back_name.append(None); continue
            gj = hr.geometry.iat[j]
            pj = gj.project(shapely.Point(r.back_x, r.back_y)) / 1000
            d = net_dist(i, j, succ, length_km, pi, pj)
            if d is None:
                a = {k: None for k in downstream(i, succ, length_km, 40.0)}
                bb = downstream(j, succ, length_km, 40.0)
                common = next((k for k in bb if k in a), None)
                d = net_dist(i, common, succ, length_km, pi, 0.0) if common is not None else None
            byp.append(round(d * 1000) if d is not None else np.nan)
            back_name.append(hr.gnis_name.iat[j])
        t["bypass_m"] = byp
        t["back_name"] = back_name
        ll = gpd.GeoSeries(gpd.points_from_xy(t.dep_x, t.dep_y), crs=cfg.CRS).to_crs(4326)
        t["lat"], t["lon"] = ll.y.round(5), ll.x.round(5)
    t.to_csv(out, index=False)
    print(f"{area}: {len(t)} departures written, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(*sys.argv[1:4])
