"""High water on a small brook, on a map that knows no flow in cfs (map_today.js tiny()): milder words only where ten times the most it may
carry stays under the danger line, and never in summer; in every doubt "wading is dangerous" (Vermont's and Jackson's smallest brooks all had it, 2026-12-30)."""
import json, os, shutil, subprocess
js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_today.js")).read()
line = lambda a: next(x for x in js.split("\n") if x.startswith(a)) + "\n"
assert "waterWarn, tiny, careLine" in js and js.count("tiny(R, p)") == 1
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    code = """const X = {D: {n0: 10}, P: {wade: [10.5, 30, 0.37]}, own: new Map(), ov: new Map()}, L = {own: new Map()}; let list = 0, bigw = 0; const listed = () => list, halfOf = () => 7, bigAt = () => bigw, riverOf = () => null, mayBeHigh = () => false;
""" + "".join(line(a) for a in ("  const quietAt",) if any(x.startswith(a) for x in js.split("\n"))) + """
    const quietAt_ = () => list; """ + "const part = () => \"early April\", withDam = () => null, nearHigh = () => false, oldHigh = () => 0;" + line("  const wade = R =>") + line("  const asEver = R =>") + js[js.index("  const wadeRisk = R =>"):js.index("  // a brook too small")] + js[js.index("  const SMALL = "):js.index("  // ... and water that isn't high for the date")].replace("quietAt(", "quietAt_(") + \
        js[js.index("  const wadeMore = R =>"):js.index("  // below a dam, where today's flow")] + "const bigWords = () => \"Big\", rank = () => 90, away = () => \"\", water = () => \"creek\";\n" + js[js.index("  function waterWarn("):js.index("  // the quietest line: a stretch")] + """
    const KM = 2.589988, R0 = {i: 1, k: 0, src: "near", held: false, kind: null, mine: null, cfr: null, cfs: null, ucfs: null, hi: 0.5, hw: 0.5, pc: 97, rise: 0.02, big: 5, ratio: 5, day: "2026-04-10", h: 6};
    const say = (sq, r, p, o) => { o = o || {}; list = o.list || 0; bigw = o.big || 0; if (o.ql) X.ql = [1]; else delete X.ql; const w = waterWarn({...R0, sq, ...r}, {a: sq * KM, q: 1.9 * sq, n: "Cold Brook", dq: "estimated from rainfall", ...p}, o.glance); return w && w[1]; };
    JSON.stringify({mild: [say(0.1), say(0.1, {hi: 0.8, hw: 0.8, big: 3}), say(0.1, {rise: 0.1}), say(0.1, {}, {}, {glance: 1}), say(0.6, {big: 1.7}), say(0.02, {big: 9.9}), say(0.1, {h: 9}), say(0.1, {h: 18})],
      strong: [say(0.95), say(0.1, {big: 12}), say(0.02, {big: 10.1}), say(0.1, {h: 10}), say(0.1, {h: 17}), say(0.1, {rise: 0.5}), say(1.2, {big: 1.1}), say(0.1, {k: 1}), say(0.1, {held: true}), say(0.1, {src: "usual"}), say(0.1, {src: "air"}), say(0.1, {kind: "spring"}), say(0.1, {kind: "partly"}), say(0.1, {i: 12}),
        say(0.1, {}, {q: null}), say(0.1, {}, {q: 5}), say(0.1, {}, {n: "Cold Spring Brook"}), say(0.1, {}, {n: "Bear River"}), say(0.1, {}, {n: "Highline Ditch"}), say(0.1, {}, {dr: "67% of its watershed on limestone or dolomite"}),
        say(0.1, {}, {dq: "a side channel of the Snake River, which drains 3,000 sq mi beside it"}), say(0.1, {}, {dq: "a second outlet of an unnamed lake"}), say(0.1, {}, {}, {list: 4}), say(0.1, {}, {a: 9 * KM}), say(0.1, {}, {}, {big: 1}), say(0.1, {}, {}, {ql: 1})],
      nop: waterWarn({...R0, sq: 0.1}, undefined)[1], own: [say(0.1, {mine: {cfs: 60}}), say(0.1, {mine: {cfs: 2}})], low: say(0.1, {hi: 1, hw: 1, pc: 50, big: 1})})"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    g, end = json.loads(r.stdout), ": likely cloudy and hard to fish. Stay out of fast water."
    assert g["mild"] == ["Very high water for this brook" + end, "High water for this brook" + end, "Very high water for this brook, and rising" + end, "Very high water today for this brook" + end, "Very high water for this brook" + end, *["Very high water for this brook" + end] * 3], g["mild"]
    assert len(g["strong"]) == 26 and all(x and x.endswith("wading is dangerous.") for x in g["strong"] + [g["nop"], g["own"][0]]), [x for x in g["strong"] if not x.endswith("dangerous.")]
    assert g["own"][1] == "Very high water for this creek." and g["low"] is None, (g["own"], g["low"])
print("small_brook: ok")
