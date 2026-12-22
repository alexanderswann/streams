#!/usr/bin/env python3
"""LIDAR_STORE_ONLY=1, point clouds: no network call of any kind, and a held grid tile counts as a window's survey only
where it holds the window's blocks. Run: .venv/bin/python tests/test_lidarstore_storeonly.py"""
import json, os, socket, sys, tempfile, time

tmp = tempfile.mkdtemp(prefix="storeonly")
os.environ.update(LIDAR_STORE=f"{tmp}/store", LIDAR_STORE_ONLY="1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, geopandas as gpd, rasterio
from pyproj import Transformer
from shapely.geometry import box
import netfetch, lidarstore as ls

calls = []


def trap(name):
    def f(*a, **k):
        calls.append((name, str(a[:2])[:120]))
        raise AssertionError(f"network call in store-only mode: {name}")
    return f


netfetch.fetch, netfetch.get = trap("netfetch.fetch"), trap("netfetch.get")
netfetch.urlretrieve = trap("netfetch.urlretrieve")
ls._open_remote = trap("_open_remote")
socket.socket.connect, socket.create_connection = trap("socket.connect"), trap("create_connection")


def held_tile(url, blocks):
    """A grid tile on disk holding exactly these blocks, with ground in them."""
    p = ls.path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    n = ls.PC_TILE // ls.PC_RES
    a = np.full((n, n), ls.NODATA, np.float32)
    for bx, by in blocks:
        a[by * ls.PC_BLOCK:(by + 1) * ls.PC_BLOCK, bx * ls.PC_BLOCK:(bx + 1) * ls.PC_BLOCK] = 100.0
    with rasterio.open(p, "w", driver="GTiff", width=n, height=n, count=1, dtype="float32", nodata=ls.NODATA,
                       crs="EPSG:3857", transform=ls._pc_grid(url)[3], tiled=True, blockxsize=ls.PC_BLOCK,
                       blockysize=ls.PC_BLOCK) as d:
        d.write(a, 1)
        d.update_tags(BLOCKS=",".join(f"{x}_{y}" for x, y in sorted(blocks)))


ix, iy = -9000, 4200
x0, y0 = ix * ls.PC_TILE, iy * ls.PC_TILE
whole = [x0 - 5000, y0 - 5000, x0 + 5000, y0 + 5000]
os.makedirs(f"{tmp}/store/_index")
for fn, rows in (("ept_index.json", [dict(name="New_2022", bounds=whole, date="2022-01-01"),
                                     dict(name="Old_2015", bounds=whole, date="2015-01-01")]),
                 ("noaa_pc_index.json", [])):
    p = f"{tmp}/store/_index/{fn}"
    json.dump(rows, open(p, "w"))
    os.utime(p, (time.time() - 90 * 86400,) * 2)          # older than the monthly refresh: still no download

# a window near the tile's south-west corner, in the project CRS
win_m = (x0 + 20, y0 + 20, x0 + 80, y0 + 80)
EPSG = 32617
t = Transformer.from_crs(3857, EPSG, always_xy=True)
xs, ys = t.transform([win_m[0], win_m[2]], [win_m[1], win_m[3]])
win = (xs[0], ys[0], xs[1], ys[1])
from rasterio.warp import transform_bounds
mb = transform_bounds(rasterio.crs.CRS.from_epsg(EPSG), rasterio.crs.CRS.from_epsg(3857), *win)
new, old = f"ept://New_2022/{ix}_{iy}.tif", f"ept://Old_2015/{ix}_{iy}.tif"
want = ls.blocks_for(ls.tile_meta(new), mb, bs=ls.PC_BLOCK)
far = {(14, 0), (15, 0)}
assert want and not (want & far), want


class Cat:
    tiles = gpd.GeoDataFrame(dict(title=["d"], url=["x"], pub=[None], project=["D"], survey=["D"], src=["1m"],
                                  date=["2020-01-01"], bbox=[{}]), geometry=[box(0, 0, 1, 1)], crs=4326)
    units = gpd.GeoDataFrame(dict(workunit=["D"], tiles_as=["D"], rank_date=["2020-01-01"]), geometry=[box(0, 0, 1, 1)], crs=4326)


def run():
    c = Cat()
    c.tiles, c.units = Cat.tiles.copy(), Cat.units.copy()
    return ls.add_point_clouds(c, EPSG, [win], f"{tmp}/cache")


# 1. the newer survey's tile is held, but not the window's blocks: the older survey that holds them is the window's
held_tile(new, far)
held_tile(old, want)
cat, need = run()
print("shadow case:", cat.pc_unit_of, sorted(need))
assert cat.pc_unit_of == {0: "PC:Old_2015@2015"} and need == {old: want}
assert not (need[old] - ls.held(old)), "a block not on disk was asked for"
assert ls.fetch(old, need[old]) == 0
# 2. the newer survey holds the window's blocks: it wins
held_tile(new, want)
cat, need = run()
print("held newer:", cat.pc_unit_of, sorted(need))
assert cat.pc_unit_of == {0: "PC:New_2022@2022"} and need == {new: want}
# 3. neither holds them: no survey
held_tile(new, far)
held_tile(old, far)
cat, need = run()
print("neither:", cat.pc_unit_of, need)
assert cat.pc_unit_of == {} and need == {}
# 4. no index in the store: none is downloaded
os.remove(f"{tmp}/store/_index/ept_index.json")
os.remove(f"{tmp}/store/_index/noaa_pc_index.json")
cat, need = run()
print("no index:", cat.pc_unit_of, need)
assert need == {}
assert not calls, calls
print("OK: no network call")
