"""Where nothing is known of today, nothing looks like today (the overview, 2026-12-30: with its gauge silent the Jackson River below Gathright Dam was blue, as at its
usual flow, while the dam let out 16 times that). Below a dam without a reading: no colour, no number, no place in the list, the same words everywhere; a river the last
reading showed high, and no newer one came: the same. An ordinary creek keeps its usual score, and the map, the list and the card say that it is the usual one.
Run: python tests/test_not_known_today.py. (With the pages: tools/today_test/gaps/none.py takes every gauge away in turn.)"""
import json, math, os, re, shutil, subprocess, sys
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
page = lambda f: open(f"{S}/{f}", encoding="utf-8").read()
cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
t, h, m = page("map_today.js"), page("map3d.html"), page("map_list.js")

# the words stand once, and the overview's own
assert t.count('const DAM = "No live reading: the dam sets this water, we don\'t know how much there is today.";') == 1
# the card: a dash and no score, neither as a badge nor in words; no share of the usual by a doubtful spring; no days ahead
card = cut(t, "  function html(p, id, stocked) {", "  // ---- the day's gauges before anything is tapped")
assert '${high || unk ? "–" :' in card and '${unk ? "not known" :' in card and "${unk ? unk : plain ?" in card and "high = V && !R.unk && highNow(V.R)" in card
assert card.index("${unk ? unk :") < card.index("At its usual flow it would be".replace("At", "at")) and "A && !R.unk &&" in t
assert "Every creek reads as usual" not in t and "its flow is about usual" not in t

if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    run = lambda js: json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    # the sum: what is not known (rate()'s own line)
    line = re.search(r"const unk = (.*?);\n", t).group(1)
    got = run("""const f = (alone, held, src, by, kept, hw, rise, pc) => { const L = {S: {kept}}; return %s; };
      JSON.stringify([f(0, 1, "usual", null, 0, 1, 0, 50), f(0, 0, "usual", null, 0, 1, 0, 50), f(0, 1, "river", {}, 0, 0.5, 0, 90), f(0, 1, "river", {}, 1, 0.5, 0, 90), f(0, 1, "river", {}, 1, 1, 0, 50),
        f(0, 0, "here", {}, 1, 1, 0.2, 70), f(0, 0, "near", null, 1, 0.5, 0, 90), f(1, 1, "usual", null, 0, 1, 0, 50)])""" % line)
    assert got == [1, 0, 0, 2, 0, 2, 0, 0], got
    # the map says it itself, always in sight; the list and the card use the same sentences
    words = cut(t, "  const DAM = ", "  // (among the notes under the search bar")
    got = run("""let on = 1, state = "", asof = null, applied = 1, L = null; const part = () => "late December", day0 = () => 0, clock = () => "10:15 AM", flows = S => Object.keys(S.flow).length > 0;
      """ + words + """
      const say = (l, st) => { L = l; state = st || ""; applied = l ? l.S.t : 0; return note(); }, S = (flow, k) => ({t: 5, flow, kept: k}), o = [];
      o.push(say({S: S({}), f: null}), say({S: S({a: 1}), f: null}), say({S: S({a: 1}), f: [1]}), say({S: S({a: 1}, 1), f: [1]}), say(null, "busy"), say(null, "failed")); on = 0; o.push(say({S: S({}), f: null}));
      JSON.stringify(o)""")
    assert got[0] == "No live readings right now. These are the usual scores for late December, not today's.", got
    assert got[1].startswith("Too few live readings right now. ") and got[1].endswith("these are the usual scores for late December, not today's."), got
    assert got[2] == "" and got[3] == "No new readings since 10:15 AM: the scores are from then." and "usual scores for late December, not today's" in got[4] and "no creek has a score" in got[5] and got[6] == "", got
    # the colours: -1 for a stretch that is not known, for its zoomed-out line too, and for everything while nothing is loaded
    ex = cut(t, "  // (-1: nothing is known of today there)", "  // a reach's score today for the creek list")
    got = run("""let X = null, L = null; const window = {};
      """ + ex + """
      const o = [expr("s", "n"), none()]; X = {D: {lo: {k: ["o", "d"], v: [["2|A", [3, 4]], ["1|B", [9]]]}}}; o.push(expr("s", "n"), JSON.stringify(small()));
      L = {none: new Set([9])}; o.push(JSON.stringify(small())); L = {none: new Set()}; o.push(JSON.stringify(small())); JSON.stringify(o)""")
    assert got[0] == -1 and got[1] is True and got[2][2][1] == ["==", ["feature-state", "td"], -1] and got[2][2][2] == -1 and got[2][2][-2] == -1, got
    assert '["2|A","1|B"]' in got[3] and '["1|B"]' in got[4] and "2|A" not in got[4] and got[5] == "false", got
    assert '["concat","",["to-string",["get","o"]],"|",["to-string",["get","d"]]]' in got[3], got
    # ... on a map whose tiles name each such line's gauges in a field of their own: by that field, and by all it carries only what the groups don't hold
    got = run("""let X = {D: {lo: {k: ["o", "d"], v: [["2|A", [3, 4]], ["1|B", [9, 12]]]}}}, L = null; const window = {MAP3D: {tiles: {lod: ["3,1", "9"]}}};
      """ + ex + """
      const o = [small()]; L = {none: new Set([4])}; o.push(small()); L = {none: new Set([9])}; o.push(small()); L = {none: new Set([12])}; o.push(small()); L = {none: new Set()}; o.push(small()); JSON.stringify(o)""")
    w = lambda *q: ["in", ["number", ["get", "w"], 0], ["literal", list(q)]]
    assert got[0][0] == "any" and got[0][1] == w(1, 2) and got[0][2][2] == ["literal", ["1|B"]], got[0]      # nothing in yet: both groups, and 12, which no group holds
    assert got[1] == w(1) and got[2] == w(2) and got[3][2] == ["literal", ["1|B"]] and got[4] is False, got
    # the list: no place for a stretch that is not known; the creek's next stretch stands for it, if it has one; the others are counted
    got = run("""const F = [{fs: 90}, {fs: 60}, {fs: 80}, {fs: 50}].map(p => ({properties: p})), LEAST = 15, window = {troutToday: {on: () => true, scored: (s, i) => i === 0 || i === 2 ? -1 : s / 2}},
      troutToday = window.troutToday, ground = () => 0, inside = () => true; let live, blank, sort = "best";
      const C = [{e: "a", r: [{id: 0}, {id: 1}]}, {e: "b", r: [{id: 2}]}, {e: "c", r: [{id: 3}]}];
      """ + cut(m, "  const drive = r =>", "  // the creeks a filter lets some stretch of through") + """
      JSON.stringify([rank().map(x => [x.c.e, x.r.id, x.s]), [...blank].map(c => c.e)])""")
    assert got == [[["a", 1, 30], ["c", 3, 25]], ["b"]], got
    # a kept answer: a reading over par.old hours is no reading
    ln = cut(t, "for (const s in o.flow)", " S = Object.assign(o, {kept: 1});")
    got = run("""const X = {P: {old: 36}}, n = Date.now(), o = {flow: {a: [1, n - 35 * 36e5], b: [1, n - 37 * 36e5]}}; """ + ln + """; JSON.stringify(Object.keys(o.flow))""")
    assert got == ["a"], got
# the numbers' look on the map: dots of their own, only while Today is on, and never over "closed to the public" or a score under 15 anyway
assert 'id: "streams-none"' in h and 'cal && calH === "t" ? ["case", noneV(),' in h and 'noneV = () => ["all", ["!", ["has", "shut"]], [">=", SV(), LOW]' in h and 'set("streams-none", k);' in h
# before today's numbers are in, the water below dams has none
assert t.index("dams(); done();") < t.index("await load(); if (on")

# the zoomed-out lines: the same characters as the tiles' own (tiles.py)
try:
    import tiles, todaylive, troutcal
except SystemExit:
    print("not known today: ok (the zoomed-out lines not checked: no settings of the area here)"); sys.exit(0)
keep, troutcal.calendar = troutcal.calendar, lambda p, cal: [{"score": p["cal"]}] * 24
try:
    F = [dict(d="A", o=2, fs=80, a=2, cal=50), dict(d="A", o=2, fs=81, a=2, cal=50), dict(d="B", fs=80, a=9000, cal=50), dict(d="B", fs=30, a=1, cal=100), dict(d="C", fs=80, a=1, cal=50)]
    got = todaylive.small_lines(F, 4, {}, [1, 1, 1, 0, 1])       # (the third has its own line at every zoom; the fourth no dam; the fifth lies in a lake)
finally:
    troutcal.calendar = keep
ch, n = tiles.lo_props({"fs": 80, "hm": tiles.ALPHA[40] * 24}), len(got["k"])
want = "|".join({"d": "A", "o": "2", "fs": str(ch["fs"]), "hm": ch["hm"]}.get(k, "") for k in got["k"])
assert got["v"] == [[want, [0, 1]]] and set(got["k"]) == set(tiles.LO_KEYS) - {"cd"}, got
assert 'tp["hm"] = "".join(ALPHA[max(0, min(100, int(math.floor((p.get("fs") or 0) * h["score"] / 100 + 0.5))))] for h in c)' in page("tiles.py")
print("not known today: ok")
