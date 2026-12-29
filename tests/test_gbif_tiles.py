"""GBIF's insect specimens are read in tiles of at most GBIF_TILE records (scripts/benthic_files.py, 2026-12-29): a large
one-degree tile is cut in four, every record comes back once, and a broken read goes on where it stopped."""
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import benthic_files as bf

random.seed(4)
W, S, E, N = -84.2, 35.0, -82.9, 36.1
# 9,000 records, most of them in one corner (as in the Smokies), some exactly on a cut
P = [(round(random.gauss(-83.4, .08), 4), round(random.gauss(35.6, .08), 4)) for _ in range(8000)]
P += [(round(random.uniform(W, E), 4), round(random.uniform(S, N), 4)) for _ in range(990)] + [(-83.7, 35.5)] * 10
REC = [dict(decimalLongitude=x, decimalLatitude=y, eventDate=f"20{10 + i % 9}-05-0{1 + i % 9}T00:00", family="Baetidae",
            genus=f"G{i}", datasetKey="k") for i, (x, y) in enumerate(P)]
calls, deepest = [], [0]
broken = [None]


def page(w, s, e, n, off, pace):
    calls.append((w, s, e, n, off))
    if broken[0] is not None and len(calls) > broken[0]:
        raise RuntimeError("no complete answer")
    hit = [r for r in REC if w <= r["decimalLongitude"] <= e and s <= r["decimalLatitude"] <= n]
    if off:
        deepest[0] = max(deepest[0], off)
    return dict(count=len(hit), results=hit[off:off + 300], endOfRecords=off + 300 >= len(hit))


bf._gbif_page = page
bf.netfetch.keep_old = lambda p, refresh, what: refresh()
want = {(r["decimalLongitude"], r["decimalLatitude"], r["genus"]) for r in REC
        if W <= r["decimalLongitude"] <= E and S <= r["decimalLatitude"] <= N}
with tempfile.TemporaryDirectory() as d:
    got = bf.gbif(W, S, E, N, d, 30, 0)
    whole = len(calls)
    assert {(g[0], g[1], g[4]) for g in got} == want and len(got) == len(want), (len(got), len(want))
    assert deepest[0] < bf.GBIF_TILE, deepest
with tempfile.TemporaryDirectory() as d:
    calls.clear(); broken[0] = whole // 2
    try:
        bf.gbif(W, S, E, N, d, 30, 0)
        raise SystemExit("FAIL: a broken read must not pass as whole")
    except RuntimeError:
        pass
    assert not [f for f in os.listdir(os.path.join(d, "_files", "gbif")) if f.startswith("box_")]
    calls.clear(); broken[0] = None
    got = bf.gbif(W, S, E, N, d, 30, 0)
    assert {(g[0], g[1], g[4]) for g in got} == want and len(calls) < whole, (len(calls), whole)
print(f"ok: {len(want)} records once each, never deeper than {deepest[0]}, a second try asks {len(calls)} of {whole} pages")
