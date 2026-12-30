#!/usr/bin/env python3
"""2026-12-29: a list of lidar tiles is whole or an error. The National Map answered a page with nothing in it and that
was taken for the end: n_georgia kept 500 of 40,183 OPR tiles, and 15,973 of its 24,025 creek lines went from the 2025
Helene survey back to 2018's. .venv/bin/python tests/test_lidar_lists_whole.py"""
import os, sys, json, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import lakelidar as ll, lidarstore as ls, netfetch

BB = (-85.6, 34.0, -83.0, 35.1)
netfetch.wait = lambda *a, **k: None
ALL = [dict(title=str(i), downloadURL=f"https://x/OPR/Projects/GA_Central_2019_B19/GA_Central_1_2019/{i}.tif",
            boundingBox=dict(minX=0, minY=0, maxX=1, maxY=1)) for i in range(1234)]
asked = []
def server(bad):
    """The server: 500 a page; bad(offset, how often asked): an answer to give instead."""
    asked.clear()
    def get(url, **q):
        o = q["offset"]; asked.append(o)
        b = bad(o, asked.count(o))
        return dict(items=ALL[o:o + q["max"]], total=len(ALL)) if b is None else b
    ll._get = get
def fails(f, *a):
    try:
        f(*a)
    except netfetch.FetchError as ex:
        return str(ex)

# 1. every page answered: all of them, one request a page
server(lambda o, n: None)
assert len(ll.tnm_items("X", BB)) == 1234 and asked == [0, 500, 1000]
assert len(ls._opr_tiles(BB)) == 1234 and ls._opr_tiles(BB)[7]["project"] == "GA_Central_1_2019"
# 2. what happened: the second page empty and without a total. An error, not 500 tiles
for empty in (dict(items=[]), dict(items=[], total=0), dict(items=[], total=1234)):
    server(lambda o, n, e=empty: e if o == 500 else None)
    assert "stopped at 500 of 1234" in (fails(ls._opr_tiles, BB) or ""), empty
# 3. empty once, there when asked again: whole
server(lambda o, n: dict(items=[]) if o == 500 and n == 1 else None)
assert len(ll.tnm_items("X", BB)) == 1234 and asked == [0, 500, 500, 1000]
# 4. an error answered as HTTP 200; a list without any total: errors
server(lambda o, n: dict(message="throttled") if o == 1000 else None)
assert "without items" in (fails(ll.tnm_items, "X", BB) or "")
server(lambda o, n: dict(items=ALL[:500]))
assert fails(ll.tnm_items, "X", BB)
# 5. a place without any tile: an empty list, no error
server(lambda o, n: dict(items=[], total=0))
assert ll.tnm_items("X", BB) == [] and asked == [0]
# 6. a kept list that is short of what its own counts file says is made again, however young
c = tempfile.mkdtemp(prefix="whole"); p = f"{c}/lidar_more.json"
def keep(n, said):
    json.dump([dict(src="opr")] * n + [dict(src="noaa")] * 9, open(p, "w"))
    json.dump(dict(counts=dict(opr=said, noaa=525), checked=time.time(), made=time.time(), readers=ls.readers()),
              open(f"{c}/lidar_more_counts.json", "w"))
    return ls.more_fresh(BB, c, p)
assert keep(500, 40183)[0] is False and "500 of 40,183" in keep(500, 40183)[1]
assert keep(40183, 40183) == (True, None) and keep(40180, 40183) == (True, None)
# 7. a creek line never goes back to an older survey because its own has gone from the lists
yr = {"GA_Statewide_B3_2018": 2018, "GA_Central_1_2019": 2019, "GA_New_1_D26": 2026}
u = lambda old, new: ls.unlisted_newer(old, new, yr, set(yr))
assert u("GA_HurricaneHelene_4_D25", "GA_Statewide_B3_2018") and u("GA_HurricaneHelene_4_D25", "")
assert not u("GA_HurricaneHelene_4_D25", "GA_New_1_D26")            # a newer one has come: traced again
assert not u("GA_Statewide_B3_2018", "GA_Central_1_2019")           # its own survey is still listed: as before
assert not u("", "GA_Central_1_2019") and not u("SurveyWithoutAYear", "GA_Central_1_2019")
print("OK")
