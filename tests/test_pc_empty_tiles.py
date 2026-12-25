"""tools/worker/pc_empty_tiles.py: of a survey's kept grids only those without ground that the index doesn't prove empty
are set aside; one with ground, a proven one and one that can't be read stay."""
import os, sys, tempfile
os.environ.setdefault("AREA", "ne_ct")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [f"{R}/scripts", f"{R}/tools/worker"]
import numpy as np, rasterio
from rasterio.transform import from_origin
import lidarstore as ls, pc_empty_tiles as t

with tempfile.TemporaryDirectory() as d:
    ls.STORE = d
    os.makedirs(f"{d}/PC/S")
    for (x, y), v in {(1, 1): None, (1, 2): 12.5, (1, 3): None, (1, 4): None}.items():
        a = np.full((512, 512), ls.NODATA, np.float32)
        if v is not None:
            a[7, 9] = v
        with rasterio.open(f"{d}/PC/S/{x}_{y}.tif", "w", driver="GTiff", dtype="float32", count=1, width=512, height=512,
                           crs="EPSG:3857", transform=from_origin(x * 1024, (y + 1) * 1024, 2, 2), nodata=ls.NODATA) as s:
            s.write(a, 1)
    open(f"{d}/PC/S/1_5.tif", "w").write("broken")
    asked = []
    ls.ept_tiles = lambda name, tiles: asked.append((name, sorted(tiles))) or {(1, 1): False, (1, 3): True}
    n, k, back = t.unproven("S")
    assert (n, k, sorted(back)) == (5, 3, [(1, 3), (1, 4)]), (n, k, back)       # (1, 4): the index doesn't say
    assert asked == [("S", [(1, 1), (1, 3), (1, 4)])], asked
print("test_pc_empty_tiles: ok")
