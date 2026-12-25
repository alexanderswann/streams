"""Compare two builds of one map, made on two machines (the Mac and the Linux build machine; README.md), 2026-12-01.
    python compare_builds.py manifest <root> <area>             one line per built file: md5, size, path
    python compare_builds.py compare <root A> <root B> <area>   files, drawn lines, scores and flows, A against B
<root> is a project or scratch root (data/derived/<area>, output/<area>). Logs, build stamps and caches are left out:
they name times and machines.
A file with the same time stamp on both sides was not built twice: both roots hold copies of one earlier file (a proof
build starts from a copy of the finished map, and one that stops half way leaves the rest as it was). Such files prove
nothing: they are counted apart ("not built"), and the lines and reaches are not compared when theirs are among them.
compare reports:
  files    data/derived/<area> and output/<area>: the same bytes, different, or on one side only
  lines    output/<area>/streams_drawn.gpkg: miles drawn on each side, and miles of each side's lines farther than
           3 ft (1 m) from the other's
  reaches  output/<area>/stream_reaches_ranked.csv, by reach id (sid): reaches on one side only; for each column, the
           reaches whose value differs; the fish score's moves (any, 1+, 10+) and the water class's changes
Files whose bytes differ are read: the same raster cells, GeoPackage features or table rows count as "the same
content" (the two machines' GDAL builds write the same values in other bytes). Exit status 0 when every file has the
same bytes or content and the drawn lines and reaches were built on both sides, else 1 (the report says how much the
differences matter).
"""
import hashlib, os, shutil, sys

SKIP_NAMES = {"build_stamp.json", ".DS_Store"}
SKIP_DIRS = {"__pycache__", "netcache"}
M_PER_MI = 1609.344


def files(root, area):
    out = {}
    for top in (f"data/derived/{area}", f"output/{area}"):
        base = os.path.join(root, top)
        for d, ds, fs in os.walk(base):
            ds[:] = sorted(x for x in ds if x not in SKIP_DIRS)
            for f in sorted(fs):
                if f in SKIP_NAMES or f.endswith((".log", ".pyc")):
                    continue
                p = os.path.join(d, f)
                out[os.path.relpath(p, root)] = p
    return out


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def far(src, other, step=10.0, tol=1.0):
    """Length of the src lines farther than tol m from every other line: points every step m along src (each standing
    for the step of line around it), measured against other with a spatial index."""
    import numpy as np, shapely
    src = [g for g in src if g is not None and not g.is_empty]
    other = np.asarray([g for g in other if g is not None and not g.is_empty], dtype=object)
    if not src:
        return 0.0
    if not len(other):
        return float(sum(g.length for g in src))
    tree = shapely.STRtree(other)
    pts, w = [], []
    for g in src:
        n = max(1, int(np.ceil(g.length / step)))
        pts.append(shapely.line_interpolate_point(g, (np.arange(n) + 0.5) / n, normalized=True))
        w.append(np.full(n, g.length / n))
    pts, w = np.concatenate(pts), np.concatenate(w)
    near = tree.query(pts, predicate="dwithin", distance=tol)
    hit = np.zeros(len(pts), bool)
    hit[near[0]] = True
    return float(w[~hit].sum())


def same_content(pa, pb):
    """For two files whose bytes differ: True when what they hold is the same, a reason when it isn't, None when the
    kind can't be read here. GeoTIFFs: the same grid, georeference, nodata and every cell (the two machines' GDAL
    wheels compress differently); GeoPackages: every layer's columns, values and geometries; CSV and JSON: the same
    rows or the same parsed value. A .gz: what it holds, by the same rules (gzip writes the time into its header, so
    one table packed twice never has the same bytes: central_vt's bed_steps.csv.gz, 2026-12-24)."""
    ext = os.path.splitext(pa)[1].lower()
    try:
        if ext == ".gz":
            import gzip, tempfile
            with tempfile.TemporaryDirectory(prefix="compare_builds_") as d:
                qa, qb = (os.path.join(d, x + os.path.basename(pa)[:-3]) for x in ("a_", "b_"))
                for p, q in ((pa, qa), (pb, qb)):
                    with gzip.open(p, "rb") as f, open(q, "wb") as g:
                        shutil.copyfileobj(f, g, 1 << 20)
                return True if md5(qa) == md5(qb) else same_content(qa, qb)
        if ext in (".tif", ".tiff"):
            import numpy as np, rasterio
            with rasterio.open(pa) as a, rasterio.open(pb) as b:
                for k in ("crs", "transform", "width", "height", "count", "dtype", "nodata"):
                    if a.profile.get(k) != b.profile.get(k):
                        return f"{k} differs"
                for i in range(1, a.count + 1):
                    x, y = a.read(i), b.read(i)
                    eq = (x == y) | (np.isnan(x) & np.isnan(y)) if x.dtype.kind == "f" else x == y
                    if not eq.all():
                        return f"{int((~eq).sum()):,} of {x.size:,} cells differ (band {i})"
            return True
        if ext == ".gpkg":
            import pyogrio, geopandas as gpd, shapely
            la, lb = (sorted(l for l, _ in pyogrio.list_layers(p)) for p in (pa, pb))
            if la != lb:
                return f"layers {la} vs {lb}"
            for l in la:
                a, b = gpd.read_file(pa, layer=l), gpd.read_file(pb, layer=l)
                if list(a.columns) != list(b.columns) or len(a) != len(b):
                    return f"layer {l}: {len(a)} vs {len(b)} rows or other columns"
                if "geometry" in a and not all(shapely.to_wkb(a.geometry.values) == shapely.to_wkb(b.geometry.values)):
                    return f"layer {l}: geometries differ"
                if not a.drop(columns="geometry", errors="ignore").equals(b.drop(columns="geometry", errors="ignore")):
                    return f"layer {l}: values differ"
            return True
        if ext == ".csv":
            import pandas as pd
            return True if pd.read_csv(pa, low_memory=False).equals(pd.read_csv(pb, low_memory=False)) else "rows differ"
        if ext == ".json":
            import json
            a, b = json.load(open(pa)), json.load(open(pb))
            if all(isinstance(d, dict) and isinstance(d.get("key"), dict) and any(os.path.isabs(k) for k in d["key"])
                   for d in (a, b)):       # a cache's own key: each input's full path, time and size (crossbox.py's
                a.pop("key"), b.pop("key")                       # inflows.json), never the same in two folders
            return True if a == b else "values differ"
    except Exception as e:                     # noqa: BLE001 (a file that won't open counts as different)
        return f"not readable ({type(e).__name__})"
    return None


def manifest(root, area):
    for rel, p in files(root, area).items():
        print(f"{md5(p)}  {os.path.getsize(p):>11}  {rel}")


def copied(pa, pb):
    """Both files are copies of one earlier file, not built twice: the same time stamp (to the microsecond) and size."""
    a, b = os.stat(pa), os.stat(pb)
    return abs(a.st_mtime_ns - b.st_mtime_ns) < 1000 and a.st_size == b.st_size and not os.path.samefile(pa, pb)


def compare(ra, rb, area):
    fa, fb = files(ra, area), files(rb, area)
    same, alike, diff, old = [], [], [], []
    for rel in sorted(set(fa) & set(fb)):
        if copied(fa[rel], fb[rel]) and md5(fa[rel]) == md5(fb[rel]):
            old.append(rel)
            continue
        if os.path.getsize(fa[rel]) == os.path.getsize(fb[rel]) and md5(fa[rel]) == md5(fb[rel]):
            same.append(rel)
        else:
            c = same_content(fa[rel], fb[rel])
            (alike if c is True else diff).append(rel if c in (True, None) else f"{rel} ({c})")
    only_a, only_b = sorted(set(fa) - set(fb)), sorted(set(fb) - set(fa))
    print(f"# {area}: A {ra}\n#{' ' * (len(area) + 2)}B {rb}\n")
    print(f"files: {len(same)} the same bytes, {len(alike)} the same content in other bytes (rasters, GeoPackages, "
          f"tables), {len(diff)} different, {len(only_a)} only in A, {len(only_b)} only in B")
    if old:
        print(f"NOT BUILT: {len(old)} more files are copies of one earlier file on both sides (the same time stamp); they "
              "prove nothing")
    for label, rows in (("different", diff), ("only in A", only_a), ("only in B", only_b), ("not built", old)):
        for rel in rows[:40]:
            print(f"  {label}: {rel}")
        if len(rows) > 40:
            print(f"  {label}: ... {len(rows) - 40} more")
    import geopandas as gpd, numpy as np, pandas as pd, shapely
    # lines
    unbuilt = {os.path.basename(x) for x in old if x.startswith(f"output/{area}/")} & {"streams_drawn.gpkg",
                                                                                     "stream_reaches_ranked.csv"}
    pa, pb = (os.path.join(r, "output", area, "streams_drawn.gpkg") for r in (ra, rb))
    if "streams_drawn.gpkg" in unbuilt:
        print("\nlines: NOT COMPARED, streams_drawn.gpkg was not built on either side")
    elif os.path.exists(pa) and os.path.exists(pb):
        ga, gb = gpd.read_file(pa), gpd.read_file(pb)
        if ga.crs is not None and ga.crs.is_geographic:       # the drawn lines are kept in degrees: metres to measure
            ga = ga.to_crs(ga.estimate_utm_crs())
        gb = gb.to_crs(ga.crs)
        far_a, far_b = far(ga.geometry.values, gb.geometry.values), far(gb.geometry.values, ga.geometry.values)
        print(f"\nlines: A draws {ga.length.sum() / M_PER_MI:,.2f} mi, B {gb.length.sum() / M_PER_MI:,.2f} mi; "
              f"A's lines farther than 3 ft from B's: {far_a / M_PER_MI:.3f} mi; B's from A's: {far_b / M_PER_MI:.3f} mi")
    else:
        print("\nlines: no streams_drawn.gpkg on " + ("either side" if not (os.path.exists(pa) or os.path.exists(pb))
                                                      else "one side"))
    # reaches
    if "stream_reaches_ranked.csv" in unbuilt:
        print("\nreaches: NOT COMPARED, stream_reaches_ranked.csv was not built on either side")
        return 1
    ca, cb = (os.path.join(r, "output", area, "stream_reaches_ranked.csv") for r in (ra, rb))
    if not (os.path.exists(ca) and os.path.exists(cb)):
        print("\nreaches: no stream_reaches_ranked.csv on one side")
        return 0 if not (diff or only_a or only_b or unbuilt) else 1
    a, b = (pd.read_csv(c, low_memory=False).set_index("sid") for c in (ca, cb))
    common = a.index.intersection(b.index)
    print(f"\nreaches: A {len(a):,}, B {len(b):,}; {len(a.index.difference(b.index))} only in A, "
          f"{len(b.index.difference(a.index))} only in B")
    a, b = a.loc[common], b.loc[common]
    moved = []
    for col in sorted(set(a.columns) & set(b.columns), key=list(a.columns).index):
        x, y = a[col], b[col]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            xv, yv = x.to_numpy(float), y.to_numpy(float)
            ne = ~((xv == yv) | (np.isnan(xv) & np.isnan(yv)))
            if ne.any():
                d = np.abs(xv - yv)[ne]
                moved.append((col, int(ne.sum()), f"largest difference {np.nanmax(d):.6g}" if np.isfinite(d).any() else "blank on one side"))
        else:
            ne = ~((x.astype(str) == y.astype(str)) | (x.isna() & y.isna()))
            if ne.any():
                moved.append((col, int(ne.sum()), "e.g. " + "; ".join(f"{i}: {x[i]!r} -> {y[i]!r}" for i in x.index[ne][:2])))
    if not moved:
        print("  every value of every common reach is the same")
    for col, n, what in moved:
        print(f"  {col}: {n} reach(es) differ ({what})")
    if "fish_score" in a:
        d = (b["fish_score"] - a["fish_score"]).abs()
        mi = (a["len_m"] if "len_m" in a else pd.Series(0.0, index=a.index)) / M_PER_MI
        print(f"  fish score moves: any {int((d > 0).sum())} ({mi[d > 0].sum():.2f} mi), 1+ {int((d >= 1).sum())} "
              f"({mi[d >= 1].sum():.2f} mi), 10+ {int((d >= 10).sum())} ({mi[d >= 10].sum():.2f} mi)")
    if "water_class" in a:
        ch = a["water_class"].astype(str) != b["water_class"].astype(str)
        print(f"  water class changed on {int(ch.sum())} reach(es)")
    return 0 if not (diff or only_a or only_b or unbuilt) else 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "manifest":
        manifest(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == "compare":
        sys.exit(compare(*sys.argv[2:]))
    else:
        print(__doc__)
        sys.exit(2)
