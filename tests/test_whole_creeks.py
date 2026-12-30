"""A filter leaves a creek whole: what it lets through in colour, the rest of the same creek thin and blue-gray (map_list.js whole, map3d.html
"streams-rest"). Runs the page's own code through osascript's JavaScript."""
import json, os, re, shutil, subprocess, tempfile
if not shutil.which("osascript"):
    raise SystemExit("test_whole_creeks: skipped (no JavaScript here)")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
read = lambda f: open(os.path.join(R, f)).read()
LIST, M3 = read("map_list.js"), read("map3d.html")

# names.js: Big River (3 stretches), two Mill Creeks in different places, Dry Run, all of whose stretches fail the filter
E = [["s", "Big River", "", 0, 0, [-80, 37, -79, 38], 0, 9], ["s", "Mill Creek", "", 0, 0, [-80, 37, -79.9, 37.1], 3, 9],
     ["s", "Mill Creek", "", 0, 0, [-79.2, 37.8, -79.1, 37.9], 4, 9], ["s", "Dry Run", "", 0, 0, [-79.5, 37.5, -79.4, 37.6], 5, 9]]
FS = [80, 20, 30, 90, 10, 15]                         # the scores of reaches 0 to 5
ds = lambda a: [v - (a[i - 1] if i else 0) for i, v in enumerate(a)]
NAMES = {"e": E, "r": {"c": ds([0, 1, 2, 3]), "k": [3, 1, 1, 1], "i": ds([0, 1, 2, 3, 4, 5]), "x": [0] * 6, "y": [0] * 6, "l": [["p"], [0] * 6], "p": [[""], [0] * 6]}}
JS = """
var window = this, out = null;
var document = {createElement: () => ({}), head: {appendChild: () => 0}, addEventListener: () => 0};
var STREAMS_NAMES = %s, FS = %s;
// (the page's own promises, answered at once: osascript ends before a real one is)
class P0 { constructor(v) { this.v = v; } then(f) { const r = f(this.v); return r instanceof P0 ? r : new P0(r); } catch() { return this; } }
var Promise = {all: a => new P0(a.map(x => x instanceof P0 ? x.v : x))};
var StreamsTiles = {index: () => new P0(FS.map(s => ({properties: {fs: s}})))};
%s
const get = {">=": (a, b) => a >= b, "<=": (a, b) => a <= b};
const ev = (x, p) => !Array.isArray(x) ? x : x[0] === "get" ? p[x[1]] : x[0] === "all" ? x.slice(1).every(y => ev(y, p)) : x[0] === "any" ? x.slice(1).some(y => ev(y, p))
  : x[0] === "match" ? (() => { const v = ev(x[1], p); for (let i = 2; i < x.length - 1; i += 2) if (x[i].includes(v)) return ev(x[i + 1], p); return ev(x[x.length - 1], p); })()
  : get[x[0]](ev(x[1], p), ev(x[2], p));
const at = (n, x, y) => ({n, xi: Math.round(x * 1e5), yi: Math.round(y * 1e5)});
const good = creekList.whole(p => p.fs >= 60).v, none = creekList.whole(p => p.fs > 99).v, all = creekList.whole(() => true).v;
const labels = all.slice(2, -1).filter((_, i) => i %% 2 === 0).flat();
JSON.stringify({big: ev(good, at("Big River", -79.5, 37.5)), arm: ev(good, at("Big River (side channel)", -79.5, 37.5)), mill: ev(good, at("Mill Creek", -79.95, 37.05)),
  mill2: ev(good, at("Mill Creek", -79.15, 37.85)), dry: ev(good, at("Dry Run", -79.45, 37.55)), unnamed: ev(good, {xi: 0, yi: 0}), none, dup: labels.length - new Set(labels).size})
""" % (json.dumps(NAMES), json.dumps(FS), LIST)
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as t:
    t.write(JS)
r = subprocess.run(["osascript", "-l", "JavaScript", t.name], capture_output=True, text=True, timeout=60); os.unlink(t.name)
assert r.returncode == 0, r.stderr[-600:]
got = json.loads(r.stdout)
assert got["big"] and got["arm"], "one stretch passes: the whole river, its side channel too"
assert got["mill"] and not got["mill2"], "two creeks of one name: only the one with a match"
assert not got["dry"] and not got["unnamed"], "a creek the filter hides whole stays hidden, unnamed water too"
assert got["none"] is None and got["dup"] == 0, "no match: nothing drawn; each name once (MapLibre refuses a label twice)"

# the page: under the coloured creeks, nothing without a filter, only what the filter leaves out, and a tap on it opens the creek's card
assert M3.index('id: "streams-rest"') < M3.index('id: "best"') < M3.index('map.addLayer({id: "streams", type')
assert re.search(r'id: "streams-rest".*filter: \["boolean", false\]', M3) and 'rest, ["!", streamFilter.expr()]' in M3
assert 'f.layer.id === "streams-rest" ? "streams" : f.layer.id' in M3 and 'id === "streams" || id === "streams-rest"' in M3
assert '"streams-lo", "streams-rest", "halo"' in M3, "the Streams switch hides it too"
assert "Thin blue-gray lines: the rest of these creeks" in read("map_filter.js")
print("test_whole_creeks: ok")
