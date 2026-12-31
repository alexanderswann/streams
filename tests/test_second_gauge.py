"""Below dams, where a stretch's gauge is silent, the next gauge on the same river speaks for it, but only a pair that passed its test on their own past days (2026-12-30: the Snake's gauge above
Alpine was silent, 20 miles "not known", with a gauge 21 miles up that stands high and low with it; the Jackson River's two gauges don't). Run: python tests/test_second_gauge.py"""
import json, os, shutil, subprocess, sys
import numpy as np, pandas as pd
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
import todaylive as t

# a river of six stretches of 5 miles, flowing south; a gauge on the first ("a") and on the fifth ("b")
deg = 5 / 69.05
lines = [[(0, 40 - deg * i), (0, 40 - deg * (i + 1))] for i in range(6)]
feats = lambda names="R" * 6: [dict(n=n, a=100.0 + 10 * i, x=0, y=l[0][1]) for i, (n, l) in enumerate(zip(names, lines))]
own, held = {0: "a", 4: "b"}, np.ones(6, bool)
rv = [["a", "1,1", "5a", 0], ["b", "3,2", "50", 0]]                    # stretches 1 and 2 go by a (5 and 10 miles), 3 and 5 by b (5 miles, under one)
days = pd.date_range("2012-01-01", "2026-12-01").strftime("%Y-%m-%d")
rng = np.random.default_rng(1)
news = np.convolve(rng.normal(size=len(days) + 60), np.ones(30) / 30 ** 0.5, "same")[30:-30] * 0.3
flow = lambda s: pd.DataFrame([], columns=["site_no", "date", "cfs"]) if s is None else s
def daily(other):
    a = 1000 * 10 ** news
    b = {"same": a * 1.2 * 10 ** rng.normal(0, 0.01, len(days)), "apart": 1200 * 10 ** (rng.permutation(news)), "flat": np.full(len(days), 1200.0)}[other]
    return pd.concat([pd.DataFrame(dict(site_no=s, date=days, cfs=v)) for s, v in (("a", a), ("b", b))])
def of(rows):
    o = {}
    for g, q, mi in rows:
        v = 0
        for n, s in enumerate(q.split(",")):
            v += int(s, 36)
            o[v] = (g, int(mi[n], 36))
    return o
D = daily("same")
got = of(t.second_gauges(feats(), lines, D, own, held, rv))
# between the two: the rest of the way; at and beyond a gauge: all of it (15 miles from the first gauge's stretch to the second's)
assert got == {0: ("b", 15), 1: ("b", 10), 2: ("b", 5), 3: ("a", 10), 4: ("a", 15), 5: ("a", 15)}, got
assert t.second_gauges(feats(), lines, daily("apart"), own, held, rv) == []        # two gauges that don't go together
assert t.second_gauges(feats(), lines, daily("flat"), own, held, rv) == []         # one that never tells of high water
assert t.second_gauges(feats("RRRRQQ"), lines, D, own, held, rv) == []             # another river
assert t.second_gauges(feats(), lines, D, own, held, [["a", "1,1", "5a", 1], rv[1]]) == []       # one only warns
assert t.second_gauges(feats(), lines, D, own, np.zeros(6, bool), []) == []        # no dam
long = [[(0, 40 - 3 * deg * i), (0, 40 - 3 * deg * (i + 1))] for i in range(6)]
assert t.second_gauges(feats(), long, D, own, held, rv) == []                      # 45 miles apart

js = open(f"{S}/map_today.js", encoding="utf-8").read()
if shutil.which("osascript"):
    fn = next(l for l in js.split("\n") if l.startswith("  const gaugeOf = "))
    code = "const X = {rv: new Map([[1, ['a', 5, 0]], [7, ['c', 3, 1]]]), rv2: new Map([[0, ['b', 15, 0]], [1, ['b', 10, 0]]]), own: new Map([[0, 'a']])}, L = {own: null}, fresh_ = s => L.own.get(s) || null;\n" + fn + """
      const go = (...on) => { L.own = new Map(on.map(s => [s, {}])); return [0, 1, 7, 9].map(i => (gaugeOf(i) || ['-'])[0]).join(''); };
      JSON.stringify([go('a', 'b'), go('b'), go('a'), go()])"""
    r = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert r == ["-ac-", "bbc-", "-ac-", "-ac-"], r                                # the second speaks only where the first is silent and it isn't
assert "if (V && !big && silent(R)) return [0," in js and "The gauge nearer by ${gone}." in js      # and the card says so, with a word on wading
print("second gauge: ok")
