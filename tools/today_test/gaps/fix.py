"""the candidate repairs as text changes to the page's own map_today.js, inside the test browser only (FIX=t1,t6 in the environment)"""
import os
FIX = {
 # T1: a gauge below a dam: the season's part is the calendar's own (none on a tailwater), not the gauge's month against its whole year
 "t1": [("let lyr = by ? (g => usualQ(g, x)[X.D.pc.indexOf(50)] - g.yr)(X.g[X.gi.get(mine ? site : rv[0])]) : lrAt(T, c, X.la[i], x);",
         "const G_ = by ? X.g[X.gi.get(mine ? site : rv[0])] : null; let lyr = by && !G_.reg ? usualQ(G_, x)[X.D.pc.indexOf(50)] - G_.yr : by && tw ? 0 : lrAt(T, c, X.la[i], x);"),
        ("const V = riverOf(R), high = V && wade(V.R) ?", "const V = riverOf(R), high = V && wade(V.R) && (C_ => C_.lin(X.P.high, V.R.ratio) < 0.92 || V.R.rise > 0.15)(K()) ?")],
 # T6: one or two open gauges are enough
 "t6": [("if (rows.length < 3) return null;", "if (rows.length < 1) return null;"), ("live: !!L.f && three[2] <= X.P.reach", "live: !!L.f && three[Math.min(2, three.length - 1)] <= X.P.reach"), ("far: three[2],", "far: three[Math.min(2, three.length - 1)],"),
        ("<= Math.max(30, three[2]) &&", "<= Math.max(30, three[Math.min(2, three.length - 1)]) &&")],
}
def js(t):
    for k in filter(None, os.environ.get("FIX", "").split(",")):
        for a, b in FIX[k]:
            assert t.count(a) == 1, (k, t.count(a), a[:80]); t = t.replace(a, b)
    return t
