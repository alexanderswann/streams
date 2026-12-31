"""A live service that turns the visitor away is left alone (map_gauges.js getJSON(), for today's numbers in map_today.js too): "busy" (429) 10
minutes, then 20, 40, 60; a fault of its own 2, 4, 8 ... 30; one wait for all requests, over a reload; the card says "No live reading just now".
Run: python tests/test_busy.py"""
import json
import os
import shutil
import subprocess

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
page = lambda f: open(f"{S}/{f}", encoding="utf-8").read()
g, t = page("map_gauges.js"), page("map_today.js")
part = g[g.index("  // ---- asking USGS ----"):g.index("  const chunks = (xs, n) =>")]
if shutil.which("osascript"):
    js = """let T = 1e12, disk = {}; Date.now = () => T; const load = k => JSON.parse(disk[k] || "null"), store = (k, v) => { disk[k] = JSON.stringify(v); return true; };
    const U = "https://api.waterdata.usgs.gov/a?b", O = "https://api.open-meteo.com/v1/forecast?x", out = {}; const min = u => Math.round(rest(u) / 6e4);
    """ + part + """
    const seq = (u, st, n) => { const r = []; for (let i = 0; i < n; i++) { heard(u, st); r.push(min(u)); T += rest(u) + 1000; } return r; };
    out.busy = seq(U, 429, 5); heard(U, 200); out.after = min(U); out.again = seq(U, 429, 1);
    waits = null; disk = {}; out.fault = seq(U, 503, 6);
    waits = null; disk = {}; heard(U, 429); heard(U, 429); heard(U, 429); out.once = min(U); heard(U, 200); out.stays = min(U); out.other = min(O);
    waits = null; out.reload = min(U); T += 9 * 6e4; out.later = min(U);
    waits = null; disk = {}; heard(U, 404); out.refused = min(U); heard(U, 429, "120"); out.own = min(U);
    waits = null; disk = {}; heard(U, 429); T += 3 * 36e5; heard(U, 429); out.fresh = min(U);
    waits = null; disk = {}; heard(U, 429); T -= 9e6; out.clock = min(U);
    JSON.stringify(out)"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got == {"busy": [10, 20, 40, 60, 60], "after": 0, "again": [10],      # one good answer ends it
                   "fault": [2, 4, 8, 16, 30, 30],
                   "once": 10, "stays": 10, "other": 0,                            # three refusals of one sending count once; another service isn't held
                   "reload": 10, "later": 1,                                       # the phone keeps it
                   "refused": 0, "own": 2, "fresh": 10, "clock": 0}, got           # a clock set back can't lock the page out for good
# no request goes round it: the wait is asked before every fetch, and these are the only two files that ask
assert part.index("if (rest(url)) throw") < part.index("await fetch(") and g.count(" fetch(") == 1 and " fetch(" not in t
assert 'gaugeLive.getJSON(url, null, wait || 20000, "default")' in t
assert t.count("No live reading just now") == 1 and t.count("noLive()") == 3 and "No live reading just now: ${W} is busy" in g
assert "Date.now() - tried < 5 * 60e3) return Promise.resolve(L);" in t       # "Update" tapped again and again
print("ok: busy 10, 20, 40, 60 min; a service's own fault 2 to 30; one wait for the whole page, kept over a reload")
