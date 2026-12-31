"""Below a dam a river is judged against its own usual for the half-month (the overview, 2026-12-30: the Snake at exactly its usual flow of June had no score on 59 miles, because June
carries more water than the year's typical day). The season's part of the score is the calendar's there; the words on wading go on by the real amount of water, also when the river is only as high as every June, and say
so. No "low water" at the usual flow. And a dam whose storage the dam list doesn't state
(Waterbury Dam: 0) is a store, if it makes a lake. Run: python tests/test_season_below_dams.py"""
import json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
t = open(f"{S}/map_today.js", encoding="utf-8").read()
line = lambda s: next(q for q in t.split("\n") if q.startswith(s)) + "\n"
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    run = lambda js: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    sums = t[t.index("    const bg = by ?"):t.index("    // a spring creek without a gauge: the neighbours' news in part")]
    out = run("""const l10 = Math.log10, C = {lin: (c, v) => { if (v <= c[0][0]) return c[0][1]; for (let i = 1; i < c.length; i++) if (v <= c[i][0]) { const [a, b] = [c[i - 1], c[i]]; return a[1] + (b[1] - a[1]) * (l10(v) - l10(a[0])) / (l10(b[0]) - l10(a[0])); } return c[c.length - 1][1]; }},
        P = {high: [[2, 1], [3, 0.8], [5, 0.5], [8, 0.25]], big: [[2.2, 1], [3.5, 0.65], [5, 0.4], [10, 0.15]]}, K = () => C, part = () => "early June", site = "g", rv = null, mine = 1, T = 0, c = 0, i = 0, x = 0, usualQ = () => [l10(4000)], lrAt = () => 0.1;
      const X = {P, D: {pc: [50]}, la: [0], gi: new Map([["g", 0]]), g: [null]};
      const go = (reg, tw, by, r, rise) => { X.g[0] = {reg, yr: 3}; rise = rise || 0;
        """ + sums + """
        const low = r < 0 ? 0.5 : 0.9, """ + re.search(r"hi = Math\.min\(C\.lin\(P\.high, 10 \*\* r\), .*?\)\);\n", t).group(0).replace("\n", "") + " " + line("    const sQ = low * hi, hw").strip() + """
        return {lyr: Math.round(1000 * lyr) / 1000, hi, hw, rise, ratio: 10 ** r, pc: 60}; };
      """ + line("  const wade = R =>") + line("  const asEver = R =>") + """
      const o = [go(1, 0, 1, 0), go(1, 1, 1, 0), go(0, 0, 1, 0), go(1, 0, 0, 0), go(1, 0, 1, l10(3)), go(1, 0, 1, 0, 0.3)];
      JSON.stringify(o.map(R => [R.lyr, R.hi > 0.99, wade(R), C.lin(P.high, R.ratio) < 0.92, ever(R)]))""")
    dam, tail, creek, none, high, up = out
    assert dam == [0.1, True, True, False, ", as usual for early June"], dam          # June's usual: a score, the warning stays, and it says that June is like that
    assert tail[0] == 0 and tail[1:4] == [True, True, False], tail                    # a tailwater: the calendar has no flow mark there
    assert creek[0] == 0.602 and not creek[1] and creek[2], creek                     # an ordinary creek's gauge: as before
    assert none[0] == 0.1, none                                                       # no gauge: the calendar's blend, as before
    assert high[2:] == [True, True, ""] and up[2:] == [True, False, ""], (high, up)      # three times the usual; rising: the warning without "as usual"
# no repair takes a wading warning away (2026-12-30: with Waterbury's gauge out of the ordinary creeks' blend 1,190 miles of Vermont lost their red line): such a gauge (reg 2) goes on
# speaking for the warning, and below a dam without a reading the line is red where the creeks near run high
if shutil.which("osascript"):
    w = t[t.index("  const withDam = R =>"):t.index("  // ... high as it always is at this time of year")] + t[t.index("  const wadeRisk = R =>"):t.index("  // a brook too small")] + t[t.index("  const wadeMore = R =>"):t.index("  // below a dam, where today's flow")]
    f = t[t.index("  function waterWarn(R, p, glance) {"):t.index("  function warnBy(R, p, glance) {")]
    r = run("""const P = {high: [[2, 1], [3, 0.8], [5, 0.5]], big: [[2.2, 1], [3.5, 0.65], [5, 0.4]], wade: [10.5, 30, 0.37]}, X = {P, cell: [0], la: [0], own: new Map()}, cal = () => 0, K = () => ({lin: (c, v) => v <= c[0][0] ? 1 : 0.5}), lrAt = () => 0, place = () => 0, pct = () => 50;
      let L = null, N = {live: true, r: 0, rise: 0, z: 0}; const near = () => N, withL = (l, f) => { const was = L; L = l; try { return f(); } finally { L = was; } };
      const rate = () => ({i: 0, src: "near", hw: L.hw, rise: 0, pc: 50}), warnBy = R => wade(R) ? [1, "high"] : [0, "care"];
      """ + w + f + """
      const one = (hw, all, src) => { L = {hw, own: new Map(), all: all === null ? null : {hw: all, all: null}}; const R = {...rate(), src: src || "near"}; return [waterWarn(R)[0], maybeHigh(R)]; };
      const dam = (r, live, o) => { N = {live, r, rise: 0, z: 0}; return nearHigh({i: 0, k: 0, held: true, unk: 1, day: "2026-12-30", ...o}); };
      JSON.stringify([one(1, null), one(1, 1), one(1, 0.5), one(0.5, 1), one(1, 0.5, "here"), dam(0.6, true), dam(0, true), dam(0.6, false), dam(0.6, true, {unk: 0}), dam(0.6, true, {held: false}), dam(0.2, true, {ucfs: 30, sq: 40}), dam(0.2, true, {ucfs: 20, sq: 40}), dam(0, true, {ucfs: 30, sq: 40})])""")
    assert r[:5] == [[0, False], [0, False], [1, True], [1, True], [0, False]], r          # by the dam's gauge too: the warning; not where a gauge of its own reads
    assert r[5:10] == [True, False, False, False, False], r
    # not high for the date, but by the creeks near over the line for wading with care, which its usual flow stays under
    assert r[10:] == [True, False, False], r
assert "if (g.reg !== 1) (s.aged ? late : g.reg ? more : rows).push(" in t and "rows, own, iced, wrows, f: krige(rows)" in t         # the score: without it
assert "if (!V && nearHigh(R)) return [1," in t
i, j, k = (t.index(q) for q in ("(s.aged ? late : g.reg ? more : rows).push(", "if (rows.length < 3) rows.push(...more.splice(0));", "L.all = more.length ||"))
assert i < j < k                # in deep frost it is Vermont's third open gauge: without it no creek had an estimate on two half-months of the year
# the reason "low water" only where it is low
assert '[R.ratio < 0.95 ? R.low : 1, "low water"]' in t
assert "V.R.hw < 0.6" in t and "R.hw < 0.6" in t and "return v >= W[1]" in t

# the dams
import geopandas as gpd, todaylive
from shapely.geometry import LineString, Point
d = tempfile.mkdtemp()
try:
    # five rivers side by side, each a line above its dam and one below; mean flow 100 cfs: 30 days are 5,950 acre-feet
    L = [dict(comid=10 * k + j, hydroseq=10 * k + 5 - j, dnhydroseq=10 * k + 4 - j if j == 0 else 0, totdasqkm=100.0 + j, qe_ma=100.0, geometry=LineString([(k * 20000, 10000 - 5000 * j), (k * 20000, 5000 - 5000 * j)])) for k in range(6) for j in (0, 1)]
    gpd.GeoDataFrame(L, crs=5070).to_file(f"{d}/nhdplus_v2.gpkg")
    dams = [("stated", 10, "9000"), ("small", 10, "500"), ("big lake", 100, "0"), ("pond", 100, "0"), ("clearly little", 10, None), ("in doubt", 60, "0")]
    acres = {0: 0, 1: 0, 2: 900, 3: 10, 4: 30, 5: 150}
    gpd.GeoDataFrame([dict(NAME=n, NID_HEIGHT=h, NORMAL_STORAGE=s, geometry=Point(k * 20000, 5000)) for k, (n, h, s) in enumerate(dams)], crs=5070).to_file(f"{d}/dams.gpkg")
    side = lambda a: (a * 4046.86) ** 0.5
    gpd.GeoDataFrame([dict(lid=str(k), geometry=Point(k * 20000, 5000 + side(a) / 2).buffer(side(a) / 2, cap_style=3)) for k, a in acres.items() if a], crs=5070).to_file(f"{d}/lakes.gpkg")
    held = lambda *a: sorted({int(c) // 10 for c in todaylive.held_back(d, f"{d}/dams.gpkg", *a)[0].comid})
    assert held() == [0], "without the lakes: as before"
    assert held(f"{d}/lakes.gpkg") == [0, 2, 5], held(f"{d}/lakes.gpkg")       # a big lake, and one that could be; not a pond, nor a dam that clearly holds little
    q = todaylive.held_back(d, f"{d}/dams.gpkg", f"{d}/lakes.gpkg")[0]
    assert sorted({int(c) // 10 for c in q.comid[q.said >= todaylive.DAM_DAYS]}) == [0]        # the one whose storage the list states: only its gauge loses its say in the warnings too
finally:
    shutil.rmtree(d)
print("season below dams: ok")
