"""A zipped file without shapes (stored.py): its tables of places are points, its picture is read under the reaches, and one with neither
says so instead of "no feature inside the study area" (2026-12-29: ten files of the inventory had come to 0 features). No network."""
import io, os, sys, zipfile
import numpy as np
os.environ.setdefault("AREA", "jackson")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import rasterio
import geopandas as gpd
from rasterio.transform import from_origin
from shapely.geometry import Point
import stored


def zipped(**files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, x in files.items():
            z.writestr(n.replace("__", "."), x)
    return b.getvalue()


def shape():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        gpd.GeoDataFrame(dict(a=[1]), geometry=[Point(-110.7, 43.5)], crs=4326).to_file(f"{d}/s.shp")
        return {f"s__{x}": open(f"{d}/s.{x}", "rb").read() for x in ("shp", "shx", "dbf", "prj")}


def read(content, ext=".zip"):
    stored._file = lambda row: content
    row = dict(url=f"https://x.gov/a{ext}", key="k", how="file", layer="")
    pic = stored.picture(row, [(-110.75, 43.55), (-110.65, 43.45), (-100.0, 43.5)])
    return pic, stored.read_file(row, (-111, 43, -110, 44))


wells = '"Station Name","Latitude","Longitude"\n"A",43.5,-110.7\n"B",45.5,-110.7\n"C",,\n'
pic, (g, why) = read(zipped(Wells__csv="\ufeff" + wells, Levels__csv="Station Name,Depth\nA,254\n", about__xml="<a/>"))
assert pic is None and list(g["Station Name"]) == ["A"] and g._part.tolist() == ["Wells.csv"] and "Levels.csv" in why, (g, why)
# a picture: the class under each point, none off it, and its classes' names
with rasterio.MemoryFile() as f:
    with f.open(driver="GTiff", width=2, height=2, count=1, dtype="uint8", crs=4326, transform=from_origin(-110.8, 43.6, .1, .1), nodata=9) as t:
        t.write(np.array([[1, 9], [0, 2]], "uint8"), 1)
    tif = f.read()
(v, codes), (g, why) = read(zipped(sub_a__tif=tif, sub_a__xml="<a/>"))
assert v[0] == 1 and v[1] == 2 and np.isnan(v[2]) and codes is None, v
assert np.isnan(stored.picture(dict(url="https://x.gov/a.zip", key="k", how="file", layer=""), [(-110.65, 43.55)])[0][0]), "no data is no class"
# shapes come first, whatever lies beside them
pic, (g, why) = read(zipped(**shape(), a__tif=tif, w__csv=wells))
assert pic is None and len(g) == 1 and g._part.tolist() == ["s"] and why == "", (g, why)
# a file with neither: said so, not "nothing there"
pic, (g, why) = read(zipped(BARRETT__SMP="x", report__pdf="y"))
assert pic is None and g is None and why.startswith("not read (no map layer") and "BARRETT.SMP" in why, why
print("test_stored_zip: ok")
