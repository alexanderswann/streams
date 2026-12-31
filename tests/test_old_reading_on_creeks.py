"""A creek's gauge: its reading counts for 12 hours, then the gauges near speak, which must be as fresh themselves. If fewer than three on the map are (no signal since the morning), 36 hours as
before. An old reading that was high still warns (the overview, 2026-12-30: "that no warning is lost"). Run: python tests/test_old_reading_on_creeks.py"""
import json, os, re, shutil, subprocess
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
js = open(f"{S}/map_today.js", encoding="utf-8").read()
py = open(f"{S}/todaylive.py", encoding="utf-8").read()
cut = lambda a, b: js[js.index(a):js.index(b, js.index(a))]
line = lambda s: next(q for q in js.split("\n") if q.startswith(s)) + "\n"
assert re.search(r"^    oldq=12,", py, re.M) and "old=36" in py and "olddam=6" in py
if shutil.which("osascript"):
    code = """const h = 3600e3, P = {old: 36, oldq: 12, olddam: 6, wade: [10.5, 30, 0.37], high: [[2, 1], [3, 0.8]], big: [[2.2, 1], [3.5, 0.65]], spring: {half: [1, 1]}};
      const G = (s, reg) => ({s, reg, yr: 1, a: 1, y: 0, x: 0, k: 0}), g = [G("own"), G("a"), G("b"), G("c"), G("dam", 1)], X = {P, g, gi: new Map(g.map((q, i) => [q.s, i])), w: [], D: {wx: [], pc: [50]},
        own: new Map([[1, "own"], [2, "dam"]]), rv: new Map(), rv2: new Map()};
      let asof = null, L = null, near_ = 0, live = true;
      const unpack = () => 0, place = () => 0, halfOf = () => 0, plus = d => d, stand = (q, v) => ({z: 0, r: v}), krige = r => r.length ? r : null, K = () => ({lin: (c, v) => v <= c[0][0] ? 1 : 0.5, at: () => 0}),
        water = () => "creek", riverOf = () => null, wadeMore = () => 0, overLine = () => false, bigAt = () => X.bg || 0, silent = () => "", nearHigh = () => false, oldHigh = () => 0, tiny = () => false, ever = () => "",
        bigWords = () => "BIG.", rank = () => 50, mayBeHigh = () => false, wade = R => R.hw < 0.92, wadeRisk = R => R.risk;
      // (a stretch as rate() gives it: by its own gauge, a reading of 0.9 is high and dangerous, 0.5 high; else by the gauges near, as near_ says)
      const rate = () => { const m = ownNow("own", {live}), s = m ? (m.r > 0.8 ? 2 : m.r > 0.4 ? 1 : 0) : near_; return {i: 1, k: 0, held: false, src: m ? "here" : "near", mine: m, hw: s ? 0.5 : 1, risk: s, day: "", ratio: 1}; };
      """ + line("  const tooOld = o =>") + line("  const fresh_ = s =>") + line("  const ownNow =") + line("  const clock = t =>") + line("  const when = t =>") + cut("  function digest(S) {", "  // the weather at a cell") \
        + line("  const withDam = R =>") + line("  const withL = (l, f) =>") + cut("  function waterWarn(R, p, glance) {", "  // the quietest line") + """
      const read = (o, near) => { live = near; const flow = {}; for (const s in o) flow[s] = [o[s][1], Date.now() - o[s][0] * h, 0, null]; digest({day: "2026-06-08", flow, temp: {}, wx: null}); const R = rate();
        return {rows: L.rows.map(q => q.s).join(), all: L.all ? L.all.rows.map(q => q.s).join() : "", own: !!R.mine, warn: (waterWarn(R, {}, false) || [0, ""])[1]}; };
      const now = {a: [1, 0], b: [1, 0], c: [1, 0]}, o = {};
      o.fresh = read({...now, own: [11, 0.9]}, true); o.old = read({...now, own: [13, 0]}, true); o.alone = read({...now, own: [13, 0.9]}, false);
      o.high = read({...now, own: [13, 0.9]}, true); o.some = read({...now, own: [13, 0.5]}, true); near_ = 1; o.care = read({...now, own: [13, 0.9]}, true); o.same = read({...now, own: [13, 0.5]}, true); near_ = 2; o.dangerous = read({...now, own: [13, 0.9]}, true); near_ = 0; X.bg = 2; o.big = read({...now, own: [13, 0.9]}, true); X.bg = 0;
      o.neighbour = read({...now, own: [1, 0], a: [13, 0]}, true); o.two = read({own: [13, 0], a: [13, 0], b: [1, 0], c: [1, 0]}, true); o.morning = read({own: [14, 0], a: [14, 0], b: [14, 0], c: [14, 0]}, true); o.dam = read({...now, own: [1, 0], dam: [1, 0]}, true);
      g[0].reg = 1; o.reg = read({...now, own: [13, 0.9]}, true); g[0].reg = undefined;
      asof = "2026-06-08"; o.past = read({...now, own: [300, 0]}, true);
      JSON.stringify(o)"""
    o = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert o["fresh"]["own"] and "own" in o["fresh"]["rows"]
    assert not o["old"]["own"] and o["old"]["rows"] == "a,b,c" and o["old"]["warn"] == "", o["old"]                # 13 hours, not high: the gauges near, and it is none of them
    assert o["alone"]["own"], o["alone"]                                                                          # no gauges near: it stays
    said = o["high"]["warn"]                                                                                      # it was high, the gauges near see nothing: the card says when
    assert said.startswith("The gauge on this creek stood high at its last reading (") and said.endswith("), and wading was dangerous then. It has sent none since. Look before you wade."), said
    assert "stood high" in o["some"]["warn"] and "dangerous" not in o["some"]["warn"], o["some"]
    assert "wading was dangerous then" in o["care"]["warn"], o["care"]                                            # they warn too, but less strongly: its word stays
    assert "with care" in o["same"]["warn"] and "stood" not in o["same"]["warn"], o["same"]                       # as strongly: theirs, it is today's
    assert "wading is dangerous" in o["dangerous"]["warn"], o["dangerous"]
    assert o["big"]["warn"].startswith("BIG. And the gauge on this creek stood high at its last reading (") and "wading was dangerous then" in o["big"]["warn"], o["big"]
    assert o["neighbour"]["rows"] == "own,b,c" and o["neighbour"]["all"] == "own,b,c,a", o["neighbour"]                                                    # an old reading doesn't speak for its neighbours either, but for their warnings
    assert o["two"]["own"] and o["two"]["rows"] == "own,a,b,c", o["two"]                                          # fewer than three fresh: all to 36 hours
    assert o["morning"]["own"] and o["morning"]["rows"] == "own,a,b,c", o["morning"]
    assert o["dam"]["rows"] == "own,a,b,c", o["dam"]
    assert o["reg"]["rows"] == "a,b,c" and "stood high" in o["reg"]["warn"], o["reg"]                              # a gauge that never speaks for others (Little Back Creek, VA) warns on its own creek
    assert o["past"]["own"], o["past"]                                                                            # a past day's have no age
assert js.count("X.P.old * 3600e3") == 5 and "(R.held ? fresh_(s) : R.mine)" in js                                 # what is asked (of the Corps too) and kept: 36 hours, as before; the card then names the silent gauge
print("old reading on creeks: ok")
