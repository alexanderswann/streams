"""A way in goes round land closed to the public, and a creek inside it is walked to from its edge (footlayer.inside, 08_hike.py). A made-up plain of
40 x 60 cells: a road along its left side, closed land across the middle. No network. Run: .venv/bin/python tests/test_closed_land_walk.py"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import footlayer as F

H, W = 40, 60
OFFS = np.array([(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a, b) != (0, 0)], np.int64)
LENS = np.hypot(*OFFS.T.astype(float))
shut = np.zeros((H, W), bool)
shut[5:35, 20:40] = True                       # way round: over the top or the bottom
pocket = np.zeros((H, W), bool)
pocket[18:22, 28:32] = True                    # open land wholly inside it
shut &= ~pocket
free, slow = np.ones(H * W), np.where(shut.ravel(), 500.0, 1.0)
seed = np.full(H * W, np.inf)
seed[np.arange(H) * W] = 0.0                   # the road: the first column
zero, lake, none = np.zeros(H * W, np.float32), np.zeros(H * W, bool), np.zeros(H * W, bool)
walk = lambda cost, bar: F.on_foot(seed, np.argsort(seed, kind="stable").astype(np.int32), cost, H, W, OFFS, LENS, 1.0, zero, bar & False, bar, none)
through = walk(free, lake)[0].reshape(H, W)
cum, tb, drop, msum, via = walk(slow, shut.ravel())
before = cum.reshape(H, W).copy()
at = (20, 50)                                  # beyond it
assert abs(through[at] - 50) < 1e-6 and before[at] > 56, (through[at], before[at])     # round it, not straight through
assert before[20, 30] > 2000                   # by crawling, a creek inside took a day
own = F.inside(shut.ravel(), cum, tb, drop, msum, via, free, H, W, OFFS, LENS, 1.0, lake).reshape(H, W)
now = cum.reshape(H, W)
assert (own == (shut | pocket)).all() and (now[~own] == before[~own]).all()             # nothing outside changes
assert abs(now[20, 25] - 25) < 1e-6 and now[20, 30] < 31 and not via.any(), now[20, 20:35]
# each route leads out of the closed land to the road, step by step, and takes less time at every step
for y in np.flatnonzero(own.ravel()):
    x, n = y, 0
    while tb[x] >= 0:
        p = x - OFFS[tb[x], 0] * W - OFFS[tb[x], 1]
        assert cum[p] < cum[x]
        x, n = p, n + 1
        assert n < 500
    assert x == drop[y] and x % W == 0
print("test_closed_land_walk: OK")
