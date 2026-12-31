"""Land closed to entry (closedwaters.py, a reach's shut) and today's score: such a reach gets no color of today's, no place in the creek
list, and on its card no "How is it today?"; the drive and the land of a waterfall stand after main's own columns in the falls list, so
"closed" and its rule are not lost. Run: python tests/test_today_closed.py"""
import json, os, re, shutil, subprocess, sys
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
page = lambda f: open(f"{S}/{f}", encoding="utf-8").read()
cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]

if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    run = lambda js: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    # the map's color: the live rating times the score, and on closed land none (gray)
    h = page("map3d.html")
    case = run("""let k = ""; const scoreK = () => k, FSV0 = "fs", SSV0 = "ss", calOf = () => 0, troutToday = {half: () => 0, expr: a => ["live", a]}, troutKinds = {cal: (c, w) => c === "n" ? ["kind", w] : null};
    """ + cut(h, "  const todayV = () =>", "  const calV = ") + """
    JSON.stringify(["", "s", "b", "n"].map(x => { k = x; return todayV(); }))""")
    assert all(c[:3] == ["case", ["has", "shut"], -1] and "live" in json.dumps(c[3]) for c in case), case
    assert case[3][3][0] == "kind" and case[0][3][0] == "live", case          # (Native, Bigger: map_kinds.js puts today into their own score)
    # the list: the best open stretch of a creek stands for it, a creek with closed stretches alone isn't there
    m = page("map_list.js")
    got = run("""const P = [{fs: 90, shut: 0}, {fs: 60}, {fs: 80, shut: 1}, {fs: 50}], F = P.map(p => ({properties: p})), LEAST = 15, window = {troutToday: {on: () => true, high: () => false, scored: s => s / 2}},
      troutToday = window.troutToday, ground = () => 0, inside = () => true; let live, sort = "best";
    const C = [{e: "a", r: [{id: 0}, {id: 1}]}, {e: "b", r: [{id: 2}]}, {e: "c", r: [{id: 3}]}];
    """ + cut(m, "  const drive = r =>", "  // ---- the words ----") + """
    JSON.stringify(rank().map(x => [x.c.e, x.r.id, x.s]))""")
    assert got == [["a", 1, 30], ["c", 3, 25]], got

# the card: today's box only where somebody may go in; the closure is the answer to "Can I fish it?", red, over it, and its sentence behind that (map_rows.js:
# tests/test_creek_card.py)
sh = page("map_shell.js")
assert "if (!noWay && window.troutToday && troutToday.ready()" in sh and sh.index('behind.fish.push(...pp.querySelectorAll(":scope > .shut:not(.way)"));') < sh.index('add("fish", R.fish({shut:') < sh.index("troutToday.card(p,")
assert 'if (stop) {' in page("map_rows.js") and page("map_rows.js").index("if (stop) {") < page("map_rows.js").index("land(o.line)") and "away: noWay}" in sh
assert "if (cald && !noWay)" in sh and "land[1] && !noWay" in sh

# the falls list: the drive (12) and the land (13) after what 06_map.py writes (10 closed, 11 its rule), in both kinds of rows
import creekfacts as C
fs = [[0, 0, "Fall", "fall", 9, "l", "Creek", 5, 1, None, 0], [0, 0, "Fall", "fall", 9, "l", "Creek", 5, 1], [0, 0, "Fall", "fall", 9, "l", "Creek", 5, 1, None, None, 3]]
un = [[0, 0, "Possible", "uncheck", 9, "d", "Creek", 5, 1, 3], [0, 0, "Possible", "uncheck", 9, "d", "Creek", 5, 1, 3, 1, 2]]
line = {"type": "LineString", "coordinates": [[0, 0], [0.01, 0.01]]}
X = {"streams": {"features": [{"properties": {"a": 1}, "geometry": line}]}, "fs_list": {"f": fs, "u": un},
     "falls": {"features": [{"properties": {"dr": d}} for d in (30, 40, 50)]}, "unmapped": {"features": [{"properties": {"dr": d}} for d in (60, 70)]}}
C.load = lambda out, b: (None, None)
C.add(X, "")
assert [r[10:13] for r in X["fs_list"]["f"]] == [[0, None, 30], [None, None, 40], [None, 3, 50]], X["fs_list"]["f"]
assert [r[9:13] for r in X["fs_list"]["u"]] == [[3, None, None, 60], [3, 1, 2, 70]] and {len(r) for k in "fu" for r in X["fs_list"][k]} == {14}
if shutil.which("osascript"):       # a map made before that: its two columns are read where they stand, never as "closed"
    old = run("""const O = {D: {tiles: {classes: {drive: 1}}, fs_list: {f: [[0, 0, "Fall", "fall", 9, "l", "Creek", 5, 1, null, 45, "o"]], u: []}}};
    """ + cut(sh, "  const fItems = () =>", "  function fallsFrame()") + """
    fItems(); JSON.stringify(fItems()[0].r.slice(10))""")
    assert old == [None, None, 45, "o"], old
use = set(re.findall(r"o\.r\[(1\d)\]", sh))
assert use == {"10", "11", "12", "13"} and "shut: o.r[10], ru: o.r[11]" in sh and "o.r[12] <= ff.drive" in sh and 'LAND[(o.r[13] || "")[0]]' in sh, use
print("test_today_closed: ok")
