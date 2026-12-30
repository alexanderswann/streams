"""Owners' names away from the water (the user, 2026-12-30: "yes, all three"): a tap on private land asks the county's own public service once, for that
spot and the owner's name alone; no address, phone or e-mail; nothing kept; no service, no connection or no answer: the link as before. All names,
counties and services here are made up.
    .venv/bin/python tests/test_owner_lookup.py
"""
import csv, json, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = f"{ROOT}/scripts"
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
import parcelsrc as P

# ---- the page's table: the layers of the map's states, the counties that may not be asked left out ----
T = P.page_table(("VA", "WV"))
assert T["all"].keys() == {"WV"} and "bath county, va" in T["c"] and "bedford county, va" not in T["c"] and "rockingham county, va" not in T["c"]
assert P.page_table(("NV",)) == {} and set(P.page_table(("VT",))["all"]) == {"VT"}
srcs, gap = P.sources(), P.gaps()
for st in sorted({P.state_of(t) or t[-2:] for r in srcs for t in P.tokens(r)}):
    t = P.page_table((st,))
    for n, g in gap.items():
        if P.state_of(g["county"]) == st:          # (what the build doesn't use the page doesn't either)
            assert n in t.get("no", []) or st not in t.get("all", {}) and (n in t.get("c", {})) == any(P.covers(s, g["county"], gap) for s in srcs), n
    assert all(url.startswith("https://") and own and (not table or "=" in join and "~dash" not in join) for _, _, _, _, url, _, own, _, table, join, _ in t["s"])
    # the owner's name and nothing else is asked for
    asked = [f for r in t["s"] for f in P.fields_of(r[6], r[7])]
    assert not [f for f in asked if re.search(r"(?i)addr|street|phone|mail(?!.*nam)|zip|city", f)], asked

js, land, page = (open(f"{S}/{f}", encoding="utf-8").read() for f in ("map_owner.js", "map_land.js", "map3d.html"))
assert "localStorage" not in js and "indexedDB" not in js and "caches" not in js and 'cache: "no-store"' in js and 'referrerPolicy: "no-referrer"' in js and 'returnGeometry: "false"' in js
assert page.count("landOwner.fill(") == 3 and not re.search(r"landOwner|OWNER_SRC", "".join(open(f"{S}/{f}").read() for f in ("map_shell.js", "map_list.js", "map_saved.js", "map_triplog.js")))

# ---- the pages carry it where the map's states have a service ----
import pages
with tempfile.TemporaryDirectory() as d:
    for st, n in ((("VA",), 1), (("NV",), 0)):
        for p in pages.write(d, "Fernvale streams", st):
            h = open(p).read()
            assert h.count("window.OWNER_SRC = {") == n == h.count("window.landOwner = {"), (st, p)

if not shutil.which("osascript"):
    print("test_owner_lookup: ok, but the page's own code was not run (no JavaScript here)"); sys.exit()


def run(code):
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r


F = {"s": [["Fernvale parcels", "Fernvale County", "open data", "https://example.org/terms", "https://example.org/a", "", "{LAST} {FIRST}", "{CO}", "", "", "On file"],
           ["Mossdale parcels", "Fernland GIS", "", "", "https://example.org/b", "LOC='Mossdale'", "{Own}", "", "https://example.org/t", "QP=QPID~num", ""],
           ["Fernland parcels", "Fernland", "", "", "https://example.org/c", "", "{Own}", "", "https://example.org/u", "PIN=MAP", ""]],
     "c": {"fernvale county, va": 0, "mossdale county, va": 1}, "all": {"WV": 2}, "no": ["elmdale county, wv"], **{k: T[k] for k in ("mail", "held", "up")}}
head = "var window = {OWNER_SRC: " + json.dumps(F) + "}, navigator = {};" + js

# ---- a name is cleaned on the page as in the build ----
N = [("FERN JOHN Q &", "AND MARY B"), ("Moss Hollow LLC", ""), ("MCFERN ANN-MARIE C/O FERN BANK PO BOX 12", ""), ("PO BOX 12", ""), ("O'MOSS TR", "O'moss Tr"), ("FERN JOHN 12 ELM RUN RD FERNVALE", ""), ("fern  farm,", "FERN FARM"),
     ("CONFIDENTIAL", ""), ("On file", ""), ("", "MOSS"), ("BRTN HLDGS 3RD LLC 24450-1234", "")]
rows = json.loads(run(head + "JSON.stringify(" + json.dumps(N) + ".map(([o, c]) => window.landOwner._.owner({own: '{O}', co: '{c}', withheld: 'On file'}, {o: o, C: c})))").stdout)
assert rows == [None if not o else "" if P.WITHHELD.match(o) or o == "On file" else P.owner(P.fill("{O}", {"o": o}), P.fill("{C}", {"C": c})) or None for o, c in N], rows
assert rows[0] == "Fern John Q & Mary B" and rows[2] == "McFern Ann-Marie" and rows[3] is None and "12" not in rows[5]

# ---- one look-up a tap: what is asked, of whom, and the names it gives ----
fake = """
  var asked = [], setTimeout = () => 1, clearTimeout = () => {}; class AbortController { constructor() { this.signal = 0; } abort() {} }
  class URLSearchParams { constructor(q) { this.q = q; } toString() { return JSON.stringify(this.q); } }
  const answers = {a: {features: [{attributes: {LAST: "MOSS", FIRST: "ANN", CO: ""}}, {attributes: {LAST: "MOSS", FIRST: "ANN", CO: null}}]}, b: {features: [{attributes: {qp: 77.0}}]}, t: {features: [{attributes: {OWN: "FERN FARM INC"}}]},
    c: {features: [{attributes: {PIN: "4-O'B"}}]}, u: {features: []}, bad: {error: {code: 400}}};
  var fetch = (u, o) => { const [url, q] = u.split("/query?"); asked.push([url, JSON.parse(q), o]); return Promise.resolve({ok: true, json: () => Promise.resolve(answers[url.slice(-1)])}); };"""
go = lambda county: run(head + fake + f"const q = window.landOwner._.source({json.dumps(county)}); window.landOwner._.ask(q, 37.8000004, -79.9).then(n => console.log(JSON.stringify([n, asked])), e => console.log('failed ' + e)); 1").stderr
n, a = json.loads(go(" Fernvale  County, VA"))
assert n == ["Moss Ann"] and len(a) == 1 and a[0][0] == "https://example.org/a" and a[0][1]["outFields"] == "CO,FIRST,LAST" and a[0][1]["where"] == "1=1", (n, a)
assert json.loads(a[0][1]["geometry"]) == {"x": -79.9, "y": 37.8} and a[0][1]["geometryType"] == "esriGeometryPoint" and a[0][1]["returnGeometry"] == "false" and a[0][2]["credentials"] == "omit"
n, a = json.loads(go("Mossdale County, VA"))
assert n == ["Fern Farm INC"] and [x[1]["where"] for x in a] == ["LOC='Mossdale'", "QPID IN (77)"] and [x[1]["outFields"] for x in a] == ["QP", "Own"], a
n, a = json.loads(go("Birchdale County, WV"))
assert n == [] and a[1][1]["where"] == "MAP IN ('4-O''B')", a
can = json.loads(run(head + "JSON.stringify(['Fernvale County, VA', 'Oakdale County, VA', 'Oakdale County, WV', 'Elmdale County, WV', '', null].map(window.landOwner.can))").stdout)
assert can == [True, False, True, False, False, False], can

say = json.loads(run(head + "JSON.stringify([['County of Fernvale'], ['Town Family Trust'], ['Fern Ann', ''], ['A', 'B', 'C', 'D'], ['<b>x']].map(window.landOwner._.say))").stdout)
assert "A public body by its name" in say[0] and say[1] == "Town Family Trust" and say[2].startswith("Fern Ann<br>") and "Withheld by law" in say[2] and say[3].startswith("4 owners") and "&lt;b&gt;x" in say[4], say

# ---- the land's card: marked only on private land whose owner no record names; the link stands without any of this ----
L = {"s": ["Fernvale Farm", "Private land open to the public"], "t": [["PAD-US 4.1", ""]], "o": [], "g": [], "ru": [], "src": "PAD-US 4.1", "built": "2026-12-30",
     "y": [["Fernvale County, VA", "Fernvale viewer", "https://example.org/v", "https://example.org/v?x={lon}&y={lat}"], ["Oakdale County, VA", "", "", ""]]}
m = re.search(r"  function record\(y.*?(?=  // the popup for piece p tapped)", land, re.S)
assert m and "own-ask" in m.group(0)
out = json.loads(run("const D = " + json.dumps(L) + ", esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\"/g, '&quot;'), row = (a, b) => b ? `<tr><td>${a}</td><td>${b}</td></tr>` : '';"
                     + m.group(0) + "JSON.stringify([asked(0, 37.8, -79.9), asked(1, 37.8, -79.9), asked(undefined, 1, 2)])").stdout)
assert out[0].startswith('<tr class="own-ask" data-q="Fernvale County, VA|37.8|-79.9"') and out[0].endswith("</td></tr>") and "Look it up in <a href=\"https://example.org/v?x=-79.900000&y=37.800000\"" in out[0].replace("&amp;", "&"), out[0]
assert "Look it up in" not in re.search(r'data-rec="([^"]*)"', out[0]).group(1) and "assessor" in out[1] and out[2] == ""
assert "own || par ? record(p.y, lat, lon, \"Record\", \"\") : asked(p.y, lat, lon)" in land and "p.c === 3 && !p.x ?" in land
print(f"test_owner_lookup: ok ({len(srcs)} services in the table)")
