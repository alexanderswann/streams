"""stored.along() gives the same answer with large shapes cut into pieces as with them whole (2026-12-23)."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, geopandas as gpd, shapely
from shapely.geometry import LineString, Polygon, Point
import stored

rng = np.random.default_rng(1)
xy = rng.uniform(0, 20000, (1500, 2))
reaches = gpd.GeoDataFrame({"sid": np.arange(1500)}, crs=32611,
                           geometry=[LineString([p, p + rng.normal(0, 200, 2)]) for p in xy])


def star(cx, cy, r, n):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    q = r * (1 + 0.15 * np.sin(37 * a))
    return Polygon(np.c_[cx + q * np.cos(a), cy + q * np.sin(a)])


big = [star(10000, 10000, 9000, 30000).difference(star(9000, 9000, 3000, 5000)), star(60000, 10000, 48000, 40000),
       LineString(np.c_[np.linspace(-5000, 25000, 25000), 10000 + 4000 * np.sin(np.linspace(0, 40, 25000))])]
geoms = big + [star(*c, 800, 40) for c in rng.uniform(0, 20000, (60, 2))]
f = gpd.GeoDataFrame({"name": [f"f{i}" for i in range(len(geoms))]}, geometry=geoms, crs=32611)
new = stored.along(reaches, f)
keep, stored.PIECE_PTS = stored.PIECE_PTS, 10 ** 12
old = stored.along(reaches, f)
stored.PIECE_PTS = keep
assert (old.n > 0).sum() > 500 and (old.n > 1).sum() > 50
assert (new.n == old.n).all() and (new.what == old.what).all(), ((new.n != old.n).sum(), (new.what != old.what).sum())
p = stored._pieces(big[0], tuple(reaches.total_bounds))
assert len(p) > 10 and max(shapely.get_num_coordinates(p)) <= stored.PIECE_PTS
print("test_stored_along OK", len(p), "pieces")

# a layer of two kinds whose large shapes all lie outside the map (2026-12-31: Vermont's national park lands, "not read
# (IndexError: arrays used as indices must be of integer type)"): its small shapes are counted, by kind, as ever
far = gpd.GeoDataFrame({"_layer": ["parks", "tracts", "tracts"], "name": ["far", "near", "far too"]}, crs=32611,
                       geometry=[star(900000, 900000, 9000, 30000), star(10000, 10000, 800, 40), star(800000, 10000, 80, 40)])
a = stored.along(reaches, far)
assert (a.n > 0).sum() > 5 and set(a.by[a.n > 0]) == {"tracts 1"} and set(a.what[a.n > 0]) == {"near"}
none = stored.along(reaches, far.iloc[[0, 2]])
assert (none.n == 0).all() and (none.by == "").all()
print("test_stored_along: large shapes outside the map OK")
