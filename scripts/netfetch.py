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

Hosts that refuse Claude (2026-12-16): a request whose host's robots.txt has a group naming Claude-User, ClaudeBot,
Claude-Web or anthropic-ai that disallows the path raises Refused before anything is asked of it (a redirect into such
a path too). The "*" group never blocks (the user, 2026-12-15). Each host's robots.txt is read once a day at most and
kept with its date (data/raw/_national/robots/); one that can't be read (a 5xx, a timeout) lets the request go, with a
NOTE. GDAL's own downloads (/vsicurl/) don't pass here.

Switches (environment), for tests:
  NET_FAIL=1         every request fails at once, as with no network; NET_FAIL=<regex>: only the URLs it matches
  NET_LOG=1          one line per request: method, host and path, the answer or the error, seconds
GDAL's own downloads (/vsicurl/ in lakelidar.py) get the same connect timeout, a stall limit and three tries through
its GDAL_HTTP_* settings, set here unless already set. NET_FAIL doesn't reach them: a test that should cut them too
sets GDAL_HTTP_PROXY=http://127.0.0.1:9 (a closed port).
"""
import os, re, sys, json, gzip, time, hashlib, threading, datetime as dt
from urllib.parse import urlsplit, urljoin
import requests

CONNECT = 15         # s to connect, TLS handshake included: a dead address or route doesn't answer in 15 s
LIMIT_X = 2          # an attempt's hard limit: CONNECT + LIMIT_X x its read timeout
HOST_FAILS = 3       # unanswered requests in a row that take a host out for COOL_OFF s
NET_FAILS = 5        # ... and to any hosts, that take the whole network out
COOL_OFF = 120

for _k, _v in (("GDAL_HTTP_CONNECTTIMEOUT", str(CONNECT)), ("GDAL_HTTP_LOW_SPEED_TIME", "120"),
               ("GDAL_HTTP_LOW_SPEED_LIMIT", "1"), ("GDAL_HTTP_MAX_RETRY", "3"), ("GDAL_HTTP_RETRY_DELAY", "10")):
    os.environ.setdefault(_k, _v)
# a saved GeoJSON whose one feature is bigger than GDAL's default limit (California's merged Basin Plan COLD layer, one
# polygon for a whole region) is read whole instead of stopping the step (2026-12-17: the laptop's s_sierra 05_score)
os.environ.setdefault("OGR_GEOJSON_MAX_OBJ_SIZE", "0")


class NetworkDown(RuntimeError):
    """The host, or the network, didn't answer the last few requests: not tried again now."""


class HostDown(NetworkDown):
    """One host didn't answer the last few requests (its own cool-off), while the network itself answers: that source
    is down, not the network. A NetworkDown still, so code that stops on a drop stops here too unless it catches this
    first (troutdata: a state's source left out or read from its copy, ne_ct 2026-12-21: risegis.ri.gov down)."""


def _out_error(host, why):
    """The exception for `why` from _out(host): HostDown for the host's own cool-off, else NetworkDown."""
    return HostDown(why) if why.startswith(f"{host} ") else NetworkDown(why)


def source_out(e):
    """Is it only this source that can't be read, so that a step which can do without it goes on and says so? A host
    that is down while the network answers; or no network at all in a run told to have none (NET_FAIL=1: a test, a
    proof build). A real drop of the network still stops the step: it would leave out every source."""
    return isinstance(e, HostDown) or (isinstance(e, NetworkDown) and os.environ.get("NET_FAIL", "") == "1")


def reason(e, n=200):
    """An error's words for an output file: without the clock time and the count of tries, which differ by the run."""
    s = re.sub(r"; (?:\S+ )?not tried again before [\d:]+", "", " ".join(str(e).split()))
    return re.sub(r"didn't answer \d+ requests in a row", "didn't answer", s)[:n]


class FetchError(RuntimeError):
    """No usable answer after a fetch()'s tries."""


class Refused(requests.exceptions.RequestException, FetchError):
    """The host's robots.txt names one of Claude's agents and disallows the path: never asked, never retried. Both a
    requests error and a FetchError, so each caller falls back as it does for a failed download."""


class HardTimeout(requests.exceptions.Timeout):
    """An attempt that ran past its hard limit."""


_lock = threading.Lock()
_fails, _down = {}, {}             # host -> unanswered requests in a row; host -> out until (time.time())
_net = {"fails": 0, "until": 0.0}
_stale = {}                        # what -> the date of the last good copy used in this step


def _host(url):
    return urlsplit(url).netloc or url[:40]


# ---- hosts whose robots.txt names Claude's agents ----
CLAUDE_AGENTS = ("claude-user", "claudebot", "claude-web", "anthropic-ai")
ROBOTS_DAYS = 1
ROBOTS_DIR = os.environ.get("ROBOTS_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                                                          "raw", "_national", "robots")
_robots, _robots_locks = {}, {}     # "scheme://host" -> {agent: [(allow, path pattern)]} of the groups naming it


def _named_rules(text):
    """{agent: [(allow, pattern), ...]} of the groups that name one of Claude's agents; "*" groups are left out."""
    out, agents, in_rules = {}, [], False
    for line in text.lstrip("\ufeff").splitlines():
        k, sep, v = line.split("#", 1)[0].partition(":")
        k, v = k.strip().lower(), v.strip()
        if not sep:
            continue
        if k == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(v.lower())
        elif k in ("allow", "disallow"):
            in_rules = True
            for g in agents:
                if g in CLAUDE_AGENTS:
                    out.setdefault(g, []).extend([(k == "allow", v)] if v else [])
    return out


def _disallowed(rules, path):
    """Whether these rules disallow `path`: the longest matching pattern wins, Allow on a tie ("*", "$" as usual)."""
    best = (-1, True)
    for allow, p in rules:
        rx = ".*".join(re.escape(x) for x in p.rstrip("$").split("*")) + ("$" if p.endswith("$") else "")
        if re.match(rx, path):
            best = max(best, (len(p), allow))
    return not best[1]


def _read_robots(base):
    """The host's named rules: kept copy of today, else one plain request. {} (allow) where it can't be read."""
    host = urlsplit(base).netloc
    kept = os.path.join(ROBOTS_DIR, re.sub(r"[^A-Za-z0-9.-]", "_", base.replace("://", "_")) + ".json")
    try:
        with open(kept, encoding="utf-8") as f:
            old = json.load(f)
        if dt.datetime.now() - dt.datetime.fromisoformat(old["read"]) < dt.timedelta(days=ROBOTS_DAYS):
            return _named_rules(old["text"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    box = {}

    def run():
        try:
            box["r"] = requests.get(base + "/robots.txt", timeout=(CONNECT, 20),
                                    headers={"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"})
        except BaseException as e:     # noqa: BLE001
            box["e"] = e
    t = threading.Thread(target=run, name=f"netfetch robots {host}", daemon=True)
    t.start()
    t.join(CONNECT + 40)
    r = box.get("r")
    if r is None or r.status_code >= 500 or r.status_code == 429:
        why = f"HTTP {r.status_code}" if r is not None else type(box.get("e", TimeoutError())).__name__
        note(f"robots.txt of {host} can't be read ({why}); the request goes ahead")
        return {}
    text = r.text if r.status_code == 200 else ""       # (none, or not to be had: nothing refuses)
    try:
        os.makedirs(ROBOTS_DIR, exist_ok=True)
        with open(f"{kept}.{os.getpid()}.tmp", "w", encoding="utf-8") as f:
            json.dump({"read": dt.datetime.now().isoformat(timespec="seconds"), "status": r.status_code,
                       "text": text}, f)
        os.replace(f"{kept}.{os.getpid()}.tmp", kept)
    except OSError:
        pass
    return _named_rules(text)


def check_refused(url):
    """Refused when the host's robots.txt names one of Claude's agents and disallows this path."""
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or u.path == "/robots.txt" or _forced(url):
        return
    base = f"{u.scheme}://{u.netloc}"
    with _lock:
        lock = _robots_locks.setdefault(base, threading.Lock())
    with lock:
        if base not in _robots:
            _robots[base] = _read_robots(base)
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    for agent, rules in _robots[base].items():
        if _disallowed(rules, path):
            raise Refused(f"{u.netloc}/robots.txt names {agent} and disallows {u.path or '/'}: not fetched")


def _check_redirect(r, *a, **kw):
    """A requests response hook: a redirect is checked before it is followed."""
    if r.is_redirect:
        check_refused(urljoin(r.url, r.headers["location"]))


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
        raise _out_error(host, why)
    check_refused(url)
    kw.setdefault("hooks", {"response": _check_redirect})
    c, r = _timeouts(kw.pop("timeout", None))
    kw["timeout"] = (c, r)
    limit = limit or c + LIMIT_X * r
    t0 = time.time()
    if _forced(url):
        _failed(host)
        _log(method, url, "NET_FAIL", t0)
        raise requests.ConnectionError(f"NET_FAIL: {host} not tried")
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
        raise _out_error(_host(url) if url else "", why)
    if os.environ.get("NET_FAIL", "") == "1":
        return
    time.sleep(seconds)


def rest(url):
    """Waits until the host's cool-off is over, and the network's (one host's slow answers alone set off both): for a
    reader whose own slow questions brought it on, before it asks the same host something smaller. Not offline."""
    with _lock:
        left = max(_down.get(_host(url), 0), _net["until"]) - time.time()
    if left > 0 and os.environ.get("NET_FAIL", "") != "1":
        time.sleep(left + 0.5)


FAULT_PAUSE = (2, 6)


def arcgis_fault(r):
    """Whether an ArcGIS server says, under an HTTP success, that it failed itself ({"error": {"code": 500 ...}}; 504,
    a timeout). A wrong question (code 400) or a layer that wants a sign-in (499) says the same when asked again."""
    if "/rest/services" not in r.url or len(r.content) > 5000 or not r.content.lstrip()[:1] == b"{":
        return False
    try:
        e = r.json().get("error")
        return isinstance(e, dict) and 500 <= int(e.get("code") or 0) < 600
    except (ValueError, TypeError, AttributeError):
        return False


def fetch(method, url, tries=3, pause=(5, 15, 30), ok=None, **kw):
    """request() until ok(response) (default: an HTTP success) or `tries` attempts, with the pauses between them.
    An ArcGIS server's own failure under an HTTP success (arcgis_fault) is asked again too, after FAULT_PAUSE; when it
    stays, the answer is given back as it is, for the caller to read (2026-12-25: the Forest Service's burn-severity
    catalog failed one time in three, and a map was built without that answer).
    A server over its request limit (HTTP 429) is waited out as long as it asks (Retry-After, 10 min at most), twice
    at most, outside the tries. FetchError when no attempt gives a usable answer; NetworkDown when the host is out."""
    asked, ok = ok, ok or (lambda r: r.ok)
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
                    if asked is None and n + 1 < tries and not kw.get("stream") and arcgis_fault(r):
                        n += 1
                        wait(FAULT_PAUSE[min(n - 1, len(FAULT_PAUSE) - 1)], url)
                        continue
                    return r
            except ValueError:                 # an answer that isn't what was asked for (JSON that doesn't parse)
                pass
            last = f"HTTP {r.status_code}: {r.text[:120]!r}"
        except Refused:
            raise                              # asked again, it says the same
        except requests.RequestException as e:
            last = f"{type(e).__name__}: {str(e)[:160]}"
        n += 1
        if n < tries:
            wait(pause[min(n - 1, len(pause) - 1)] if isinstance(pause, (tuple, list)) else pause, url)
    raise FetchError(f"no usable answer from {_host(url)} after {tries} tries ({last})")


def more(js, n, size):
    """Whether an ArcGIS layer has more features after this page of `n` (`size` were asked for): the server's word where
    it gives it, at the top of its answer or in its properties, never the page's length. ArcGIS cuts a page first and
    leaves out what isn't in the box after, so a page of 971 of 1,000 can say "more" (2026-12-25: 44 stored layers were
    kept to such a first page and called whole)."""
    said = [d["exceededTransferLimit"] for d in (js, js.get("properties") or {}) if "exceededTransferLimit" in d]
    return n > 0 and (any(said) if said else n >= size)


def once(feats):
    """The features, each once (by its id, or by all it holds where the server gives none): after a short page the next
    one starts where the features that came end, so some can come twice."""
    seen, out = set(), []
    for f in feats:
        k = f.get("id")
        k = json.dumps(f, sort_keys=True) if k is None else k
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out


def unsent(ok, names, asks=150):
    """Which of `names` (a layer's fields) a server can't send, where asking for all of them fails: ok(some of them) is
    asked by halves, `asks` times at most (None when that isn't enough). A field of binary data, or one the layer lists
    and its table no longer has, makes every query for all fields fail (2026-12-25)."""
    left = [asks]

    def bad(ns):
        left[0] -= 1
        if left[0] < 0:
            raise OverflowError
        if ok(ns):
            return []
        return list(ns) if len(ns) == 1 else bad(ns[:len(ns) // 2]) + bad(ns[len(ns) // 2:])
    try:
        return bad(list(names)) if names else []
    except OverflowError:
        return None


OVERPASS = ("https://overpass-api.de/api/interpreter",)   # .fr dropped 2026-12-15: "only available to white-listed usages"
UA = {"User-Agent": "la-stream-analysis/0.1 (personal GIS project)"}
_REFUSED = {}          # mirror url -> why, for mirrors that refuse this address for good (see overpass())


def overpass(q, tries=14, read=None):
    """The elements of an Overpass query. Since 2026-12-10 from the local OpenStreetMap extracts (osmlocal.py, on
    Geofabrik's state extracts, osmsource.py): the public servers no longer serve this project (below). A query outside
    what osmlocal answers raises osmlocal.Unsupported (a ValueError: the step stops rather than use a wrong answer);
    when the extracts can't be had (no copy and no network) the error is a RuntimeError, as before, and the callers go
    on to their last good copy. OVERPASS=1 adds the public servers as a fallback after a local failure (off by
    default: a bulk query there gets this address banned).

    The public servers, with OVERPASS=1: from the two public mirrors in turn (the kumi mirror stopped answering in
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
    import osmlocal
    try:
        return osmlocal.query(q)
    except osmlocal.Unsupported:
        raise
    except Exception as e:             # noqa: BLE001 (no extract and no network; a broken extract)
        if os.environ.get("OVERPASS", "") != "1":
            raise RuntimeError(f"Overpass failed: the local OpenStreetMap extracts can't answer ({_short(e)})") from e
        print(f"NOTE the local OpenStreetMap extracts can't answer ({_short(e)}); asking the public servers "
              f"(OVERPASS=1)", flush=True)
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
        raise _out_error(host, why)
    if _forced(url):
        _failed(host)
        raise OSError(f"NET_FAIL: {host} not tried")
    check_refused(url)
    box = {}

    def run():
        try:
            with urllib.request.urlopen(url, timeout=read) as src, open(path + ".part", "wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            os.replace(path + ".part", path)      # whole or not at all: a cut download never replaces the last copy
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
    return os.environ.get("AREA", "-")      # (the note's map; "-" for a tool run outside any map)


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
_cah = threading.local()  # for each last_good() / keep_old() under way in this thread: whether its copy exists


def _copy_stack():
    st = getattr(_cah, "s", None)
    if st is None:
        st = _cah.s = []
    return st


def rate_wait(seconds, url):
    """The wait a server over its request limit asks for (HTTP 429). On 2026-11-22 the USGS Water Data API asked for 35
    minutes, then 8 more: a rebuild would stall there. A wait over RATE_WAIT_MAX s is not waited out when the fetch has
    a last good copy (RateLimited, which last_good() / keep_old() turn into that copy); without one it is."""
    if seconds > RATE_WAIT_MAX and _copy_stack() and _copy_stack()[-1]:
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


def copy_day(name):
    """The day the last good copy of `name` was fetched, or None without one."""
    try:
        with gzip.open(f"{_dir()}/{name}.json.gz", "rt") as f:
            m = re.search(r'"fetched": "([^"]+)"', f.read(200))
        return dt.datetime.fromisoformat(m.group(1)).date() if m else None
    except (OSError, ValueError):
        return None


GROWS_PAUSE = 30


def _filled(d):
    """How many values an answer holds, however deep; an empty list, text or dict holds none."""
    if isinstance(d, (dict, list, tuple)):
        return sum(map(_filled, d.values() if isinstance(d, dict) else d))
    return int(d is not None and d != "")


def _held(path):
    """How many values a kept copy holds; 0 without one, or for one over 3 MB (reading those again takes longer than
    the check is worth, and an empty answer in their place shows on the map's checks)."""
    try:
        if os.path.getsize(path) > 3e6:
            return 0
        with gzip.open(path, "rt") as f:
            return _filled(json.load(f)["data"])
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return 0


def last_good(name, fetch, what, also=(), grows=False):
    """fetch()'s result, saved as `name`'s last good copy; when fetch() fails, that copy (see the module's docstring),
    or else the first there of the copies under the older names `also`. A Partial answer is used and not saved.
    `grows`: a record that is only added to (a stocking season's list). An answer with under half of what its copy
    holds is a failure of the server, asked once more and then not taken over the copy (2026-12-25: PFBC's schedule
    answered "no stockings" for 17 counties within one minute, and their whole seasons were written over)."""
    path = f"{_dir()}/{name}.json.gz"
    also = list(also) + [name.replace(k, o) for k, o in _LEGACY.items() if k in name]     # its pre-2026-12-01 name
    olds = [path] + [f"{_dir()}/{a}.json.gz" for a in also]
    _copy_stack().append(any(os.path.exists(p) for p in olds))
    try:
        data = fetch()
        had = _held(path) if not isinstance(data, Partial) else 0
        if grows:
            if _filled(data) < had / 2:
                wait(GROWS_PAUSE)
                data = fetch()
                if not isinstance(data, Partial) and _filled(data) < had / 2:
                    raise FetchError(f"its answer holds {_filled(data):,} values, the copy {had:,}")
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
        _copy_stack().pop()
    if had >= 20 and _filled(data) < had / 2 and not grows:      # it may be so (fires out, a list replaced): taken, but said
        note(f"{what}: the answer holds {_filled(data):,} values, the copy before it {had:,}; taken, and that copy kept "
             f"as {name}.fuller.json.gz")
        try:
            os.replace(path, f"{_dir()}/{name}.fuller.json.gz")
        except OSError:
            pass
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
    _copy_stack().append(all(os.path.exists(p) for p in paths))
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
        _copy_stack().pop()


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
