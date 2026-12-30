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
# the page: a creek whose own gauge is iced over today, on a map without the flow files, has its gauge's usual flow but no tested range:
# no figure in cfs (it stopped the whole map: Jackson, 2026-12-30, 10 of 18 gauges iced). With the files: the figure and its range
import shutil, subprocess
if shutil.which("osascript"):
    m = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "map_today.js"), encoding="utf-8").read()
    part = m[m.index("    const sq = 10 ** (X.la[i] * 0.08 - 2)"):m.index("    const sure = {flow: kind")]
    js = """const f = (X, src) => { const i = 0, x = 23.5, h = 23, r = 0, wk = 1, site = "1", usualCfs = () => 50;
""" + part + """    return [cfs, cfr, ucfs]; };
    const R = [[[.5, 2], [.6, 1.5], [.5, 2]], [[.5, 2], [.6, 1.5], [.5, 2]]], fl = {sq_mi: [5, 25, 100], range: [[R, R, R, R]]};
    JSON.stringify([f({la: [50]}, "near"), f({la: [50], ql: [1400], qk: [0], fl}, "near"), f({la: [50], ql: [1400], qk: [0], fl}, "here")])"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got == [[None, None, 50], [50, [30, 75], 50], [None, None, 50]], got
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
