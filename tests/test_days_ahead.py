"""The flow over the next days: a map whose gauges go on otherwise than the common sum has its own nine numbers (data/today/days_ahead.json, tools/today_test/days_ahead.py), by one rule
for all maps. Run: python tests/test_days_ahead.py"""
import json, os, shutil, subprocess, sys, tempfile
import numpy as np, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ.setdefault("AREA", "lexington_va")
sys.path[:0] = [f"{R}/scripts", f"{R}/tools/today_test"]
import todaylive as t, days_ahead as d
STEP = t.PAR["step"]

# ---- which numbers a map gets
F = json.load(open(f"{R}/data/today/days_ahead.json"))
own = lambda m: t.own_step(f"{R}/data/today/{m}.json")
assert own("jackson") == {"step": d.SAME} and own("central_vt") == own("lexington_va") == {}, "Jackson as today, Vermont and Virginia the common sum"
for m, o in F.items():
    assert len(o["step"]) == 9 and np.isfinite(o["step"]).all() and o["kind"] in d.KINDS[1:], m
    assert all(a < b for a, b in zip(o["miss"], o["miss_common"])), m
    assert own(m) == ({"step": o["step"]} if o.get("confirmed") and not o.get("open") else {}), m
assert {m for m, o in F.items() if o.get("exception")} == {"jackson"} == set(d.EXCEPTION), "a limit missed is written down, never taken for met"
assert t.own_step("/nowhere/x.json") == {}
with tempfile.TemporaryDirectory() as q:
    json.dump({"a": {"step": d.SAME, "open": 1, "confirmed": "x"}, "b": {"step": d.SAME, "confirmed": "x"}, "d": {"step": d.SAME}}, open(f"{q}/days_ahead.json", "w"))
    assert t.own_step(f"{q}/a.json") == {} and t.own_step(f"{q}/b.json") == {"step": d.SAME} and t.own_step(f"{q}/c.json") == {} and t.own_step(f"{q}/d.json") == {}
src = open(f"{R}/scripts/todaylive.py", encoding="utf-8").read()
assert "par=dict(PAR, **own_step(temp_file)," in src and '"days_ahead.json"))) if os.path.exists(p)]' in src, "written into the page's data, and made again when the file changes"
# (rivers of the flow model's blind test in Jackson, unopened on Dec 31, 2026)
S = pd.read_csv(f"{R}/tools/today_test/days_ahead_sites.csv", dtype=str)
assert not set(S.site_no) & {"13011500", "13014500", "13015000", "13018000", "13018350", "13019438", "13019500", "13051000", "13051500"}


# ---- the rule, on made rivers: one that keeps its flow, one that runs down by the common sum
def rivers(go, n=9, seed=5):
    g, X = np.random.default_rng(seed), []
    days = pd.date_range("2019-10-01", "2024-09-30")
    for s in range(n):
        rain = np.where(g.random(len(days)) < 0.3, g.gamma(0.7, 0.5, len(days)), 0).clip(0, 3)
        warm = ((days.month >= 6) & (days.month < 10)).astype(float)
        r = np.zeros(len(days))
        for i in range(1, len(days)):
            r[i] = go(r[i - 1], rain[i], rain[i - 1], warm[i - 1]) + g.normal(0, 0.02)
        e = dict(s=str(s), d=days, warm=warm)
        for k in range(4):
            e.update({f"{a}{k}": pd.Series(v).shift(-k).values for a, v in (("r", r), ("p", rain), ("l", 0 * r), ("z", np.clip(2.7 * r, -3, 3)))})
        X.append(pd.DataFrame(e).dropna())
    return pd.concat(X, ignore_index=True)


common = lambda r, p1, p0, w: (d.terms("own", *(np.array([v]) for v in (r, p1, p0, w))) @ np.array(STEP))[0]
a = d.judge(rivers(lambda r, p1, p0, w: 0.995 * r), t.PAR)
b = d.judge(rivers(common), t.PAR)
c = d.judge(rivers(lambda r, p1, p0, w: 0.9 * r + 0.3 * p1 - 0.03, n=9), t.PAR)
assert a["pick"] == "same" and a["step"] == d.SAME and not a["open"], a
assert b["pick"] == "common" and b["step"] == STEP, b
assert c["pick"] == "own" and abs(c["step"][0] - 0.9) < 0.02 and abs(c["step"][2] - 0.3) < 0.02, c
few = d.judge(rivers(lambda r, p1, p0, w: 0.9 * r + 0.3 * p1 - 0.03, n=4), t.PAR)
assert set(few["miss"]) == {"common", "same"}, "numbers of its own only from eight gauges on"

# ---- the page works it out as the tool does
if shutil.which("osascript"):
    js = open(f"{R}/scripts/map_today.js", encoding="utf-8").read()
    f = js[js.index("  function ahead(r, w, k, warm) {"):]
    f = f[:f.index("\n  }\n") + 5]
    x = rivers(common, n=1).iloc[200:230].reset_index(drop=True)
    for step in (STEP, d.SAME, F["feather_yuba"]["step"]):
        rows = x[["r0", "p0", "p1", "p2", "p3", "warm"]].values.tolist()
        code = f"const X = {{P: {{step: {json.dumps(step)}}}}}, L = {{d0: 0}};\n{f}\nJSON.stringify({json.dumps(rows)}.map(q => [1, 2, 3].map(k => ahead(q[0], {{r: q.slice(1, 5)}}, k, q[5]))))"
        got = np.array(json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60, check=True).stdout))
        assert np.abs(got - d.ahead(step, x)).max() < 1e-9, step
    assert np.abs(d.ahead(d.SAME, x) - x[["r0"]].values).max() == 0
    # ... and the card claims no forecast of the flow where there is none
    n = next(q for q in js.split("\n") if q.startswith("  const nextNote ="))
    say = lambda step: subprocess.run(["osascript", "-l", "JavaScript", "-e", f"const X = {{P: {{step: {json.dumps(step)}}}}};\n{n}\nnextNote()"], capture_output=True, text=True, timeout=60, check=True).stdout.strip()
    assert say(STEP) == say(F["feather_yuba"]["step"]) == "From the forecast: rough."
    assert say(d.SAME).startswith("The flow is taken as it is today") and say([1.0] + [0.0] * 8) == say(d.SAME)
    assert '<div class="cdm">${nextNote()}</div>' in js
print("ok")
