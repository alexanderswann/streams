"""the candidate repairs as text changes to the page's own map_today.js, inside the test browser only (FIX=t1,t6 in the environment)"""
import os
FIX = {
 # T1: a gauge below a dam: the season's part is the calendar's own (none on a tailwater), not the gauge's month against its whole year
 "t1": [("let lyr = by ? (g => usualQ(g, x)[X.D.pc.indexOf(50)] - g.yr)(X.g[X.gi.get(mine ? site : rv[0])]) : lrAt(T, c, X.la[i], x);",
         "const G_ = by ? X.g[X.gi.get(mine ? site : rv[0])] : null; let lyr = by && !G_.reg ? usualQ(G_, x)[X.D.pc.indexOf(50)] - G_.yr : by && tw ? 0 : lrAt(T, c, X.la[i], x);"),
        ("const V = riverOf(R), high = V && wade(V.R) ?", "const V = riverOf(R), high = V && wade(V.R) && (C_ => C_.lin(X.P.high, V.R.ratio) < 0.92 || V.R.rise > 0.15)(K()) ?")],
 # T1, second variant: as t1, and the wading words keep the old measure (hw: the gauge's month against its own whole year)
 "t1b": [("let lyr = by ? (g => usualQ(g, x)[X.D.pc.indexOf(50)] - g.yr)(X.g[X.gi.get(mine ? site : rv[0])]) : lrAt(T, c, X.la[i], x);",
          "const G_ = by ? X.g[X.gi.get(mine ? site : rv[0])] : null, own_ = G_ ? usualQ(G_, x)[X.D.pc.indexOf(50)] - G_.yr : null; let lyr = by && !G_.reg ? own_ : by && tw ? 0 : lrAt(T, c, X.la[i], x);"),
         ("const sQ = low * hi;", "const sQ = low * hi, hw = own_ === null ? hi : Math.min(hi, C.lin(P.big, 10 ** (r + own_)));"), ("low, hi, sL, sun: sf,", "low, hi, hw, sL, sun: sf,"),
         ("const wade = R => R.hi < 0.92 ||", "const wade = R => R.hw < 0.92 ||"),
         ('V.R.hi < 0.6 ? "Very high water"', 'V.R.hw < 0.6 ? "Very high water"'), ('return [1, `${R.hi < 0.6 ? "Very high" : "High"} water${glance ? " today" : ""}${k ?', 'return [1, `${R.hw < 0.6 ? "Very high" : "High"} water${glance ? " today" : ""}${k ?'),
         ("const V = riverOf(R), high = V && wade(V.R) ?", "const V = riverOf(R), high = V && wade(V.R) && (C_ => C_.lin(X.P.high, V.R.ratio) < 0.92 || V.R.rise > 0.15)(K()) ?")],
 # T6: one or two open gauges are enough
 "t6": [("if (rows.length < 3) return null;", "if (rows.length < 1) return null;"), ("live: !!L.f && three[2] <= X.P.reach", "live: !!L.f && three[Math.min(2, three.length - 1)] <= X.P.reach"), ("far: three[2],", "far: three[Math.min(2, three.length - 1)],"),
        ("<= Math.max(30, three[2]) &&", "<= Math.max(30, three[Math.min(2, three.length - 1)]) &&")],
 # T2: a dam sets the water here, its gauge is on the list and sent nothing: no number, no colour (R.lost)
 "t2": [("let z = by ? by.z : src", "const lost = held && src === \"usual\" && !alone && !(rv && rv[2]) && !!(site || rv); let z = by ? by.z : src"), ("return {i, k, kind, damp,", "return {i, k, lost, kind, damp,"),
        ("{td: v / 100, tr: u > 0 ? v / u : 1}", "{td: R.lost ? 0 : v / 100, tr: R.lost ? 0 : u > 0 ? v / u : 1}"), ("return R ? Math.min(100, score * R.rating / 100) : null; };", "return R ? R.lost ? 0 : Math.min(100, score * R.rating / 100) : null; };")],
 # T3: a side arm has its river's standing (ARMS: {arm: river stretch}, out/arms_<map>.json)
 "t3": [("if (!t0 || !L) return null;\n    const day = plus(L.S.day, k)", "if (!t0 || !L) return null;\n    const ar = window.__ARMS && __ARMS[i] != null ? __ARMS[i] : i;\n    const day = plus(L.S.day, k)"),
        ("const c = X.cell[i], N = near(c, X.la[i]), w = weather(c)", "const c = X.cell[i], N = near(X.cell[ar], X.la[ar]), w = weather(c)"),
        ("site = X.own.get(i), mine = site && L.own.get(site);\n    const at =", "site = X.own.get(ar), mine = site && L.own.get(site);\n    const at ="), ("held = !!(f & 4);\n", "held = !!(X.f[ar] % 8 & 4);\n"),
        ("X.rv ? X.rv.get(i) : null, rg =", "X.rv ? X.rv.get(ar) : null, rg ="), (": lrAt(T, c, X.la[i], x);", ": lrAt(T, X.cell[ar], X.la[ar], x);")],
}
def js(t):
    for k in filter(None, os.environ.get("FIX", "").split(",")):
        for a, b in FIX[k]:
            assert t.count(a) == 1, (k, t.count(a), a[:80]); t = t.replace(a, b)
    return t
