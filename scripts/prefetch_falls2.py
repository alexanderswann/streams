"""Fill the area's _shared caches for agencyfalls2 / barriers (real network, only those readers, a page a second), so the
step runs after it offline (NET_FAIL=1) like the other agency layers. AREA=<area> python prefetch_falls2.py"""
import os, sys, json, re, time
from config import *
import sources, shapely, geopandas as gpd
import agencyfalls, agencyfalls2 as A2, barriers
import importlib.util

boxes = gpd.GeoSeries([shapely.box(*R["bbox"]) for R in REGIONS.values()], crs=CRS)
W, S, E, N = gpd.GeoSeries([boxes.union_all().envelope.segmentize(1000)], crs=CRS).to_crs(4326).total_bounds
KEY = [round(float(v), 5) for v in (W, S, E, N)]


def cached(path, days, fetch, what, tag=None):
    if os.path.exists(path):
        old = json.load(open(path))
        if isinstance(old, dict) and old.get("bbox") == KEY and time.time() - os.path.getmtime(path) < days * 86400:
            return old["data"]
    try:
        data = fetch()
    except Exception as e:  # noqa: BLE001
        print(f"NOTE: {what} not fetched ({str(e)[:100]})")
        return None
    json.dump({"bbox": KEY, "query": tag, "data": data}, open(path, "w"))
    return data


def kfn(name, default):
    n = (name or "").lower()
    if re.search(r"swim|bathing", n): return "swimming hole"
    if re.search(r"cascade", n): return "cascade"
    if re.search(r"\bfalls?\b|cataract", n): return "waterfall"
    if re.search(r"rapid|shoal", n): return "rapids"
    return default


states = set(AREA_STATES) | set(sources.pick("gnis_states", AREA, WORKED_OUT.get("gnis_states", AREA_STATES)) or ())
bb = (W, S, E, N)
rows, cnt, _ = A2.more_rows(bb, states, kfn, cached, SHARED)
w, wn = A2.wwd_rows(bb, states, kfn, cached, SHARED)
u, un = A2.usgs_rows(bb, kfn, cached, SHARED)
g, gn = A2.ga_rows(bb, states, kfn, cached, SHARED)
print(AREA, states, cnt, wn, un, gn)
d, n = barriers.read_all(bb, states, SHARED) if hasattr(barriers, "read_all") else (None, None)
print("barriers", n)
