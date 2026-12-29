"""rasterfiles.sample(): raster files read at points, from a web server on this machine. A zip's members come by range
(never the whole archive), a tif by its blocks, neighbouring tiles as one raster; a cell outside the data is NaN, never 0,
whether the file names its NoData, the registry does, or neither; PRISM's Alaska grids name no projection and count their
longitudes on past 180 (2026-12-28)."""
import http.server, io, os, re, sys, tempfile, threading, zipfile

os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, rasterio
from rasterio.transform import from_origin
from rasterio.warp import transform
import netfetch, rasterfiles as R

netfetch.check_refused = lambda url: None               # (no robots.txt to ask on this machine)
tmp = tempfile.mkdtemp()
sent = {}


class Srv(http.server.SimpleHTTPRequestHandler):
    ranges = True

    def log_message(self, *a):
        pass

    def do_GET(self):
        p = os.path.join(tmp, self.path.split("?")[0].lstrip("/"))
        if not os.path.exists(p):
            return self.send_error(404)
        b = open(p, "rb").read()
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
        if m and self.ranges:
            a, e = int(m[1]), min(int(m[2] or len(b) - 1), len(b) - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{e}/{len(b)}")
            b = b[a:e + 1]
        else:
            self.send_response(200)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Accept-Ranges", "bytes" if self.ranges else "none")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(b)
            sent[self.path] = sent.get(self.path, 0) + len(b)

    do_HEAD = do_GET


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Srv)
srv.handle_error = lambda *a: None                      # (a reader that hangs up once it knows the server gives no ranges)
threading.Thread(target=srv.serve_forever, daemon=True).start()
WEB = f"http://127.0.0.1:{srv.server_address[1]}"


def tif(name, a, west, north, cell=0.01, crs="EPSG:4326", nodata=None, **kw):
    a = np.atleast_3d(a.T).T if a.ndim == 2 else a
    with rasterio.open(f"{tmp}/{name}", "w", driver="GTiff", width=a.shape[2], height=a.shape[1], count=a.shape[0], dtype=a.dtype,
                       crs=crs, transform=from_origin(west, north, cell, cell), nodata=nodata, **kw) as d:
        d.write(a)


def ask(url, pts, layer="", where="", fields="", bbox=(-150.0, 60.0, -149.0, 61.0)):
    return R.sample(dict(url=url, layer=layer, where=where, fields=fields), pts, bbox, {})


grid = np.arange(100, dtype="float32").reshape(10, 10)              # west -150, north 60.1; row 0 is the north one
P = [(-149.995, 60.095), (-149.905, 60.005), (-149.955, 60.055), (-148.0, 60.05)]     # NW cell, SE cell, middle, off it
tif("a.tif", grid, -150.0, 60.1)
d = ask(f"{WEB}/a.tif", P)
assert d["values"] == [[0.0, 99.0, 44.0, None]] and not d["note"], d              # a real 0 stays 0; a point off the raster: none

# no data: named by the file; by the row; the numbers no grid measures; never 0
for name, fill, kw, fields in (("n1.tif", 7, dict(nodata=7), ""), ("n2.tif", 0, {}, "nodata=0"), ("n3.tif", -9999, {}, ""), ("n4.tif", -3.4028235e38, {}, "")):
    g = grid + 1
    g[0, 0] = fill
    tif(name, g.astype("float32"), -150.0, 60.1, **kw)
    assert ask(f"{WEB}/{name}", P, fields=fields)["values"][0][:2] == [None, 100.0], name

# one value under nearly every point is said: how a fill that nobody named shows (Homer's lidar, 0.0 on 15,466 of 15,551)
g = np.zeros((10, 10), "float32"); g[9, 9] = 5
tif("fill.tif", g, -150.0, 60.1)
many = [(-149.995 + 0.01 * i, 60.095 - 0.01 * j) for i in range(10) for j in range(10)]
assert ask(f"{WEB}/fill.tif", many)["note"] == "one value, 0, on 99 of 100 points", ask(f"{WEB}/fill.tif", many)["note"]
assert not ask(f"{WEB}/a.tif", many)["note"]
assert not ask(f"{WEB}/fill.tif", many, fields="mostly=0")["note"] and ask(f"{WEB}/fill.tif", many, fields="mostly=5")["note"]

# many bands: the first one, and the note says so; their mean; each its own column. Scale and offset are the file's
tif("b.tif", np.stack([grid, grid + 2, grid + 4]), -150.0, 60.1)
assert ask(f"{WEB}/b.tif", P[:1])["note"] == "only the first band of 3" and ask(f"{WEB}/b.tif", P[:1])["values"] == [[0.0]]
assert ask(f"{WEB}/b.tif", P[:1], fields="mean")["values"] == [[2.0]]
d = ask(f"{WEB}/b.tif", P[:1], fields="all")
assert d["names"] == ["b_b01", "b_b02", "b_b03"] and d["values"] == [[0.0], [2.0], [4.0]], d

# marked #whole: one plain request, not block by block
sent.clear()
assert ask(f"{WEB}/a.tif?download=1#whole", P)["values"] == [[0.0, 99.0, 44.0, None]] and sent == {"/a.tif?download=1": os.path.getsize(f"{tmp}/a.tif")}, sent

# a zip: its members by range, chosen by the pattern; the archive isn't fetched whole. Without ranges it is
big = np.random.default_rng(1).random((400, 400)).astype("float32")
tif("big.tif", big, -150.0, 64.0)
with zipfile.ZipFile(f"{tmp}/z.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for m in ("x/swe_01.tif", "x/swe_02.tif"):
        z.write(f"{tmp}/a.tif", m)
    z.write(f"{tmp}/big.tif", "x/other.tif")
    z.writestr("__MACOSX/x/._swe_01.tif", b"junk")
    z.writestr("read me.txt~", b"words")
d = ask(f"{WEB}/z.zip", P, layer=r"swe_\d\d\.tif$")
size = os.path.getsize(f"{tmp}/z.zip")
assert d["names"] == ["swe_01", "swe_02"] and d["values"][1] == [0.0, 99.0, 44.0, None], d
assert sent["/z.zip"] < size, (sent["/z.zip"], size)
Srv.ranges = False
assert ask(f"{WEB}/z.zip", P, layer=r"swe_01")["values"][0][1] == 99.0
Srv.ranges = True
try:
    ask(f"{WEB}/z.zip", P, layer="nothing_like_it")
    raise SystemExit("a pattern that names no member must fail")
except netfetch.FetchError as e:
    assert "no member" in str(e)

# a class raster's names come from the table beside it
import geopandas as gpd, pandas as pd, pyogrio
pyogrio.write_dataframe(pd.DataFrame(dict(Value=[44, 99], Fine_LC=["Sedge", "Alder"], Count=[2.0, 5.5])), f"{tmp}/v.dbf", driver="ESRI Shapefile")
with zipfile.ZipFile(f"{tmp}/veg.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.write(f"{tmp}/a.tif", "veg.tif")
    z.write(f"{tmp}/v.dbf", "veg.tif.vat.dbf")
d = ask(f"{WEB}/veg.zip", P)
assert [(c["Value"], c["Fine_LC"], c["Count"]) for c in d["codes"]] == [(44, "Sedge", 2.0), (99, "Alder", 5.5)] and d["names"] == ["veg"], d

# a netCDF of days, stored from the south up as SNAP's are: the mean over the days, by the netCDF library and by GDAL
try:
    import netCDF4
except ImportError:
    netCDF4 = None
if netCDF4:
    d = netCDF4.Dataset(f"{tmp}/ros.nc", "w")
    for n, k in (("time", 4), ("y", 10), ("x", 10)):
        d.createDimension(n, k)
        d.createVariable(n, "f8", (n,))[:] = range(k)
    d["y"][:], d["x"][:] = 1100500 + 1000 * np.arange(10), 200500 + 1000 * np.arange(10)
    d["y"].standard_name, d["x"].standard_name, d["y"].units, d["x"].units = "projection_y_coordinate", "projection_x_coordinate", "m", "m"
    m = d.createVariable("albers", "i4")
    m.setncatts(dict(rasterio.crs.CRS.from_epsg(3338).to_dict() and dict(grid_mapping_name="albers_conical_equal_area", standard_parallel=[55.0, 65.0],
                longitude_of_central_meridian=-154.0, latitude_of_projection_origin=50.0, false_easting=0.0, false_northing=0.0, semi_major_axis=6378137.0,
                inverse_flattening=298.257222101)))
    v = d.createVariable("ROS", "f4", ("time", "y", "x"), fill_value=-999.9, zlib=True)
    v.grid_mapping = "albers"
    d.createVariable("other", "f4", ("time", "y", "x"))[:] = 1
    a = np.stack([grid + k for k in (0, 1, 2, 5)])                  # row 0 is the southern one here
    a[:, 0, 0] = -999.9
    a[3, 9, 9] = -999.9                                             # one day missing: the mean of the others
    v[:] = a
    d.close()
    x, y = transform(3338, 4326, [200500, 209500, 203500], [1100500, 1109500, 1102500])
    N = list(zip(x, y))
    got = ask(f"{WEB}/ros.nc", N, layer="::ROS", fields="mean")
    assert got["values"] == [[None, 100.0, 25.0]] and not got["note"], got
    keep, R._stack = R._stack, lambda *a: None
    assert ask(f"{WEB}/ros.nc", N, layer="::ROS", fields="mean")["values"] == got["values"]       # GDAL's own answer is the same
    assert [c[2] for c in ask(f"{WEB}/ros.nc", N, layer="::ROS", fields="all")["values"]] == [23.0, 24.0, 25.0, 28.0]
    R._stack = keep
    assert [c[2] for c in ask(f"{WEB}/ros.nc", N, layer="::ROS", fields="all")["values"]] == [23.0, 24.0, 25.0, 28.0]

# a member that can't be read is named and the rest are read; when none can, the row is not read
with zipfile.ZipFile(f"{tmp}/half.zip", "w") as z:
    z.write(f"{tmp}/a.tif", "a.tif")
    z.writestr("b.tif", b"no raster")
d = ask(f"{WEB}/half.zip", P)
assert d["names"] == ["a"] and d["note"].startswith("1 of 2 rasters not read (b: "), d
try:
    ask(f"{WEB}/{{1..2}}/none.tif", P)
    raise SystemExit("files that aren't there must fail")
except netfetch.FetchError:
    pass

# a plain ASCII grid that names no projection, its longitudes counted on past 180 (PRISM's Alaska: 172 to 237)
rows = [" ".join(str(r * 10 + c) for c in range(10)) for r in range(10)]
rows[0] = "-9999 " + rows[0].split(" ", 1)[1]
with zipfile.ZipFile(f"{tmp}/ak_07.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("ak.07.txt", "ncols 10\nnrows 10\nxllcorner 210.0\nyllcorner 60.0\ncellsize 0.01\nNODATA_value -9999\n" + "\n".join(rows))
d = ask(f"{WEB}/ak_{{07..07}}.zip", P)
assert d["values"][0] == [None, 99.0, 44.0, None], d

# tiles beside each other are one raster; a projected one; an address with the box filled in, in its projection too
tif("t_1.tif", grid, -150.0, 60.1); tif("t_2.tif", grid + 100, -149.9, 60.1)
d = ask(f"{WEB}/t_{{1,2}}.tif", [P[0], (-149.895, 60.095), P[3]], where="mosaic")
assert d["names"] == ["value"] and d["values"] == [[0.0, 100.0, None]] and d["files"] == 2, d
tif("alb.tif", np.full((50, 50), 3, "int16"), 200000, 1200000, cell=1000, crs="EPSG:3338", nodata=-1)
x, y = transform(3338, 4326, [225500], [1175500])
assert ask(f"{WEB}/alb.tif", [(x[0], y[0]), P[3]])["values"] == [[3.0, None]]
assert R.expand("u?b={w},{s},{e},{n}", (-150, 60, -149, 61)) == [("u?b=-150.00000,60.00000,-149.00000,61.00000", "")]
w, e = [float(v) for v in R.expand("{w@3338},{e@3338}", (-150, 60, -149, 61))[0][0].split(",")]
assert 200000 < w < 230000 and 260000 < e < 300000, (w, e)
assert [n for _u, n in R.expand("{tmin,tmax}_{01..02}_{tmin,tmax}")] == ["tmin_01", "tmin_02", "tmax_01", "tmax_02"]
print("test_rasterfiles: ok")
