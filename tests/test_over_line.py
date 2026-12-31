# a creek over the line of danger though it isn't high for the date: usual flow under the line, today more than usual (the Hoback, April 8, 2026:
# 833 cfs, 2.7 times the line, and no word). The page's rule, and the list a map without flows in cfs has for it
import base64, gzip, io, json, os, shutil, subprocess, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import todaylive as tl

path, about = (os.path.join(HERE, "..", "data", "today", "jackson_flow" + e) for e in (".csv.gz.b64", ".json"))
z = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read())))).drop_duplicates("sid")
z = z[z.l.notna() & (z.x == 0) & z.w.isna() & (z.keep.fillna(0) == 0) & (z.keepq.fillna(0) == 0)].head(400).reset_index(drop=True)
use = np.exp((z.l.values[:, None] + np.array(json.load(open(about))["shapes"], float)[z.s.values.astype(int)]) / 100)
W = tl.PAR["wade"]
sq = (use.max(1) / 0.8 / W[1]) ** (1 / W[2])                            # sizes at which the year's biggest usual flow is 0.8 of the line
held = np.zeros(len(z), bool); held[1] = True
def over(n0):
    o = []
    tl.big_water(path, about, z.sid.tolist(), n0, sq / 0.386102, {}, [], held, over=o)
    v, at = 0, {}
    for k, d in enumerate(o[0].split(",")):
        v += int(d, 36); at[v] = [int(c, 36) for c in o[1][24 * k:24 * k + 24]]
    return at
at = over(len(z))
use_line = use / (W[1] * sq ** W[2])[:, None]
lands = ~((use.mean(1) > tl.SPRING_RUN * sq) & (sq < tl.RUN_SQ))
assert lands.sum() > 50 and 1 not in at, (lands.sum(), 1 in at)         # below a dam: other words
for i in np.flatnonzero(lands & ~held):
    for h in range(24):
        u, d = use_line[i, h], at[i][h]
        assert (d == 0) == (u < 0.4) and (not d or (1 + d / 10) * u >= 1 - 1e-9 and (d / 10 + 0.9) * u < 1 + 1e-9), (i, h, u, d)
assert not any(i in at for i in np.flatnonzero(~lands)) and max(over(100)) < 100      # a spring's run, a lake's water: no such line

if shutil.which("osascript"):
    m = open(os.path.join(HERE, "..", "scripts", "map_today.js"), encoding="utf-8").read()
    part = m[m.index("  const overLine = R =>"):m.index("  // below a dam, where today's flow isn't known: the gauge on the same river")]
    js = "const halfOf = d => { const [, m, a] = d.split('-').map(Number); return 2 * (m - 1) + (a > 15 ? 1 : 0); };" + \
        "const X = {P: {wade: [10.5, 30, 0.37], care: 4, run: 50}, ov: new Map([[7, '000000100000000000000000']])};" + part + \
        "const R = o => overLine({i: 7, src: 'near', day: '2026-04-08', ratio: 1.2, sq: 100, ucfs: 150, ...o}), c = 30 * 100 ** 0.37;" + \
        "JSON.stringify([R({}), R({ratio: 1.05}), R({day: '2026-05-08'}), R({i: 8}), R({src: 'usual'}), R({cfs: c + 1}), R({cfs: c - 1}), R({mine: {cfs: c + 1}, src: 'here'}), R({mine: {cfs: c - 1}, src: 'here'}), R({cfs: c + 1, sq: 30, ucfs: 130})])"
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got == [True, False, False, False, False, True, False, True, False, False], got
    w = m[m.index("  function warnBy("):m.index("  // the quietest line:")]
    assert w.index("if (big) {") < w.index("if (overLine(R))") < w.index("if (mayBeHigh(R))"), "big water's own words first, then this"
print("ok")
