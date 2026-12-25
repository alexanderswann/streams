"""Point-cloud grids of the lidar store that hold no ground although the survey's own index doesn't prove there is none:
until f0716d6 (2026-12-25) a read that failed with PDAL's words "no points" was kept as "no ground" and never tried again
(kenai_test, Dec 3: 108 of 116 reaches without lidar).
  AREA=<area> .venv/bin/python tools/worker/pc_empty_tiles.py <survey> [--set-aside]
Prints how many of the survey's kept tiles hold no ground, and how many of those its index says may hold some
(lidarstore.ept_tiles: True also where the index can't be read). With --set-aside those move to
PC/<survey>.unproven-<date>/ (nothing is deleted), so the next build reads them again; the ones without ground come back
as a grid of no data, read well this time. Reads the network (the index), and the store's drive."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from concurrent.futures import ThreadPoolExecutor
import numpy as np, rasterio
import lidarstore as ls


def empty(p):
    """Whether a kept tile holds no ground at all; None when it can't be read (a build reads such a tile again itself)."""
    try:
        with rasterio.open(p) as s:
            return not bool((s.read(1) != ls.NODATA).any())
    except rasterio.errors.RasterioIOError:
        return None


def unproven(survey):
    """(tiles kept, tiles without ground, those of them the index doesn't prove empty: {(ix, iy): file})."""
    d = f"{ls.STORE}/PC/{survey}"
    f = {tuple(int(v) for v in n[:-4].split("_")): f"{d}/{n}" for n in sorted(os.listdir(d))
         if n.endswith(".tif") and ".tmp" not in n}
    with ThreadPoolExecutor(8) as ex:
        e = dict(zip(f, ex.map(empty, f.values())))
    none = [t for t in f if e[t]]
    may = ls.ept_tiles(survey, none) if none else {}
    return len(f), len(none), {t: f[t] for t in none if may.get(t, True)}


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 1 or not os.path.isdir(f"{ls.STORE}/PC/{a[0]}"):
        raise SystemExit(__doc__ if len(a) != 1 else f"no kept tiles of {a[0]} in {ls.STORE}/PC")
    n, k, back = unproven(a[0])
    print(f"{a[0]}: {n:,} tiles kept, {k:,} without ground, {len(back):,} of those not proven empty by the survey's index")
    if "--set-aside" in sys.argv and back:
        to = f"{ls.STORE}/PC/{a[0]}.unproven-{time.strftime('%Y%m%d-%H%M')}"
        os.makedirs(to)
        for p in back.values():
            os.rename(p, f"{to}/{os.path.basename(p)}")
        print(f"moved to {to}: the next build reads them again")
