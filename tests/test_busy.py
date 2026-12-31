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
    const API = "https://api.waterdata.usgs.gov", when = t => "6:50 PM", navigator = {onLine: true}, U = "https://api.waterdata.usgs.gov/a?b", O = "https://api.open-meteo.com/v1/forecast?x", out = {}; const min = u => Math.round(rest(u) / 6e4);
    """ + part + """
    const seq = (u, st, n) => { const r = []; for (let i = 0; i < n; i++) { heard(u, st); r.push(min(u)); T += rest(u) + 1000; } return r; };
    out.busy = seq(U, 429, 5); heard(U, 200); out.after = min(U); out.again = seq(U, 429, 1);
    const anew = () => { waits = {}; disk = {}; };
    anew(); out.fault = seq(U, 503, 6);
    anew(); heard(U, 429); heard(U, 429); heard(U, 429); out.once = min(U); heard(U, 200); out.stays = min(U); out.other = min(O); out.words = noLive();
    waits = {}; out.reload = min(U); T += 9 * 6e4; out.later = min(U);
    anew(); heard(U, 404); out.refused = min(U); heard(U, 429, "120"); out.short = min(U);
    anew(); heard(U, 429, "5400"); out.named = min(U); anew(); heard(U, 429, new Date(T + 45 * 6e4).toUTCString()); out.date = min(U);
    anew(); heard(U, 429, "junk"); out.junk = min(U); anew(); heard(U, 429, "9e9"); out.day = min(U);
    anew(); heard(U, 429); T += 3 * 36e5; heard(U, 429); out.fresh = min(U);
    anew(); heard(U, 429); T -= 9e6; out.clock = min(U); anew(); out.plain = noLive();
    anew(); heard(U, 503); out.down = noLive();
    JSON.stringify(out)"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got == {"busy": [10, 20, 40, 60, 60], "after": 0, "again": [10],      # one good answer ends it
                   "fault": [2, 4, 8, 16, 30, 30],
                   "once": 10, "stays": 10, "other": 0,                            # three refusals of one sending count once; another service isn't held
                   "reload": 10, "later": 1,                                       # the phone keeps it
                   "refused": 0, "short": 10, "named": 90, "date": 45, "junk": 10, "day": 1440,      # a longer time the service names counts, a shorter one doesn't
                   "fresh": 10, "clock": 0,                                                        # a clock set back can't lock the page out
                   "words": "No live reading just now: USGS is busy. Asked again after 6:50 PM. ", "plain": "No live reading just now. ",
                   "down": "No live reading just now: USGS doesn't answer. Asked again after 6:50 PM. "}, got
# no request goes round it: the wait is asked before every fetch, and these are the only two files that ask
assert part.index("if (rest(url)) throw") < part.index("await fetch(") and g.count(" fetch(") == 1 and " fetch(" not in t
assert 'gaugeLive.getJSON(url, null, wait || 20000, "default")' in t
# a missing reading is never good news: where the warning of high water would stand, the card says that it can't say; so does today's flow
assert 'We can\'t say whether the water is high: look before you wade.</div>`' in t and '(missed || navigator.onLine === false) ? unseen() : ""), 0]' in t
assert 'noLive() + " We can\'t say whether the water is high.")' in t and 'W === "USGS" ? noLive() :' in g and t.count("No live reading") == 2 and 'const DAM = "No live reading: the dam sets this water' in t and '"No live readings right now."' in t and "${noLive()} So high or low" not in t and ": noLive()} So high or low water doesn't show." in t
assert "Date.now() - tried < 5 * 60e3) return Promise.resolve(L);" in t       # "Update" tapped again and again
print("ok: busy 10, 20, 40, 60 min; a service's own fault 2 to 30; one wait for the whole page, kept over a reload")
