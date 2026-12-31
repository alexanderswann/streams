"""The page holds a creek's drainage in steps of a fifth. Where that puts it in another size class of the flow table than its own, the page is told its true size: else a creek of 4.7 sq mi got the
wading words of those over 5, whose margin is smaller (live-score-gaps, 2026-12-31). Run: python tests/test_true_sizes.py"""
import os, sys
os.environ.setdefault("AREA", "lexington_va")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, f"{R}/scripts")
import numpy as np, todaylive
fl = {"sq_mi": [5, 15, 100], "wade": {"sq_mi": [5, 25, 100]}}
sq = np.geomspace(0.05, 900, 4000)
got = todaylive.true_sizes(sq / 0.386102, fl)
held = 10 ** (np.round((np.log10(sq / 0.386102) + 2) / 0.08) * 0.08 - 2) * 0.386102
cl = lambda v: [sum(v >= e for e in (5, 15, 25, 100))]
for i, v in enumerate(sq):
    page = got.get(i, held[i])                    # what map_today.js goes by
    assert cl(page) == cl(v), (v, page)
    assert i not in got or abs(got[i] / v - 1) < 1e-4
assert 0 < len(got) < 0.1 * len(sq), len(got)      # only the few beside an edge
assert todaylive.true_sizes([4.73 / 0.386102, 3.0, None or 0], fl) == {0: 4.73}
assert set(todaylive.true_sizes([16.0 / 0.386102, 14.6 / 0.386102, 26 / 0.386102], {"sq_mi": [5, 15, 100]})) <= {0, 1}     # a table without classes of its own for wading
js = open(f"{R}/scripts/map_today.js", encoding="utf-8").read()
assert "const sq = (X.D.sq || {})[i] || 10 ** (X.la[i] * 0.08 - 2) * 0.386102, ucfs" in js
print("true sizes: ok")
