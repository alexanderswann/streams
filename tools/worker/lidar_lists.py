"""Makes a map's kept list of lidar surveys (lidar_more.json) again with this checkout's lidarstore.py, for a build whose
frozen code reads its sources less well: the build then only reads the new file, its code stays as it is.

    cd <build>/scripts && AREA=<map> ../.venv/bin/python lidar_lists.py <folder with the new lidarstore.py> <build>/scripts <the map's _shared/cache> [w,s,e,n]

The box is the map's own, as 05e_trace_lines.py takes it, unless given. A source that doesn't answer leaves the old list as
it is and is named in the note."""
import sys, os, collections
sys.path[:0] = [sys.argv[1], sys.argv[2]]        # the new lidarstore.py's folder, then the build's scripts
import lidarstore as ls, geopandas as gpd
from shapely.geometry import box
cache = sys.argv[3]
if len(sys.argv) > 4:
    b = tuple(map(float, sys.argv[4].split(",")))
else:
    from config import REGIONS, CRS
    b = tuple(gpd.GeoSeries([box(*v["bbox"]) for v in REGIONS.values()], crs=CRS).buffer(3000).to_crs(4326).total_bounds)
print(ls.__file__, b, flush=True)
rows, note = ls.more_tiles(b, cache)
print(len(rows), "rows; note:", note)
for k, v in sorted(collections.Counter((r["src"], r["project"], r["date"][:4] if r.get("date") else None) for r in rows).items(), key=str):
    if k[0] != "opr": print(" ", *k, v)
