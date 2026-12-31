"""The words on wading go by the wider of two tops of today's flow: the range's own and that of the table before it (the flow file's "wade"). The new range alone found fewer dangerous days on small
creeks (85 of 100, not 88; with the wider top 90: the flow model's hidden gauges, 2026-12-30). The card's range stays the range's own. Run: python tests/test_wading_tops.py"""
import base64, gzip, json, os, shutil, subprocess, sys, tempfile
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
import todaylive as t
js = open(f"{S}/map_today.js", encoding="utf-8").read()
line = lambda s: next(q for q in js.split("\n") if q.startswith(s)) + "\n"
d = tempfile.mkdtemp(); f, a = f"{d}/x_flow.csv.gz.b64", f"{d}/x_flow.json"
def got(cols, **more):
    open(f, "w").write(base64.b64encode(gzip.compress(cols.encode())).decode())
    json.dump(dict(shapes=[[0] * 24], range=[[[[[.5, 2]] * 3] * 2] * 4] * 2, sq_mi=[5, 25, 100], test=dict(gauges=64, within50=71), **more), open(a, "w"))
    return t.flows(f, a, ["c:s1", "c:s2", "c:s3"], 3)
new, old, tops = "sid,l,s,k,x,f,c\nc:s1,230,0,0,0,0,1\nc:s3,230,0,0,0,0,0\n", "sid,l,s,k,x,f\nc:s1,230,0,0,0,0\n", dict(sq_mi=[5, 25, 100], top=[[[[2] * 3] * 2] * 4] * 2)
w = got(new, wade=tops)
assert w["fl"]["wade"] == tops and [t.ALPHA.index(q) for q in w["qc"]] == [1, 0, 0], w
for one in (got(new), got(old), got(old, wade=tops)):
    assert "qc" not in one, one                                              # no old tops, or none can be told: the range's own
assert "wade" not in got(old)["fl"]
if shutil.which("osascript"):
    a, b = js.index("    const wd = X.fl && X.fl.wade"), js.index("\n", js.index("    const cfr = cfs != null ?"))
    code = "const f = (wade, qc, cfs, sq, h, wk, least) => { const i = 0, X = {fl: {wade}, qc}, fq = [[1, 1], [0.5, 1.8], [0.4, 3]], ucfs = null, site = null;\n" + js[a:b] + "\nreturn [cfw, cfr && cfr[1]]; };\n" + """
      const W = {sq_mi: [5, 25, 100], top: [0, 1].map(c => [0, 1, 2, 3].map(z => [0, 1].map(s => [0, 1, 2].map(w => 1 + c + z / 10 + s + w / 100))))};
      JSON.stringify([f(W, [1], 100, 3, 0, 1, 0), f(W, [1], 100, 30, 14, 1, 0), f(W, [0], 100, 3, 0, 1, 0), f(undefined, null, 100, 3, 0, 1, 0), f(W, [0], null, 3, 0, 1, 0), f(W, [0], 1, 3, 0, 1, 9)])"""
    o = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    near = lambda p, q: all((x is None) == (y is None) and (x is None or abs(x - y) < 1e-6) for x, y in zip(p, q))
    assert near(o[0], [201, 180]), o                                         # limestone, under 5 sq mi, winter: the old top is the wider; the card's own stays
    assert near(o[1], [321, 180]), o                                         # 25 to 100 sq mi, summer
    assert near(o[2], [180, 180]), o                                         # the range's own is the wider
    assert near(o[3], [180, 180]) and near(o[4], [None, None]) and near(o[5], [9, 9]), o          # a table without them; no flow in cfs; the springs above
assert "R.mine.cfs : R.cfw, W = X.P.wade;" in js and "cfr, cfw, ucfr," in js
print("wading tops: ok")
