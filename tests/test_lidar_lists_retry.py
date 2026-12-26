#!/usr/bin/env python3
"""2026-12-25: one dropped request must not leave a lidar source out of a build (Kenai's lines were traced without NOAA's
surveys, 974 reaches): NOAA's collections that failed are asked again, and so is a whole source of the tile lists; and a
listing is read to its last page.
.venv/bin/python tests/test_lidar_lists_retry.py"""
import os, sys, json, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import lidarstore as ls, netfetch

ls.time = type("T", (), dict(sleep=staticmethod(lambda s: None), time=staticmethod(__import__("time").time)))
BB = (-152.0, 59.0, -149.0, 61.0)
N = 40


class R:
    status_code = 200

    def __init__(self, text="", j=None):
        self.text, self._j = text, j

    def raise_for_status(self):
        pass

    def json(self):
        return self._j


tries = {}
def get(url, params=None, timeout=None, **k):
    pre = (params or {}).get("prefix", "")
    if pre == "dem/":
        return R("".join(f"<Prefix>dem/c{i}/</Prefix>" for i in range(N)))
    if pre.endswith("/stac/noaa_items"):
        return R("" if "/c9/" in pre else f"<Key>{pre}_m1.ndjson</Key>")
    if pre:                                        # c9: a file of another name, on the second page of the listing
        return (R(f"<Key>{pre}z_items.ndjson</Key>") if params.get("continuation-token") == "a&b" else
                R(f"<Key>{pre}a.json</Key><NextContinuationToken>a&amp;b</NextContinuationToken>"))
    return R(json.dumps(dict(id="t", bbox=[-151, 60, -150.9, 60.1], assets=dict(data=dict(href=url + ".tif")), properties={})))
def fetch(method, url, **k):
    nm = url.split("/dem/")[1].split("/")[0]
    tries[nm] = tries.get(nm, 0) + 1
    if tries[nm] <= FAIL.get(nm, 0):
        raise netfetch.FetchError("dropped")
    if nm == "c5":
        r = R(); r.status_code = 404
        return r
    return R(j=dict(title=nm, extent=dict(spatial=dict(bbox=[[-151, 60, -150, 61]]))))
netfetch.get, netfetch.fetch = get, fetch

# 1. two collections fail once and twice: the list is whole all the same
c = tempfile.mkdtemp(prefix="retry"); FAIL = dict(c3=1, c7=2)
rows = ls._noaa_tiles(BB, c)
j = json.load(open(f"{c}/noaa_collections.json"))
assert len(rows) == N - 1 and len(j["cols"]) == N - 1 and j["no_stac"] == ["c5"] and ls.noaa_list_whole(c), (len(rows), j["no_stac"])
assert tries["c3"] == 2 and tries["c7"] == 3 and tries["c1"] == 1
# (len(rows) counts c9 too: its list of tiles stands on the second page, as Kachemak Bay's did after 1,000 names)
# 2. one that never answers: an error, no partial list kept
tries.clear(); c = tempfile.mkdtemp(prefix="retry"); FAIL = dict(c3=9)
try:
    ls._noaa_tiles(BB, c); raise SystemExit("a partial list was taken")
except netfetch.FetchError:
    assert not os.path.exists(f"{c}/noaa_collections.json") and tries["c3"] == 3
# 3. the server out (most fail): not asked over and over
tries.clear(); FAIL = {f"c{i}": 9 for i in range(N)}
try:
    ls._noaa_tiles(BB, c); raise SystemExit("a list from no answer")
except netfetch.FetchError:
    assert tries["c3"] == 1
# 4. a whole source that fails the first time is in the list; one that fails twice is named, the others kept
calls = {}
def src(nm, bad=0):
    def f(*a):
        calls[nm] = calls.get(nm, 0) + 1
        if calls[nm] <= bad:
            raise RuntimeError("down")
        return [dict(project=nm)]
    return f
ls.source_counts = lambda b: dict(opr=1)
for nm, bad in (("_opr_tiles", 1), ("_noaa_tiles", 0), ("_dogami_tiles", 2), ("_ags_tiles", 0), ("_uav_tiles", 0), ("_pasda_tiles", 0), ("_ot_tiles", 0)):
    setattr(ls, nm, src(nm, bad))
c = tempfile.mkdtemp(prefix="retry"); rows, note = ls.more_tiles(BB, c)
assert sorted(r["project"] for r in rows) == ["_ags_tiles", "_noaa_tiles", "_opr_tiles", "_ot_tiles", "_pasda_tiles", "_uav_tiles"], rows
assert calls["_opr_tiles"] == 2 and calls["_dogami_tiles"] == 2 and calls["_noaa_tiles"] == 1 and "DOGAMI" in note and "OPR" not in note, (calls, note)
# 5. a source down while a list is kept: its rows of the last copy stay, the others' are new; the network out: all stays
import time
P = f"{c}/lidar_more.json"
def kept():
    json.dump([dict(project="old_dg", src="dogami"), dict(project="old_noaa", src="noaa")], open(P, "w")); os.utime(P, (1, 1))
kept(); calls.clear(); rows, note = ls.more_tiles(BB, c)
assert {r["project"] for r in rows} == {"old_dg", "_opr_tiles", "_noaa_tiles", "_ags_tiles", "_uav_tiles", "_pasda_tiles", "_ot_tiles"}, rows
assert {r["project"] for r in json.load(open(P))} == {r["project"] for r in rows} and "1 tiles of the last copy kept" in note, note
assert time.time() - os.path.getmtime(P) > 30 * 86400          # and asked again at the next build
kept(); calls.clear()
for nm in ("_opr_tiles", "_noaa_tiles", "_ags_tiles"):
    setattr(ls, nm, src(nm, 9))
rows, note = ls.more_tiles(BB, c)
assert {r["project"] for r in rows} == {"old_dg", "old_noaa"} and "last copy used" in note, (rows, note)
print("test_lidar_lists_retry: ok")
