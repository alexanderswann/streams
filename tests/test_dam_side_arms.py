"""The side arms of a dammed river never have a number from ordinary creeks near (2026-12-30: 3 miles in Virginia and Wyoming had): one that takes the river's water (its upper end within 100 m of
the river, or at the lower end of such an arm) goes by the river's gauge, one that may be the river's is "not known today". An arm of an ordinary river stays as it was. Run: python tests/test_dam_side_arms.py"""
import base64, gzip, json, os, sys, tempfile
import numpy as np, pandas as pd
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
import todaylive as t
m = 1 / 111000                                   # a metre in degrees north
side = "a side channel of the Test River, which drains 100 sq mi beside it: the routing sends"
lake = "a second outlet of an unnamed lake: x; it is scored on the size of the creek the main outlet starts (100 sq mi), and"
L = [("river", None, 259.0, [(0, 1.0), (0, 0.9)]),                      # 0 the river, flowing south; 100 sq mi
     ("arm", side, 0.5, [(50 * m, 0.98), (0.004, 0.97)]),               # 1 begins 50 m from it
     ("arm 2", side, 0.6, [(0.004, 0.97), (0, 0.95)]),                  # 2 begins where 1 ends, 350 m off
     ("own", side, 0.5, [(0.005, 0.93), (0, 0.92)]),                    # 3 begins 450 m off: a creek of its own, maybe
     ("outlet", lake, 0.5, [(0.0001, 0.99), (0.004, 0.985)]),           # 4 a lake's second outlet
     ("creek", None, 0.5, [(20 * m, 0.96), (0, 0.955)]),                # 5 a creek beside the river, no arm by its card
     ("far", side.replace("100 sq", "300 sq"), 0.5, [(0, 0.94), (0, 0.93)])]    # 6 names a river of another size
feats = [dict(n=n, dq=q, a=a, x=c[0][0], y=c[0][1]) for n, q, a, c in L]
arm, other = t.river_arms(feats, [c for *_, c in L])
assert arm == {1: 0, 2: 0} and other == {3: 0, 4: 0}, (arm, other)
assert t.river_arms(feats[:1], [L[0][3]]) == ({}, {})

# the river's gauge goes along to the arms that take its water, and only where a dam holds them
d = tempfile.mkdtemp()
p = f"{d}/x_flow.csv.gz.b64"
sid = [f"s{i}" for i in range(7)]
csv = "sid,g,m\n" + "\n".join(f"s{i},{'01' if i == 0 else ''},{'7' if i == 0 else ''}" for i in range(7)) + "\n"
open(p, "w").write(base64.b64encode(gzip.compress(csv.encode())).decode())
G, own = [["01"]], {99: "01"}
def of(rv):
    o = {}
    for g, q, mi, w in rv:
        v = 0
        for n, s in enumerate(q.split(",")):
            v += int(s, 36)
            o[v] = (g, int(mi[n], 36), w)
    return o
held = np.array([1, 1, 1, 1, 1, 0, 0], bool)
assert of(t.river_gauges(p, "-", sid, held, own, G, arm)) == {0: ("01", 7, 0), 1: ("01", 7, 0), 2: ("01", 7, 0)}
assert of(t.river_gauges(p, "-", sid, held, own, G)) == {0: ("01", 7, 0)}
assert of(t.river_gauges(p, "-", sid, np.zeros(7, bool), own, G, arm)) == {}
assert of(t.river_gauges(p, "-", sid, held, {0: "01"}, G, arm)) == {1: ("01", 0, 0), 2: ("01", 0, 0)}        # the gauge stands on the river's own stretch

js = open(f"{S}/map_today.js", encoding="utf-8").read()
assert "X.arm = new Set(D.arm || [])" in js and 'X.arm.has(R.i) ? "the river beside it"' in js
py = open(f"{S}/todaylive.py", encoding="utf-8").read()
assert py.index("fl[i] |= fl[j] & 4") < py.index("f=[E(a + 8 * b) for a, b in zip(fl, ord_)]")          # before the page's columns are made
print("side arms of dammed rivers: ok")
