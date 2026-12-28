"""A picture service's cells outside its survey are no value. export_sample asks for them marked (a server that isn't asked
fills them with 0 and names no NoData: Homer's lidar, 2026-12-28), and a real 0 inside the survey stays a 0."""
import io, os, sys
import numpy as np, rasterio
from rasterio.transform import from_bounds
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import netfetch, stored

asked = {}


def server(method, url, params=None, **k):
    asked.update(params)
    w, h = map(int, params["size"].split(","))
    W, S, E, N = map(float, params["bbox"].split(","))
    a = np.zeros((h, w), "float32")                 # outside the survey: a plain 0 ...
    if "noData" in params:
        a[:] = float(params["noData"])              # ... or the mark it was asked for
    a[:, : w // 2] = 0 if ZERO else 42.5            # the survey: the western half
    buf = io.BytesIO()
    with rasterio.open(buf, "w", driver="GTiff", width=w, height=h, count=1, dtype="float32", crs=4326,
                       transform=from_bounds(W, S, E, N, w, h), nodata=float(params["noData"]) if NAMES and "noData" in params else None) as f:
        f.write(a, 1)

    class R:
        content = buf.getvalue()
    return R


netfetch.fetch = server
pts = [(-151.9, 59.6), (-151.8, 59.7), (-150.2, 59.8), (-150.0, 60.0)]
for ZERO in (False, True):
    for NAMES in (True, False):                     # some servers mark the cells and don't say so in the file
        v = stored.export_sample("https://example.test/ImageServer", pts, "t", px=200)
        assert np.allclose(v[:2], 0 if ZERO else 42.5) and np.isnan(v[2:]).all(), (ZERO, NAMES, v)
assert asked["pixelType"] == "F32"                  # an 8-bit answer couldn't hold the mark
print("ok")
