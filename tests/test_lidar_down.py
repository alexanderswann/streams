#!/usr/bin/env python3
"""The lidar surveys are gone down until there is ground (lidarstore.Down, 2026-12-29): in the Oregon Cascades the two
newest surveys over Canyon Creek, the Oak Grove Fork and the Sandy at Marmot, by their outlines, hold nothing there, and
the third, with the ground, was never fetched; and a mixed window was named after the first survey even where that one
gave nothing. Four made-up surveys here, small files on this disk (no network): 2023 and 2020 with holes, 2013 and 2009
whole. .venv/bin/python tests/test_lidar_down.py"""
import os, shutil, sys, tempfile
import numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from rasterio.transform import from_origin
from shapely.geometry import box

tmp = tempfile.mkdtemp(prefix="lidardown")
os.environ["LIDAR_STORE"] = f"{tmp}/store"
for v in ("LIDAR_STORE_ONLY", "NET_FAIL"):
    os.environ.pop(v, None)
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import lidarstore as ls

os.makedirs(ls.STORE)
CRS, X0, Y1, N = 26910, 500000.0, 5000000.0, 1024        # one tile of 1024 x 1024 cells of 2 m, four blocks
GROUND = {"NEW_2023": [(0, 400), (1200, 1230)], "MID_2020": [(1600, 1700)], "OLD_2013": [(0, 1900)], "OLDER_2009": [(0, 2048)]}
#          (metres from the tile's west edge where each has ground; its outline is the whole tile)
rows = []
for k, (name, spans) in enumerate(GROUND.items()):
    z = np.full((N, N), ls.NODATA, np.float32)
    for a, b in spans:
        z[:, a // 2:b // 2] = 100.0 + k
    d = f"{tmp}/src_lidar/{name}"
    os.makedirs(d)
    with rasterio.open(f"{d}/tile.tif", "w", driver="GTiff", dtype="float32", count=1, width=N, height=N, crs=CRS,
                       transform=from_origin(X0, Y1, 2, 2), nodata=ls.NODATA, tiled=True) as f:
        f.write(z, 1)
    rows.append(dict(url=f"file://{d}/tile.tif", project=name, src="noaa", date=f"{name[-4:]}-07-01"))
g = gpd.GeoSeries([box(X0, Y1 - 2 * N, X0 + 2 * N, Y1)] * 4, crs=CRS).to_crs(4326)


class cat:
    tiles = gpd.GeoDataFrame(pd.DataFrame(rows), geometry=g.values, crs=4326)
    units = gpd.GeoDataFrame(dict(workunit=list(GROUND), tiles_as=list(GROUND), src="noaa"), geometry=g.values, crs=4326)


def win(a, b):
    """A creek's corridor from a to b metres east of the tile's edge: (its window, its shape)."""
    s = shapely.LineString([(X0 + a + 42, Y1 - 700), (X0 + b - 42, Y1 - 700)]).buffer(42)
    return tuple(float(v) for v in s.bounds), s


name = lambda u: u.split("/")[-2]
got = []


def fetch(need):
    for u, b in need.items():
        got.append(name(u))
        ls.fetch(u, b)


def read(w):
    li = ls.Lidar(cat, CRS)
    a, _, wu = li.read(w[0], w[1])
    li.close()
    return (None if a is None else round(float(np.nanmedian(a)), 1)), wu


full, bare, half, most, none = win(100, 380), win(700, 1000), win(300, 480), win(360, 1100), win(1920, 2040)
W = [full, bare, half, most]

# what is planned first stays: the newest by its outline and one spare; neither has ground at the second creek
first = ls.plan(cat, CRS, [w for w, _ in W])
assert sorted(map(name, first)) == ["MID_2020", "NEW_2023"], first
fetch(first)
assert read(full) == (100.0, "NEW_2023") and read(bare) == (None, None)
# down the list: the third survey, for the windows with a gap alone, and not the fourth once they are full
got.clear()
down = ls.Down(cat, CRS, *zip(*W))
need = down.next()
print("asked for next:", [name(u) for u in need], "for windows", sorted(set(range(4)) - down.filled))
assert [name(u) for u in need] == ["OLD_2013"] and down.filled == {0}
fetch(need)
assert down.next() == {} and down.filled == {0, 1, 2, 3} and got == ["OLD_2013"]
assert read(bare) == (102.0, "OLD_2013"), read(bare)
# a window two surveys fill together is named after the one that gave most of it, not the first that was read
assert read(full)[1] == "NEW_2023"
li = ls.Lidar(cat, CRS)
li.units = li.units[li.units.workunit.isin(["NEW_2023", "MID_2020", "OLD_2013"])].reset_index(drop=True)
old = f"{tmp}/src_lidar/OLD_2013/tile.tif"
with rasterio.open(ls.path_of(f"file://{old}"), "r+") as f:                 # (2013's ground begins where 2023's ends)
    a = f.read(1)
    a[:, :200] = ls.NODATA
    f.write(a, 1)
for w, says in ((win(100, 500), "NEW_2023"), (win(360, 1100), "OLD_2013")):
    a, _, wu = li.read(w[0], w[1])
    print("read together:", wu)
    assert a is not None and wu == says, (says, wu)
li.close()

# a window that is full asks for nothing, whatever the rest of the list holds; nothing is ever fetched twice
assert ls.Down(cat, CRS, [full[0]], [full[1]]).next() == {}
# ground nowhere but in the last: one survey a round, each once; where none has any the list ends
got.clear()
d2 = ls.Down(cat, CRS, [none[0]], [none[1]])
rounds = 0
while need := d2.next():
    fetch(need)
    rounds += 1
print("the last of the list:", got, "rounds", rounds)
assert got == [*got[:-1], "OLDER_2009"] and rounds <= 4 and d2.filled == {0}
off = win(2060, 2200)
d3 = ls.Down(cat, CRS, [off[0]], [off[1]])
assert d3.next() == {} and not d3.filled
# a tile that didn't come counts as no ground there: the next one is asked for, and the search ends
shutil.rmtree(f"{ls.STORE}/USER")
d4 = ls.Down(cat, CRS, [bare[0]], [bare[1]])
seen = []
while need := d4.next():
    seen += [name(u) for u in need]
    fetch({u: b for u, b in need.items() if name(u) != "OLD_2013"})
print("with 2013 unreachable:", seen)
assert seen == ["NEW_2023", "MID_2020", "OLD_2013", "OLDER_2009"] and d4.filled == {0}

# 05e goes down the list before it asks for a point cloud, and 05f reads again a reach that had no ground
src = open(f"{HERE}/../scripts/05e_trace_lines.py").read()
assert src.index("full = further_down(gaps)") < src.index("lidarstore.add_point_clouds(cat, EPSG, [w for _, w in gw]")
assert "key[i] in _bare" in open(f"{HERE}/../scripts/05f_falls.py").read()
shutil.rmtree(tmp)
print("test_lidar_down: ok")
