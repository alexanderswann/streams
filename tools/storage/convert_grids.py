"""Stages 1 and 2 of smaller storage: the big float grids already on disk, rewritten with ZSTD + the floating-point
predictor (scripts/storage.py), lossless (2026-12-16).

    python tools/storage/convert_grids.py [--root <project root>] [--run] [--force] [--repoint <root>] [<family> ...]

families (all when none is named):
  dem_tiles     data/raw/<area>/<range>/dem_tiles/*.tif   stored as 3DEP served them, uncompressed   about 47 % smaller
  dem_10m       data/raw/<area>/<range>/dem_10m.tif                                                  about 32 %
  dem_cond      data/derived/<area>/<range>/dem_cond.tif (float64, stays float64)                    about 30 %
  dem_filled    data/derived/<area>/<range>/dem_filled.tif                                           about 31 %
  hike_minutes  data/derived/<area>/<range>/hike_minutes.tif                                         about 21 %

Without --run it lists what it would convert and their size. With --run each file is written to <file>.zstd.tmp in
blocks, read back block by block and compared with the original bit for bit (NaN included), along with its grid,
georeference, nodata, dtype and tags; only then does it replace the original, keeping its modification time (some
steps judge a cache by its age). A file already stored with predictor 3 is left alone, so a stopped run can start again.
It refuses to run while a pipeline step is running (any python process on scripts/<step>.py) unless --force.

--repoint <root> (a baseline or a scratch root that cloned this data, Mac only): where <root>/<same path> holds the
same bytes the file had before, it becomes an APFS clone of the converted file. Its cells stay the same, its bytes
change (as the project's do); ask the overview before using it on a baseline.

Space: each file needs its compressed size free while it is converted. On the Mac, the old blocks stay used while a
baseline or scratch root still holds an APFS clone of the old file (README.md in this folder).
"""
import glob, os, subprocess, sys, time

import numpy as np
import rasterio
from rasterio.windows import Window

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FAMILIES = {
    "dem_tiles": "data/raw/*/*/dem_tiles/*.tif",
    "dem_10m": "data/raw/*/*/dem_10m.tif",
    "dem_cond": "data/derived/*/*/dem_cond.tif",
    "dem_filled": "data/derived/*/*/dem_filled.tif",
    "hike_minutes": "data/derived/*/*/hike_minutes.tif",
}
ROWS = 2048   # rows per block read: a 10 m grid 20,000 cells wide in float64 is 330 MB per block


def busy():
    """Pipeline steps running now (python on scripts/NN_*.py), as ps lists them."""
    ps = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout.splitlines()
    return [l for l in ps if "python" in l and "/scripts/" in l and any(c.isdigit() for c in l.split("/scripts/")[-1][:2])]


def done(p):
    with rasterio.open(p) as s:
        return str(s.tags(ns="IMAGE_STRUCTURE").get("PREDICTOR")) == "3"   # ZSTD, or deflate where GDAL lacks ZSTD


def sha1(p):
    import hashlib
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def repoint_to(p, root, rel, h0):
    """Make root/rel an APFS clone of p when it holds the bytes p had (SHA-1 h0). True when it did."""
    q = os.path.join(root, rel)
    if not os.path.isfile(q) or os.path.islink(q) or sha1(q) != h0:
        return False
    qs = os.stat(q)
    subprocess.run(["cp", "-c", p, q + ".zstd.tmp"], check=True)
    os.utime(q + ".zstd.tmp", ns=(qs.st_atime_ns, qs.st_mtime_ns))
    os.replace(q + ".zstd.tmp", q)
    return True


def convert(p):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import storage
    st = os.stat(p)
    tmp = p + ".zstd.tmp"
    with rasterio.open(p) as s:
        prof = s.profile.copy()
        tags = s.tags()
        btags = [s.tags(i) for i in range(1, s.count + 1)]
        if s.dtypes[0][:5] != "float":
            return None
        for k in ("predictor", "zstd_level", "compress", "blockxsize", "blockysize", "tiled", "interleave"):
            prof.pop(k, None)
        prof.update(**storage.smooth_float(s.dtypes[0]))
        with rasterio.open(tmp, "w", **prof) as d:
            for r0 in range(0, s.height, ROWS):
                w = Window(0, r0, s.width, min(ROWS, s.height - r0))
                d.write(s.read(window=w), window=w)
            if tags:
                d.update_tags(**tags)
            for i, t in enumerate(btags, 1):
                if t:
                    d.update_tags(i, **t)
    with rasterio.open(p) as s, rasterio.open(tmp) as d:
        for k in ("crs", "transform", "width", "height", "count", "dtype", "nodata"):
            if s.profile.get(k) != d.profile.get(k):
                os.remove(tmp)
                raise RuntimeError(f"{p}: {k} differs in the converted copy")
        if s.tags() != d.tags():
            os.remove(tmp)
            raise RuntimeError(f"{p}: tags differ in the converted copy")
        for r0 in range(0, s.height, ROWS):
            w = Window(0, r0, s.width, min(ROWS, s.height - r0))
            a, b = s.read(window=w), d.read(window=w)
            # bit for bit: the same bytes per cell, so NaN payloads and -0.0 count too
            if not np.array_equal(a.view(np.uint8), b.view(np.uint8)):
                os.remove(tmp)
                raise RuntimeError(f"{p}: cells differ in rows {r0}-{r0 + w.height} of the converted copy")
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, p)
    return st.st_blocks * 512, os.stat(p).st_blocks * 512


def main():
    args = sys.argv[1:]
    run, force = "--run" in args, "--force" in args
    root = ROOT
    if "--root" in args:
        root = args[args.index("--root") + 1]
        args.remove(root)
    repoint = None
    if "--repoint" in args:
        repoint = os.path.abspath(args[args.index("--repoint") + 1])
        args.remove(args[args.index("--repoint") + 1])
    fams = [a for a in args if not a.startswith("--")] or list(FAMILIES)
    for f in fams:
        if f not in FAMILIES:
            sys.exit(f"unknown family {f}; one of {', '.join(FAMILIES)}")
    if run and not force and busy():
        sys.exit("a pipeline step is running:\n  " + "\n  ".join(busy()[:5]) + "\nrun again when it is done, or --force")
    tot_b = tot_a = 0
    for f in fams:
        files = sorted(glob.glob(os.path.join(root, FAMILIES[f])))
        fb = fa = n = rp = 0
        t0 = time.time()
        for p in files:
            if done(p):
                continue
            if not run:
                fb += os.stat(p).st_blocks * 512
                n += 1
                continue
            h0 = sha1(p) if repoint else None
            r = convert(p)
            if r and repoint:
                rp += repoint_to(p, repoint, os.path.relpath(p, root), h0)
            if r:
                fb, fa, n = fb + r[0], fa + r[1], n + 1
        if run:
            print(f"{f}: {n} files {fb / 1e9:.2f} -> {fa / 1e9:.2f} GB ({time.time() - t0:.0f} s)"
                  + (f", {rp} copies in {repoint} re-pointed" if repoint else ""), flush=True)
        else:
            print(f"{f}: {n} of {len(files)} files to convert, {fb / 1e9:.2f} GB now", flush=True)
        tot_b, tot_a = tot_b + fb, tot_a + fa
    print(f"all: {tot_b / 1e9:.2f} -> {tot_a / 1e9:.2f} GB" if run else f"all: {tot_b / 1e9:.2f} GB to convert "
          "(dry run: --run to convert)")


if __name__ == "__main__":
    main()
