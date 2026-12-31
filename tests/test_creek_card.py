"""The creek card in short (the user, 2026-12-30, "Yes, build it"): four answers first, everything else a tap away, nothing lost.
    .venv/bin/python tests/test_creek_card.py
1. docs/creek-card.md names every row of the creek's popup: a new one without a place there fails here.
2. A card with all of them on it, built by map_shell.js itself in a headless Chrome: each line and button stands where the list says.
3. The rows' words (map_rows.js) against the long card's own: never "no" for an empty record, never "you may fish here", a closure or a permit
   never left out, no green beside high water, two lines of a phone at most, nothing cut off with larger text.
Names of places here are made up."""
import csv, html, itertools, json, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda f: open(f"{ROOT}/{f}", encoding="utf-8").read()
cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
shell, rows_js, places = read("scripts/map_shell.js"), read("scripts/map_rows.js"), read("scripts/map_places.js")

# ---- 1. the list and the popup's own rows ----
doc = read("docs/creek-card.md")
table = lambda t: [tuple(c.strip() for c in l.strip("|").split("|")) for l in t.splitlines() if l.startswith("|") and not re.match(r"\|(?:---| Line)", l)]
ROWS, REST = table(cut(doc, "## The popup's rows", "## The other lines")), table(cut(doc, "## The other lines", "## The rows' words"))
place = {r[0]: r[2] for r in ROWS}
page = read("scripts/map3d.html")
pop = cut(page, "  function streamPop(p, fid) {", "  // A waterfall's or unmapped find's way to its creek profile")
src = {"map3d.html": pop, "map_filter.js": cut(read("scripts/map_filter.js"), "speciesRow", "return {init"), "map_score.js": read("scripts/map_score.js"),
       "map_routes.js": read("scripts/map_routes.js"), "map_calendar.js": cut(read("scripts/map_calendar.js"), "window.calRow", "// a tap on the row"), "map_specs.js": read("scripts/map_specs.js")}
labels = {m for t in src.values() for m in re.findall(r"<tr[^>]*><td>([A-Z][\w ]+)</td>", t)} | {"Summer flow", "NHD flow", "Best time", "Specs"}
assert {"Heat", "Fire", "Notes", "Soil", "Stocking", "Notice", "Species", "Who can fish here", "Route"} <= labels, sorted(labels)
assert labels - set(place) == set(), f"no place for a row of the popup in docs/creek-card.md: {sorted(labels - set(place))}"
assert set(place) - labels == set(), f"docs/creek-card.md names a row the popup hasn't: {sorted(set(place) - labels)}"
for r in ROWS + REST:
    f = re.match(r"[\w.]+", r[1])[0]
    assert os.path.exists(f"{ROOT}/scripts/{f}"), r
# what other files put on the card, still there
for f, t in (("map_facts.js", ['fold("Fish history"', 'fold("River section"', '"sf-name"']), ("map_kinds.js", ["What you are likely to find", '"tk-b"']), ("map_saved.js", ["sv-save"]),
             ("map_triplog.js", ["Log a trip"]), ("map_report.js", ["Something wrong or missing here?"])):
    assert all(x in read(f"scripts/{f}") for x in t), (f, t)

# ---- 2. the card itself, with everything on it ----
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def chrome(body):
    d = tempfile.mkdtemp(prefix="creekcard")
    try:
        open(f"{d}/t.html", "w", encoding="utf-8").write("<!doctype html><meta charset=utf-8><body>" + body)
        r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", f"--user-data-dir={d}/p", "--window-size=1200,900", "--virtual-time-budget=1500", "--dump-dom",
                            f"file://{d}/t.html"], capture_output=True, text=True, timeout=60)
        m = re.search(r'<pre id="out">(.*?)</pre>', r.stdout, re.S)
        assert m, "the page said nothing: " + (r.stderr + r.stdout)[-900:]
        return json.loads(html.unescape(m[1]))
    finally:
        shutil.rmtree(d, ignore_errors=True)


CLS = {"Wild score": "fsr fwr", "Stocked score": "fsr ssr", "Best time": "calr", "Specs": "spr", "Who can fish here": "pubr", "Route": "rtr"}
for c, f in (("fsr fwr", "map_score.js"), ("fsr ssr", "map_score.js"), ("calr", "map_calendar.js"), ("spr", "map_specs.js"), ("rtr", "map_routes.js")):
    assert f'class="{c}"' in read(f"scripts/{f}"), (c, f)
CELL = {"Wild score": "81 · ahead of 96 % of reaches here ⓘ<div class='fsb'>MARK</div>", "Stocked score": "40<div class='fsb'>MARK</div>", "Route": "MARK",
        "Best time": "<div class='calh'><span class='calt'>Best time</span> MARK</div><div class='cald'><b>Usual for Dec 16–31</b>: poor (23) · cold water<div>x</div><i>fish late morning into the afternoon, when it is warmest</i></div>",
        "Access": "Drive 54 min (40 mi) from Fernvale → park at MARK → hike 14 min · Closed to cars on the way: ROADS · 0.4 mi of the way is a road marked private (OpenStreetMap)",
        "Notes": "⚠ Dam 3 mi upstream (Fern Dam): the water can rise quickly · MARK · ⚠ non-Forest-Service land · built channel (by name): fish score × 0.2",
        "Fire": "MARK · ⚠ debris-flow hazard high", "Who can fish here": "MARK <a href='#'>Map ↗</a>"}
cell = lambda k: CELL.get(k, "MARK").replace("MARK", "MARK " + k + ".")
tr = "".join(f'<tr class="{CLS.get(k, "")}">' + (f"<td colspan=2>{cell(k)}</td>" if k == "Best time" else f'<td>{"" if k == "Specs" else k}</td><td{" data-v=x" if k == "Who can fish here" else ""}>{cell(k)}' +
             ("<button class='lkb'>Similar streams</button>" if k == "Specs" else "") + "</td>") + "</tr>" for k in place)
P = {"n": "Fern Run", "fs": 81, "ss": 40, "pf": "f2019B,x2021", "la": "h3", "wi": 950, "fr": "Landowner permit required: FRTEXT", "acc": cell("Access"), "wq": "pH 4.4: too acid for trout", "oc": "0", "wn": "1", "pm": "0", "tk": "b;v;n;;;;;80;s2019:4",
     "flags": cell("Notes"), "x": -79.5, "y": 38.0, "th": [38.0, -79.5]}
D = {"tiles": {"classes": {"drive": 1}}, "lbl": {"orders": [{"t": "ORDER holds here.", "k": "care", "s": "Fernland Forestry", "u": "https://example.org/o"}, {"t": "Fern Road, where the way in starts, is open to cars May 1 to Dec 15 only.", "k": "care", "s": "x", "y": ["12-16", "04-30"]}],
                                               "permits": [["A Fern Pass is needed", "Fernland Parks", "https://example.org/p", "2026-12-30"]], "closed_places": [[38.0, -79.5, "Fern Lot", 0, "a"]], "place_rules": [{"t": "Closed: STARTLINE.", "k": "in", "s": "x"}]}}
body = f"""<div class="maplibregl-popup"><div class="maplibregl-popup-content"><button class="maplibregl-popup-close-button">×</button><div class="pp"><b>Fern Run</b><div class="dw">WHERE<div class="nw">INTOLINE</div></div>@@<table>{tr}</table>
<a href="profiles.html#q=Fern">Open</a></div></div></div><pre id="out"></pre>
<script>window.PLACES_DAY = "2026-12-30"; var D = {json.dumps(D)}, P = {json.dumps(P)};
window.streamFilter = {{score: () => "", speciesName: c => ({{B: "brook trout"}})[c] || ""}};
window.troutCal = {{fly: () => ({{short: "FLYLINE"}})}};
window.troutToday = {{ready: () => true, on: () => false, card: () => {{ const b = document.createElement("div"); b.className = "td-ask"; b.textContent = "How is it today?"; b.top = document.createElement("div"); b.top.textContent = "HIGHWATER"; window.BOX = b; return b; }}}};</script>
<script>{places}</script><script>{rows_js}</script>
<script>{shell.replace("  window.mapShell = {", "  window.__set = (o, m) => { O = o; M = m; home = document.createElement('div'); setSheet = () => {}; }; window.mapShell = {", 1)}</script>
<script>try {{ __set({{D, FLAT: true}}, {{getZoom: () => 12}});
 const el = document.querySelector(".maplibregl-popup"), pp = el.querySelector(".pp"), t = pp.querySelector("table");
 t.insertAdjacentHTML("beforebegin", placeSay.orderLines(P, D) + placeSay.wayLines(P, D));
 const words0 = [...pp.querySelectorAll("table td")].map(x => x.textContent);
 mapShell.popup({{getElement: () => el, on() {{}}, remove() {{}}, isOpen: () => true}}, {{id: "streams", p: P, fid: 1, lngLat: {{lng: -79.5, lat: 38}}}});
 const card = el.querySelector(".sh-card"), order = [...card.children], at = n => order.findIndex(c => c.contains(n)), four = order.findIndex(c => c.classList.contains("sq-rows"));
 const place = n => {{ const e = n.nodeType === 3 ? n.parentElement : n, q = e.closest("details.sq"), s = e.closest("details.sh-sec");
   if (q) return e.closest("summary") ? "the row " + q.querySelector(".sq-q").textContent : q.querySelector(".sq-q").textContent; if (s) return e.closest("summary") ? "a title" : "section: " + s.querySelector("summary").firstChild.textContent.trim();
   if (e.closest(".sh-hd")) return "head"; if (e.closest(".sh-acts")) return "button"; if (e.closest(".sh-way")) return "under the buttons"; if (at(e) < four) return "over the answers"; if (e.closest(".td-ask")) return "under the answers"; return "elsewhere"; }};
 const find = w => {{ const o = new Set(), k = document.createTreeWalker(card, NodeFilter.SHOW_TEXT); for (let n; n = k.nextNode();) if (n.data.includes(w)) o.add(place(n)); return [...o]; }};
 const got = {{}}; for (const k of {json.dumps(list(place))}) got[k] = find("MARK " + k + ".");
 const rest = {{}}; for (const w of {json.dumps(["81", "Fern Run", "WHERE", "INTOLINE", "Ahead of", "HIGHWATER", "Dam 3 mi", "debris-flow", "Trout proven here", "too acid", "fish score ×", "ORDER", "FRTEXT", "Partly public land (about 30%).", "Partly private land", "A Fern Pass is needed", "non-Forest-Service",
                                              "catch limits", "Usual for Dec 16", "FLYLINE", "hike 14 min", "ROADS", "marked private", "Fern Road", "Check the walk in: off", "How is it today?", "Share", "Profile", "Similar", "Route", "Directions", "STARTLINE"])}) rest[w] = find(w);
 const rows = [...card.querySelectorAll(".sq")].map(d => [d.querySelector(".sq-q").textContent, d.querySelector(".sq-d").className, d.querySelector(".sq-a").textContent, d.open]);
 BOX.dispatchEvent(new CustomEvent("water-high", {{detail: true}}));
 const high = card.querySelectorAll(".sq")[2].querySelector(".sq-a").textContent, links = [...card.querySelectorAll(".sq-go")].map(b => b.textContent);
 // how the rows' words stand on a phone: the longest ones, two lines at most; with text half as large again, nothing cut off
 const box = document.createElement("div"); box.style.cssText = "width:343px;font:14px/1.42 system-ui"; document.body.append(box);
 const tall = @TALL@.map(([k, a]) => {{ const r = creekRows.row(k, a); box.append(r); const s = r.querySelector(".sq-a"), h = s.getBoundingClientRect().height; r.style.fontSize = "21px"; const w = r.scrollWidth - r.clientWidth, h2 = r.querySelector("summary").scrollHeight - r.querySelector("summary").clientHeight; r.style.fontSize = "";
   // (and at any width the arrow has a word before it on its line)
   let alone = 0; for (let x = 288; x < 344; x += 5) {{ box.style.width = x + "px"; if (r.querySelector(".sq-m").getBoundingClientRect().left < s.getBoundingClientRect().left + 9) alone++; }} box.style.width = "343px"; r.remove(); return [a.slice(1).join(" "), Math.round(h / 19), w, h2, alone]; }});
 out.textContent = JSON.stringify({{got, rest, rows, high, links, order: order.map(c => c.className), tall}});
}} catch (e) {{ out.textContent = JSON.stringify({{error: String(e) + " " + (e.stack || "")}}); }}</script>"""

# ---- 3. the words ----
say = None
if not shutil.which("osascript"):
    print("   skipped the words (no JavaScript here)")
else:
    parts = cut(shell, "  const yr = y =>", "  // the walk in to public water") + cut(shell, "  function landWords(", "  // Directions to where a way in starts")
    pf = [",".join(x) for n in (1, 2, 3) for x in itertools.combinations(["f2019BN", "x2021", "d2020B", "w", "m", "k2026", "k", "i2012", "t2020B", "l2015BNR", "t2020BNR"], n) if len({y[0] for y in x}) == n]
    A = [{"pf": x} for x in pf] + [{"pf": x, "sp": "B2015"} for x in ("", "t2020B")] + [{"spn": s} for s in ("B:1:u2", "B:1:d3,N:1:d3,R:1:d3", "")] + [{"pf": "t2020B", "spn": "N:1:u1"}]
    L = [[la, v] for la in ("o", "h3", "p", "r", "") for v in ("", "listed as public", "open with limits", "closed", "part is closed", "public: both banks", "not sure", "no public right on record")]
    rules = list(csv.DictReader(open(f"{ROOT}/data/access_rules.csv", encoding="utf-8")))
    per = sorted({r["words"] for r in rules if r["kind"] == "permit"}); care = sorted({r["words"] for r in rules if r["kind"] in ("care", "ask")})
    stops = ["Listed as closed to the public: Fern Range, military land. Don't go in without permission.", "Listed as closed to the public: Fernvale's drinking water, no entry without a permit. Check before you go.",
             "Listed as closed to the public: the condors' sanctuary in the Fern National Forest, except four narrow corridors: along Moss Creek and Oak Creek. Check before you go."]
    acc = ["Drive 54 min (40 mi) from Fernvale → park at X → hike 14 min", "Drive 112 min (89 mi) from Fernvale → park at X → walk the bike 4 min → bike 64 min on fire roads → hike 36 min · 0.4 mi of the way is a road marked private (OpenStreetMap)",
           "Drive 9 min (3 mi) from Fernvale → park at X → hike 0 min", "No route from an open road", "Drive 100 min (3 mi) from Fernvale → park at X → bike 40 min (⚠ double-check bike access, 3 min of the ride: X) → hike 114 min · 2 mi of the drive is rough dirt, high clearance advised"]
    # what map_kinds.js answer() can say of one kind, in its own words
    kjs = cut(read("scripts/map_kinds.js"), "  function told(p, k) {", "\n  }\n")
    kinds_say = [": " + re.sub(r"\$\{[^}]*\}", "2021", x or y) for x, y in re.findall(r'\? (?:`([^`]+)`|"([^"]+)")', kjs[kjs.index("const e = "):])] + [": by its water", " in 1998, none in 2005", " found, 2009"]
    assert {": none in a 2021 survey", ": in the state's samples of 2001 to 2012", ": seen by an angler, 2021"} <= set(kinds_say) and len(kinds_say) >= 13, kinds_say
    js = "var window = globalThis; " + rows_js + parts + f"""
      window.streamFilter = {{speciesName: c => ({{B: "brook trout", N: "brown trout", R: "rainbow trout"}})[c] || ""}}; const R = window.creekRows, per = {json.dumps(per)}, care = {json.dumps(care)};
      const lines = {json.dumps(L)}.map(([la, v]) => [la, v, landWords({{la}}, v)[0]]), uniq = [...new Set(lines.map(x => x[2]))], fish = o => R.fish(Object.assign({{orders: [], permits: [], name: "Fern Run", flags: ""}}, o));
      const ways = [[], [{{t: "Fern Road, where the way in starts, is open to cars May 1 to Dec 15 only.", now: true, to: "04-30"}}], [{{t: "On the way by car: Fern Road is closed for the winter until Apr 30.", now: true}}],
        [{{t: "The way in runs 0.4 mi through a closed area. Winter range: closed to everyone from Dec 1 to May 1.", now: true, to: "05-01"}}], [{{t: "Fern Road, where the way in starts, is open to cars May 1 to Dec 15 only.", now: false}}]];
      JSON.stringify({{FULL: R.FULL,
        proof: {json.dumps(A)}.flatMap(p => ["", "wild brook trout"].map(l => [p, l, proofWords(p).t, R.proof(proofParts(p), l, () => true)])),
        land: lines.map(x => [...x, fish({{line: x[2]}})]),
        permit: per.map(t => [t, R.permitName(t)]), both: uniq.flatMap(line => per.map(t => [line, t, fish({{line, permits: [[t]]}})])), three: uniq.map(line => fish({{line, permits: [[per[0]], [per[1]]], orders: [{{t: care[0], k: "care", now: true}}]}})),
        care: care.flatMap(t => ["Public land.", "Private land."].map(line => [t, fish({{line, orders: [{{t, k: "care", now: true}}]}})])),
        kind: ["Very likely.", "Not known.", "Possible.", "Unlikely.", "Yes."].flatMap(w => ["Wild Snake River cutthroat trout", "Wild Yellowstone cutthroat trout", "Wild brook trout", "Brown, rainbow or cutthroat trout"].flatMap(n =>
          {json.dumps(kinds_say)}.filter(e => e[0] === ":" || !/ or /.test(n)).map(e => [w, n + e, R.kind(w, n + e)]))),
        one: [["u", ["a:x"]], ["u", ["i"]], ["u", ["z2021"]], ["u", ["s1998", "z2005"]], ["u", ["s2009", "z2005"]], ["u", ["f2020"]], ["u", ["p2022"]], ["x", []], ["p", ["z2021"]], ["l", []], ["v", ["s2019"]]].map(([w, ev]) => [w, ev, (() => {{
          const about_ = {{kn: () => true}}, has = () => true, one = () => "n", natives = () => "", bigs = () => "", NAME = {{n: "Brown trout"}}, nameOf = r => NAME[r.k], isWild = () => false, rows = () => [{{k: "n", w, ev}}], RANK = "vlpux",
            WORD = {{v: ["Very likely"], l: ["Likely"], p: ["Possible"], u: ["Unlikely"], x: ["Not known"]}}; {kjs} }} return told({{}}, "kn"); }})()]),
        stop: {json.dumps(stops)}.map(shut => fish({{shut, line: "Public land.", permits: [[per[0]]]}})), winter: fish({{line: "Public land.", orders: [{{t: "Winter range: closed to everyone from Dec 1 to May 1, except on the routes the forest names.", k: "in", now: true, to: "05-01"}}]}}),
        later: fish({{line: "Public land.", orders: [{{t: "Winter range: closed to everyone from Dec 1 to May 1.", k: "in", now: false}}]}}), range: fish({{line: "Public land.", orders: [{{t: "Winter range: travel is restricted from Dec 15 to Mar 30. Read the order before you go.", k: "care", now: true, to: "03-30"}}]}}),
        fr: ["Closed to fishing all year (Fern rule 7)", "No fishing here, Oct 1 to May 1", "Landowner permit required: an annual, no-cost permit"].map(fr => fish({{fr, line: "Public land."}})), listed: fish({{line: "Public land.", flags: "⚠ No Public Access"}}),
        season: ["best (80)", "good (60) · bright sun on open water", "fair (40) · cold water", "poor (20)", "bad (3) · near-freezing water"].flatMap(w => [false, true].flatMap(high => ["fish early morning and evening, when it is coolest", "fish late morning into the afternoon, when it is warmest; nymphs near the bottom",
          "best in low light, early or late; evening often best", "good all day; evening often best", ""].map(tod => [w, high, R.season({{line: "Usual for Dec 16–31: " + w, score: +/\\((\\d+)/.exec(w)[1], tod, high}})]))), none: R.season({{line: ""}}), away: R.season({{away: true, line: "Usual for Dec 16–31: good (60)"}}),
        far: {json.dumps(acc)}.flatMap(a => ways.flatMap((w, i) => [false, true].map(walk => [a, i, walk, R.far({{acc: a, ways: w, walk, start: false}})]))), start: R.far({{acc: {json.dumps(acc[0])}, ways: [], start: true}}),
        out: [R.far({{acc: "Closed. · Parking outside it: Drive 40 min (22 mi) from Fernvale → park at X", shut: true}}), R.far({{acc: "Closed.", shut: true}}), R.far({{acc: {json.dumps(acc[0])}, away: true}})]}})"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    say = json.loads(r.stdout); full = lambda a: " ".join(a[1:]).strip()
    NAMES = r"\b(brook|brown|rainbow)\b"
    for p, likely, long, a in say["proof"]:
        t, q = full(a), {x[0]: x[1:] for x in (p.get("pf") or "").split(",") if x}
        assert set(re.findall(r"\b(?:19|20)\d\d\b", t)) <= set(re.findall(r"\b(?:19|20)\d\d\b", long)), (p, long, t)
        assert set(re.findall(NAMES, t.lower())) <= set(re.findall(NAMES, (long + likely).lower())), (p, long, t)
        assert (a[0] == "no") == ("x" in q and not set(q) & set("fdwmki")), (p, a)          # (a survey looked and found none, and nothing else is known)
        assert (a[1] == "Yes.") == ("f" in q and "x" not in q), (p, a)
        assert not re.match(r"No\b(?! survey)", a[1]) and ("x" not in q or q["x"] in t), (p, a)
        if not q and not p.get("sp"): assert a[1].startswith("No survey here") if not likely else a[1] == "Likely.", (p, a)
    # one kind: red only where a survey looked and found none since it was last found, never on the water's word or an empty record
    assert [a[0] for _, _, a in say["one"]] == ["maybe", "maybe", "no", "no", "maybe", "maybe", "maybe", "unknown", "maybe", "maybe", "yes"] and all(a[1] == "Unlikely." for w, _, a in say["one"] if w == "u"), say["one"]
    long = [x for x in say["kind"] if len(x[0]) + 1 + len(x[2]) > say["FULL"]]
    assert not long, f"{len(long)} of {len(say['kind'])} too long for two lines: {long}"
    for w, t, a in say["kind"]:          # (shorter where it has to be: the kind, the year and what the record is stay)
        assert a == t or len(w) + 1 + len(t) > say["FULL"], (w, t, a)
        assert len(w) + 1 + len(a) <= say["FULL"] and re.findall(r"\b(?:19|20)\d\d\b", t) == re.findall(r"\b(?:19|20)\d\d\b", a), (w, t, a)
        assert set(re.findall(r"(?i)snake river|yellowstone|brook|brown|rainbow|cutthroat|none|dna|stocked|found|seen|caught", t.lower())) <= set(re.findall(r"(?i)snake river|yellowstone|brook|brown|rainbow|cutthroat|none|dna|stocked|found|seen|caught", a.lower())), (w, t, a)
    assert ["unknown", "No survey here", "that we know of"] in [x[3] for x in say["proof"]]
    every = [x[-1] for k in ("proof", "land", "both", "care", "season", "far") for x in say[k]] + say["three"] + say["stop"] + say["fr"] + say["out"] + [say[k] for k in ("winter", "later", "range", "listed", "none", "away", "start")]
    for a in every:
        assert a[0] in ("yes", "maybe", "no", "unknown") and a[1] and not re.search(r"\byou (?:may|can) fish\b|undefined|NaN|null", full(a)), a
    # whose land: green only where the land or the list says public, and never a word that isn't in the long line's sense
    for la, v, line, a in say["land"]:
        assert (a[0] == "yes") == (line in ("Public land.", "Listed as open to the public.")), (la, v, line, a)
        assert ("rivate" in full(a)) == ("rivate" in line) or line.startswith("Partly"), (line, a)
        if "losed" in line and "Limited" not in line: assert a[0] == "no" and "losed" in a[1], (line, a)
    KIND = r"(?i)permit|\bpass\b|parkpass|\bfee\b|\btag\b|stamp"
    assert all(re.search(KIND, n) and len(n) <= 48 and len(b) <= 32 and re.search(KIND, b) for _, (n, b) in say["permit"]), say["permit"]
    for t, (n, _) in say["permit"]:          # (its own name: "National Forest Permit", "Discover Pass")
        m = re.search(r"\b(?:National Forest Permit|Discover Pass|ParkPass|parking tag|tribal permit|National Forest stamp)\b", t)
        assert not m or m[0].lower() in n.lower(), (t, n)
    for line, t, a in say["both"]:
        assert re.search(KIND + "|; more$", full(a)) or a[0] == "no" or "rules first" in full(a), (line, t, a)
    assert all(re.search("; more$|permit", full(a)) or a[1].startswith("Closed") for a in say["three"]), say["three"]
    assert all(a[0] != "yes" for _, a in say["care"]) and any("Landowner permit needed" in full(a) for _, a in say["care"]), say["care"]
    assert [full(a) for a in say["stop"]] == ["Closed. Fern Range, military land", "Closed. Fernvale's drinking water, no entry without a permit", "Closed. Nobody may go in"] and all(a[0] == "no" for a in say["stop"]), say["stop"]
    assert full(say["winter"]) == "Closed until May 1. Winter range; with exceptions" and say["winter"][0] == "no" and full(say["later"]) == "Public land." and say["later"][0] == "yes"
    assert full(say["range"]) == "Public land. Winter range: travel is restricted until Mar 30" and say["range"][0] == "maybe" and say["listed"][0] == "maybe" and "closed" in full(say["listed"])
    assert [a[0] for a in say["fr"]] == ["no", "no", "maybe"] and full(say["fr"][0]).startswith("Closed to fishing.") and say["fr"][2][1] == "Landowner permit required.", say["fr"]
    for w, high, a in say["season"]:
        assert not (high and a[0] == "yes") and (w.split()[0] in full(a).lower()), (w, high, a)
        if high and a[0] != "no": assert "high water today" in full(a), a
    assert say["none"][0] == say["away"][0] == "unknown"
    for t, i, walk, a in say["far"]:
        s = full(a)
        if t.startswith("No route"): assert a[0] == "unknown" and "No way in found" in s, a; continue
        assert ("Road closed until Apr 30" in s and a[0] == "no") == (i in (1, 2)), (t, i, a)
        assert "drive" in s and (not walk or a[0] != "yes" and re.search("walk in|; more$", s)), (t, walk, a)
        assert "private" not in t or re.search("private|; more$", s), (t, a)
        assert i != 3 or re.search("closed area|; more$", s) and a[0] == "maybe", (t, i, a)
    assert [full(x[3]) for x in say["far"][:1]] == ["54 min drive, then a 14 min hike"] and "start is closed" in full(say["start"]) and say["start"][0] == "maybe"
    assert "outside" in full(say["out"][0]) and "No way in shown" in full(say["out"][1]) and say["out"][2][0] == "unknown"

if not os.path.exists(CHROME):
    print("   skipped the card itself (no Chrome here)")
else:
    tall = [[k, x[-1]] for k, n in (("trout", "proof"), ("fish", "both"), ("fish", "care"), ("season", "season"), ("far", "far")) for x in (say or {}).get(n, [])]
    tall = [json.loads(x) for x in sorted({json.dumps(t, ensure_ascii=False) for t in tall})]
    g = chrome(body.replace("@@", "").replace("@TALL@", json.dumps(tall, ensure_ascii=False).replace("</", "<\\/")))
    assert "error" not in g, g
    # (a section's title can go on: "Why it scores 81 for all trout", "Stocked water: 40")
    for k, w in place.items():
        assert any(p == w or w.startswith("section: ") and p.startswith(w) for p in g["got"][k]), f"{k}: the list says {w}, the card has it at {g['got'][k] or 'NO PLACE: it is lost'}"
    want = {"81": "head", "Fern Run": "head", "WHERE": "head", "INTOLINE": "head", "Ahead of": "head", "HIGHWATER": "over the answers", "Dam 3 mi": "over the answers", "debris-flow": "over the answers", "Trout proven here": "Trout?", "too acid": "Trout?", "fish score ×": "Trout?",
            "ORDER": "Can I fish it?", "FRTEXT": "Can I fish it?", "Partly public land (about 30%).": "Can I fish it?", "Partly private land": "Can I fish it?", "A Fern Pass is needed": "Can I fish it?", "non-Forest-Service": "Can I fish it?", "catch limits": "Can I fish it?",
            "Usual for Dec 16": "This season?", "FLYLINE": "This season?", "hike 14 min": "How far?", "ROADS": "How far?", "marked private": "How far?", "Fern Road": "How far?", "Check the walk in: off": "How far?", "How is it today?": "under the answers",
            "Share": "button", "Profile": "button", "Similar": "button", "Route": "button", "Directions": "under the buttons", "STARTLINE": "under the buttons"}
    for w, p in want.items():
        assert p in g["rest"][w], f"{w!r}: the list says {p}, the card has it at {g['rest'][w] or 'NO PLACE: it is lost'}"
    assert "over the answers" not in g["rest"]["FRTEXT"] + g["rest"]["ORDER"] and all(not r[3] for r in g["rows"])
    assert [r[0] for r in g["rows"]] == ["Trout?", "Can I fish it?", "This season?", "How far?"]
    o = g["order"]; i = o.index("sq-rows"); assert o[0] == "sh-hd" and o[i + 1] == "td-ask" and o[i + 2] == "sh-acts" and o[i + 3] == "sh-way", o
    assert g["rows"][2][2] == "Poor. Cold water; late morning into the afternoon is best\u00a0›" and g["high"].startswith("Poor.") and len(g["links"]) >= 3, (g["rows"], g["high"], g["links"])
    over = [x for x in g["tall"] if x[1] > 2 or x[2] > 0 or x[3] > 0 or x[4]]
    assert len(g["tall"]) > 200 and not over, f"{len(over)} of {len(g['tall'])} rows over two lines, cut off with larger text, or with the arrow alone on a line: {over[:8]}"
# the stocking's rows in the stocked score's table: words that wrap, not points on one line that ran off the phone (map_score.js .fsb td:last-child)
assert ".shell .sh-pop .sh-sec .fsb td:nth-child(2){white-space:normal;text-align:left" in shell
assert '"map_rows.js"' in read("scripts/pages.py") and "docs/creek-card.md" in rows_js
print(f"test_creek_card: ok ({len(ROWS) + len(REST)} lines on the list)")
