"""Stored answers of the live services (USGS's gauges, the weather, other operators' gauges) for every browser check of the maps (the overview,
2026-12-30: our page tests asked USGS so often that it turned this whole connection away, the user's iPhone with it).

The rule: no check asks these services itself. pagecheck.Chrome (deploy.sh's page loads and onemap_check.py) and quiet.py (any Playwright script)
start their browser with ARG, which leads the services' names nowhere, and answer each request from stored_answers.json: real numbers, kept once
(stored_make.py says which and from when), their times moved to now. A request of a kind this file doesn't know is no answer but a failure of the
check (tests/test_stored.py). One look a deploy goes out for real, live_look.py's, so that a changed service is noticed."""
import json
import os
import time
from urllib.parse import parse_qs, urlparse

LIVE = ("usgs.gov", "open-meteo.com", "noaa.gov", "weather.gov", "usace.army.mil")
ARG = "--host-resolver-rules=" + ",".join(f"MAP {w}{h} ~NOTFOUND" for h in LIVE for w in ("", "*."))
PATTERNS = [f"*://{w}{h}/*" for h in LIVE for w in ("", "*.")]
HEAD = {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"}
CODES = {"00060": "q", "00065": "h", "00010": "w"}
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stored_answers.json")
_kept = None


def is_live(url):
    h = (urlparse(url).hostname or "").lower()
    return any(h == x or h.endswith("." + x) for x in LIVE)


def kept():
    global _kept
    if _kept is None:
        with open(FILE, encoding="utf-8") as f:
            _kept = json.load(f)
    return _kept


def _iso(t, day=False):
    return time.strftime("%Y-%m-%d" if day else "%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(t))


def _days(a, b):
    """the days a..b, both in"""
    from datetime import date, timedelta
    a, b = date.fromisoformat(a), date.fromisoformat(b)
    return [(a + timedelta(n)).isoformat() for n in range((b - a).days + 1)]


def answer(url, now=None):
    """The service's answer to this address as the page's code reads it, or None where nothing here knows how to answer it. A gauge that
    isn't kept gets what USGS gives for one with no current reading: no line."""
    now, u = now or time.time(), urlparse(url)
    q, host, K = parse_qs(u.query), u.hostname or "", kept()
    one = lambda k, d="": q.get(k, [d])[0]
    sites = [s.removeprefix("USGS-") for v in q.get("monitoring_location_id", []) for s in v.split(",")]
    G = K["gauges"]
    if host == "api.waterdata.usgs.gov" and u.path.endswith("/latest-continuous/items"):
        F = [{"properties": {"monitoring_location_id": "USGS-" + s, "parameter_code": c, "time": _iso(now - 1500), "value": str(G[s][CODES[c]]),
                             "qualifier": None, "approval_status": "Provisional"}}
             for s in sites if s in G for c in one("parameter_code").split(",") if CODES.get(c) in G[s]]
        return {"type": "FeatureCollection", "features": F, "links": []}
    if host == "api.waterdata.usgs.gov" and u.path.endswith("/daily/items"):
        k = CODES.get(one("parameter_code"))
        F = [{"properties": {"monitoring_location_id": "USGS-" + s, "time": d, "value": str(G[s][k])}}
             for s in sites if k in G.get(s, {}) for d in _days(*one("datetime").split("/"))]
        return {"type": "FeatureCollection", "features": F, "links": []}
    if host == "api.waterdata.usgs.gov" and u.path == "/statistics/v0/observationNormals":
        d = one("start_date")
        F = [{"properties": {"monitoring_location_id": "USGS-" + s, "data": [{"parent_statistic_id": "00003", "values": [
            {"time_of_year": d, "computation": "percentile", "percentiles": ["10", "25", "50", "75", "90"], "values": [str(v) for v in G[s]["p"]],
             "sample_count": 30}, {"time_of_year": d, "computation": "maximum", "value": str(2 * G[s]["p"][4])}]}]}} for s in sites if "p" in G.get(s, {})]
        return {"type": "FeatureCollection", "features": F, "next": None}
    if host in ("api.open-meteo.com", "archive-api.open-meteo.com") and u.path in ("/v1/forecast", "/v1/archive"):
        X, T, V = K["weather"], one("latitude").split(","), one("daily").split(",")
        D = _days(one("start_date"), one("end_date")) if one("start_date") else _days(_iso(now - 864e2 * int(one("past_days", "0")), True),
                                                                                     _iso(now + 864e2 * (int(one("forecast_days", "7")) - 1), True))
        P = X["points"]
        return [{"latitude": float(y), "longitude": float(x), "daily": {"time": D, **{v: [P[i % len(P)].get(v, [20] * X["n"])[n % X["n"]] for n in range(len(D))] for v in V}}}
                for i, (y, x) in enumerate(zip(T, one("longitude").split(",")))]
    if host == "cwms-data.usace.army.mil" and u.path.endswith("/timeseries/recent"):          # (map_today.js corps(): the same gauges in the Corps' form)
        with open(os.path.join(os.path.dirname(FILE), "..", "..", "data", "today", "corps_gauges.csv"), encoding="utf-8") as f:
            of = {r[2]: r[0] for r in (x.rstrip("\n").split(",") for x in f)}
        if not one("office"):
            return None                                          # (the service itself gave no answer to such a request, 2026-12-31)
        return [{"id": n, "dqu": {"cwms-ts-id": n, "unit-id": "cfs", "date-time": int((now - 1800) * 1000), "value": K["gauges"][of[n]]["q"], "quality-code": 3}}
                for n in one("ts-ids", "").split(",") if n in of and (K["gauges"].get(of[n]) or {}).get("q") is not None]
    if host == "cwms-data.usace.army.mil" and u.path.endswith("/timeseries"):
        return {"values": [[int((now - 3600 * n) * 1000), K["cwms"], 0] for n in (3, 2, 1)]}
    if host == "api.water.noaa.gov" and "/gauges/" in u.path:
        v = K["nws"].get(u.path.rsplit("/", 1)[-1])
        return {"status": {"observed": {"validTime": _iso(now - 1800), "primary": -999 if v is None else v, "secondary": -999}}}
    return None
