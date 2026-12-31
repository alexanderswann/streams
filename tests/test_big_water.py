"""The card's words on big water, whose usual flow is itself too much to wade (todaylive.big_water(), map_today.js bigAt()):
who gets them, by what, that nothing takes them off the card, and that a stretch whose flow isn't known says so
(silence must not read as safe)"""
import base64, gzip, json, os, pathlib, sys, tempfile
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import numpy as np
import todaylive as t

line = lambda sq: t.PAR["wade"][1] * sq ** t.PAR["wade"][2]
KM = 2.589988
flat = lambda cfs: int(round(100 * np.log(cfs)))
# a gauge of 500 sq mi, 2,000 cfs all year but 100 cfs in July to October
q = np.zeros((24, len(t.PC)))
q[:] = 100 * (np.log10(2000) - 3)
q[12:20] = 100 * (np.log10(100) - 3)
G = [["01", 38, -79, np.log10(500 * KM), 1, 3.0, q.ravel().astype(int).tolist()]]
#        sid    l           x  g    q  w  river  sq mi  (what it is)
rows = [("own", flat(5), 0, "", "", "", "", 500),          # the gauge is its own
        ("river", flat(900), 0, "", "", "", "", 300),      # an estimate, over the line
        ("small", flat(20), 0, "", "", "", "", 15),        # under it
        ("dammed", 0, 1, "01", 100, "d", "", 500),         # below a dam, with a gauge on the river
        ("dammed far", 0, 1, "01", 40, "d", "", 200),      # ... 2.5 times smaller: 800 cfs, over twice the line
        ("dammed no", 0, 1, "", "", "d", "", 500),         # below a dam, no gauge: not known
        ("pond", 0, 1, "", "", "d", "", 15),               # ... smaller than any that is ever big water: no
        ("taken", 0, 1, "", "", "v", "", 500),             # below a diversion, no gauge
        ("side", flat(1200), 1, "", "", "s", 800, 0.1),    # an arm of a big river
        ("side small", flat(30), 1, "", "", "s", 15, 0.1), # an arm of a creek
        ("close", flat(230), 0, "", "", "", "", 300),      # an estimate at 0.93 of the line
        ("under", flat(180), 0, "", "", "", "", 300),      # ... at 0.73: no
        ("held", flat(100), 0, "", "", "", "", 400),       # below a dam by the page's own look at the dams
        ("spring", flat(26), 0, "", "", "", "", 0.06),     # a spring's run
        ("snow", flat(130), 0, "", "", "", "", 20),        # as much for its size, but no spring's run: snow's melt, a valley's ground water
        ("kept", flat(100), 0, "", "", "", "", 300),       # under the line by the new table; no measurement backs that (keep, keepq)
        ("lake", flat(900), 0, "", "", "", "", 300)]       # a lake's water (from n0 on)
with tempfile.TemporaryDirectory() as d:
    csv = "sid,l,s,k,x,f,g,q,w,r,keep,keepq\n" + "".join(f"{s},{l},0,0,{x},0,{g},{k},{w},{float(r_) * KM if r_ else ''},{'192,768' if s == 'kept' else ','}\n" for s, l, x, g, k, w, r_, _ in rows)
    open(f"{d}/f.b64", "w").write(base64.b64encode(gzip.compress(csv.encode())).decode())
    json.dump(dict(shapes=[[0] * 24], range=[], sq_mi=[], test=dict(gauges=80, within50=70)), open(f"{d}/f.json", "w"))
    run = lambda: t.big_water(f"{d}/f.b64", f"{d}/f.json", np.array([r[0] for r in rows], object), len(rows) - 1, [r[7] * KM for r in rows], {0: "01"}, G,
                              [r[0] == "held" for r in rows])
    out = run()
    json.dump(dict(shapes=[[0] * 24], test=dict(gauges=80, within50=30)), open(f"{d}/f.json", "w"))
    assert run() == [], "a map that shows no flow in cfs and never tested the line says nothing of it"
    big = lambda **k: json.dump(dict(shapes=[[0] * 24], test=dict(gauges=80, within50=30), big=dict(dict(gauges=20, right=95, found=99, near=.9), **k)), open(f"{d}/f.json", "w"))
    big()
    assert run() == out, "its own test of the line is enough, and near is never narrower than NEAR"
    big(near=.7)
    wide = {n for mask, code, ids in run() if code == 6 for n in [rows[int(v)][0] for v in np.cumsum([int(x, 36) for x in ids.split(",")])]}
    assert wide == {"close", "under", "kept"}, wide          # (a map that is estimated too low says "may be" from further down)
    for bad in (dict(right=70), dict(found=80), dict(gauges=5)):
        big(**bad)
        assert run() == [], bad
got = {}
for mask, code, ids in out:
    v = 0
    for s in ids.split(","):
        v += int(s, 36)
        got.setdefault(rows[v][0], {})[code] = mask
year = (1 << 24) - 1
wet = sum(1 << h for h in range(24) if not 12 <= h < 20)
assert line(500) > 100 and 900 > line(300) and 800 > 2 * line(200) and t.NEAR * line(300) < 230 < line(300) and 180 < t.NEAR * line(300)
assert got == {"own": {1: wet}, "river": {0: year}, "dammed": {1: wet, 3: year - wet}, "dammed far": {1: wet, 3: year - wet},
               "dammed no": {2: year}, "taken": {5: year}, "side": {4: year}, "close": {6: year}, "held": {3: year},
               "snow": {0: year}, "kept": {0: 192, 6: 768}}, got

js, pages = open(f"{HERE}/../scripts/map_today.js").read(), open(f"{HERE}/../scripts/pages.py").read()
assert "often too deep or too fast to wade, even at its usual flow." in js and 'k < 2 ? " This flow is a rough estimate." : ""' in js
assert "window.TODAY_BIG" in pages and "window.TODAY_BIG" in js, "the list is in the page itself"
# on the card before today's numbers are asked for, while they come, when they don't, where there is no rating, when a sum fails
# (at the card's head, which is only empty while the box of today's numbers is open)
assert 'return [(bigBox(id, p) || careLine(id, null, p) || clay) + (!l && !asof && (missed || navigator.onLine === false) ? unseen() : ""), 0];' in js and 'const head = full ? ["", red] : headBox(o.id, o.p);' in js
assert 'full = !!box.querySelector(".td-h")' in js and "couldn't be worked out here. Look before you wade." in js
# a map without the list (Jackson before its flow files): by size and by the reach's own gauge, never a milder word on a big river
import shutil, subprocess
if shutil.which("osascript"):
    part = js[js.index("  const ROUGH = [100, 500];"):js.index(", quietAt = (i, h)")] + ";\n" + js[js.index("  const bigWords = "):js.index("  const quietWords = ")]
    # (the words as 06_map.side_text writes them)
    m6 = (pathlib.Path(__file__).resolve().parents[1] / "scripts/06_map.py").read_text()
    assert "beside it: the routing sends the whole" in m6 and "this channel's own drainage is small; " in m6 and "it is scored on the size of {size_}" in m6
    second = ("a second outlet of an unnamed lake: NHD maps the lake's water leaving by this channel too, but the routing sends it all down the lake's main outlet, so this channel's own drainage is "
              "small; it is scored on the size of the creek the main outlet starts (0.26 sq mi), and on NHD's class for this channel, intermittent \u00b7  \u00b7 late-summer greenness 0.68")
    code = "const SECOND = " + json.dumps(second) + ";" + """const window = {}, halfOf = () => 23, place = () => 23, day0 = () => "2026-12-30"; let list = 0, usual = null; const listed = () => list, usualCfs = () => usual; let X = null;
""" + part + """
    const at = (sq, o) => { o = o || {}; usual = o.u == null ? null : o.u; list = o.list || 0; if (o.map) window.TODAY_BIG = []; else delete window.TODAY_BIG;
      X = o.x === 0 ? null : {D: {n0: 10}, own: new Map(o.u == null ? [] : [[o.i || 1, "01"]]), P: {wade: [10.5, 30, 0.37]}, la: [0, 50]};
      return bigAt(o.i || 1, 23, {a: sq / 0.386102, n: o.n, fl: o.fl}, o.m == null ? null : {day: "2026-12-30", mine: {cfs: o.m}}); };
    const arm = (n, map) => { if (map) window.TODAY_BIG = []; else delete window.TODAY_BIG;
      return [`a side channel of the Otter Creek, which drains ${n} sq mi beside it: the routing · x`, SECOND.replace(/\\([\\d.]+ sq mi\\)/, `(${n} sq mi)`)].map(dq => sideArm({dq})); };
    JSON.stringify([[at(5084, {u: 1070, m: 912}), at(600, {u: 20, m: 15}), at(150), at(99), at(150, {u: 60, m: 60}), at(150, {u: 60, m: 400}), at(60, {u: 200, m: 90}), at(150, {x: 0}), at(150, {x: 0, fl: "summer: reservoir"}),
      at(5084, {i: 12}), at(5084, {map: 1}), at(5, {list: 2, map: 1})], arm("1,934"), arm("99.8"), arm("934", 1), sideArm({dq: "estimated from rainfall"}), bigWords(3, 0, {n: "Snake River"}), bigWords(3, 1, {n: "Flat Creek"}), bigWords(2, 0, {})])"""
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got[0] == [3, 3, 3, 0, 0, 3, 3, 3, 0, 0, 0, 2], got[0]
    look = ": how deep it runs isn't known. Look before you wade."
    assert got[1:5] == [["Side arm of a big river" + look, "Second outlet of a lake on a big river" + look], ["", ""], ["", ""], ""], got[1:5]
    assert got[5:] == ["Big river: often too deep or too fast to wade.", "Big creek, and more than usual: often too deep or too fast to wade.",
                       "Big water: often too deep or too fast to wade, even at its usual flow."], got[5:]
# from 300 sq mi on the card is never silent about the water, whatever the calculation and the day's gauge say (the Hoback in
# October, 2026-12-30); a small creek at low water and a lake get no line
if shutil.which("osascript"):
    code = """const halfOf = () => 20, place = () => 20, day0 = () => "2026-10-25"; let usual = 100, X = null; const usualCfs = () => usual;
""" + js[js.index("  const water = p => "):].split("\n")[0] + "\n" + js[js.index("  const WIDE = 300;"):js.index("  function warnings(R, p) {")] + """
    const at = (sq, o) => { o = o || {}; usual = o.u === undefined ? 100 : o.u; X = o.x === 0 ? null : {D: {n0: 10}, own: new Map([[1, "01"]]), P: {wade: [10.5, 30, 0.37], care: 20, run: 1}, la: [0, 50]};
      return careLine(o.i || 1, o.m == null ? null : {mine: {cfs: o.m}}, {a: sq / 0.386102, n: o.n || "Hoback River", fl: o.fl}).replace(/<[^>]*>/g, ""); };
    JSON.stringify([at(563, {u: 184}), at(563, {u: 40}), at(563, {u: 184, m: 20}), at(563, {u: null}), at(563, {x: 0}), at(299, {u: 5}), at(8, {u: 1}), at(563, {i: 12, u: 184}), at(563, {x: 0, fl: "summer: reservoir"}), at(628, {u: 40, n: "Otter Creek"}),
      at(20, {u: 500}), at(0.4, {u: 20})])"""      # (25 cfs a sq mi in the snow's melt: said; a spring's run of 50: not)
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout)
    least, care = "A big river, even when it is low: wade only with care.", "At its usual flow, wade only with care."
    assert got == [care, least, least, least, least, "", "", "", "", least.replace("river", "creek"), care, ""], got
# below a dam, the gauge on the same river: the warning, the flow's row and the sum; not where the river's gauges read apart
with tempfile.TemporaryDirectory() as d:
    f = pathlib.Path(d) / "x_flow.csv.gz.b64"
    csv = "sid,g,m\na,01,\nb,01,3\nc,01,12\nd,02,1\ne,01,40\nf,01,2\n"
    f.write_text(base64.b64encode(gzip.compress(csv.encode())).decode())
    ab = pathlib.Path(d) / "x_flow.json"
    ab.write_text(json.dumps(dict(river=dict(warn=["02"]))))
    rv = t.river_gauges(str(f), str(ab), list("abcdef"), [True] * 5 + [False], {0: "01"}, [["01"], ["02"]])
    wo = t.river_gauges(str(f), str(ab), list("abcdef"), [True] * 5 + [False], {0: "01", 4: "02"}, [["01"], ["02"]])
assert wo == [["01", "1,1", "3c", 0], ["02", "3", "1", 1]], wo
assert rv == [["01", "1,1", "3c", 0]], rv       # (d's gauge isn't on the page, e is too far, f isn't below a dam, a store of water lies above a)
rate = js[js.index("  function rate(i, k, as, alone) {"):js.index("  // the season's flow over the year's typical day")]
assert "const rv = !mine && held && !alone && X.rv ? X.rv.get(i) : null, rg = rv && !rv[2] ? L.own.get(rv[0]) : null" in rate and "riverOf" not in rate
assert rate.count('src !== "usual" && src !== "river"') == 1 and 'if (R.held && (R.src !== "usual" || R.unk) || R.unk) rows.push(["Next", `<span class="cdm">Not known${R.held ? ": the dam sets its water" : ""}.' in js, "no forecast below a dam"
assert "Not scored for today: at its usual flow it would be" in js and "rate(id, 0, null, true)" in js and "mayBeHigh(R) || riverHigh(R)" in js

# the quiet line in all the same places (bigBox() ends in it), in today's box where no wading warning stands
assert ': quietBox(i, p, h); };' in js and 'warn.wade ? "" : R.mine && quietAt' in js and "o.wade = !!ww;" in js
# the season's line is the usual, never "Now", and a day of high water takes its colour; the gauges are looked at without a tap: one
# request for all of them, kept half an hour, given up after five seconds, and said by the same words as after the tap
shell, calj = open(f"{HERE}/../scripts/map_shell.js").read(), open(f"{HERE}/../scripts/map_calendar.js").read()
assert "Now, " not in shell + calj + js and "Now (" not in shell + calj + js and '? "Usual for " : ""}${hName(h)}' in calj
assert 'o.band.className = head[1] ? "sh-now" : o.tone' in js and "parts.splice(top, 0, box.top);" in shell
assert js.count('StreamsLoad.script("today_data.js")') == 1 and js.count("await numbers();") == 3
assert '${high || unk ? "–" : Math.round(R.rating) + "%"}</i>' in js, "the badge says what its number is"
assert "GL = {keep: 30, wait: 5, again: 2}" in js and "if (looking) return looking;" in js and "GL.wait * 1000" in js
assert js.count("waterWarn(R, p") == 3 and "waterWarn(rate(o.id), o.p)" in js
assert js.count("Look before you wade.") >= 3 and "it runs below a dam, with no gauge." in js and "A side arm: we don't know how much of the water runs here." in js
# one warning, the stronger: high water first, then this, then the rest
w = js[js.index("function waterWarn(R, p, glance)"):]
assert w.index("if (vk >= 0)") < w.index("if (!V && wade(R))") < w.index("if (big)") < w.index("if (mayBeHigh(R))") < w.index("const m = wadeMore(R)") and "big ? 2 : wadeRisk(R)" in w
# the calendar's own air goes into the live sum's water and insects (without it every rating was empty in spring)
assert js.count("C.food(T, t0 === 8000 ? null : wt, tw, h, ") == 2 and js.count("airOf(ws, i, ") == 2
c = open(f"{HERE}/../scripts/map_calendar.js").read()
assert "hatchShift(T, T.water, wt, h, air)" in c and "airPart}" in c
print("ok")
