"""The public access and the stream type filter (map_filter.js): the land letter the tile step writes on each reach, and what "Public access" and "All public
land" let through, on the page's per-reach table and on the map alike; the same for the types. Runs the page's own code through osascript's JavaScript."""
import json, os, shutil, subprocess, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ.setdefault("AREA", "lexington_va")
import tiles
read = lambda f: open(os.path.join(R, f)).read()

# ---- the letter: creekfacts.py's "la" without its share; closed land wins; no record is none, never "private" ----
L = tiles.land_letter
assert [L({"la": x}) for x in ("o", "h6", "p", "r")] == ["o", "h", "p", "r"]
assert L({"la": "o", "shut": 0}) == "c" and L({"shut": 2}) == "c"
assert L({}) is None and L({"la": ""}) is None and L({"la": None}) is None
assert "ld" in tiles.IDX and "la" not in tiles.TILE_KEYS, "the card's own record keeps its la, with the share"

if not shutil.which("osascript"):
    raise SystemExit("test_access_and_type_filter: skipped (no JavaScript here)")

# ---- the filter ----
PROPS = [{"ld": "o"}, {"ld": "h"}, {"ld": "p"}, {"ld": "r"}, {"ld": "c"}, {}, {"ld": "p", "lo": 1}, {"ld": "c", "lo": 1}, {"lo": 1}]
JS = """
var window = this, html = "";
const stub = () => new Proxy(function () {}, {apply: () => stub(), set: (t, k, v) => { if (k === "innerHTML") html += v; return true; },
  get: (t, k) => k === "querySelectorAll" ? () => [stub(), stub()] : k === "classList" ? {add() {}, remove() {}, toggle() {}} : k === "style" ? {setProperty() {}} : k === Symbol.toPrimitive ? () => "" : stub()});
var document = {createElement: stub, getElementById: () => null, head: stub(), addEventListener() {}, dispatchEvent() {}}, CustomEvent = function () {}, location = {hash: ""}, setTimeout = f => 0, clearTimeout = () => 0;
var troutKinds = {has: () => false, expr: () => null, LINK: {}};
%s
const ev = (x, p, id) => !Array.isArray(x) ? x : x[0] === "get" ? (p[x[1]] === undefined ? null : p[x[1]]) : x[0] === "id" ? id : x[0] === "coalesce" ? (v => v === null ? x[2] : v)(ev(x[1], p, id))
  : x[0] === "all" ? x.slice(1).every(y => ev(y, p, id)) : x[0] === "any" ? x.slice(1).some(y => ev(y, p, id)) : x[0] === "match" ? x[2].includes(ev(x[1], p, id)) : x[0] === "==" ? ev(x[1], p, id) === ev(x[2], p, id)
  : x[0] === "!=" ? ev(x[1], p, id) !== ev(x[2], p, id) : (() => { throw x[0]; })();
const P = %s, features = P.map(p => ({properties: p, mi: 1})), out = {};
const T = "LlFSf?", kinds = T.split("");
const start = (hash, access, t) => { location.hash = hash; html = "";
  streamFilter.init({features, section: stub(), note: stub(), apply() {}, drive: 0, lakeSpecies: {}, access, types: t === undefined ? null : () => ({then: f => { [...t].forEach((c, i) => { if (/[a-z]/i.test(c)) P[i].ty = c; }); f(t); }}), openList: () => ({then: f => f(P.map((p, i) => p.lo ? i : -1).filter(i => i >= 0))})}); return html; };
const look = () => [P.map(p => +!!streamFilter.pass(p)).join(""), P.map((p, i) => +!!ev(streamFilter.expr(), p, i)).join(""), streamFilter.part(), streamFilter.active().map(a => a.t).join()];
out.none = start("#1,2,3&access=public", []).includes("Who may fish"); out.off = look();
out.row = start("#1,2,3&access=public", ["o", "p"]).includes("Who may fish"); out.pub = look();
start("#1,2,3&access=all", ["o"]); out.all = look();
start("#1,2,3&access=bogus", ["o"]); out.bad = look();
streamFilter.update({access: "public"}); streamFilter.update(streamFilter.active()[0].off); out.taken = look();
start("#1,2,3&type=limestone", [], T); out.lime = look();
start("#1,2,3&type=freestone", [], T); out.free = look();
start("#1,2,3&type=tailwater", [], T); out.dam = look();
start("#1,2,3&type=limestone", [], ""); out.bare = look(); start("#1,2,3&type=limestone", []); out.none2 = look();
JSON.stringify(out)
""" % (read("map_filter.js"), json.dumps(PROPS))
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as t:
    t.write(JS)
r = subprocess.run(["osascript", "-l", "JavaScript", t.name], capture_output=True, text=True, timeout=60); os.unlink(t.name)
assert r.returncode == 0, r.stderr[-800:]
g = json.loads(r.stdout)
every = "1" * len(PROPS)
assert not g["none"] and g["off"] == [every, every, "", ""], ("a map without the letters: no such filter, and a link that names it hides nothing", g["off"])
assert g["row"]
assert g["pub"] == ["110000101", "110000101", "&access=public", "Public access"], ("public or part public land, or on the state's list; closed never, and no record is no yes", g["pub"])
assert g["all"] == ["100000000", "100000000", "&access=all", "All public land"], g["all"]
assert g["bad"] == [every, every, "", ""] and g["taken"] == g["bad"], (g["bad"], g["taken"])

# ---- the stream type: with those that are probably one; an unknown one is left out; a type (or a map without types) that isn't here hides nothing ----
n = len(PROPS)
assert g["lime"] == ["11" + "0" * (n - 2)] * 2 + ["&type=limestone", "Limestone"], g["lime"]
assert g["free"] == ["00101" + "0" * (n - 5)] * 2 + ["&type=freestone", "Freestone"], g["free"]
assert g["dam"] == g["bare"] == g["none2"] == [every, every, "", ""], (g["dam"], g["bare"], g["none2"])

# ---- the state's list: a permit counts, a closed part doesn't, and another build's words are not this one's ----
PUB = {"n0": 9, "w": [{"c": "o"}, {"c": "p"}, {"c": "c"}, {"c": "q"}], "r": {"1": [1, 0, 0, 0, 0, [], [[0, 1]]], "2": [1, 0, 0, 0, 0, [], [[1, 1]]], "3": [1, 0, 0, 0, 0, [], [[0, 1], [2, 1]]],
       "4": [1, 0, 0, 0, 0, [], [[3, 1]]], "5": [1, 1, 0, 0, 0, []]}, "ag": [], "n": []}
JS = "var window = this, PUBLIC = %s;\n%s\npublicLoad(); JSON.stringify([publicOpen(9), publicOpen(8)])" % (json.dumps(PUB), read("map_public.js"))
r = subprocess.run(["osascript", "-l", "JavaScript", "-e", JS], capture_output=True, text=True, timeout=60)
assert r.returncode == 0, r.stderr[-600:]
assert json.loads(r.stdout) == [[1, 2], []], r.stdout
print("test_access_and_type_filter: ok")
