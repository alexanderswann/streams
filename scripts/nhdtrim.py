"""NHD's HU4 GeoPackages without the layers the project never reads (smaller storage, stage 4; 2026-12-16).

USGS's staged NHD_H_<hu4>_HU4_GPKG.gpkg holds 30 layers; the pipeline and the audits read seven of them (KEEP). The
rest (NHDFeatureToMetadata, NHDReachCrossReference, the WBD outlines but HU12, NHDFlowlineVAA, ...) are 26 % of the
40 files on the Mac (4.7 of 18.3 GB, measured 2026-12-16). A trimmed file keeps the kept layers' tables, spatial
indexes and rows exactly; reads return the same rows in the same order.

audit/scripts/nhd_layers_kept.py fails when code names an NHD or WBD layer that KEEP leaves out: add it here first
(and fetch the HU4 files again, since a trimmed file can't get a layer back).

    python scripts/nhdtrim.py [--run] [<gpkg> ...]   every HU4 file in data/raw/_national when none is named;
                                                    without --run it only reports what it would drop. A file that
                                                    can't be trimmed is left as it is and named, the others go on,
                                                    and the exit status is 1
    python scripts/nhdtrim.py --same <dir A> <dir B>  is every kept layer of B's HU4 files the same as in A's, row by
                                                    row, with the same spatial index? Exit 0 when all are
"""
import hashlib, marshal, os, sqlite3, sys

KEEP = ("NHDFlowline", "NHDWaterbody", "NHDArea", "NHDLine", "NHDPoint", "NHDFlow", "WBDHU12")
# every layer USGS ships in the HU4 GeoPackages (2026-12-16), for the readers' check
ALL = ("CLIPPOLY", "ExternalCrosswalk", "NHDArea", "NHDAreaEventFC", "NHDFCode", "NHDFeatureToMetadata", "NHDFlow",
       "NHDFlowline", "NHDFlowlineVAA", "NHDLine", "NHDLineEventFC", "NHDMetadata", "NHDPoint", "NHDPointEventFC",
       "NHDProcessingParameters", "NHDReachCodeMaintenance", "NHDReachCrossReference", "NHDSourceCitation", "NHDStatus",
       "NHDVerticalRelationship", "NHDWaterbody", "WBDHU10", "WBDHU12", "WBDHU14", "WBDHU16", "WBDHU2", "WBDHU4",
       "WBDHU6", "WBDHU8", "WBDLine")
_KEEP = {k.lower() for k in KEEP}


def _layers(c):
    return [r[0] for r in c.execute("select table_name from gpkg_contents")]


def kept(c):
    """What a reader can get from the kept layers of an open file: {table: (its CREATE statement, its rows' number and
    SHA-1)} for each kept layer and each table of its spatial index (GDAL reads a box in the index's order), and their
    lines in the GeoPackage's own tables. Two files with equal kept() give every read the same rows in the same order."""
    c.text_factory = bytes
    b = lambda v: v.decode() if isinstance(v, bytes) else v
    sql = {b(n): q for n, q in c.execute("select name, sql from sqlite_master where type = 'table'")}
    mine = lambda t: t.lower() in _KEEP or any(t.lower().startswith(f"rtree_{k}_") for k in _KEEP)
    out = {}
    for t in sorted(filter(mine, sql)):
        h, n = hashlib.sha1(), 0
        for row in c.execute(f'select rowid, * from "{t}" order by rowid'):
            h.update(marshal.dumps(row, 2))
            n += 1
        out[t] = (sql[t], n, h.hexdigest())
    for meta in ("gpkg_contents", "gpkg_geometry_columns", "gpkg_ogr_contents", "gpkg_extensions"):
        if meta in sql:
            rows = [x for x in c.execute(f"select * from {meta}") if any(isinstance(v, bytes) and b(v).lower() in _KEEP for v in x)]
            out[meta] = (b"", len(rows), hashlib.sha1(marshal.dumps(sorted(rows, key=repr), 2)).hexdigest())
    c.text_factory = str
    return out


def differ(path_a, path_b):
    """The tables of the kept layers that aren't the same in both files (empty: every read gives the same)."""
    k = []
    for p in (path_a, path_b):
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            k.append(kept(c))
        finally:
            c.close()
    return sorted(t for t in set(k[0]) | set(k[1]) if k[0].get(t) != k[1].get(t))


def to_drop(path):
    """The layers trim() would drop from path (empty when it is trimmed already)."""
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return [t for t in _layers(c) if t.lower() not in _KEEP]
    finally:
        c.close()


def trim(path, log=print):
    """Drop every layer but KEEP from the GeoPackage at path, through a copy that is checked before it replaces path.
    The file's modification time is kept. Returns (bytes before, bytes after)."""
    drop = to_drop(path)
    before = os.path.getsize(path)
    if not drop:
        return before, before
    st = os.stat(path)
    tmp, tmp2 = path + ".trim.tmp", path + ".trim2.tmp"
    for t in (tmp, tmp2):
        if os.path.exists(t):
            os.remove(t)
    src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    was, stay = kept(src), sorted(t for t in _layers(src) if t.lower() in _KEEP)
    src.execute("vacuum into ?", (tmp,))
    src.close()
    c = sqlite3.connect(tmp)
    geom = dict(c.execute("select table_name, column_name from gpkg_geometry_columns").fetchall())
    for t in drop:
        if t in geom:
            c.execute(f'drop table if exists "rtree_{t}_{geom[t]}"')
        c.execute(f'drop table if exists "{t}"')      # NHD_H_0413 and 0414 list a CLIPPOLY they don't hold
        for meta in ("gpkg_contents", "gpkg_geometry_columns", "gpkg_extensions", "gpkg_ogr_contents",
                     "gpkg_metadata_reference", "gpkg_data_columns"):
            try:
                c.execute(f"delete from {meta} where table_name = ?", (t,))
            except sqlite3.OperationalError:
                pass
    c.commit()
    c.execute("vacuum into ?", (tmp2,))
    c.close()
    os.remove(tmp)
    c = sqlite3.connect(f"file:{tmp2}?mode=ro", uri=True)
    ok = c.execute("pragma quick_check").fetchone()[0] == "ok"
    now, left = kept(c), sorted(_layers(c))
    c.close()
    if not ok or now != was or left != stay:
        os.remove(tmp2)
        raise RuntimeError(f"{path}: the trimmed copy failed its check ({ok=}, not the same: "
                           f"{sorted(t for t in set(was) | set(now) if was.get(t) != now.get(t))}, layers {left})")
    os.utime(tmp2, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp2, path)
    after = os.path.getsize(path)
    log(f"{os.path.basename(path)}: {before / 1e9:.2f} -> {after / 1e9:.2f} GB, dropped {len(drop)} layers")
    return before, after


def main(args):
    import glob
    hu4 = lambda d: sorted(glob.glob(f"{d}/NHD_H_*_HU4_GPKG.gpkg"))
    if "--same" in args:
        a, b = ({os.path.basename(p): p for p in hu4(d)} for d in args[args.index("--same") + 1:][:2])
        bad = [f"{n}: on one side only" for n in sorted(set(a) ^ set(b))]
        for n in sorted(set(a) & set(b)):
            d = differ(a[n], b[n])
            print(f"{n}: {'the kept layers are the same' if not d else 'NOT THE SAME: ' + ', '.join(d)}; layers it "
                  f"would drop: A {len(to_drop(a[n]))}, B {len(to_drop(b[n]))}", flush=True)
            bad += [n] * bool(d)
        print(f"{len(set(a) & set(b))} files compared, {len(bad)} not the same" + (f": {'; '.join(bad)}" if bad else ""))
        return 1 if bad or not a else 0
    run, files = "--run" in args, [a for a in args if a != "--run"]
    if not files:
        files = hu4(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/raw/_national"))
    tb, ta, bad = 0, 0, []
    for p in files:
        b = a = os.path.getsize(p)
        try:
            if run:
                b, a = trim(p)
            else:
                d = to_drop(p)
                print(f"{os.path.basename(p)}: would drop {len(d)} layers" + (f" ({', '.join(d[:6])}...)" if d else ""))
        except (sqlite3.Error, RuntimeError, OSError) as e:      # one bad file doesn't keep the others from their trim
            bad.append(os.path.basename(p))
            print(f"FAILED {os.path.basename(p)}: {type(e).__name__}: {e}", flush=True)
            for t in (p + ".trim.tmp", p + ".trim2.tmp"):
                if os.path.exists(t):
                    os.remove(t)
        tb, ta = tb + b, ta + a
    print(f"{len(files)} files: {tb / 1e9:.2f} -> {ta / 1e9:.2f} GB" + ("" if run else " (dry run: --run to trim)"))
    if bad:
        print(f"FAILED: {len(bad)} of {len(files)} files are not trimmed: {', '.join(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
