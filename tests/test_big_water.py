"""The card's words on big water, whose usual flow is itself too much to wade (todaylive.big_water(), map_today.js bigAt()):
who gets them, by what, and that nothing takes them off the card"""
import base64, gzip, json, os, sys, tempfile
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
#        sid    l           x  g    q      sq mi  (what it is)
rows = [("own", flat(5), 0, "", "", 500),         # the gauge is its own
        ("river", flat(900), 0, "", "", 300),     # an estimate, over the line
        ("small", flat(20), 0, "", "", 15),       # under it
        ("dammed", 0, 1, "01", 100, 500),         # below a dam, with a gauge on the river
        ("dammed far", 0, 1, "01", 40, 200),      # ... 2.5 times smaller: 800 cfs, over twice the line
        ("dammed no", 0, 1, "", "", 500),         # below a dam, no gauge: nothing said
        ("side", flat(1200), 1, "", "", 0.1),     # a side channel: no figure
        ("spring", flat(26), 0, "", "", 0.06),    # a spring's run
        ("lake", flat(900), 0, "", "", 300)]      # a lake's water (from n0 on)
with tempfile.TemporaryDirectory() as d:
    csv = "sid,l,s,k,x,f,g,q\n" + "".join(f"{s},{l},0,0,{x},0,{g},{k}\n" for s, l, x, g, k, _ in rows)
    open(f"{d}/f.b64", "w").write(base64.b64encode(gzip.compress(csv.encode())).decode())
    json.dump(dict(shapes=[[0] * 24], range=[], sq_mi=[], test=dict(gauges=80, within50=70)), open(f"{d}/f.json", "w"))
    run = lambda: t.big_water(f"{d}/f.b64", f"{d}/f.json", np.array([r[0] for r in rows], object), len(rows) - 1, [r[5] * KM for r in rows], {0: "01"}, G)
    out = run()
    json.dump(dict(shapes=[[0] * 24], test=dict(gauges=80, within50=30)), open(f"{d}/f.json", "w"))
    assert run() == [], "a map that shows no flow in cfs says nothing of it"
got = {}
for mask, sure, ids in out:
    v = 0
    for s in ids.split(","):
        v += int(s, 36)
        got[rows[v][0]] = (mask, sure)
year, wet = (1 << 24) - 1, sum(1 << h for h in range(24) if not 12 <= h < 20)
assert line(500) > 100 and 900 > line(300) and 800 > 2 * line(200)
assert got == {"own": (wet, 1), "river": (year, 0), "dammed": (wet, 1), "dammed far": (wet, 1)}, got

js, pages = open(f"{HERE}/../scripts/map_today.js").read(), open(f"{HERE}/../scripts/pages.py").read()
assert "often too deep or too fast to wade, even at its usual flow." in js and 'k < 2 ? " This flow is a rough estimate." : ""' in js
assert "window.TODAY_BIG" in pages and "window.TODAY_BIG" in js, "the list is in the page itself"
# on the card before today's numbers are asked for, while they come, when they don't, where there is no rating, when a sum fails
assert js.count("bigBox(id) + `") == 3 and "bigBox(o.id) + `<button" in js and js.count("bigBox(o.id)") == 2
# one warning, the stronger: high water first, then this, then the rest
w = js[js.index("function warnings(R)"):]
assert w.index("if (wade(R))") < w.index("else if (big)") < w.index("else if (mayBeHigh(R))") < w.index("else if (wadeMore(R))") and "big ? 2 : wadeRisk(R)" in w
# the calendar's own air goes into the live sum's water and insects (without it every rating was empty in spring)
assert js.count("C.food(T, t0 === 8000 ? null : wt, tw, h, ") == 2 and js.count("airOf(ws, i, ") == 2
c = open(f"{HERE}/../scripts/map_calendar.js").read()
assert "hatchShift(T, T.water, wt, h, air)" in c and "airPart}" in c
print("ok")
