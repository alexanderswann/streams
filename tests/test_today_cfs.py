"""The live card's flow in cfs (todaylive.flows): only on a map whose own hidden gauges pass, never below a dam or on a lake"""
import base64, gzip, json, os, sys, tempfile
sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../scripts")
import todaylive as t

d = tempfile.mkdtemp()
f, a = f"{d}/x_flow.csv.gz.b64", f"{d}/x_flow.json"
rows = "sid,l,s,k,x,f\nc:s1,230,0,0,0,987\nc:s2,-250,0,1,0,0\nc:s3,400,0,0,1,500\nc:s4,300,0,0,0,0\n"          # s3: below a dam; s4: a lake's own water
open(f, "w").write(base64.b64encode(gzip.compress(rows.encode())).decode())


def got(test):
    j = dict(shapes=[[0] * 24], range=[[[[[.5, 2]] * 3] * 2] * 4] * 2, sq_mi=[5, 25, 100])
    json.dump(dict(j, **({"test": test} if test else {})), open(a, "w"))
    return t.flows(f, a, ["c:s1", "c:s2", "c:s3", None, "c:s4"], 4)


two = lambda s: [t.ALPHA.index(s[i]) * 90 + t.ALPHA.index(s[i + 1]) for i in range(0, len(s), 2)]
assert two(got(dict(gauges=64, within50=71))["ql"]) == [1230, 750, 0, 0, 0], "a level where there is one, none below a dam, for an unknown reach or on a lake"
assert got(dict(gauges=64, within50=71))["qf"] == {0: 9.8}, "what the springs above give at their least, rounded down, only where a figure is said"
assert got(None) == {}, "a map never tested says no cfs"
assert got(dict(gauges=14, within50=36)) == {}, "a map that fails its hidden gauges says no cfs"
assert got(dict(gauges=3, within50=90)) == {}, "too few hidden gauges prove nothing"
assert t.flows(f"{d}/none", a, [], 0) == {}
# clay land where the map's own hidden places on clay failed (Central Vermont, 2026-12-30): no figure, the reaches' numbers for the card's
# words; a lake on clay has neither. And the sizes under which the range stands alone, and under which no gauge stood, go along
clay = "sid,l,s,k,x,f,w\n" + "".join(f"c:s{i},230,0,0,{x},0,{w}\n" for i, x, w in ((1, 0, ""), (2, 1, "c"), (3, 1, "d"), (4, 1, "c"), (5, 1, "c")))
c_, about = f"{d}/c_flow.csv.gz.b64", f"{d}/c_flow.json"
open(c_, "w").write(base64.b64encode(gzip.compress(clay.encode())).decode())
json.dump(dict(shapes=[[0] * 24], range=[[[[[.5, 2]] * 3] * 2] * 4] * 2, sq_mi=[5, 25, 100], test=dict(gauges=18, within50=74), alone=15, untested=3.8), open(about, "w"))
r = t.flows(c_, about, ["c:s1", "c:s2", "c:s3", "c:s4", "c:s5"], 4)
assert two(r["ql"]) == [1230, 0, 0, 0, 0] and r["cl"] == "1,2" and (r["fl"]["alone"], r["fl"]["untested"]) == (15, 3.8), r
assert "cl" not in got(dict(gauges=64, within50=71)) and "alone" not in got(dict(gauges=64, within50=71))["fl"], "a map without them: as before"
# the page: a creek whose own gauge is iced over today, on a map without the flow files, has its gauge's usual flow but no tested range:
# no figure in cfs (it stopped the whole map: Jackson, 2026-12-30, 10 of 18 gauges iced). With the files: the figure and its range
import shutil, subprocess
if shutil.which("osascript"):
    m = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_today.js"), encoding="utf-8").read()
    part = m[m.index("    const sq = (X.D.sq || {})[i] || 10 ** (X.la[i] * 0.08 - 2)"):m.index("    const sure = {flow: kind")]
    js = """const f = (X, src) => { const i = 0, x = 23.5, h = 23, r = 0, wk = 1, site = "1", usualCfs = () => 50;
""" + part + """    return [cfs, cfr, ucfs]; };
    const R = [[[.5, 2], [.6, 1.5], [.5, 2]], [[.5, 2], [.6, 1.5], [.5, 2]]], Q = R.map(h => h.map(() => [.1, 9])), fl = {sq_mi: [5, 25, 100], range: [[Q, R, R, R]]}, D = {};
    // (the last: a creek of 4.73 sq mi whose step says 5.09 has the range of those under 5)
    JSON.stringify([f({D, la: [50]}, "near"), f({D, la: [50], ql: [1400], qk: [0], fl}, "near"), f({D, la: [50], ql: [1400], qk: [0], fl}, "here"), f({D, la: [39], ql: [1400], qk: [0], fl}, "near"), f({D: {sq: {0: 4.73}}, la: [39], ql: [1400], qk: [0], fl}, "near")])"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got == [[None, None, 50], [50, [30, 75], 50], [None, None, 50], [50, [30, 75], 50], [50, [5, 450], 50]], got
    # how a figure is said: a number and its range; the range alone where it is wide, and on a brook under fl.alone sq mi always. On clay
    # land no figure and why; with a gauge of its own the creek is as any other
    part = m[m.index("  const flo = v =>"):m.index("  // where today stands among the days of its date")]
    js = """const l10 = Math.log10; let X; const f = (sq, cfs, cfr, fl) => { X = {fl, cl: new Set([7])}; return cfsWords({sq, cfs, cfr}); };
""" + part + """    JSON.stringify([f(20, 12, [8, 18], {}), f(20, 12, [8, 18], {alone: 15}), f(14, 12, [8, 18], {alone: 15}), f(20, 12, [2, 18], {}), f(3, .05, [.01, .08], {alone: 15}), onClay({i: 7}), onClay({i: 7, site: "1"}), onClay({i: 8}),
      vague({cfr: [1, 21]}), vague({cfr: [1, 19]}), vague({cfr: null}), vague({cfr: [1, 21], mine: {}})])"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got == ["about <b>12 cfs</b> (likely 8 to 18)"] * 2 + ["<b>likely 8 to 18 cfs</b>", "<b>likely 2 to 18 cfs</b>", "<b>under 0.1 cfs</b>", True, False, False, True, False, False, False], got
    # where it comes from: that the figure is an estimate, how often the range holds, and that no gauge stood on so small a creek, on a map
    # with a spring map (R.kind) and on one without
    part = m[m.index("  function flowFrom(R) {"):m.index("  function waterFrom(R) {")]
    js = "const X = {fl: {untested: 3.8}}, vague = R => !!R.vague;" + part + """const N = {n: 9, mi: 6, far: 20, on: k => k === "o" ? 9 : 0};
    JSON.stringify([[2, 5, "ordinary"], [2, 5, undefined], [9, 5, undefined], [2, null, undefined], [9, 5, undefined, 1]].map(([sq, cfs, kind, vague]) => flowFrom({N, sq, cfs, kind, vague})))"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert [("3 days in 4" in t, "untested" in t) for t in got] == [(False, True), (False, True), (True, False), (False, False), (False, False)] and got[3] == got[4] == '<span class="cdm">9 gauges within 30 mi, nearest 6 mi</span>', got
    # a map whose estimates missed its warm readings (Jackson): an estimated creek is never called good for trout, and from D.heat on
    # the card says that it can't tell; a creek with its own thermometer, and a map without D.heat, as before
    words, warn = m[m.index("  const blind = R =>"):m.index("  // the water's own warning, one line")], m[m.index("  function warnings(R, p) {"):m.index("  function why(R) {")]
    js = """const L = {S: {now: {}}}, clock = 0, waterWarn = () => null; let X; const c = f => (f - 32) / 1.8;
""" + words + warn + """
    const say = (heat, F, tsrc, brook) => { X = {D: {heat}, P: {stop: [65, 68], margin: 2}}; const R = {T: c(F), usT: c(F), sT: 1, tsrc, brook, sure: {}, sq: 9}; return [waterWords(R), warnings(R, {}).join()]; };
    JSON.stringify([say(57, 60, "near"), say(57, 52, "air"), say(57, 60, "here"), say(undefined, 60, "near"), say(57, 67, "near"), say(57, 71, "usual"), say(57, 65.5, "near", true)])"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert [("good for trout" in a, "can't tell" in a, "can't tell" in b) for a, b in got[:4]] == [(False, True, True), (False, True, False), (True, False, False), (True, False, False)], got
    assert "may pass 68" in got[4][1] and got[5][1].startswith("Too warm to fish") and got[6][1].startswith("Warm for brook trout"), got
    j = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "today", "jackson.json")))
    assert j["heat"] == 57 and j["off"] == [5, 5]
    # the weather's words: snow is named as snow, and only rain goes into what lifts the creek
    part = m[m.index("  const inch = v =>"):m.index("  function wxWords(R)")]
    js = part + """JSON.stringify([falls(0.3, 0, "of "), falls(0, 4.9, ""), falls(0.21, 3.5, "of "), falls(null, 0.01, "of ")])"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got == ["0.3 in of rain", "4.9 in snow", "0.2 in of rain and 3.5 in of snow", ""], got
    assert "About ${(X.D.off || [3, 4])[R.sq < 1 ? 1 : 0]} °F off on average." in m, "how far off, by the map's own test"
    assert "precipitation_sum" not in m and "r: d.rain_sum.map(" in m
print("ok")
