#!/usr/bin/env python3
"""A point cloud's grid tile is skipped only where the survey's own index proves it holds no ground, and "no points" is
never confused with "could not be read" (lidarstore.py: ept_tiles, noaa_tiles, add_point_clouds, _fetch_pc; 2026-12-25).
No network, no PDAL: a made-up octree and tile index answer. Run: .venv/bin/python tests/test_lidar_empty_tiles.py"""
import collections, json, os, sys, tempfile

tmp = tempfile.mkdtemp(prefix="emptytiles")
os.environ["LIDAR_STORE"] = f"{tmp}/store"
os.environ.pop("LIDAR_STORE_ONLY", None)
os.environ.pop("NET_FAIL", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, geopandas as gpd, rasterio
from pyproj import Transformer
from shapely.geometry import box
import netfetch, lidarstore as ls

os.makedirs(f"{tmp}/store/_index")
T = ls.PC_TILE
asked, down = collections.Counter(), set()       # requests by address; addresses that fail now


class Answer:
    def __init__(self, content=b"", status=200):
        self.content, self.status_code, self.ok, self.raw = content, status, status < 400, self
        self.text = content.decode("latin1")

    def json(self):
        return json.loads(self.content)

    def read(self, n):
        return self.content[:n]

    def close(self):
        pass


web = {}


def get(url, **kw):
    asked[url] += 1
    if any(d in url for d in down):
        raise netfetch.requests.ConnectionError("down")
    if url not in web:
        return Answer(status=404)
    return Answer(web[url], 200)


def fetch(method, url, **kw):
    r = get(url + ("?" + kw["params"]["prefix"] if kw.get("params") else ""))
    if not r.ok:
        raise netfetch.FetchError(f"HTTP {r.status_code}")
    return r


netfetch.get, netfetch.fetch, netfetch.wait = get, fetch, lambda *a, **k: None
ls.pdal_ok = lambda: True


def ground_xy(files, td):                        # (the coarse nodes' "LAZ" here: LASF + the ground points as JSON)
    pts = [p for f in files for p in json.loads(open(f, "rb").read()[4:])]
    return np.array(pts, float).reshape(-1, 2)


real_ground_xy, ls._ground_xy = ls._ground_xy, ground_xy

# ---- a survey: a cube of 64 km from (0, 0), nodes of 2 km at depth 5, a page boundary at depth 3 (8 km)
# flown: the 2 km cell (0, 0) densely; a thin edge at (5000, 5000) whose few points stayed in the 4 km node (4, 1, 1); a
# far part at 40 km under a page of its own
SV = "Made_Up_2020"
tree = {"0-0-0-0": 900, "1-0-0-0": 800, "2-0-0-0": 700, "3-0-0-0": -1, "1-1-1-0": 60, "2-2-2-0": 50, "3-5-5-0": -1}
near = {"3-0-0-0": 600, "4-0-0-0": 500, "4-1-1-0": 40, "5-0-0-0": 400}
far = {"3-5-5-0": 30, "4-10-10-0": 20, "5-20-20-0": 10}
R = f"{ls.EPT_ROOT}/{SV}"
web[f"{R}/ept.json"] = json.dumps(dict(bounds=[0, 0, 0, 65536, 65536, 65536])).encode()
web[f"{R}/ept-hierarchy/0-0-0-0.json"] = json.dumps(tree).encode()
web[f"{R}/ept-hierarchy/3-0-0-0.json"] = json.dumps(near).encode()
web[f"{R}/ept-hierarchy/3-5-5-0.json"] = json.dumps(far).encode()
for k in {**tree, **near, **far}:
    web[f"{R}/ept-data/{k}.laz"] = b"LASF" + json.dumps([[5000.0, 5000.0]] if k == "4-1-1-0" else [[100.0, 100.0]]).encode()


def pages():
    return sorted(u.rsplit("/", 1)[1][:-5] for u in asked if "ept-hierarchy" in u)


def fresh(disk=False):
    ls._ept.clear(); ls._pc_tiles.clear(); asked.clear(); down.clear()
    if disk:
        p = f"{tmp}/store/_index/ept_hier/{SV}.json"
        if os.path.exists(p):
            os.remove(p)


edge, dense, empty = (4, 4), (0, 0), (6, 6)      # the thin edge's tile; a flown one; one under the 8 km page, no points
got = ls.ept_tiles(SV, [edge, dense, empty])
print("octree:", got, "pages", pages())
assert got == {edge: True, dense: True, empty: False}, got      # (a missing 2 km node alone would have dropped the edge)
assert pages() == ["0-0-0-0", "3-0-0-0"], "a page far from the tiles was read"
assert sum("ept-data" in u for u in asked) and not any("3-5-5-0" in u for u in asked)
# a point within the padding outside a tile reaches it: the tiles around a corner
c = ls._Octree(SV)
c.walk([ls._tile_box(5, 5)])
web[f"{R}/ept-data/4-1-1-0.laz"] = b"LASF" + json.dumps([[5120.0 + 3, 5120.0 + 3]]).encode()
c.coarse([(4, 4), (5, 5), (4, 5), (5, 4), (6, 6)])
assert [c.none[t] for t in ((4, 4), (5, 5), (4, 5), (5, 4), (6, 6))] == [1, 1, 1, 1, 0], c.none
web[f"{R}/ept-data/4-1-1-0.laz"] = b"LASF" + json.dumps([[5000.0, 5000.0]]).encode()

# a new process asks nothing again; more tiles read only what is missing
fresh()
assert ls.ept_tiles(SV, [edge, dense, empty]) == got and not asked, dict(asked)
assert ls.ept_tiles(SV, [(40, 40)]) == {(40, 40): True} and pages() == ["3-5-5-0"]
# the whole-survey copies made before 2026-12-25 (no "none") are taken as they are
fresh(disk=True)
os.makedirs(f"{tmp}/store/_index/ept_hier", exist_ok=True)
json.dump(dict(x0=0, y0=0, span=65536, nodes={**tree, **near, **far}), open(f"{tmp}/store/_index/ept_hier/{SV}.json", "w"))
assert ls.ept_tiles(SV, [edge, dense, empty]) == got and not pages()

# ---- what can't be read is "not known": gridded now, never written down as empty, asked again the next time
for what, why in (("ept-hierarchy/3-0-0-0", "a page"), ("ept-data/2-0-0-0", "a coarse node"), ("ept.json", "the survey"),
                  ("ept-hierarchy/0-0-0-0", "the first page")):
    fresh(disk=True)
    down.add(what)
    assert ls.ept_tiles(SV, [empty]) == {empty: True}, why
    p = f"{tmp}/store/_index/ept_hier/{SV}.json"
    assert not os.path.exists(p) or "6_6" not in json.load(open(p))["none"], why
    down.clear()
    assert ls.ept_tiles(SV, [empty]) == {empty: False}, f"{why}: not asked again"
_gx, ls._ground_xy = ls._ground_xy, lambda f, td: None             # PDAL fails on the coarse nodes
fresh(disk=True)
assert ls.ept_tiles(SV, [empty]) == {empty: True}
ls._ground_xy = _gx
assert ls.ept_tiles(SV, [empty]) == {empty: False}
ls.pdal_ok = lambda: False
fresh(disk=True)
assert ls.ept_tiles(SV, [empty]) == {empty: True}
ls.pdal_ok = lambda: True
print("octree: failed reads are not known, and asked again")

# ---- NOAA: the collection's tile index
UTM = "EPSG:32610"
to_u = Transformer.from_crs(3857, UTM, always_xy=True)


ix, iy = -13300, 5400                                              # (in Oregon: a grid tile and its neighbours)
NM, D = "noaa-geoid18-4242", f"{ls.NOAA}/laz/geoid18/4242"


def sq(i, j, f0=0.0, f1=1.0):
    return ((i + f0) * T, (j + f0) * T, (i + f1) * T, (j + f1) * T)


rows = [[f"{D}/{n}.copc.laz", UTM, *sq(i, iy, 0.02, 0.98)] for i, n in ((ix, "a"), (ix + 2, "b"), (ix + 4, "c"), (ix + 6, "d"))]
os.makedirs(f"{tmp}/store/_index/noaa_pc", exist_ok=True)
tl = [(ix, iy), (ix + 1, iy), (ix + 2, iy), (ix + 8, iy)]
fresh()
ls._pc_tiles[NM] = rows + [[f"{D}/e.copc.laz", UTM, *sq(ix + 1, iy, 1.01, 1.5)]]
g = ls.noaa_tiles(NM, tl)
print("NOAA:", [g[t] for t in tl])
assert [g[t] for t in tl] == [True, True, True, False] and not asked, g      # (e: 10 m outside tile 2, within its padding)
# the tile index not read: None, not "no tiles"; and nothing is written for a tile asked for then
fresh()
down.add("4242")
assert ls.noaa_tiles(NM, tl) is None and NM not in ls._pc_tiles
u = f"ept://{NM}/{ix}_{iy}.tif"
try:
    ls.fetch(u, {(0, 0)})
    raise AssertionError("a tile was written without its survey's tile index")
except RuntimeError as e:
    assert "could not be read" in str(e)
assert not os.path.exists(ls.path_of(u))
# read from the bucket: the index asked for by its own name (a first page of 1,000 names stops before "tileindex" in a
# collection of 1,000 tiles or more: NOAA's Kenai survey of 3,161 looked like one without tiles), and kept
import io, zipfile
with tempfile.TemporaryDirectory() as sd:
    gpd.GeoDataFrame(dict(url=[r[0] for r in rows], srs=[UTM] * 4), geometry=[box(*r[2:]) for r in rows], crs=3857).to_file(f"{sd}/i.shp")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in os.listdir(sd):
            z.write(f"{sd}/{f}", f)
ask = f"{ls.NOAA}/?{ls.NOAA_PC}/geoid18/4242/tileindex"
web[ask] = b""
fresh()
assert ls.noaa_pc_tiles(NM) is None and ls.noaa_pc_tiles(NM) is None and asked[ask] == 2    # none listed: not known
web[ask] = b"<Key>laz/geoid18/4242/tileindex_x.gpkg</Key><Key>laz/geoid18/4242/tileindex_x.zip</Key>"
web[f"{ls.NOAA}/laz/geoid18/4242/tileindex_x.zip"] = buf.getvalue()
got = ls.noaa_pc_tiles(NM)
assert [r[:2] for r in got] == [r[:2] for r in rows] and np.allclose([r[2:] for r in got], [r[2:] for r in rows], atol=0.01)
ls._pc_tiles.clear(); asked.clear()
assert len(ls.noaa_pc_tiles(NM)) == 4 and not asked
print("NOAA: an index that could not be read is not an empty one")
# a collection dated by its points' week seconds (September 14-20, 2011) is dated by its title
dd = [dict(title=a, date=b) for a, b in (("2008 Kenai Watershed Forum Lidar: Kenai Peninsula, AK", "2011-09-14"), ("2012 Lidar: Fall Creek, OR", "2011-09-18"),
      ("2013 - 2014 USGS Lidar: Post-Sandy (MA, NH, RI)", "2013-11-16"), ("Lidar: Baker Pass, 2012", "1980-01-06"), ("Lidar", "2011-09-14"),
      ("2007 USGS Lidar: Barrier Islands", None))]
assert [e["date"] for e in ls._title_dates(dd)] == ["2008-07-01", "2011-09-18", "2013-11-16", "2012-07-01", "2011-09-14", "2007-07-01"], dd

# ---- add_point_clouds: the newest survey that may have ground; held blocks ask nothing; not read -> the next, and told
EPSG = 32610


class Cat:
    def __init__(self):
        self.tiles = gpd.GeoDataFrame(dict(title=["d"], url=["x"], pub=[None], project=["D"], survey=["D"], src=["1m"],
                                           date=["2020-01-01"], bbox=[{}]), geometry=[box(0, 0, 1, 1)], crs=4326)
        self.units = gpd.GeoDataFrame(dict(workunit=["D"], tiles_as=["D"], src=["1m"], rank_date=["2020-01-01"]),
                                      geometry=[box(0, 0, 1, 1)], crs=4326)


def held_tile(url, blocks, z):
    p = ls.path_of(url)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    n = T // ls.PC_RES
    a = np.full((n, n), ls.NODATA, np.float32)
    for bx, by in blocks:
        a[by * 64:(by + 1) * 64, bx * 64:(bx + 1) * 64] = z
    with rasterio.open(p, "w", driver="GTiff", width=n, height=n, count=1, dtype="float32", nodata=ls.NODATA, crs="EPSG:3857",
                       transform=ls._pc_grid(url)[3], tiled=True, blockxsize=64, blockysize=64) as d:
        d.write(a, 1)
        d.update_tags(BLOCKS=",".join(f"{x}_{y}" for x, y in blocks))


def win(i, j):
    return to_u.transform_bounds(*sq(i, j, 0.3, 0.6))


whole = [(ix - 20) * T, (iy - 20) * T, (ix + 20) * T, (iy + 20) * T]
index = [dict(name=n, bounds=whole, date=f"{y}-01-01") for n, y in (("A_2022", 2022), ("B_2018", 2018), ("C_2010", 2010))]
ls.ept_index, ls.noaa_pc_index = (lambda c_: index), (lambda c_: [])
says, calls = {}, []


def pc_tiles(name, tiles):
    calls.append((name, tuple(sorted(tiles))))
    s = says.get(name, True)
    return None if s is None else {t: s if isinstance(s, bool) else t in s for t in tiles}


_pt, ls.pc_tiles = ls.pc_tiles, pc_tiles
wins = [win(ix, iy), win(ix + 1, iy), win(ix, iy + 1)]
says.update(A_2022={(ix, iy)}, B_2018={(ix, iy), (ix + 1, iy)})
cat, need = ls.add_point_clouds(Cat(), EPSG, wins, tmp)
print("choice:", cat.pc_unit_of)
assert cat.pc_unit_of == {0: "PC:A_2022@2022", 1: "PC:B_2018@2018", 2: "PC:C_2010@2010"} and not cat.pc_unread
assert calls == [("A_2022", tuple(sorted([(ix, iy), (ix + 1, iy), (ix, iy + 1)]))), ("B_2018", tuple(sorted([(ix + 1, iy), (ix, iy + 1)]))),
                 ("C_2010", ((ix, iy + 1),))], calls               # each survey asked once, for the windows still open
# gridded before without ground: the next survey; gridded with ground: taken; neither asks the index
calls.clear()
u0 = f"ept://A_2022/{ix}_{iy}.tif"
held_tile(u0, need[u0], ls.NODATA)
cat, _ = ls.add_point_clouds(Cat(), EPSG, wins[:1], tmp)
assert cat.pc_unit_of == {0: "PC:B_2018@2018"} and [c_[0] for c_ in calls] == ["B_2018"], (cat.pc_unit_of, calls)
held_tile(u0, need[u0], 50.0)
calls.clear()
cat, nd = ls.add_point_clouds(Cat(), EPSG, wins[:1], tmp)
assert cat.pc_unit_of == {0: "PC:A_2022@2022"} and not calls and nd == {u0: need[u0]}
# an index that could not be read: the next survey now, and the window is named
says["B_2018"] = None
cat, _ = ls.add_point_clouds(Cat(), EPSG, wins, tmp)
assert cat.pc_unit_of[1] == "PC:C_2010@2010" and cat.pc_unread == {1, 2}, (cat.pc_unit_of, cat.pc_unread)
# only surveys newer than the DEM read there by PC_NEWER_BY years
says.clear()
cat, _ = ls.add_point_clouds(Cat(), EPSG, wins[1:], tmp, newer_than=[2019, 2021])
assert cat.pc_unit_of == {0: "PC:A_2022@2022"}, cat.pc_unit_of
ls.pc_tiles = _pt
# a NOAA collection whose tile touches the grid tile but not the window: the next survey (no block gridded in vain)
index[:0] = [dict(name=NM, bounds=whole, date="2024-01-01")]
for f1, want in ((0.25, "PC:A_2022@2022"), (0.4, f"PC:{NM}@2024")):          # (the window starts at 0.3 of the tile)
    fresh()
    ls._pc_tiles[NM] = [[f"{D}/part.copc.laz", UTM, *sq(ix, iy, 0.0, f1)]]
    held_tile(u0, need[u0], 50.0)
    cat, _ = ls.add_point_clouds(Cat(), EPSG, wins[:1], tmp)
    assert cat.pc_unit_of == {0: want} and not cat.pc_unread, (f1, cat.pc_unit_of)
del index[0]
print("add_point_clouds: ok")

# ---- gridding: a grid of no data is "no ground" and kept; any other end of PDAL is a failed read, nothing written
def ends(rc, txt, make):
    def run(pipe, cap, tries=3):
        if make:
            with rasterio.open(pipe[-1]["filename"], "w", driver="GTiff", width=T // 2, height=T // 2, count=1, dtype="float32",
                               nodata=ls.NODATA, crs="EPSG:3857", transform=rasterio.transform.from_origin(0, 0, 2, 2)) as d:
                d.write(np.full((1, T // 2, T // 2), ls.NODATA, np.float32))
        return rc, txt
    return run


fresh()
ls._pc_tiles[NM] = [[f"{D}/gone.copc.laz", UTM, *sq(ix + 10, iy)]]
_rp = ls.run_pdal
for url in (f"ept://{SV}/{ix + 10}_{iy}.tif", f"ept://{NM}/{ix + 10}_{iy}.tif"):
    for rc, txt, make in ((1, "Unable to write GDAL data with no points for output", False), (-6, "Could not read from", True), (0, "", False)):
        ls.run_pdal = ends(rc, txt, make)
        try:
            ls.fetch(url, {(2, 2)})
            raise AssertionError(f"rc {rc} written as no ground")
        except RuntimeError as e:
            assert "pdal" in str(e)
        assert not os.path.exists(ls.path_of(url))
    ls.run_pdal = ends(0, "", True)
    ls.fetch(url, {(2, 2)})
    assert ls._ground(url) == {(2, 2): False} and ls.held(url) == {(2, 2)}
ls.run_pdal = _rp
print("gridding: ok")

# ---- PDAL's own part, where it is installed: ground points only, their places kept
if os.path.exists(ls.PDAL):
    with open(f"{tmp}/p.csv", "w") as f:
        f.write("X,Y,Z,Classification\n-13600000.25,5400000.5,10,2\n-13599000,5401000,11,1\n-13598000,5402000,12,2\n")
    rc, txt = ls.run_pdal([{"type": "readers.text", "filename": f"{tmp}/p.csv"},
                           {"type": "writers.las", "filename": f"{tmp}/p.laz", "scale_x": 0.01, "scale_y": 0.01, "offset_x": "auto", "offset_y": "auto"}], 120)
    assert rc == 0, txt
    xy = real_ground_xy([f"{tmp}/p.laz"], tmp)
    assert np.allclose(np.sort(xy[:, 0]), [-13600000.25, -13598000]) and len(xy) == 2, xy
    assert real_ground_xy([f"{tmp}/none.laz"], tmp) is None        # a file that can't be read: not "no ground"
    print("PDAL: ok")
print("test_lidar_empty_tiles: ok")
