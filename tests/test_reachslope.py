#!/usr/bin/env python3
"""A reach's slope (reachslope.py, 2026-12-29): the Downie River above Downieville falls 2.4 % and its 46 ft piece read
0.0 %, as 13,830 reaches (2,930 mi) did. On made-up creeks here, 10 m cells: a piece of one step reads its creek's slope;
a road's fill at a reach's end makes no flat creek, a dam above it no steep one; a swamp, a wide river and a pond stay flat between steep creeks; a
short steep piece is measured on itself, over its own cells; a brook isn't measured along the river it joins, nor
through a lake, nor along a line laid lower; the pieces of one line share a slope; no terrain, no slope. And 05_score.py
takes its slopes from there. .venv/bin/python tests/test_reachslope.py"""
import os, subprocess, sys, tempfile
import numpy as np
from shapely.geometry import LineString
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
from reachslope import slopes, DROP_M, FAR_M


def creek(falls, cuts, bumps=None):
    """A creek running east on 10 m cells: falls = [(cells, % slope)], cut into reaches at the cells of cuts.
    (lines, height function); bumps: {cell: metres the terrain reads too high there}."""
    h = np.concatenate([[1000.0], 1000.0 - np.cumsum(np.concatenate([np.full(n, p / 10.0) for n, p in falls]))])
    for c, m in (bumps or {}).items():
        h[c] += m
    ends = [0, *cuts, len(h) - 1]
    lines = [LineString([(10.0 * c, 0.0) for c in range(a, b + 1)]) for a, b in zip(ends[:-1], ends[1:])]
    return lines, lambda x, y=None: h[np.rint(np.asarray(x) / 10).astype(int)]


def run(lines, height, km2=None, lake=None, **k):
    n = len(lines)
    p, over, how = slopes(lines, height, [10.0] * n if km2 is None else km2, [False] * n if lake is None else lake, **k)
    return np.round(p, 1), over, how


# a piece of one step (the Downie River: 14 m, start and own end in one cell)
L, z = creek([(120, 2.4)], [60, 61])
p, over, how = run(L, z)
print("one step:", p, over, how)
assert p.tolist() == [2.4, 2.4, 2.4] and how.tolist() == ["own", "on", "own"] and 200 <= over[1] <= 220

# a road's fill (3 m) at the last cell of a 120 m reach on a 1 % creek: it climbs, and read 0.0
L, z = creek([(150, 1.0)], [60, 72], {71: 3.0})
p, over, how = run(L, z)
print("a fill at its end:", p, over)
assert z([600.0])[0] - z([710.0])[0] < 0 and 0.7 <= p[1] <= 1.3

# flat water stays flat: 600 m of swamp between creeks of 10 %, 3 km of river, a pond the terrain draws level
L, z = creek([(50, 10.0), (60, 0.0), (50, 10.0)], [50, 110], {70: 0.3, 90: -0.2})
p, _, how = run(L, z)
print("a swamp between steep creeks:", p, how)
assert p[1] <= 0.2 and p[0] == p[2] == 10.0
L, z = creek([(900, 0.01)], [300, 600])
p, over, how = run(L, z)
print("a river of 0.01 %:", p, over, how)
assert (p == 0).all() and (how == "flat").all()
L, z = creek([(50, 5.0), (8, 0.0), (50, 5.0)], [50, 58])
p, _, how = run([*L[:1], LineString(L[1].coords), *L[2:]], z)
print("a pond of 80 m:", p, how)
assert p.tolist() == [5.0, 0.0, 5.0] and how[1] == "level"
# ... and one too flat to tell is measured no further than FAR_M
L, z = creek([(400, 0.05)], [200, 210])
p, over, how = run(L, z)
assert how[1] == "flat" and FAR_M <= over[1] <= FAR_M + 20 and p[1] <= 0.1

# past its end may be a dam or a fall: no more slope than the reach's own drop allows, the terrain's 1 m either way (the
# Tallulah below Burton Dam, level for 1,370 ft, would have read the dam's face as its own)
L, z = creek([(40, 0.0), (1, 200.0), (42, 0.1), (60, 0.1)], [40, 41, 83])
p, over, how = run(L, z)
print("a level reach below a dam:", p, over, how)
assert how[2] == "on" and p[2] <= 0.3 and z([410.0])[0] - z([820.0])[0] < DROP_M

# a short steep piece is measured on itself, over the cells its drop is read between (five steps, not six: it read 15.0)
L, z = creek([(50, 4.0), (6, 18.0), (50, 4.0)], [50, 56])
p, over, how = run(L, z)
print("a steep piece of 60 m:", p, over, how)
assert p[1] == 18.0 and how[1] == "own" and over[1] == 50

# two heights are never nearer than the terrain's cell: a piece from 1 m before a cell's edge fell 9 m "in 1 m" (900 %)
L, z = creek([(40, 0.0), (1, 90.0), (40, 0.0)], [40])
piece = LineString([(394.0, 0.0), (395.0, 0.0), (400.0, 0.0), (410.0, 0.0)])
edge = lambda x, y=None: np.where(np.asarray(x) < 395.0, 1000.0, 991.0)
p, _, how = run([piece], edge)
print("a piece at a cell's edge:", p, how)
assert p[0] <= 90.0 and how[0] == "own"
# ... and a one-cell piece at the foot of a dam (30 m) doesn't stop at the dam's one cell
L, z = creek([(40, 0.0), (1, 300.0), (80, 1.0)], [41, 42])
p, over, how = run(L, z)
print("one step at a dam's foot:", p, over, how)
assert how[1] == "on" and over[1] >= 30 and p[1] < 150

# a brook of 1 km2, 40 m long, into a flat river of 500: its slope isn't the river's, nor the river's the brook's
river, z = creek([(300, 0.0)], [150])
brook = LineString([(1500.0, 40.0 - 10 * k) for k in range(5)])
h = lambda x, y: np.where(np.asarray(y) > 0, 1000.0 + 0.05 * np.asarray(y), z(x))
p, over, how = run([*river, brook], h, km2=[500.0, 500.0, 1.0])
print("a brook into a river:", p, how)
assert p[2] == 5.0 and how[2] == "end" and (p[:2] == 0).all()
# between two lakes: as far as it goes
L, z = creek([(50, 0.0), (5, 3.0), (50, 0.0)], [50, 55])
p, over, how = run(L, z, lake=[True, False, True])
assert p[1] == 3.0 and how[1] == "end" and over[1] == 40
p, over, _ = run(L[:2] + [L[2]], z, lake=[True, False, False])      # ... out of a lake: down its creek only
assert p[1] < 1.0 and 200 <= over[1] <= 210
# a line laid lower (03b's low_channel) runs on along the creek, but no other reach is measured along one
L, z = creek([(60, 2.0)], [30, 31])
assert run(L, z, low=[True, False, True])[2][1] == "end" and run(L, z, low=[False, True, False])[2][1] == "on"

# two pieces of one line (cut below a lake, or where a name ends) keep the line's slope
L, z = creek([(20, 1.0), (20, 9.0)], [20])
p, over, _ = run(L, z, whole=[7, 7])
print("the pieces of one line:", p, over)
assert p[0] == p[1] == round((z([0.0])[0] - z([390.0])[0]) / 390 * 100, 1)
assert run(L, z)[0].tolist() != p.tolist()

# no terrain: no slope, and never a missing one
L, z = creek([(60, 2.0)], [30])
p, _, _ = run(L, lambda x, y: np.where(np.asarray(x) < 300, np.nan, z(x)))
assert np.isfinite(p).all() and p[0] == 0.0

# the step takes them from there, for every piece, and nothing clips a climb to 0 any more
src = open(f"{HERE}/../scripts/05_score.py").read()
assert "reachslope.slopes(s.geometry.values, _height, full_km2, in_water, whole=_line" in src
assert src.count('s["gradient_pct"] =') == 1 and '"gradient_pct"] = np.clip' not in src

# the card says so (map_specs.js, under macOS's JavaScriptCore where there is one)
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
if os.path.exists(JSC):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write("var window = this, document = {createElement: () => ({}), getElementById: () => ({}), head: {appendChild() {}}, addEventListener() {}, "
                 "querySelectorAll: () => []}, location = {hash: ''}, addEventListener = () => {};\n" + open(f"{HERE}/../scripts/map_specs.js").read()
                 + "\nfor (const gr of [0, 0.1, 2.4]) print(streamSpecs.row({a: 20, o: 3, q: 12, gr}, {like: false}));\n")
    out = subprocess.run([JSC, fh.name], capture_output=True, text=True)
    os.unlink(fh.name)
    said = out.stdout.replace("\u00a0", " ").strip().split("\n")
    assert out.returncode == 0 and len(said) == 3, out
    assert "slope too flat to measure (under about 0.2%)" in said[0] and ", under " in said[0], said[0]
    assert "slope 0.1%" in said[1] and "slope 2.4%" in said[2] and ", under " not in said[1], said
print("test_reachslope: ok")
