"""Stage 3 (and the rest of stage 4) of smaller storage on the Mac: macOS's own file compression for the big files
the pipeline reads but seldom rewrites (2026-12-16).

APFS compresses a file in place of its blocks (the same as `ditto --hfsCompression`): every program still reads the
same bytes, so no reader changes and no map can change. Measured 2026-12-16 on samples of every family (in memory,
zlib in 64 KiB pieces as APFS does it; a 118 MB GeoPackage test: 0.49 of its blocks, reads as fast):

  family          where                                              GB now   share kept   GB saved
  nhd_gpkg        data/raw/_national/NHD_H_*_HU4_GPKG.gpkg (trimmed)  13.6     0.44         7.6
  osm_cells       data/raw/_national/osm_cells/*/*.pkl                3.6      0.40         2.1
  national_gdb    data/raw/_national/**/*.gdbtable                    2.0      0.56         0.9
  caches          data/raw/*/_shared/cache/*.json|geojson|csv         4.0      0.35         2.6
  store           data/raw/*/_shared/store/*.geojson                  3.1      0.27         2.3
  flow            data/raw/*/_shared/flow/ nf_batches, natural_flows, daily_*.csv   2.6   0.23   2.0
  bathymetry      data/raw/*/_shared/bathymetry/**/*.csv              0.5      0.19         0.4
  range_gpkg      data/raw/*/<range>/*.gpkg                           3.7      0.57         1.6
  nlcd            data/raw/*/<range>/nlcd_impervious.tif (as served)  0.6      0.12         0.5

    python tools/storage/apfs_compress.py [--run] [--force] [--min-days N] [--repoint <baseline root>] [<family> ...]

Without --run it lists the files it would compress and their size. With --run, each file is copied compressed to a
temporary file beside it (ditto --hfsCompression), checked (the same bytes by SHA-1, the same size and modification
time, flagged compressed) and moved over the original, unless the original changed meanwhile. A file changed in the
last --min-days (default 2) days, one already compressed, one with hard links, and one APFS won't compress are left
alone. When a step later rewrites a file it is stored plain again: run this again after a publish.

--repoint <root> (a baseline, e.g. baselines/pub_ef9097a): where <root>/<same path> holds the same bytes as the file
had, it becomes an APFS clone of the compressed file, so the old blocks are freed once no other copy holds them. It
changes no byte the baseline reads; ask the overview before using it on a baseline.

Space: a project file and its clones in baselines and scratch roots share their blocks. Compressing the project's
copy frees nothing while a clone still holds the old blocks; --repoint (or removing old scratch roots) frees them.
"""
import glob, hashlib, os, stat, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FAMILIES = {
    "nhd_gpkg": ["data/raw/_national/NHD_H_*_HU4_GPKG.gpkg"],
    "osm_cells": ["data/raw/_national/osm_cells/*/*.pkl"],
    "national_gdb": ["data/raw/_national/**/*.gdb/*.gdbtable"],
    "caches": ["data/raw/*/_shared/cache/*.json", "data/raw/*/_shared/cache/*.geojson", "data/raw/*/_shared/cache/*.csv"],
    "store": ["data/raw/*/_shared/store/*.geojson"],
    "flow": ["data/raw/*/_shared/flow/nf_batches/*.csv", "data/raw/*/_shared/flow/natural_flows.csv",
             "data/raw/*/_shared/flow/daily_*.csv"],
    "bathymetry": ["data/raw/*/_shared/bathymetry/**/*.csv"],
    "range_gpkg": ["data/raw/*/*/*.gpkg"],
    "nlcd": ["data/raw/*/*/nlcd_impervious.tif"],
}
MIN_BYTES = 1 << 16   # files under 64 KB are left alone: little to gain


def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def busy():
    ps = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout.splitlines()
    return [l for l in ps if "python" in l and "/scripts/" in l and any(c.isdigit() for c in l.split("/scripts/")[-1][:2])]


def candidates(root, fams, min_days):
    now = time.time()
    for f in fams:
        seen = set()
        for g in FAMILIES[f]:
            for p in sorted(glob.glob(os.path.join(root, g), recursive=True)):
                rp = os.path.realpath(p)
                if rp in seen or not os.path.isfile(p) or os.path.islink(p):
                    continue
                seen.add(rp)
                st = os.stat(p)
                if (st.st_flags & stat.UF_COMPRESSED or st.st_nlink > 1 or st.st_size < MIN_BYTES
                        or now - st.st_mtime < min_days * 86400 or p.endswith(".tmp")):
                    continue
                yield f, p, st


def compress(p, st, repoint):
    tmp = os.path.join(os.path.dirname(p), f".{os.path.basename(p)}.apfs.tmp")
    if os.path.exists(tmp):
        os.remove(tmp)
    h0 = sha1(p)
    subprocess.run(["ditto", "--hfsCompression", p, tmp], check=True)
    s2, now = os.stat(tmp), os.stat(p)
    if not s2.st_flags & stat.UF_COMPRESSED:
        os.remove(tmp)
        return None                      # APFS found nothing to gain
    if (now.st_mtime_ns, now.st_size, now.st_ino) != (st.st_mtime_ns, st.st_size, st.st_ino) or sha1(tmp) != h0 \
            or s2.st_size != st.st_size:
        os.remove(tmp)
        raise RuntimeError(f"{p}: changed while compressing, or the compressed copy differs; left as it was")
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, p)
    freed = 0
    if repoint:
        q = os.path.join(repoint, os.path.relpath(p, ROOT_USED))
        if os.path.isfile(q) and not os.path.islink(q) and os.path.getsize(q) == st.st_size and sha1(q) == h0:
            qs = os.stat(q)
            subprocess.run(["cp", "-c", p, q + ".apfs.tmp"], check=True)
            os.utime(q + ".apfs.tmp", ns=(qs.st_atime_ns, qs.st_mtime_ns))
            os.chmod(q + ".apfs.tmp", stat.S_IMODE(qs.st_mode))
            os.replace(q + ".apfs.tmp", q)
            freed = 1
    return st.st_blocks * 512, os.stat(p).st_blocks * 512, freed


def main():
    global ROOT_USED
    args = sys.argv[1:]
    run, force = "--run" in args, "--force" in args
    min_days = float(args[args.index("--min-days") + 1]) if "--min-days" in args else 2
    repoint = os.path.abspath(args[args.index("--repoint") + 1]) if "--repoint" in args else None
    ROOT_USED = os.path.abspath(args[args.index("--root") + 1]) if "--root" in args else ROOT
    skip = {args[args.index(o) + 1] for o in ("--min-days", "--repoint", "--root") if o in args}
    fams = [a for a in args if not a.startswith("--") and a not in skip] or list(FAMILIES)
    for f in fams:
        if f not in FAMILIES:
            sys.exit(f"unknown family {f}; one of {', '.join(FAMILIES)}")
    if sys.platform != "darwin":
        sys.exit("APFS compression is for the Mac; the Linux build machine has the room")
    if run and not force and busy():
        sys.exit("a pipeline step is running:\n  " + "\n  ".join(busy()[:5]) + "\nrun again when it is done, or --force")
    tot = {}
    for f, p, st in candidates(ROOT_USED, fams, min_days):
        t = tot.setdefault(f, [0, 0, 0, 0])
        if not run:
            t[0] += 1
            t[1] += st.st_blocks * 512
            continue
        try:
            r = compress(p, st, repoint)
        except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
            print(f"  skipped {os.path.relpath(p, ROOT_USED)}: {e}", flush=True)
            continue
        if r:
            t[0] += 1
            t[1] += r[0]
            t[2] += r[1]
            t[3] += r[2]
    for f in fams:
        n, b, a, rp = tot.get(f, [0, 0, 0, 0])
        if run:
            print(f"{f}: {n} files {b / 1e9:.2f} -> {a / 1e9:.2f} GB" + (f", {rp} baseline copies re-pointed" if repoint else ""))
        else:
            print(f"{f}: {n} files to compress, {b / 1e9:.2f} GB now")
    if not run:
        print("dry run: --run to compress")


if __name__ == "__main__":
    main()
