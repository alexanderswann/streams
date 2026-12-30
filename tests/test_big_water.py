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
        ("pond", 0, 1, "", "", "d", "", 20),               # ... smaller than any that is ever big water: no
        ("taken", 0, 1, "", "", "v", "", 500),             # below a diversion, no gauge
        ("side", flat(1200), 1, "", "", "s", 800, 0.1),    # an arm of a big river
        ("side small", flat(30), 1, "", "", "s", 60, 0.1), # an arm of a creek
        ("close", flat(230), 0, "", "", "", "", 300),      # an estimate at 0.93 of the line
        ("under", flat(180), 0, "", "", "", "", 300),      # ... at 0.73: no
        ("held", flat(100), 0, "", "", "", "", 400),       # below a dam by the page's own look at the dams
        ("spring", flat(26), 0, "", "", "", "", 0.06),     # a spring's run
        ("lake", flat(900), 0, "", "", "", "", 300)]       # a lake's water (from n0 on)
with tempfile.TemporaryDirectory() as d:
    csv = "sid,l,s,k,x,f,g,q,w,r\n" + "".join(f"{s},{l},0,0,{x},0,{g},{k},{w},{float(r_) * KM if r_ else ''}\n" for s, l, x, g, k, w, r_, _ in rows)
    open(f"{d}/f.b64", "w").write(base64.b64encode(gzip.compress(csv.encode())).decode())
    json.dump(dict(shapes=[[0] * 24], range=[], sq_mi=[], test=dict(gauges=80, within50=70)), open(f"{d}/f.json", "w"))
    run = lambda: t.big_water(f"{d}/f.b64", f"{d}/f.json", np.array([r[0] for r in rows], object), len(rows) - 1, [r[7] * KM for r in rows], {0: "01"}, G,
                              [r[0] == "held" for r in rows])
    out = run()
    json.dump(dict(shapes=[[0] * 24], test=dict(gauges=80, within50=30)), open(f"{d}/f.json", "w"))
    assert run() == [], "a map that shows no flow in cfs says nothing of it"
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
               "dammed no": {2: year}, "taken": {5: year}, "side": {4: year}, "close": {6: year}, "held": {3: year}}, got

js, pages = open(f"{HERE}/../scripts/map_today.js").read(), open(f"{HERE}/../scripts/pages.py").read()
assert "often too deep or too fast to wade, even at its usual flow." in js and 'k < 2 ? " This flow is a rough estimate." : ""' in js
assert "window.TODAY_BIG" in pages and "window.TODAY_BIG" in js, "the list is in the page itself"
# on the card before today's numbers are asked for, while they come, when they don't, where there is no rating, when a sum fails
assert js.count("bigBox(id, p) + `") == 3 and "bigBox(o.id, o.p) + `<button" in js and js.count("bigBox(o.id, o.p)") == 2
# below a dam, the gauge on the same river: a warning and the flow's row, never the sum (its reading isn't in rate())
with tempfile.TemporaryDirectory() as d:
    f = pathlib.Path(d) / "x_flow.csv.gz.b64"
    csv = "sid,g,m\na,01,\nb,01,3\nc,01,12\nd,02,1\ne,01,40\nf,01,2\n"
    f.write_text(base64.b64encode(gzip.compress(csv.encode())).decode())
    rv = t.river_gauges(str(f), list("abcdef"), [True] * 5 + [False], {0: "01"}, [["01"], ["02"]])
assert rv == [["01", "1,1", "3c"]], rv       # (d's gauge isn't on the page, e is too far, f isn't below a dam, a store of water lies above a)
rate = js[js.index("  function rate(i, k, as) {"):js.index("  // the season's flow over the year's typical day")]
assert "riverOf" not in rate and "X.rv" not in rate
assert "Not scored for today: at its usual flow it would be" in js and "mayBeHigh(R) || riverHigh(R)" in js

# the quiet line in all the same places (bigBox() ends in it), in today's box where no wading warning stands
assert ': quietBox(i, p, h); };' in js and "warn.wade || R.mine && quietAt" in js and "o.wade = o.length > before" in js
assert js.count("Look before you wade.") >= 3 and "it runs below a dam, with no gauge." in js and "A side arm: we don't know how much of the water runs here." in js
# one warning, the stronger: high water first, then this, then the rest
w = js[js.index("function warnings(R, p)"):]
assert w.index("if (wade(R))") < w.index("else if (big)") < w.index("else if (mayBeHigh(R))") < w.index("else if (wadeMore(R))") and "big ? 2 : wadeRisk(R)" in w
# the calendar's own air goes into the live sum's water and insects (without it every rating was empty in spring)
assert js.count("C.food(T, t0 === 8000 ? null : wt, tw, h, ") == 2 and js.count("airOf(ws, i, ") == 2
c = open(f"{HERE}/../scripts/map_calendar.js").read()
assert "hatchShift(T, T.water, wt, h, air)" in c and "airPart}" in c
print("ok")
