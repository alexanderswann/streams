"""stored.read_file() on a row that names many files: a shapefile lying open beside its parts, one a map cell, read as one
layer with each water's lowest and highest height; one file that fails fails the row, by name (USGS's IfSAR breaklines,
2026-12-28)."""
import os, sys, tempfile, types

os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import config, netfetch, stored, geopandas as gpd, shapely

config.MAP_OUT = d = tempfile.mkdtemp()
stored._kept = lambda name, fetch, what, also=(): fetch()
netfetch.fresh_copy = lambda *a, **k: None
os.makedirs(f"{d}/web")


def cell(name, shapes):
    gpd.GeoDataFrame({"Id": [0] * len(shapes)}, geometry=shapes, crs=4326).to_crs(3338).to_file(f"{d}/web/{name}.shp")


def water(x, y, *z):
    ring = [(x, y), (x + .01, y), (x + .01, y + .01), (x, y + .01)]
    return shapely.Polygon([(*p, h) for p, h in zip(ring, (z * 4)[:4])])


cell("N6000W15000P_hydrography", [water(-149.9, 60.1, 132.0), water(-149.8, 60.1, 101.5, 99.25)])
cell("N6000W15015P_Hydrography", [water(-150.1, 60.1, 5.0), water(-150.24, 60.1, 7.0)])      # the second lies outside the box
asked, gone = [], set()


def fetch(method, url, **kw):
    n = url.rsplit("/", 1)[-1]
    asked.append(n)
    if n in gone:
        raise netfetch.FetchError("404 for it")
    return types.SimpleNamespace(content=open(f"{d}/web/{n}", "rb").read())


netfetch.fetch = fetch
row = dict(id="AK-1", key="k", url="https://x.gov/b/{N6000W15000P_hydrography,N6000W15015P_Hydrography}.shp", layer="", where="",
           fields="", note="", how="file", states="AK")
BOX = (-150.2, 60.0, -149.5, 60.3)
g, why = stored.read_file(row, BOX)
assert not why and len(g) == 3 and len(asked) == 8, (why, asked)
g = g.sort_values("z_low")
assert g.z_low.tolist() == [5.0, 99.25, 132.0] and g.z_high.tolist() == [5.0, 101.5, 132.0]
assert set(g._layer) == {"N6000W15000P_hydrography.shp", "N6000W15015P_Hydrography.shp"} and g.crs.to_epsg() == 4326

gone.add("N6000W15015P_Hydrography.dbf")
g, why = stored.read_file(row, BOX)
assert g is None and why.startswith("not read (FetchError") and "N6000W15015P_Hydrography.shp, file 2 of 2" in why, why
gone.clear()
g, why = stored.read_file(row, (-140, 60, -139, 61))
assert not len(g) and why == "no feature inside the study area", why

# one file, as before: a list with places, and no heights where none are drawn
open(f"{d}/web/one.csv", "w").write("name,lat,lon\na,60.1,-150.0\n")
g, why = stored.read_file({**row, "url": "https://x.gov/b/one.csv"}, BOX)
assert len(g) == 1 and "z_low" not in g and not why
print("test_stored_files: ok")
