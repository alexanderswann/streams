#!/usr/bin/env python3
"""2026-12-21: the kept OPR/NOAA/DOGAMI tile list is made again when a source lists more than when it was made
(lidarstore.more_fresh), not only after 30 days. .venv/bin/python tests/test_lidarmore_fresh.py"""
import os, sys, json, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import lidarstore as ls, netfetch

cache = tempfile.mkdtemp(prefix="fresh")
p = f"{cache}/lidar_more.json"
json.dump([dict(project="X")], open(p, "w"))
json.dump(dict(listed=0, cols=[], no_stac=[]), open(f"{cache}/noaa_collections.json", "w"))
BB = (-123.2, 43.4, -121.0, 45.8)
asked, made = [], []
ls.source_counts = lambda b: (asked.append(1), COUNTS)[1]
netfetch.keep_old = lambda path, refresh, what: (made.append(1), [dict(project="NEW")])[1]

def meta(counts, checked, readers=ls.readers()):
    json.dump(dict(counts=counts, checked=checked, made=checked, readers=readers), open(f"{cache}/lidar_more_counts.json", "w"))
def old(days):
    t = time.time() - days * 86400
    os.utime(p, (t, t))

# 1. counts the same: the kept list, one question
COUNTS = dict(opr=10, noaa=5, dogami=3); meta(dict(opr=10, noaa=5, dogami=3), time.time() - 13 * 3600); old(5)
rows, note = ls.more_tiles(BB, cache)
assert rows == [dict(project="X")] and not note and len(asked) == 1 and not made, (rows, note, asked, made)
assert time.time() - json.load(open(f"{cache}/lidar_more_counts.json"))["checked"] < 60      # (checked again: noted)
# 2. just checked: no question at all
rows, note = ls.more_tiles(BB, cache)
assert rows == [dict(project="X")] and len(asked) == 1 and not made
# 3. a source lists more (OPR 10 -> 12): made again, with a note
meta(dict(opr=10, noaa=5, dogami=3), time.time() - 13 * 3600); COUNTS = dict(opr=12, noaa=5, dogami=3)
rows, note = ls.more_tiles(BB, cache)
assert rows == [dict(project="NEW")] and made and "opr 10 -> 12" in (note or ""), (rows, note)
# 4. no source answers (offline): the kept list
made.clear(); COUNTS = {}; meta(dict(opr=10), time.time() - 13 * 3600)
rows, note = ls.more_tiles(BB, cache)
assert rows == [dict(project="X")] and not made
# 5. a list with no counts kept: left alone while a day young, made again when older and a source answers
os.remove(f"{cache}/lidar_more_counts.json"); COUNTS = dict(opr=10); old(0.5)
assert ls.more_tiles(BB, cache)[0] == [dict(project="X")] and not made
old(2); rows, note = ls.more_tiles(BB, cache)
assert rows == [dict(project="NEW")] and made
# 6. the kept list's own limit and STORE_ONLY
made.clear(); meta(dict(opr=10), time.time()); old(31); COUNTS = dict(opr=10)
assert ls.more_tiles(BB, cache)[0] == [dict(project="NEW")] and made
# 7. a source added to the code since the list was made: made again, even when just checked; not offline
made.clear(); old(1); meta(dict(opr=10), time.time(), "before"); COUNTS = dict(opr=10)
rows, note = ls.more_tiles(BB, cache)
assert rows == [dict(project="NEW")] and made and "added to the code" in note, (rows, note)
made.clear(); COUNTS = {}; meta(dict(opr=10), time.time(), None)
assert ls.more_tiles(BB, cache)[0] == [dict(project="X")] and not made
r0 = ls.readers(); ls.PASDA["another_2026"] = dict(kind="las", url="x"); assert ls.readers() != r0; del ls.PASDA["another_2026"]
assert ls.readers() == r0
ls.STORE_ONLY = True; made.clear(); old(40)
ls.more_tiles(BB, cache)
assert not made                                       # (store-only: never asks, never makes it again)
print("test_lidarmore_fresh: ok")
