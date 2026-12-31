"""Below a dam a reading counts for 6 hours, elsewhere for 12 (test_old_reading_on_creeks.py; the overview, 2026-12-30: Gathright Dam went from 200 to 2,657 cfs within a day). An older one gives no number; if it was high the red
line stays and says when it was read. Run: python tests/test_old_reading_below_dams.py"""
import json, os, re, shutil, subprocess, sys
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
js = open(f"{S}/map_today.js", encoding="utf-8").read()
line = lambda s: next(q for q in js.split("\n") if q.startswith(s)) + "\n"
py = open(f"{S}/todaylive.py", encoding="utf-8").read()
assert re.search(r"^    olddam=6,", py, re.M) and "old=36" in py
if shutil.which("osascript"):
    code = """const P = {olddam: 6, wade: [10.5, 30, 0.37], high: [[2, 1], [3, 0.8]], big: [[2.2, 1], [3.5, 0.65]]}, g = {s: "g", yr: 3, a: 3}, X = {P, own: new Map([[0, "g"]]), rv: new Map([[1, ["g", 5, 0]], [2, ["silent", 5, 0]]]), rv2: new Map([[2, ["g", 9, 0]]]), gi: new Map([["g", 0]]), g: [g], D: {pc: [50]}},
        place = () => 0, usualQ = () => [X.lowq ? 1.9 : 3], pct = () => 50, K = () => ({lin: (c, v) => v <= c[0][0] ? 1 : 0.5});
      let asof = null, L = {own: new Map()};
      """ + line("  const tooOld = o =>") + line("  const fresh_ = s =>") + line("  const clock = t =>") + line("  const when = t =>") + js[js.index("  const oldHigh = R =>"):js.index("    return 0; };\n") + 17] + """
      const h = 3600e3, at = (hours, r) => { L.own = new Map([["g", {t: hours === null ? 0 : Date.now() - hours * h, r: r || 0, rise: 0, z: 0}]]); };
      const o = [];
      for (const [a, r] of [[5, 0.6], [7, 0.6], [7, 0], [30, 0.6], [null, 0.6]]) { at(a, r); o.push([!!fresh_("g"), oldHigh({i: 1, k: 0, held: true, day: ""}) > 0, oldHigh({i: 1, k: 0, held: false, day: ""}) > 0, oldHigh({i: 1, k: 2, held: true, day: ""}) > 0]); }
      at(7, 0.6); o.push([oldHigh({i: 2, k: 0, held: true, day: ""}) > 0]); L.own.get("g").r = 0; L.own.get("g").cfs = 200; g.yr = 1.9; X.lowq = 1; o.push([oldHigh({i: 1, k: 0, held: true, day: ""}) > 0]); X.lowq = 0; g.yr = 3;
      asof = "2026-06-08"; at(7, 0.6); o.push([!!fresh_("g"), oldHigh({i: 1, k: 0, held: true, day: ""}) > 0]);
      const now = new Date(); now.setHours(12, 0, 0, 0); const t = now.getTime();
      JSON.stringify([o, when(t), when(t - 24 * h), new Date(t - 24 * h).toLocaleDateString("en-US", {weekday: "long"})])"""
    o, today, before, day = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert o[0] == [True, False, False, False]                                    # 5 hours: counts
    assert o[1] == [False, True, False, False]                                    # 7 hours and high: no number, the warning stays; elsewhere and for tomorrow nothing
    assert o[2] == [False, False, False, False]                                   # 7 hours, at its usual flow
    assert o[3] == [False, True, False, False] and o[4] == [True, False, False, False]     # 30 hours; a reading without a time (a past day's)
    assert o[5] == [True], o                                                      # the second gauge's old reading, where the first has none
    assert o[6] == [True], o                                                      # not high for the date, but over the wading line its usual flow stays under
    assert o[7] == [True, False], o
    assert today.startswith("12:00") and before.startswith(day + ", "), (today, before)
rate = js[js.index("  function rate(i, k, as, alone) {"):js.index("    // flow\n")]
assert "mine = site && (held ? fresh_(site) : ownNow(site, N))" in rate             # an ordinary creek's gauge: test_old_reading_on_creeks.py
assert "if (was) return [1, " in js and js.index("if (was) return [1, ") < js.index("if (V && !big && silent(R)) return [0,")
assert "when(V.R.mine.t)" in js and "when(R.mine.t)" in js                         # the card names the hour, and another day
print("old reading below dams: ok")
