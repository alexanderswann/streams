"""Details of each departure from departures.py that carries A_MIN+ km2 and runs OFF_MIN+ m off NHD's network:
how far off the routed path goes, how much of it the map draws, how much of NHD's channel it bypasses that the map
leaves undrawn, and what the ground along NHD's line does there (a rim the line crosses, a road over it, filled
ground). Read-only.  python dep_detail.py <root> <area> <census.csv> <out.csv>"""
import sys, os
import numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import departures as D

A_MIN, OFF_MIN = 1.0, 100


def main(root, area, cen, out):
    cfg = D.load_config(root, area)
    t = pd.read_csv(cen)
    t = t[(t.dep_km2 >= A_MIN) & (t.off_m >= OFF_MIN)].copy()
    boxes = {r: v["bbox"] for r, v in cfg.REGIONS.items()}
    x0, y0 = min(b[0] for b in boxes.values()), min(b[1] for b in boxes.values())
    x1, y1 = max(b[2] for b in boxes.values()), max(b[3] for b in boxes.values())
    hr, succ = D.nhd_area(cfg, (x0 - 5000, y0 - 5000, x1 + 5000, y1 + 5000))
    length_km = hr.length.values / 1000
    hr["up_km"] = D.upstream_km(succ, length_km)
    import areaclip
    clip = areaclip.outline(cfg.CRS)
    drawn = gpd.read_file(f"{root}/output/{area}/streams_drawn.gpkg").to_crs(cfg.CRS)
    dsi = drawn.sindex
    out_rows = []
    for reg, tt in t.groupby("region"):
        der, raw = f"{root}/data/derived/{area}/{reg}", f"{root}/data/raw/{area}/{reg}"
        with rasterio.open(f"{der}/flowdir.tif") as s:
            fd = s.read(1); T = s.transform
        H, W = fd.shape
        inv = ~T
        zf = rasterio.open(f"{der}/dem_filled.tif").read(1)
        fill = rasterio.open(f"{der}/fill_depth.tif").read(1)
        with rasterio.open(f"{raw}/dem_10m.tif") as s:
            b = boxes[reg]
            win = rasterio.windows.from_bounds(*b, s.transform).round_offsets().round_lengths()
            z = s.read(1, window=win, boundless=True, fill_value=np.nan).astype(np.float32)
        z = z[:H, :W]
        from scipy.ndimage import minimum_filter
        z3 = minimum_filter(np.nan_to_num(z, nan=1e5), size=3)
        roads = gpd.read_file(f"{raw}/osm_roads.gpkg").to_crs(cfg.CRS) if os.path.exists(f"{raw}/osm_roads.gpkg") else None
        rsi = roads.sindex if roads is not None else None
        for _, r in tt.iterrows():
            i = int(r.line)
            # the routed path from the departure, until it is back
            rr, cc = int(r.dep_r), int(r.dep_c)
            path = [(rr, cc)]
            for _ in range(int(r.off_m / 10 * 1.0) + 5):
                k = int(fd[rr, cc])
                if not (D.DRl[k] or D.DCl[k]):
                    break
                r2, c2 = rr + D.DRl[k], cc + D.DCl[k]
                if not (0 <= r2 < H and 0 <= c2 < W):
                    break
                rr, cc = r2, c2
                path.append((rr, cc))
            xs, ys = T * (np.array([p[1] for p in path]) + 0.5, np.array([p[0] for p in path]) + 0.5)
            pts = shapely.points(xs, ys)
            netids = D.downstream(i, succ, length_km, 40.0)
            net = shapely.union_all([hr.geometry.iat[k] for k in netids])
            off = shapely.distance(pts, net)
            maxoff = float(off.max())
            # drawn along the routed path, where it is 60+ m off NHD
            near_drawn = np.zeros(len(pts), bool)
            cand = dsi.query(shapely.box(xs.min() - 30, ys.min() - 30, xs.max() + 30, ys.max() + 30))
            if len(cand):
                du = shapely.union_all(drawn.geometry.values[cand])
                near_drawn = shapely.distance(pts, du) <= 20
            step = np.r_[0, np.hypot(np.diff(xs), np.diff(ys))]
            drawn_off_m = float(step[(off > 60) & near_drawn].sum())
            # NHD's channel bypassed: from the departure down the line (and on down the network) for bypass_m
            g = hr.geometry.iat[i]
            p0 = g.project(shapely.Point(r.dep_x, r.dep_y))
            byp = r.bypass_m if np.isfinite(r.bypass_m) else 1500.0
            byp = min(byp, 3000.0)
            seg_pts = []
            cur, pos, left = i, p0, byp
            seen = set()
            while left > 0 and cur not in seen:
                seen.add(cur)
                gl = hr.geometry.iat[cur]
                take = min(gl.length - pos, left)
                if take > 0:
                    seg_pts.append(shapely.line_interpolate_point(gl, np.arange(pos, pos + take, 5.0)))
                left -= max(take, 0)
                nxt = [k for k in succ[cur] if hr.ftype.iat[k] in (460, 558, 334)]
                if not nxt:
                    break
                cur = max(nxt, key=lambda k: hr.up_km.iat[k])
                pos = 0.0
            lp = np.concatenate(seg_pts) if seg_pts else np.array([])
            undrawn_m = rim = rim_len = fill_share = np.nan
            road = False
            if len(lp):
                lx, ly = shapely.get_x(lp), shapely.get_y(lp)
                cand = dsi.query(shapely.box(lx.min() - 70, ly.min() - 70, lx.max() + 70, ly.max() + 70))
                dd = shapely.distance(lp, shapely.union_all(drawn.geometry.values[cand])) if len(cand) else np.full(len(lp), 1e9)
                undrawn_m = float((dd > 60).sum() * 5.0)
                cs, rs = inv * (lx, ly)
                rs, cs = np.floor(rs).astype(int), np.floor(cs).astype(int)
                ok = (rs >= 0) & (rs < H) & (cs >= 0) & (cs < W)
                zl = np.where(ok, z3[rs.clip(0, H - 1), cs.clip(0, W - 1)], np.nan)
                zdep = float(zf[int(r.dep_r), int(r.dep_c)])
                # the rim: the first 1.5 km of line, up to where the line's ground is back 0.5 m below the departure
                k_end = len(zl)
                below = np.flatnonzero(zl < zdep - 0.5)
                rise = zl - zdep
                upto = min(k_end, 300)
                okr = upto and np.isfinite(rise[:upto]).any()
                rim = float(np.nanmax(rise[:upto])) if okr else np.nan
                rim_len = float((rise[:upto] > 0.5).sum() * 5.0)
                kmax = int(np.nanargmax(rise[:upto])) if okr else 0
                fill_share = float(np.mean(np.where(ok, fill[rs.clip(0, H - 1), cs.clip(0, W - 1)], 0) > 0.05))
                if roads is not None and np.isfinite(rim) and rim > 0.5:
                    pm = shapely.Point(lx[kmax], ly[kmax])
                    rc = rsi.query(pm.buffer(40))
                    road = bool(len(rc))
            inside = bool(clip is None or shapely.contains_xy(clip, r.dep_x, r.dep_y))
            out_rows.append(dict(r.to_dict(), maxoff_m=round(maxoff), drawn_off_m=round(drawn_off_m),
                                 undrawn_m=undrawn_m, rim_m=None if not np.isfinite(rim) else round(rim, 2),
                                 rim_len_m=rim_len, road=road, fill_dep=round(float(fill[int(r.dep_r), int(r.dep_c)]), 2),
                                 fill_share=None if not np.isfinite(fill_share) else round(fill_share, 2),
                                 in_map=inside))
        del fd, zf, fill, z, z3
    o = pd.DataFrame(out_rows)
    o.to_csv(out, index=False)
    print(f"{area}: {len(o)} departures detailed")


if __name__ == "__main__":
    main(*sys.argv[1:5])
