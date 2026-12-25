"""Stage 1 of smaller storage: NHD's HU4 zips move to the external drive (2026-12-16).

Each data/raw/_national/NHD_H_<hu4>_HU4_GPKG.zip (7.3 GB for 40 files on 2026-12-16) only ever made its GeoPackage:
02_download_vectors.py now reads the GeoPackage when it is there and needs the zip only to make a missing one (it
downloads the zip again then). The user's rule for the drive (2026-12-02): move, don't delete: copy, check, remove.

    python tools/storage/move_nhd_zips.py [--run] [--to <folder>]

<folder> defaults to /Volumes/Extreme/Claude/Fishing/archive/nhd_hu4_zips. A zip moves only when its GeoPackage is
beside it; the copy on the drive is read back and compared by SHA-256 before the Mac's copy is removed. Without
--run it lists what it would move.
"""
import glob, hashlib, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
NATIONAL = os.path.join(ROOT, "data/raw/_national")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main():
    args = sys.argv[1:]
    run = "--run" in args
    to = args[args.index("--to") + 1] if "--to" in args else "/Volumes/Extreme/Claude/Fishing/archive/nhd_hu4_zips"
    zips = [z for z in sorted(glob.glob(f"{NATIONAL}/NHD_H_*_HU4_GPKG.zip")) if os.path.exists(z[:-4] + ".gpkg")]
    total = sum(os.path.getsize(z) for z in zips)
    if not run:
        print(f"{len(zips)} zips with their GeoPackage beside them, {total / 1e9:.2f} GB, would move to {to}")
        return
    if not os.path.isdir(os.path.dirname(to.rstrip("/"))):
        sys.exit(f"{os.path.dirname(to.rstrip('/'))} is not there: is the external drive plugged in?")
    os.makedirs(to, exist_ok=True)
    moved = 0
    for z in zips:
        dst = os.path.join(to, os.path.basename(z))
        h = sha256(z)
        if not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(z) and sha256(dst) == h):
            shutil.copyfile(z, dst + ".part")
            if sha256(dst + ".part") != h:
                os.remove(dst + ".part")
                print(f"  {os.path.basename(z)}: the drive's copy differs; kept on the Mac")
                continue
            os.replace(dst + ".part", dst)
        os.remove(z)
        moved += os.path.getsize(dst)
        print(f"  moved {os.path.basename(z)} ({os.path.getsize(dst) / 1e9:.2f} GB)", flush=True)
    print(f"moved {moved / 1e9:.2f} GB to {to}")


if __name__ == "__main__":
    main()
