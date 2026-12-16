"""Downloads that fail fast, and the last good copy when one fails (2026-11-22).

Two network drops on 2026-11-22 (the Mac moved between Wi-Fi and a phone hotspot and back) stalled and failed a
12-map rebuild: 11_context.py waited 90 minutes in one ArcGIS query on connections whose address had gone (its page
size shrank to one feature and never grew back), 47 minutes on another connection, and stopped an area on
"iNaturalist failed". Every download in the pipeline goes through here:

  get(url, ...), post(url, ...), request(method, url, ...)
      requests.get / .post / .request, one attempt (the caller's loop retries; fetch() below is a loop), with
      - CONNECT s to connect (TLS handshake included) and the caller's read timeout between bytes;
      - a hard limit on the whole attempt, CONNECT + LIMIT_X x the read timeout (or limit=): a DNS lookup that never
        returns, a stuck handshake or a server trickling bytes is cut as well. With stream=True it covers the answer's
        head; the body is read by the caller, with the read timeout between bytes;
      - a breaker: a host that failed HOST_FAILS requests in a row without answering (no connection, reset, timed
        out, cut at the hard limit), or NET_FAILS such requests in a row to any hosts, counts as unreachable for
        COOL_OFF s. (A server that times out three times in a row isn't answering, whatever the reason; a page too
        big for a server comes back as an error answer, which doesn't count.) A request to it
        raises NetworkDown at once, and so does wait(), the pause between a caller's tries. NetworkDown is a
        RuntimeError, not a requests error: the callers' retry loops (which catch requests' errors) end there and the
        step goes on to its last good copy. After COOL_OFF s one request may try again. Any answer (any HTTP status)
        clears the host.
  fetch(method, url, tries=3, pause=..., ok=...)  a few tries of request() until ok(response); FetchError (a
      RuntimeError) when none gives a usable answer
  last_good(name, fetch, what, also=())    fetch()'s result (anything JSON can hold), kept as the last good copy in
      data/raw/<area>/_shared/netcache/<name>.json.gz. When fetch() fails (no network, a server that answers
      nonsense): that copy, a dated NOTE in the log, and asof(what) gives its date. The error again when there is none.
      `also`: names the copy was kept under before (tried in turn when `name` has none).
  keep_old(path, fetch, what)     the same for a download kept as a file of its own (a week or a month): fetch()
      rewrites `path`; when it fails the earlier file stays, with the NOTE.
An empty answer (a box with no closed roads, no named stream) is an answer: it is kept like any other, since without
a copy the step can't run offline. A partial answer, or an error page, is not.
  asof(*what)                     ' (as of Nov 21)' when any of those sources came from a last good copy in this step,
      else '': for the source wording the map shows (closures' source, fire perimeters' source, trout records' label).
  usgs_key(url)                   {"X-Api-Key": key} for a request to the USGS Water Data APIs, else {}: the key from
      USGS_API_KEY or, when that's unset, the private file ~/.config/usgs/api_key (2026-11-24)
  fcc_auth(url)                   {"username", "hash_value"} for a request to the FCC's Public Data API, else {}: the
      user's FCC username and API token from FCC_BDC_USERNAME / FCC_BDC_TOKEN or the private file ~/.config/fcc/bdc_api

A copy is used whatever its age: a rebuild on day-old closures with a dated note is better than no map. With the
network up nothing here changes what a step makes (the same requests, the same answers); only the copies are written.

robots.txt (2026-12-15): every request through request(), get(), post(), fetch() and urlretrieve() is checked first
against its host's robots.txt (RFC 9309: the group for this project's agent token or else "*", the longest matching
Allow/Disallow, "*" and "$" in patterns, a tie allows). A disallowed URL raises RobotsDisallowed (a RuntimeError, so a
step goes on to its last good copy) and is never sent. robots.txt is fetched once a day per host and kept in
~/.cache/fishing-robots/; a 4xx answer means no rules; a 5xx answer, or no answer and no kept copy, means everything is
disallowed until it answers (RFC 9309 2.3.1). There is no switch to turn this off. The exception is API_TERMS: official
public data APIs used within their own published terms (the user, 2026-12-15, academic use).

Switches (environment), for tests:
  NET_FAIL=1         every request fails at once, as with no network; NET_FAIL=<regex>: only the URLs it matches
  NET_LOG=1          one line per request: method, host and path, the answer or the error, seconds
GDAL's own downloads (/vsicurl/ in lakelidar.py) get the same connect timeout, a stall limit and three tries through
its GDAL_HTTP_* settings, set here unless already set. NET_FAIL doesn't reach them: a test that should cut them too
sets GDAL_HTTP_PROXY=http://127.0.0.1:9 (a closed port).
"""
import os, re, sys, json, gzip, time, hashlib, threading, datetime as dt
from urllib.parse import urlsplit
import requests

CONNECT = 15         # s to connect, TLS handshake included: a dead address or route doesn't answer in 15 s
LIMIT_X = 2          # an attempt's hard limit: CONNECT + LIMIT_X x its read timeout
HOST_FAILS = 3       # unanswered requests in a row that take a host out for COOL_OFF s
NET_FAILS = 5        # ... and to any hosts, that take the whole network out
COOL_OFF = 120

for _k, _v in (("GDAL_HTTP_CONNECTTIMEOUT", str(CONNECT)), ("GDAL_HTTP_LOW_SPEED_TIME", "120"),
               ("GDAL_HTTP_LOW_SPEED_LIMIT", "1"), ("GDAL_HTTP_MAX_RETRY", "3"), ("GDAL_HTTP_RETRY_DELAY", "10")):
    os.environ.setdefault(_k, _v)


class NetworkDown(RuntimeError):
    """The host, or the network, didn't answer the last few requests: not tried again now."""


class FetchError(RuntimeError):
    """No usable answer after a fetch()'s tries."""


class HardTimeout(requests.exceptions.Timeout):
    """An attempt that ran past its hard limit."""


class RobotsDisallowed(RuntimeError):
    """The host's robots.txt doesn't allow this URL for this project: not sent."""


AGENT = "la-stream-analysis"                 # the product token of UA below, matched against robots.txt groups
ROBOTS_DIR = os.path.expanduser("~/.cache/fishing-robots")
ROBOTS_DAY = 86400
_robots = {}                                 # "scheme://host" -> (fetched at, rules or None for "disallow all")

# Official public data APIs whose owners publish them for scripted use, with their own terms (keys, rate limits, user
# agent rules), but whose robots.txt (written for crawlers) disallows the API paths. The user, 2026-12-15: "this is all
# for academic use keep going". These are used within their published terms instead of robots.txt; every other host
# follows robots.txt. A site that refuses Claude's agents by name, or that has refused this address (overpass-api.de
# answered "permanently banned" on 2026-12-10), is never added here: OSM comes from local extracts instead.
API_TERMS = {
    "api.waterdata.usgs.gov": "https://api.waterdata.usgs.gov/docs/ (API key; USGS information policies)",
    "api.inaturalist.org": "https://api.inaturalist.org/v1/docs/ (about 1 request a second, 10,000 a day)",
    "query.wikidata.org": "https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual (query limits, user agent)",
    "irma.nps.gov": "https://irma.nps.gov/DataStore/ (NPS public DataStore; 1 s between requests)",
    "cdec.water.ca.gov": "https://water.ca.gov/Conditions-of-Use",
    "data.usbr.gov": "https://data.usbr.gov/ (Reclamation RISE, public domain)",
}


def _robots_parse(text):
    """robots.txt -> [(allow, pattern)] for AGENT's group, or "*"'s when none names AGENT (RFC 9309 2.2)."""
    groups, agents, rules, last_rule = [], [], [], False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if last_rule:
                groups.append((agents, rules))
                agents, rules, last_rule = [], [], False
            agents.append(v.lower())
        elif k in ("allow", "disallow"):
            last_rule = True
            if v:
                rules.append((k == "allow", v))
    if agents:
        groups.append((agents, rules))
    mine = [r for a, rs in groups for r in rs if any(x != "*" and x in AGENT for x in a)]
    if any(any(x != "*" and x in AGENT for x in a) for a, _ in groups):
        return mine
    return [r for a, rs in groups for r in rs if "*" in a]


def _robots_match(pattern, path):
    rx = "".join(".*" if ch == "*" else ("$" if ch == "$" and i == len(pattern) - 1 else re.escape(ch))
                 for i, ch in enumerate(pattern))
    return re.match(rx, path) is not None


def _robots_allows(rules, path):
    best = None                              # (length, allow)
    for allow, pat in rules:
        if _robots_match(pat, path):
            n = len(pat)
            if best is None or n > best[0] or (n == best[0] and allow):
                best = (n, allow)
    return True if best is None else best[1]


def _robots_rules(base):
    """The rules for `base` ("https://host"): from memory, the day's kept copy, or robots.txt itself."""
    now = time.time()
    got = _robots.get(base)
    if got and now - got[0] < ROBOTS_DAY:
        return got[1]
    path = os.path.join(ROBOTS_DIR, re.sub(r"[^A-Za-z0-9.-]", "_", base) + ".json")
    kept = None
    try:
        with open(path) as f:
            kept = json.load(f)
        if now - kept["at"] < ROBOTS_DAY:
            _robots[base] = (kept["at"], kept["rules"])
            return kept["rules"]
    except (OSError, ValueError, KeyError):
        pass
    host = _host(base)
    try:
        r = requests.get(base + "/robots.txt", headers=UA, timeout=(CONNECT, 30), allow_redirects=True)
        if 400 <= r.status_code < 500:
            rules = []                       # "unavailable": no rules (RFC 9309 2.3.1.3)
        elif r.status_code >= 500:
            rules = None                     # "unreachable": disallow all (2.3.1.4)
        else:
            rules = _robots_parse(r.text[:500_000])
        _answered(host)
    except requests.RequestException:
        if kept:                             # an older copy is better than guessing
            return kept["rules"]
        _failed(host)
        raise NetworkDown(f"{host}: robots.txt didn't answer, so nothing is sent there")
    _robots[base] = (now, rules)
    try:
        os.makedirs(ROBOTS_DIR, exist_ok=True)
        with open(path + ".tmp", "w") as f:
            json.dump({"at": now, "rules": rules}, f)
        os.replace(path + ".tmp", path)
    except OSError:
        pass
    return rules


def robots_check(url):
    """Raise RobotsDisallowed unless the host's robots.txt allows `url` (http and https only)."""
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or u.path == "/robots.txt" or u.hostname in API_TERMS:
        return
    rules = _robots_rules(f"{u.scheme}://{u.netloc}")
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    if rules is None or not _robots_allows(rules, path):
        raise RobotsDisallowed(f"{u.netloc}{u.path[:80]}: robots.txt disallows it; not sent "
                               f"({'robots.txt answers with a server error' if rules is None else 'a Disallow rule'})")


_lock = threading.Lock()
_fails, _down = {}, {}             # host -> unanswered requests in a row; host -> out until (time.time())
_net = {"fails": 0, "until": 0.0}
_stale = {}                        # what -> the date of the last good copy used in this step


def _host(url):
    return urlsplit(url).netloc or url[:40]


def _out(host):
    """Why `host` isn't tried now (it, or the whole network, is in its cool-off), or None."""
    now = time.time()
    with _lock:
        if now < _down.get(host, 0):
            return f"{host} didn't answer {_fails.get(host, 0)} requests in a row; not tried again before " \
                   f"{dt.datetime.fromtimestamp(_down[host]):%H:%M:%S}"
        if now < _net["until"]:
            return f"the network didn't answer {_net['fails']} requests in a row; {host} not tried again before " \
                   f"{dt.datetime.fromtimestamp(_net['until']):%H:%M:%S}"
    return None


def _failed(host):
    with _lock:
        _fails[host] = _fails.get(host, 0) + 1
        _net["fails"] += 1
        if _fails[host] >= HOST_FAILS:
            _down[host] = time.time() + COOL_OFF
        if _net["fails"] >= NET_FAILS:
            _net["until"] = time.time() + COOL_OFF


def _answered(host):
    with _lock:
        _fails[host] = 0
        _down.pop(host, None)
        _net["fails"], _net["until"] = 0, 0.0


def _forced(url):
    f = os.environ.get("NET_FAIL", "")
    return bool(f) and (f == "1" or re.search(f, url) is not None)


def _timeouts(timeout):
    """(connect, read) from a caller's timeout: one number was both, now the connect part is CONNECT at most."""
    if timeout is None:
        return CONNECT, 120.0
    c, r = timeout if isinstance(timeout, tuple) else (timeout, timeout)
    return min(c or CONNECT, CONNECT), r


def _log(method, url, what, t0):
    if os.environ.get("NET_LOG"):
        u = urlsplit(url)
        print(f"net {method} {u.netloc}{u.path[-60:]} -> {what} {time.time() - t0:.1f}s", flush=True)


def request(method, url, limit=None, **kw):
    """One attempt of requests.request(method, url, **kw) within its time limits (see the module's docstring).
    Raises requests' errors as requests does (HardTimeout is a requests Timeout), or NetworkDown."""
    host = _host(url)
    why = _out(host)
    if why:
        raise NetworkDown(why)
    c, r = _timeouts(kw.pop("timeout", None))
    kw["timeout"] = (c, r)
    limit = limit or c + LIMIT_X * r
    t0 = time.time()
    if _forced(url):
        _failed(host)
        _log(method, url, "NET_FAIL", t0)
        raise requests.ConnectionError(f"NET_FAIL: {host} not tried")
    robots_check(url)
    box = {}

    def run():
        try:
            box["r"] = requests.request(method, url, **kw)
        except BaseException as e:     # noqa: BLE001 (handed back to the caller's thread)
            box["e"] = e
    t = threading.Thread(target=run, name=f"netfetch {host}", daemon=True)
    t.start()
    t.join(limit)
    try:
        if t.is_alive():               # left to finish or time out on its own; nothing reads its answer
            raise HardTimeout(f"{host}: no complete answer within {limit:.0f} s")
        if "e" in box:
            raise box["e"]
    except requests.RequestException as e:
        if isinstance(e, (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError)):
            _failed(host)              # no answer: no connection, reset, timed out, cut short
        _log(method, url, type(e).__name__, t0)
        raise
    _answered(host)
    _log(method, url, box["r"].status_code, t0)
    return box["r"]


def get(url, **kw):
    return request("GET", url, **kw)


def post(url, **kw):
    return request("POST", url, **kw)


def wait(seconds, url=None):
    """The pause between a caller's tries; NetworkDown at once instead when the host (or the network) is out. With
    NET_FAIL=1 (a test with no network: every request fails at once, nothing is tried) there is nothing to wait for:
    the same tries, failures and NetworkDown as ever, in the same order, without the pauses (20-40 s a step offline)."""
    why = _out(_host(url)) if url else None
    if why is None and time.time() < _net["until"]:
        why = f"the network didn't answer {_net['fails']} requests in a row"
    if why:
        raise NetworkDown(why)
    if os.environ.get("NET_FAIL", "") == "1":
        return
    time.sleep(seconds)


def fetch(method, url, tries=3, pause=(5, 15, 30), ok=None, **kw):
    """request() until ok(response) (default: an HTTP success) or `tries` attempts, with the pauses between them.
    A server over its request limit (HTTP 429) is waited out as long as it asks (Retry-After, 10 min at most), twice
    at most, outside the tries. FetchError when no attempt gives a usable answer; NetworkDown when the host is out."""
    ok = ok or (lambda r: r.ok)
    last, waits, n = None, 0, 0
    while n < tries:
        try:
            r = request(method, url, **kw)
            if r.status_code == 429 and waits < 2:
                s = r.headers.get("Retry-After", "")
                s = min(int(s) if s.isdigit() else 600, 600)
                rate_wait(s + 5, url)
                waits += 1
                continue
            try:
                if ok(r):
                    return r
            except ValueError:                 # an answer that isn't what was asked for (JSON that doesn't parse)
                pass
            last = f"HTTP {r.status_code}: {r.text[:120]!r}"
        except requests.RequestException as e:
            last = f"{type(e).__name__}: {str(e)[:160]}"
        n += 1
        if n < tries:
            wait(pause[min(n - 1, len(pause) - 1)] if isinstance(pause, (tuple, list)) else pause, url)
    raise FetchError(f"no usable answer from {_host(url)} after {tries} tries ({last})")


OVERPASS = ("https://overpass-api.de/api/interpreter",)   # .fr dropped 2026-12-15: "only available to white-listed usages"
UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}
_REFUSED = {}          # mirror url -> why, for mirrors that refuse this address for good (see overpass())


def overpass(q, tries=14, read=None):
    """The elements of an Overpass query, from the two public mirrors in turn (the kumi mirror stopped answering in
    Nov 2026). A busy mirror (502 / 429 / 504 under load; each allows about two queries at once per address, so ranges
    running side by side queue up) is waited for, longer each time (30 s, up to 2 min: ~25 min over 14 tries); one that
    doesn't answer at all is passed over after 5 s. An answer whose "remark" carries a runtime error (the query timed
    out or ran out of memory: its elements are only part of the result, audit finding 10, 2026-11-22) is no answer.
    The read timeout is the query's own [timeout:] plus a minute. RuntimeError("Overpass failed") after `tries`;
    NetworkDown when the network is out."""
    if read is None:
        m = re.search(r"\[timeout:(\d+)\]", q)
        read = int(m.group(1)) + 60 if m else 900
    # A mirror that refuses this address for good (2026-12-10: overpass-api.de answers "Your queries are permanently
    # banned", overpass.openstreetmap.fr 403 "only available to white-listed usages") is never retried: each retry
    # cost up to ~40 min a call, and the callers keep their last good copy. Both refusing, or OVERPASS_OFF=1: fail at
    # once. The lasting fix is local OSM extracts instead of the public Overpass servers.
    if os.environ.get("OVERPASS_OFF", "") == "1":
        raise RuntimeError("Overpass failed: OVERPASS_OFF=1")
    for attempt in range(tries):
        live = [u for u in OVERPASS if u not in _REFUSED]
        if not live:
            raise RuntimeError("Overpass failed: every public mirror refuses this address (" +
                               "; ".join(f"{_host(u)}: {w}" for u, w in _REFUSED.items()) + ")")
        url, answered = live[attempt % len(live)], False
        try:
            r = request("POST", url, data={"data": q}, timeout=(20, read), headers=UA)
            answered = True
            body = (r.text or "")[:400].lower()
            if r.status_code == 403 or "permanently banned" in body or "white-listed" in body:
                _REFUSED[url] = f"HTTP {r.status_code}: {' '.join(r.text.split())[:120]}"
                print(f"NOTE Overpass ({_host(url)}) refuses this address for good, not tried again this run: "
                      f"{_REFUSED[url]}", flush=True)
                continue
            if r.ok:
                js = r.json()
                if "elements" in js and "error" not in str(js.get("remark", "")).lower():
                    return js["elements"]
                print(f"Overpass ({_host(url)}): {' '.join(str(js.get('remark', 'no elements')).split())[:160]}",
                      flush=True)
        except NetworkDown:            # this mirror is out; the other one may not be
            pass
        except (requests.RequestException, ValueError):
            pass
        if attempt < tries - 1:
            wait(min(30 * (attempt + 1), 120) if answered else 5)
    raise RuntimeError("Overpass failed")


def urlretrieve(url, path, read=120, limit=3600):
    """urllib.request.urlretrieve (PRISM's FTP server) within a read timeout and a hard limit, for one attempt."""
    import urllib.request
    host = _host(url)
    why = _out(host)
    if why:
        raise NetworkDown(why)
    if _forced(url):
        _failed(host)
        raise OSError(f"NET_FAIL: {host} not tried")
    robots_check(url)
    box = {}

    def run():
        try:
            with urllib.request.urlopen(url, timeout=read) as src, open(path, "wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            box["ok"] = True
        except BaseException as e:     # noqa: BLE001
            box["e"] = e
    t = threading.Thread(target=run, name=f"netfetch {host}", daemon=True)
    t.start()
    t.join(limit)
    if t.is_alive() or "e" in box:
        _failed(host)
        raise box.get("e") or OSError(f"{host}: download not complete within {limit} s")
    _answered(host)


# ---- the USGS Water Data API key ----
USGS_HOST = "api.waterdata.usgs.gov"
_usgs = {}


def usgs_key(url):
    """{"X-Api-Key": key} for a request to the USGS Water Data APIs (https, that host only: a "next" link that led
    anywhere else gets {}), else {}. Without a key those APIs count requests by connection, shared with anything else
    on it (a rebuild waited an hour on that limit on 2026-11-24); a free key from https://api.waterdata.usgs.gov/signup/
    gets 1,000 an hour of its own (its X-RateLimit-Limit on 2026-11-24). The key is USGS_API_KEY, or when that's unset
    or empty the private file ~/.config/usgs/api_key (USGS_API_KEY_FILE names another), read once per process: a shell
    started before the key was stored sends it as well. No key, no header (the requests go as before). The key is never
    printed: one that isn't a single word of letters, digits, - and _ (two lines, a stray quote) is left out, with a
    NOTE that doesn't show it."""
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname != USGS_HOST:
        return {}
    if "key" not in _usgs:
        k, src = os.environ.get("USGS_API_KEY", "").strip(), "USGS_API_KEY"
        if not k:
            src = os.path.expanduser(os.environ.get("USGS_API_KEY_FILE") or "~/.config/usgs/api_key")
            try:
                with open(src, encoding="utf-8", errors="replace") as f:
                    k = f.read().strip()
            except OSError:                    # no file: no key
                k = ""
        if k and not re.fullmatch(r"[A-Za-z0-9_-]+", k):
            note(f"the USGS API key in {src} isn't a single word of letters and digits: requests go without a key")
            k = ""
        _usgs["key"] = k
    return {"X-Api-Key": _usgs["key"]} if _usgs["key"] else {}


# ---- the FCC National Broadband Map's Public Data API: a username and an API token ----
FCC_HOSTS = ("bdc.fcc.gov", "broadbandmap.fcc.gov")
_fcc = {}


def fcc_auth(url):
    """{"username": ..., "hash_value": token} for a request to the FCC's Public Data API (https, one of FCC_HOSTS, a
    path under /api/public/), else {}. The FCC's website turns away programs (an "Access Denied" page to anything that
    isn't a browser); its API is the FCC's way for them, and it answers only a user of an FCC account with a token made
    in the National Broadband Map (its "Manage API Access"; the FCC's terms are agreed there). They are
    FCC_BDC_USERNAME and FCC_BDC_TOKEN, or when those are unset the private file ~/.config/fcc/bdc_api (FCC_BDC_FILE
    names another), two lines "username=..." and "token=...", read once per process (a value written in <> or quotes,
    as a template shows it, is read without them). Never printed: a username or token that doesn't look like one
    (spaces, a second line run in) is left out, with a NOTE that doesn't show it."""
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname not in FCC_HOSTS or not u.path.startswith("/api/public/"):
        return {}
    if "auth" not in _fcc:
        def bare(v):
            v = v.strip()
            while len(v) >= 2 and (v[0], v[-1]) in (("<", ">"), ('"', '"'), ("'", "'")):
                v = v[1:-1].strip()
            return v
        who = {"username": bare(os.environ.get("FCC_BDC_USERNAME", "")),
               "token": bare(os.environ.get("FCC_BDC_TOKEN", ""))}
        src = "FCC_BDC_USERNAME / FCC_BDC_TOKEN"
        if not (who["username"] and who["token"]):
            src = os.path.expanduser(os.environ.get("FCC_BDC_FILE") or "~/.config/fcc/bdc_api")
            who = {"username": "", "token": ""}
            try:
                with open(src, encoding="utf-8", errors="replace") as f:
                    for line in f:
                        k, sep, v = line.partition("=")
                        if sep and k.strip().lower() in who:
                            who[k.strip().lower()] = bare(v)
            except OSError:                    # no file: no token
                pass
        ok = (re.fullmatch(r"[^\s\"'<>\\]{1,254}", who["username"] or "") and
              re.fullmatch(r"[A-Za-z0-9+/=_.-]{16,256}", who["token"] or ""))
        if (who["username"] or who["token"]) and not ok:
            note(f"the FCC username or API token in {src} doesn't look like one: requests go without them")
        _fcc["auth"] = {"username": who["username"], "hash_value": who["token"]} if ok else {}
    return dict(_fcc["auth"])


# ---- the last good copies ----
def _area():
    return os.environ.get("AREA", "la")


def _dir():
    from config import SHARED
    d = f"{SHARED}/netcache"
    os.makedirs(d, exist_ok=True)
    return d


_LEGACY = {}      # key -> the name the same request had before 2026-12-01 (see key())


def _even(x):
    """Floats to 10 significant digits, in lists, tuples and dicts too: a box reprojected on another machine (the
    Linux build machine, tools/worker/) can differ from the Mac's in a last digit, and its copies must keep one name."""
    if isinstance(x, float):
        return float(f"{x:.10g}")
    if isinstance(x, (list, tuple)):
        return [_even(v) for v in x]
    if isinstance(x, dict):
        return {k: _even(v) for k, v in x.items()}
    return x


def key(*parts):
    """A short stable name for a request's identity (url, query, box ...), the same on every machine: floats count to
    10 significant digits (2026-12-01; a degree's tenth digit is under 0.4 in). The name the request had before, from
    the full floats, stays readable: last_good() reads a copy kept under it (the Mac's saved copies, and baselines)."""
    k = hashlib.sha1(json.dumps(_even(list(parts)), sort_keys=True, default=str).encode()).hexdigest()[:12]
    old = hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:12]
    if old != k:
        _LEGACY[k] = old
    return k


def note(msg):
    """A dated NOTE line in the step's log (the drivers append every step's output to data/<stage>_<area>.log)."""
    print(f"NOTE {_area()} {dt.datetime.now():%Y-%m-%d %H:%M}: {msg}", flush=True)


def _short(e):
    return f"{type(e).__name__}: {' '.join(str(e).split())[:160]}"


def _mark(what, when):
    _stale[what] = min(when, _stale.get(what, when))


class Partial:
    """What a fetch returns when a part of its answer is missing (a request in it was refused): last_good() hands it
    on, as the step always used it, but never keeps it as the last good copy."""
    def __init__(self, data, why):
        self.data, self.why = data, why


class RateLimited(RuntimeError):
    """A server asked to wait longer than RATE_WAIT_MAX s, and a last good copy is at hand: that copy, now."""


RATE_WAIT_MAX = 120      # s: a longer wait a server asks for (HTTP 429, Retry-After) isn't waited out when there is a copy
_copy_at_hand = []       # for each last_good() / keep_old() under way: whether its copy exists


def rate_wait(seconds, url):
    """The wait a server over its request limit asks for (HTTP 429). On 2026-11-22 the USGS Water Data API asked for 35
    minutes, then 8 more: a rebuild would stall there. A wait over RATE_WAIT_MAX s is not waited out when the fetch has
    a last good copy (RateLimited, which last_good() / keep_old() turn into that copy); without one it is."""
    if seconds > RATE_WAIT_MAX and _copy_at_hand and _copy_at_hand[-1]:
        raise RateLimited(f"{_host(url)} asks to wait {seconds / 60:.0f} min (over its request limit)")
    print(f"{_host(url)} is rate limiting: waiting {seconds // 60 + 1:.0f} min", flush=True)
    time.sleep(seconds)


def fresh_copy(name, days):
    """The last good copy of `name` when it was fetched within `days` days, else None: for slow sources (the counties'
    parcel rolls, 11d_parcels.py) that a rebuild needn't fetch again each time."""
    try:
        with gzip.open(f"{_dir()}/{name}.json.gz", "rt") as f:
            old = json.load(f)
        if dt.datetime.now() - dt.datetime.fromisoformat(old["fetched"]) <= dt.timedelta(days=days):
            return old["data"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def last_good(name, fetch, what, also=()):
    """fetch()'s result, saved as `name`'s last good copy; when fetch() fails, that copy (see the module's docstring),
    or else the first there of the copies under the older names `also`. A Partial answer is used and not saved."""
    path = f"{_dir()}/{name}.json.gz"
    also = list(also) + [name.replace(k, o) for k, o in _LEGACY.items() if k in name]     # its pre-2026-12-01 name
    olds = [path] + [f"{_dir()}/{a}.json.gz" for a in also]
    _copy_at_hand.append(any(os.path.exists(p) for p in olds))
    try:
        data = fetch()
        if isinstance(data, Partial):
            note(f"{what}: part of the answer is missing ({data.why}); used, but not kept as the last good copy")
            return data.data
    except Exception as e:             # noqa: BLE001 (any network or server failure)
        old = None
        for p in olds:
            if not os.path.exists(p):
                continue
            try:
                with gzip.open(p, "rt") as f:
                    old = json.load(f)
                break
            except (OSError, ValueError) as e2:
                note(f"the last good copy of {what} can't be read ({_short(e2)})")
        if old is None:
            note(f"{what} not fetched ({_short(e)}) and there is no earlier copy")
            raise
        when = dt.datetime.fromisoformat(old["fetched"])
        _mark(what, when)
        note(f"{what} not fetched ({_short(e)}); using the last good copy, of {when:%Y-%m-%d %H:%M}")
        return old["data"]
    finally:
        _copy_at_hand.pop()
    tmp = f"{path}.{os.getpid()}.tmp"
    try:                               # (a copy that can't be written never stops the step that fetched it)
        with gzip.open(tmp, "wt", compresslevel=3) as f:
            json.dump({"fetched": dt.datetime.now().isoformat(timespec="seconds"), "what": what, "data": data}, f)
        os.replace(tmp, path)
    except (TypeError, ValueError, OSError) as e:
        note(f"the last good copy of {what} was not written ({_short(e)})")
        try:
            os.remove(tmp)
        except OSError:
            pass
    return data


def keep_old(path, fetch, what):
    """fetch() (which rewrites the file `path`, or each of a list of paths); when it fails and the earlier files are
    all there, they stay."""
    paths = [path] if isinstance(path, str) else list(path)
    _copy_at_hand.append(all(os.path.exists(p) for p in paths))
    try:
        return fetch()
    except Exception as e:             # noqa: BLE001
        if not all(os.path.exists(p) for p in paths):
            note(f"{what} not fetched ({_short(e)}) and there is no earlier copy")
            raise
        when = dt.datetime.fromtimestamp(min(os.path.getmtime(p) for p in paths))
        _mark(what, when)
        note(f"{what} not refreshed ({_short(e)}); using the copy of {when:%Y-%m-%d %H:%M}")
        return None
    finally:
        _copy_at_hand.pop()


def stale(*what):
    """The date of the oldest last good copy used in this step among `what` (all sources when none given), or None."""
    days = [d for w, d in _stale.items() if not what or w in what]
    return min(days) if days else None


def stale_names():
    """The sources read from a last good copy so far in this step."""
    return set(_stale)


def when(*what):
    """'Nov 21' (with the year when it isn't this year's) when any of `what` came from a last good copy in this step,
    the oldest such copy's day; else ''."""
    d = stale(*what) if what else None
    if d is None:
        return ""
    return f"{d:%b} {d.day}" + (f", {d.year}" if d.year != dt.date.today().year else "")


def asof(*what):
    """' (as of Nov 21)' when any of `what` came from a last good copy in this step, else ''."""
    w = when(*what)
    return f" (as of {w})" if w else ""


def tag(df, col, *what):
    """df with asof(*what) added to its text column `col`, when any of `what` came from a last good copy in this
    step; otherwise (or with no rows) df itself, untouched."""
    a = asof(*what)
    if not a or not len(df):
        return df
    return df.assign(**{col: (df[col].fillna("").astype(str) + a).str.strip()})
