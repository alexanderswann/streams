"""Compare two builds of one map, made on two machines (the Mac and the Linux build machine; README.md), 2026-12-01.
    python compare_builds.py manifest <root> <area>             one line per built file: md5, size, path
    python compare_builds.py compare <root A> <root B> <area>   files, drawn lines, scores and flows, A against B
<root> is a project or scratch root (data/derived/<area>, output/<area>). Logs, build stamps and caches are left out:
they name times and machines.
compare reports:
  files    data/derived/<area> and output/<area>: the same bytes, different, or on one side only
  lines    output/<area>/streams_drawn.gpkg: miles drawn on each side, and miles of each side's lines farther than
           3 ft (1 m) from the other's
  reaches  output/<area>/stream_reaches_ranked.csv, by reach id (sid): reaches on one side only; for each column, the
           reaches whose value differs; the fish score's moves (any, 1+, 10+) and the water class's changes
Exit status 0 when every file has the same bytes, else 1 (the report says how much the differences matter).
"""
import hashlib, os, sys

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


def manifest(root, area):
    for rel, p in files(root, area).items():
        print(f"{md5(p)}  {os.path.getsize(p):>11}  {rel}")


def compare(ra, rb, area):
    fa, fb = files(ra, area), files(rb, area)
    same, diff = [], []
    for rel in sorted(set(fa) & set(fb)):
        (same if os.path.getsize(fa[rel]) == os.path.getsize(fb[rel]) and md5(fa[rel]) == md5(fb[rel]) else diff).append(rel)
    only_a, only_b = sorted(set(fa) - set(fb)), sorted(set(fb) - set(fa))
    print(f"# {area}: A {ra}\n#{' ' * (len(area) + 2)}B {rb}\n")
    print(f"files: {len(same)} the same bytes, {len(diff)} different, {len(only_a)} only in A, {len(only_b)} only in B")
    for label, rows in (("different", diff), ("only in A", only_a), ("only in B", only_b)):
        for rel in rows[:40]:
            print(f"  {label}: {rel}")
        if len(rows) > 40:
            print(f"  {label}: ... {len(rows) - 40} more")
    import geopandas as gpd, numpy as np, pandas as pd, shapely
    # lines
    pa, pb = (os.path.join(r, "output", area, "streams_drawn.gpkg") for r in (ra, rb))
    if os.path.exists(pa) and os.path.exists(pb):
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
    ca, cb = (os.path.join(r, "output", area, "stream_reaches_ranked.csv") for r in (ra, rb))
    if not (os.path.exists(ca) and os.path.exists(cb)):
        print("\nreaches: no stream_reaches_ranked.csv on one side")
        return 0 if not (diff or only_a or only_b) else 1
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
    return 0 if not (diff or only_a or only_b) else 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "manifest":
        manifest(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == "compare":
        sys.exit(compare(*sys.argv[2:]))
    else:
        print(__doc__)
        sys.exit(2)
