"""An empty frame is "nothing there", never a stop (w_nc's 06_map on the laptop, 2026-12-02: every box's
buried_reaches.gpkg was empty, and draw_through stopped on shapely.points([])). Run:
    .venv/bin/python tests/test_empty_frames.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, shapely, geopandas as gpd
from geomutil import xy_points

# the frame draw_through reads the buried reaches from, with no rows (the files there, all empty)
empty = gpd.GeoDataFrame({"area_km2": []}, geometry=[], crs=26917)
try:
    shapely.points([g_.coords[-1][:2] for g_ in empty.geometry.values])
    raise AssertionError("shapely.points([]) no longer stops: the guard may be dropped, but keep the test")
except ValueError:
    pass                                            # the failure as it was

p = xy_points(g_.coords[-1][:2] for g_ in empty.geometry.values)
assert p.shape == (0,), p.shape
t = shapely.STRtree(p)
assert len(t.query(shapely.Point(0, 0), predicate="dwithin", distance=80)) == 0

# with rows, the same points as before: last vertex, x and y only (3D lines too)
lines = gpd.GeoSeries([shapely.LineString([(0, 0, 5), (1, 2, 6)]), shapely.LineString([(3, 3), (4, 5)])])
q = xy_points(g_.coords[-1][:2] for g_ in lines.values)
assert q.shape == (2,) and [(g.x, g.y) for g in q] == [(1.0, 2.0), (4.0, 5.0)] and not shapely.has_z(q).any()
assert shapely.equals(q, shapely.points([g_.coords[-1][:2] for g_ in lines.values])).all()
print("test_empty_frames: ok")
