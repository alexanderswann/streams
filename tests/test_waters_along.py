"""A designated line that names no stream (BLM's fish lines) is the trout water of the reaches it runs along, not of a creek its end or its
crossing touches (11_context.py's runs_along): a score raised by one names a record of that creek."""
import ast, os, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString

line = lambda *p: LineString([(500000 + x, 4000000 + y) for x, y in p])
src = ast.parse(open(f"{R}/11_context.py").read())
want = {"runs_along", "OWN_SHARE", "ALONG_M"}
ns = dict(pd=pd, np=np)
exec(compile(ast.Module([n for n in src.body if getattr(n, "name", None) in want or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in want], []),
             "11_context", "exec"), ns)
s = gpd.GeoDataFrame([("river", "Columbia River", line((-2000, 0), (0, 0))), ("mouth", "Columbia River", line((0, 0), (37, 0))), ("low", "Hardy Creek", line((20, 0), (20, 67))),
                      ("mid", "Hardy Creek", line((20, 67), (20, 1000))), ("side", None, line((20, 500), (900, 500))), ("top", "Hardy Creek", line((20, 1000), (20, 2400)))],
                     columns=["sid", "name", "geometry"], crs=32610)
def reads(*w):
    """Which reaches keep each water: (its line, along)."""
    f = gpd.GeoDataFrame(dict(along=[a for _, a in w]), geometry=[g.buffer(25) for g, _ in w], crs=32610)
    t = gpd.sjoin(s.assign(geometry=s.buffer(30))[["sid", "geometry"]], f[["geometry"]], predicate="intersects")
    return [sorted(ns["runs_along"](t, s, "sid", 30, f).query("index_right == @i").sid) for i in range(len(w))]
fish = line((20, 0), (20, 1100))
assert reads((fish, True)) == [["low", "mid"]]                                            # not the river at its mouth, the side creek, nor the creek above the fish
assert reads((fish, False)) == [["low", "mid", "mouth", "river", "side", "top"]]          # a named or an older source's line: as before
assert reads((line((20, 0), (20, 500)), True), (line((20, 500), (20, 1100)), True)) == [["low", "mid"], ["mid"]]    # in pieces: together
f = gpd.GeoDataFrame(dict(x=[1]), geometry=[fish.buffer(25)], crs=32610)                    # no such line on the map
t = gpd.sjoin(s[["sid", "geometry"]], f[["geometry"]])
assert ns["runs_along"](t, s, "sid", 30, f) is t
print("test_waters_along: ok")
