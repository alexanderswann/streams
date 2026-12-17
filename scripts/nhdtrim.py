"""NHD's HU4 GeoPackages without the layers the project never reads (smaller storage, stage 4; 2026-12-16).

USGS's staged NHD_H_<hu4>_HU4_GPKG.gpkg holds 30 layers; the pipeline and the audits read seven of them (KEEP). The
rest (NHDFeatureToMetadata, NHDReachCrossReference, the WBD outlines but HU12, NHDFlowlineVAA, ...) are 26 % of the
40 files on the Mac (4.7 of 18.3 GB, measured 2026-12-16). A trimmed file keeps the kept layers' tables, spatial
indexes and rows exactly; reads return the same rows in the same order.

audit/scripts/nhd_layers_kept.py fails when code names an NHD or WBD layer that KEEP leaves out: add it here first
(and fetch the HU4 files again, since a trimmed file can't get a layer back).

    python scripts/nhdtrim.py [--run] [<gpkg> ...]   every HU4 file in data/raw/_national when none is named;
                                                    without --run it only reports what it would drop
"""
import os, sqlite3, sys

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
    counts = {t: src.execute(f'select count(*) from "{t}"').fetchone()[0] for t in _layers(src) if t.lower() in _KEEP}
    src.execute("vacuum into ?", (tmp,))
    src.close()
    c = sqlite3.connect(tmp)
    geom = dict(c.execute("select table_name, column_name from gpkg_geometry_columns").fetchall())
    for t in drop:
        if t in geom:
            c.execute(f'drop table if exists "rtree_{t}_{geom[t]}"')
        c.execute(f'drop table "{t}"')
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
    after_counts = {t: c.execute(f'select count(*) from "{t}"').fetchone()[0] for t in counts}
    left = _layers(c)
    c.close()
    if not ok or after_counts != counts or sorted(left) != sorted(counts):
        os.remove(tmp2)
        raise RuntimeError(f"{path}: the trimmed copy failed its check ({ok=}, rows {after_counts} vs {counts})")
    os.utime(tmp2, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp2, path)
    after = os.path.getsize(path)
    log(f"{os.path.basename(path)}: {before / 1e9:.2f} -> {after / 1e9:.2f} GB, dropped {len(drop)} layers")
    return before, after


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--run"]
    run = "--run" in sys.argv[1:]
    if not args:
        import glob
        NATIONAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/raw/_national")
        args = sorted(glob.glob(f"{NATIONAL}/NHD_H_*_HU4_GPKG.gpkg"))
    tb = ta = 0
    for p in args:
        if run:
            b, a = trim(p)
        else:
            d = to_drop(p)
            print(f"{os.path.basename(p)}: would drop {len(d)} layers" + (f" ({', '.join(d[:6])}...)" if d else ""))
            b = a = os.path.getsize(p)
        tb, ta = tb + b, ta + a
    print(f"{len(args)} files: {tb / 1e9:.2f} -> {ta / 1e9:.2f} GB" + ("" if run else " (dry run: --run to trim)"))
