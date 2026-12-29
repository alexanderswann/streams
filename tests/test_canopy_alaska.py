"""11_context.canopy_tif on an Alaska map: MRLC's 2016 canopy, not 2011's (the same layer with the burns since taken out),
and a raster kept from 2011's layer is read again although it is under 90 days old (2026-12-28)."""
import ast, io, os, sys, tempfile, time
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
import numpy as np, rasterio
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds

src = ast.parse(open(f"{R}/11_context.py").read())
want = ("canopy_tif", "_canopy_alaska", "_made_of")
body = [n for n in src.body if isinstance(n, ast.FunctionDef) and n.name in want or isinstance(n, ast.Assign) and
        getattr(n.targets[0], "id", "") in ("AK_CANOPY", "TCC")]
assert len(body) == 5
d, asked = tempfile.mkdtemp(), []
BBOX = (659000, 6691000, 665000, 6695000)


class Net:
    @staticmethod
    def fetch(method, url, params=None, ok=None, **kw):
        asked.append(dict(params)["CoverageId"])
        W, S, E, N = transform_bounds(26905, 3338, *BBOX)
        a = np.full((400, 400), 60, "uint8")
        a[:, :100] = 127                                    # not a percent: no data
        m = io.BytesIO()
        with rasterio.open(m, "w", driver="GTiff", width=400, height=400, count=1, dtype="uint8", crs="EPSG:3338",
                           transform=from_origin(W - 300, N + 300, 30, 30)) as t:
            t.write(a, 1)
        return type("Ans", (), dict(content=m.getvalue()))

    @staticmethod
    def keep_old(path, fetch, what):
        fetch()


ns = dict(os=os, time=time, np=np, rasterio=rasterio, from_origin=from_origin, netfetch=Net, UA={}, CRS="EPSG:26905", EPSG=26905,
          AREA_STATES=["AK"], REGIONS=dict(r=dict(bbox=BBOX)), raw_dir=lambda r: d)
exec(compile(ast.Module(body, []), "canopy", "exec"), ns)
p = ns["canopy_tif"]("r")
with rasterio.open(p) as t:
    a = t.read(1)
    assert t.tags()["layer"] == ns["AK_CANOPY"] == "mrlc_download__NLCD_2016_Tree_Canopy_AK" and t.nodata == 255
assert set(np.unique(a)) == {60, 255} and asked == [ns["AK_CANOPY"]]
ns["canopy_tif"]("r")
assert len(asked) == 1                                      # fresh, and of that layer: not asked again
with rasterio.open(p, "r+") as t:
    t.update_tags(layer="")                                 # one made before, of 2011
ns["canopy_tif"]("r")
assert len(asked) == 2
os.utime(p, (time.time() - 91 * 86400,) * 2)
ns["canopy_tif"]("r")
assert len(asked) == 3
print("test_canopy_alaska: ok")
