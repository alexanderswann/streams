"""A designated line that names no stream (BLM's fish lines) is the trout water of the reaches it runs along, not of a creek its end or its
crossing touches (classscope.py): a score raised by one names a record of that creek."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd
from shapely.geometry import LineString
import classscope

line = lambda *p: LineString([(500000 + x, 4000000 + y) for x, y in p])
s = gpd.GeoDataFrame([("river", "Columbia River", line((-2000, 0), (0, 0))), ("mouth", "Columbia River", line((0, 0), (37, 0))), ("low", "Hardy Creek", line((20, 67), (20, 0))),
                      ("mid", "Hardy Creek", line((20, 1000), (20, 67))), ("side", None, line((900, 500), (20, 500))), ("top", "Hardy Creek", line((20, 2400), (20, 1000)))],
                     columns=["sid", "name", "geometry"], crs=32610)
def reads(*w):
    """Which reaches keep each water."""
    f = gpd.GeoDataFrame(dict(Designation="Cutthroat trout water, the fish seen in a field survey (BLM)", Name=""), geometry=[g.buffer(25) for g in w], crs=32610, index=range(len(w)))
    t = gpd.sjoin(s.assign(geometry=s.buffer(30))[["sid", "geometry"]], f, predicate="intersects")
    t = t[classscope.speaks(t, s, "sid", 30, f, s.sid)]
    return [sorted(t[t.index_right == i].sid) for i in range(len(w))]
fish = line((20, 0), (20, 1100))
assert reads(fish) == [["low", "mid"]]                                            # not the river at its mouth, the side creek, nor the creek above the fish
assert reads(line((20, 0), (20, 500)), line((20, 500), (20, 1100))) == [["low", "mid"], ["mid"]], reads(line((20, 0), (20, 500)), line((20, 500), (20, 1100)))    # in pieces: together
print("test_waters_along: ok")
