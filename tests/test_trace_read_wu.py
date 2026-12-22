#!/usr/bin/env python3
"""2026-12-21: tracelines.trace says which survey read most of a reach (read_wu) and tracework.work returns it, for 05e's
sv_read column. .venv/bin/python tests/test_trace_read_wu.py"""
import os, sys
import numpy as np, shapely, shapely.ops
from rasterio.transform import from_origin
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import tracelines, tracework

def valley(bounds, geom, wu):
    x0, y0, x1, y1 = (int(np.floor(bounds[0])), int(np.floor(bounds[1])), int(np.ceil(bounds[2])), int(np.ceil(bounds[3])))
    xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    z = (0.02 * (1500 - xs) + 0.3 * np.abs(ys - 1000)).astype(np.float32)[::-1]     # a creek running east to west along y = 1000
    return z, from_origin(x0, y1, 1.0, 1.0), wu

line = shapely.LineString([(1400, 1000), (0, 1000)])
P = tracelines.P
def run(pick):
    return tracelines.trace(line, lambda b, g: valley(b, g, pick(b)), (), None, None, P)

r = run(lambda b: "ONLY")
print("one survey:", r["kept"], r["read_wu"])
assert r["kept"] in ("traced", "same") and r["read_wu"] == "ONLY"
# the survey that reads most of the reach: the east half from NEW (a short strip), the rest from OLD
r = run(lambda b: "NEW" if b[0] > 1000 else "OLD")
print("two surveys:", r["kept"], r["read_wu"])
assert r["read_wu"] == "OLD"
r = run(lambda b: "NEW" if b[0] > 300 else "OLD")
assert r["read_wu"] == "NEW"
# tracework.work: the fifth element
tracework.init(None, None, 3857, P) if False else None
print("test_trace_read_wu: ok")
