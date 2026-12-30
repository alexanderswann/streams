"""Streets, road names and road numbers for the map's background (streetnames.py): output/<area>/streets.pmtiles, which map_streets.js draws.
Outside every score, and nothing else reads it. Run after 06_map.py, before 06p_pages.py, which puts map_streets.js into the pages of a map that
has the file. A run removes the old file first, so one that fails leaves the map with Esri's names alone, as before."""
import os, time
import geopandas as gpd, shapely
from shapely.geometry import box
from config import REGIONS, CRS, MAP_OUT
import netfetch, streetnames

t0, path = time.time(), f"{MAP_OUT}/streets.pmtiles"
if os.path.exists(path):
    os.remove(path)
# region by region, so that a large map asks for no ground between its regions; a road two of them share is read once (streetnames.lines)
B = gpd.GeoSeries([box(*v["bbox"]) for v in REGIONS.values()], crs=CRS).to_crs(4326)
ways = []
for w, s, e, n in B.bounds.values:
    ways += netfetch.overpass(streetnames.QUERY.format(s=s, w=w, n=n, e=e), tries=6, read=900)
got = streetnames.write(path + ".part", ways, shapely.union_all(B.values))
os.replace(path + ".part", path)
print(f"streets.pmtiles {os.path.getsize(path):,} bytes; {got['roads']:,} roads, {got['named']:,} with a name; numbered: {got['signs']}; {time.time() - t0:.0f} s")
