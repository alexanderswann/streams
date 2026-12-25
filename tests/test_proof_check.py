"""tools/storage/proof_check.py: PASS only when both builds made every file and all of them agree (2026-12-24: a file
that neither build made counted as passed; so did a map whose data was only half converted). Run: .venv/bin/python tests/test_proof_check.py"""
import os, shutil, subprocess, sys, tempfile, time
import geopandas as gpd, numpy as np, pandas as pd, rasterio
from shapely.geometry import LineString

HERE = os.path.dirname(os.path.abspath(__file__))
top = tempfile.mkdtemp(prefix="proof_check_")
A, B = (os.path.join(top, x) for x in "AB")


def put(root, when, score=50.0):
    o, d = f"{root}/output/m", f"{root}/data/derived/m/_shared"
    os.makedirs(o, exist_ok=True), os.makedirs(d, exist_ok=True)
    gpd.GeoDataFrame({"sid": [1]}, geometry=[LineString([(-72.9, 44), (-72.8, 44)])], crs=4326).to_file(f"{o}/streams_drawn.gpkg")
    pd.DataFrame({"sid": [1], "fish_score": [score], "len_m": [8000.0], "water_class": ["x"]}).to_csv(
        f"{o}/stream_reaches_ranked.csv", index=False)
    open(f"{d}/terrain.json", "w").write("{}")
    for dp, _, fs in os.walk(root):
        for f in fs:
            os.utime(f"{dp}/{f}", (when, when))


def run():
    r = subprocess.run([sys.executable, f"{HERE}/../tools/storage/proof_check.py", A, B, "--out", f"{top}/out"],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


HU4 = ["0108", "0430"]


def raw(root, trimmed, tiles):
    """Two HU4 files and two elevation tiles; the first `trimmed` and `tiles` of them converted."""
    n, d = f"{root}/data/raw/_national", f"{root}/data/raw/m/box/dem_tiles"
    os.makedirs(n, exist_ok=True), os.makedirs(d, exist_ok=True)
    for i, h in enumerate(HU4):
        p = f"{n}/NHD_H_{h}_HU4_GPKG.gpkg"
        if os.path.exists(p):
            os.remove(p)
        for layer in ["NHDFlowline"] + ["WBDHU4"] * (i >= trimmed):
            gpd.GeoDataFrame({"x": [1]}, geometry=[LineString([(0, 0), (1, 1)])], crs=4326).to_file(p, layer=layer)
        kw = dict(compress="deflate", predictor=3) if i < tiles else {}
        with rasterio.open(f"{d}/{h}.tif", "w", driver="GTiff", width=4, height=4, count=1, dtype="float32", **kw) as t:
            t.write(np.ones((1, 4, 4), "float32"))


raw(A, 0, 0), raw(B, 2, 2)
now = time.time()
put(A, now), put(B, now + 5)
rc, t = run()
assert rc == 0 and "| m | PASS |" in t and "| 0 / 0 | 0 | 2 of 2, 2 of 2 | 0.000 / 0.000 | 0 |" in t, t
put(B, now + 5, score=40.0)
rc, t = run()
assert rc == 1 and "| m | FAIL |" in t, t
put(B, now + 5)
for r in (A, B):                                  # one file neither build made: an old copy on both sides
    os.utime(f"{r}/data/derived/m/_shared/terrain.json", (1.7e9, 1.7e9))
rc, t = run()
assert rc == 1 and "| m | FAIL |" in t and "| 0 / 0 | 1 | 2 of 2, 2 of 2 | 0.000 / 0.000 | 0 |" in t, t
put(A, now), put(B, now + 5)
for side, trimmed, tiles in ((B, 1, 2), (B, 2, 1), (A, 1, 0), (A, 0, 2)):   # B half converted, or A not as it was
    raw(A, 0, 0), raw(B, 2, 2), raw(side, trimmed, tiles)
    rc, t = run()
    assert rc == 1 and "| m | FAIL |" in t and "NOT AS IT SHOULD BE" in open(f"{top}/out/m.txt").read(), t
shutil.rmtree(top)
print("test_proof_check: OK")
