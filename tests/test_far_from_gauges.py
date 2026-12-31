"""Gauges answer, but none near enough to a creek: its card says that high water can't be told, at its head and in the box (the user: silence must not read as safe; found 2026-12-31 with
the Army Corps' twenty gauges in USGS's place: 4,918 creeks in Virginia's north had no word of it). Run: python tests/test_far_from_gauges.py"""
import json, os, shutil, subprocess
js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_today.js"), encoding="utf-8").read()
cut = lambda a, b: js[js.index(a):js.index(b, js.index(a))]
assert js.count("far(R)") == 2 and 'quiet = quiet_ || ((R.unk || far(R)) && !warn.wade ?' in js and '"No live gauge near enough to say whether the water is high."' in js
if shutil.which("osascript"):
    code = """let asof = null, L, W = null, R, missed = 0; const X = {cl: new Set()}, CLAY = "", glanceOf = () => L, day0 = () => "2026-12-31", halfOf = () => 23, withL = (l, f) => f(), rate = () => R, waterWarn = () => W, esc = s => s,
      quietAt = () => 0, quietBox = () => "Q", riverOf = () => null, careLine = () => "", bigBox = () => "", unseen = () => "UNSEEN", navigator = {onLine: true}, console = {error: e => { throw e; }};
      """ + cut("  const far = R =>", "  const unseen = ") + cut("  function headBox(id, p) {", "  // the card's block: open with today's numbers") + """
      const o = {}, say = () => headBox(1, {}), l = (n, corps) => ({S: {corps}, rows: Array(n).fill(0)});
      L = l(14, 1); R = {src: "usual", unk: 0}; o.far = say(); R = {src: "near", unk: 0}; o.near = say(); R = {src: "usual", unk: 1}; o.dam = say();
      R = {src: "usual", unk: 0}; W = [0, "Big water"]; o.big = say(); W = [1, "High water"]; o.high = say(); W = null; L = l(0); o.none = say(); asof = "2026-06-08"; L = l(14); o.past = say();
      JSON.stringify(o)"""
    o = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    no = "we can't say whether the water is high. Look before you wade."
    assert o["far"][0].startswith("Q") and no in o["far"][0] and no in o["big"][0] and "Big water" in o["big"][0], o
    assert all(no not in o[k][0] for k in ("near", "dam", "high", "none", "past")), o        # (below a dam and with no reading at all the card has its own words)
    assert "Army Corps" in o["high"][0] and o["high"][1] == 1, o
print("far from every gauge: ok")
