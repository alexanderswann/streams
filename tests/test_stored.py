"""tools/test_site/stored.py: no check of ours asks USGS, the weather service or Open-Meteo (the overview, 2026-12-30: our page tests had USGS turn this
whole connection away). Every request the pages make has a stored answer in the service's own form; one of a kind nobody stored fails the check; every
browser a check starts is cut off from these services; one look a deploy is live. python tests/test_stored.py"""
import base64
import glob
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "..", "tools")
sys.path.insert(0, os.path.join(T, "test_site"))
import pagecheck  # noqa: E402
import stored  # noqa: E402

NOW = time.mktime((2027, 6, 10, 12, 0, 0, 0, 0, 0))
USGS = "https://api.waterdata.usgs.gov"
K = stored.kept()
Q = [s for s, g in K["gauges"].items() if "q" in g and "p" in g][:3]
W = [s for s, g in K["gauges"].items() if "w" in g][:2]
ids = lambda S: ",".join("USGS-" + s for s in S)


def day(n):
    return time.strftime("%Y-%m-%d", time.gmtime(NOW + 86400 * n))


# the addresses the pages ask (map_today.js, map_gauges.js), each with what the page reads from the answer
a = stored.answer(f"{USGS}/ogcapi/v1/collections/latest-continuous/items?f=json&monitoring_location_id={ids(Q + ['99999999'])}&parameter_code=00060%2C00065%2C00010%2C00011&limit=1000", NOW)
got = {(p["monitoring_location_id"], p["parameter_code"]): p for p in (f["properties"] for f in a["features"])}
assert {k[0] for k in got} == {"USGS-" + s for s in Q}, "a gauge nobody stored has no line, as at USGS"
for s in Q:
    p = got["USGS-" + s, "00060"]
    assert float(p["value"]) == K["gauges"][s]["q"] and p["time"].startswith(day(0)) and p["qualifier"] is None
a = stored.answer(f"{USGS}/ogcapi/v0/collections/daily/items?f=json&parameter_code=00060&statistic_id=00003&monitoring_location_id={ids(Q)}&datetime={day(-2)}/{day(0)}", NOW)
assert sorted(f["properties"]["time"] for f in a["features"][:3]) == [day(-2), day(-1), day(0)] and len(a["features"]) == 9
assert not stored.answer(f"{USGS}/ogcapi/v0/collections/daily/items?parameter_code=00010&monitoring_location_id={ids(Q)}&datetime={day(-2)}/{day(-1)}", NOW)["features"] or set(Q) & set(W)
a = stored.answer(f"{USGS}/statistics/v0/observationNormals?monitoring_location_id=USGS-{Q[0]}&monitoring_location_id=USGS-{Q[1]}&parameter_code=00060&start_date=06-10&end_date=06-10", NOW)
v = a["features"][1]["properties"]["data"][0]["values"][0]
assert len(a["features"]) == 2 and v["time_of_year"] == "06-10" and [float(x) for x in v["values"]] == K["gauges"][Q[1]]["p"] == sorted(K["gauges"][Q[1]]["p"])
for more, n, d0 in (("past_days=10&forecast_days=7", 17, day(-10)), (f"start_date={day(-10)}&end_date={day(6)}", 17, day(-10))):
    a = stored.answer(f"https://{'archive-api' if 'start' in more else 'api'}.open-meteo.com/v1/{'archive' if 'start' in more else 'forecast'}?latitude=43.9,44.1,44.2&longitude=-73.3,-73.1,-72.9&daily=temperature_2m_mean,rain_sum,"
                      f"precipitation_probability_max&{more}", NOW)
    assert len(a) == 3 and a[0]["daily"]["time"][0] == d0 and all(len(x["daily"][k]) == n for x in a for k in ("time", "temperature_2m_mean", "rain_sum", "precipitation_probability_max")), a[0]
s = next(iter(K["nws"]))
assert stored.answer(f"https://api.water.noaa.gov/nwps/v1/gauges/{s}", NOW)["status"]["observed"]["primary"] == K["nws"][s]
assert len(stored.answer("https://cwms-data.usace.army.mil/cwms-data/timeseries?name=x&office=NWW", NOW)["values"]) == 3

# what the live services are, and what isn't one
for u in (f"{USGS}/ogcapi/v9/collections/new/items", "https://waterservices.usgs.gov/nwis/iv/?sites=1", "https://api.weather.gov/points/1,2", "https://forecast.weather.gov/x"):
    assert stored.is_live(u) and stored.answer(u, NOW) is None, u
for u in ("https://server.arcgisonline.com/x", "https://basemap.nationalmap.gov/x", "http://127.0.0.1:1/usgs.gov", "https://notusgs.gov/x", "https://alexanderswann.github.io/streams-test/"):
    assert not stored.is_live(u), u
for h in stored.LIVE:
    assert f"MAP {h} ~NOTFOUND" in stored.ARG and f"MAP *.{h} ~NOTFOUND" in stored.ARG and f"*://*.{h}/*" in stored.PATTERNS

# every live host the page's code names is one of them (a new service needs a stored answer first)
code = "\n".join(open(f, encoding="utf-8").read() for f in [f"{HERE}/../scripts/map_today.js", f"{HERE}/../scripts/map_gauges.js"])
for u in re.findall(r"= \"(https://[^\"]+)\"", code):
    assert stored.is_live(u), f"{u}: a service the checks would ask for real"


# the browser's side: a request that comes to paused() is answered, one nobody stored is refused and kept as the check's error
class Fake(pagecheck.Chrome):
    def __init__(self, live=False):
        self.live, self.given, self.unknown, self.away, self.sent, self.n, self.w = live, [], [], set(), [], 0, os.open(os.devnull, os.O_WRONLY)

    def call(self, method, params=None, session=None, timeout=30):
        self.sent.append((method, params))

    def send(self, method, params=None, session=None):
        super().send(method, params, session)
        self.sent.append((method, params))


ask = lambda u, s="S": {"method": "Fetch.requestPaused", "sessionId": s, "params": {"requestId": "1", "request": {"url": u}}}
c = Fake()
c.quiet("S")
assert c.sent[-1][0] == "Fetch.enable" and len(c.sent[-1][1]["patterns"]) == 2 * len(stored.LIVE)
good = f"{USGS}/ogcapi/v1/collections/latest-continuous/items?monitoring_location_id={ids(Q)}&parameter_code=00060"
c.paused(ask(good))
m, p = c.sent[-1]
assert m == "Fetch.fulfillRequest" and len(json.loads(base64.b64decode(p["body"]))["features"]) == 3 and c.given == [good] and not c.unknown
c.paused(ask(f"{USGS}/something/new"))
assert c.sent[-1][0] == "Fetch.failRequest" and c.unknown == [f"{USGS}/something/new"]
c.send("Network.emulateNetworkConditions", {"offline": True}, "S")            # no connection: no answer from here either
c.paused(ask(good))
assert c.sent[-1][1]["errorReason"] == "InternetDisconnected" and len(c.given) == 1
c.send("Network.emulateNetworkConditions", {"offline": False}, "S")
c.paused(ask(good))
assert len(c.given) == 2
src = open(f"{T}/test_site/pagecheck.py").read()
assert "[] if live else [stored.ARG]" in src and "for u in c.unknown], [], set()" in src, "a page's unknown live request is the page check's error"
assert "not c.unknown)" in open(f"{T}/test_site/onemap_check.py").read()
live = Fake(live=True)
live.quiet("S")
assert not live.sent

# every browser a tool or a test starts is cut off; only live_look.py's is not, and deploy.sh starts it once
for f in glob.glob(f"{T}/**/*.py", recursive=True) + glob.glob(f"{HERE}/*.py"):
    s, n = open(f, encoding="utf-8").read(), os.path.basename(f)
    if n == "test_stored.py":
        continue
    starts = [m.start() for m in re.finditer(r"chromium\.launch\(|\"--remote-debugging-p", s)]
    assert all("stored.ARG" in s[i:i + 700] for i in starts), f"{n}: a browser that could ask the live services (add stored.ARG)"
    assert n == "live_look.py" or not re.search(r"live ?= ?True", s), f"{n}: live"
d = open(f"{T}/test_site/deploy.sh").read()
assert len(re.findall(r"^\s*\$PY \$S/live_look\.py", d, re.M)) == 1 and d.index("live_look.py") > d.index("6. pushed")
print(f"ok: {len(K['gauges'])} gauges stored; every request of the pages answered, nothing live asked")
