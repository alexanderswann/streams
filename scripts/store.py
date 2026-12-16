"""Read and keep the inventoried access, trail, road and closure sources the maps don't use yet (the user's rule,
2026-12-10: every source is read and stored; docs/data-coverage-playbook.md "No skips"), without ever bulk-copying an
agency's database (rule 8).

data/store_sources.csv lists the sources (id, inv_row, state, kind, url). Each source is read for the maps whose states
it covers ("US": all), inside each map's box, and kept in one database, STORE_DIR/store.sqlite:
  ArcGIS layer                        all fields, the features inside the box, paged
  ArcGIS service, folder or item      its layers about access, trails, roads or closures (all of them when it has
                                      LAYERS_ALL or fewer); a file item is the agency's published file
  Socrata dataset                     the rows inside the box (the whole table when it has no location column)
  file or web page                    the file itself; a PDF's text as well
Limits: a layer with more than PER_BOX features in one box, or PER_LAYER over all boxes, is not paged ("bulk": the
row goes to the user with the address). One request at a time per server, PAUSE apart. A host that refuses Claude's agents by name is not read. A refusal
(401, 403, 429, a bot check, a token) is not retried or got around. A copy younger than DAYS is not asked again.
Not a pipeline step: no build runs it.

Table result: one line per (source, layer, map): outcome read | bulk | refused | robots | failed | no query, the
features or bytes kept, and why.

Usage: STORE_DIR=<folder> python store.py [--list]        (--list: print the outcome counts)
"""
import os, sys, re, csv, json, gzip, time, sqlite3, threading, subprocess
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 180
PAUSE = 1.0
BATCH = 500
PER_BOX = 20_000
PER_LAYER = 60_000
LAYERS_ALL = 4
MAX_FILE = 300_000_000
HOSTS_AT_ONCE = 5
AGENT = "stream-analysis/0.1 (personal GIS project)"
UA = {"User-Agent": AGENT}
# A host whose robots.txt refuses Claude's agents by name is never read by this script (Claude wrote and runs it), and
# never under another name; a general Disallow doesn't stop a read (the user, 2026-12-15; playbook "robots.txt")
NAMED = re.compile(r"(?im)^\s*user-agent:\s*((?:claude|anthropic)[\w.-]*)")
ABOUT = re.compile(r"(?i)access|trail|road|route|clos|gate|park|fish|boat|ramp|launch|paddl|water trail|easement|"
                   r"recreation|angl|pier|campground|day.?use|wildlife area|wma|game land|state land|forest land|public land|"
                   r"wilderness|bridge|hunt|mvum|bike|bicycle|hik|seasonal")


# an outage, not an answer about the source: it stays unfinished and the next run asks again
TRANSIENT = re.compile(r"(?i)didn't answer|max retries|no complete answer|HTTP 5\d\d|connection|timed? ?out|chunked|NET_FAIL")


class Refused(Exception):
    pass


class Robots(Exception):
    pass


class Bulk(Exception):
    pass


_lock = threading.Lock()
_robots = {}
_last = {}


def db():
    d = os.environ["STORE_DIR"]
    os.makedirs(d, exist_ok=True)
    c = sqlite3.connect(f"{d}/store.sqlite", check_same_thread=False, timeout=60)
    c.execute("create table if not exists item (url text, area text, fetched text, n integer, data blob, "
              "primary key (url, area))")
    c.execute("create table if not exists result (id text, inv_row text, area text, layer text, outcome text, "
              "n integer, note text, day text, primary key (id, area, layer))")
    return c


def boxes():
    """{map: ((w, s, e, n), {states})} for every visible map (each asked of its own config in its own process)."""
    from config import AREAS
    code = ("import accesspoints as A, json; print(json.dumps([list(A.area_bounds()), list(A.area_states())]))")
    out = {}
    for a, v in AREAS.items():
        if v.get("hidden"):
            continue
        p = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=dict(os.environ, AREA=a), capture_output=True,
                           text=True)
        if p.returncode:
            print(f"store: no box for {a} ({p.stderr.strip()[-150:]})")
            continue
        b, st = json.loads(p.stdout.strip().splitlines()[-1])
        out[a] = (b, set(st))
    return out


def _allowed(url):
    u = urlparse(url)
    host = f"{u.scheme}://{u.netloc}"
    if host not in _robots:
        import netfetch
        try:
            r = netfetch.get(host + "/robots.txt", headers=UA, timeout=30)
            text = r.text if r.status_code == 200 and "<html" not in r.text[:500].lower() else ""
        except Exception:            # noqa: BLE001 (no robots.txt to be had: the request itself decides)
            text = ""
        rp = RobotFileParser()
        rp.parse(text.splitlines())
        _robots[host] = (rp, NAMED.findall(text))
    rp, named = _robots[host]
    return all(rp.can_fetch(a, url) for a in named)


def _ask(url, params=None, post=False, stream=False):
    import netfetch
    if not _allowed(url):
        raise Robots("its robots.txt refuses Claude's agents by name")
    host = urlparse(url).netloc
    wait = _last.get(host, 0) + PAUSE - time.time()
    if wait > 0:
        time.sleep(wait)
    try:
        if post:
            r = netfetch.post(url, data=params, headers=UA, timeout=120)
        else:
            r = netfetch.get(url, params=params, headers=UA, timeout=120, **({"stream": True} if stream else {}))
    finally:
        _last[host] = time.time()
    if r.status_code in (401, 403, 429):
        raise Refused(f"HTTP {r.status_code}")
    if r.status_code >= 400:
        raise OSError(f"HTTP {r.status_code}")
    return r


def _json(url, params=None, post=False):
    p = dict(params or {})
    p.setdefault("f", "json")
    j = _ask(url, p, post).json()
    e = j.get("error") if isinstance(j, dict) else None
    if e:
        if e.get("code") in (401, 403, 498, 499):
            raise Refused(f"{e.get('code')}: {e.get('message')}")
        raise OSError(f"{e.get('code')}: {str(e.get('message'))[:120]}")
    return j


def layers_of(url):
    """[(layer url or file url, name, 'layer' | 'file')] of an ArcGIS layer, service, folder or item address."""
    u = url.split("?")[0].rstrip("/")
    m = re.search(r"item\.html\?id=([0-9a-f]{32})", url)
    if m:
        item = f"https://www.arcgis.com/sharing/rest/content/items/{m.group(1)}"
        j = _json(item)
        if j.get("url") and re.search(r"(Feature|Map)Server", j["url"]):
            return layers_of(j["url"])
        return [(f"{item}/data", j.get("name"), "file")]
    if re.search(r"/(Feature|Map)Server/\d+$", u, re.I):
        return [(u, None, "layer")]
    if re.search(r"/(Feature|Map)Server$", u, re.I):
        j = _json(u)
        lays = [(f"{u}/{l['id']}", l.get("name") or "", "layer") for l in j.get("layers", []) if not l.get("subLayerIds")]
        lays += [(f"{u}/{t['id']}", t.get("name") or "", "layer") for t in j.get("tables", [])]
        if len(lays) <= LAYERS_ALL:
            return lays
        return [x for x in lays if ABOUT.search(x[1])]
    if re.search(r"/rest/services(/[^/]+)?$", u, re.I):
        j = _json(u)
        root = u.split("/rest/services")[0] + "/rest/services"
        out = []
        for s in j.get("services", []):
            if s.get("type") in ("MapServer", "FeatureServer") and ABOUT.search(s["name"]):
                out += layers_of(f"{root}/{s['name']}/{s['type']}")
        return out
    return []


def read_layer(lurl, bbox, room):
    """The layer's features inside the box (a table: its rows) as GeoJSON features, or None where it can't be queried.
    More than `room` of them: Bulk, nothing paged."""
    info = _json(lurl)
    if info.get("type") in ("Raster Layer", "Group Layer") or "Query" not in str(info.get("capabilities", "Query")):
        return None
    q = dict(where="1=1", returnIdsOnly="true")
    if info.get("geometryType"):
        q.update(geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope", inSR=4326,
                 spatialRel="esriSpatialRelIntersects")
    ids = _json(f"{lurl}/query", q, post=True).get("objectIds") or []
    if len(ids) > room:
        raise Bulk(f"{len(ids)} features in the box")
    step = min(BATCH, int(info.get("maxRecordCount") or BATCH))
    feats, i, fmt = [], 0, "geojson"
    while i < len(ids):
        p = dict(objectIds=",".join(map(str, ids[i:i + step])), outFields="*", outSR=4326, f=fmt)
        try:
            j = _ask(f"{lurl}/query", p, post=True).json()
        except ValueError:
            j = {}
        if "features" not in j:
            if fmt == "geojson":
                fmt = "json"          # an old server without GeoJSON: its Esri JSON is kept as it comes
                continue
            if step > 25:
                step //= 4
                continue
            raise OSError(f"no usable answer: {str(j)[:120]}")
        feats += j["features"]
        i += step
    return feats


def read_file(url):
    """(bytes, text of a PDF or None) of a file or page."""
    r = _ask(url, stream=True)
    buf = bytearray()
    for chunk in r.iter_content(1 << 20):
        buf += chunk
        if len(buf) > MAX_FILE:
            raise Bulk(f"file over {MAX_FILE // 10**6} MB")
    head = bytes(buf[:4000]).decode("utf-8", "ignore").lower()
    if re.search(r"cf-challenge|_incapsula_|are you a robot|request unsuccessful|g-recaptcha-response", head):
        raise Refused("a bot check")
    text = None
    if buf[:5] == b"%PDF-":
        try:
            import io
            from pypdf import PdfReader
            text = "\n\f\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(bytes(buf))).pages)
        except Exception as e:           # noqa: BLE001
            print(f"  PDF text not extracted ({str(e)[:80]}): the PDF is kept  {url}")
    return bytes(buf), text


def read_socrata(url, bbox):
    m = re.search(r"https?://([^/]+)/(?:.*?/)?d/(\w{4}-\w{4})", url)
    host, ds = m.group(1), m.group(2)
    meta = _ask("/".join(["https:", "", host, "api", "views", ds + ".json"])).json()
    geo = next((c["fieldName"] for c in meta.get("columns", []) if c.get("dataTypeName") in
                ("point", "location", "multiline", "line", "multipolygon", "polygon")), None)
    rows, off = [], 0
    while True:
        p = {"$limit": 5000, "$offset": off, "$order": ":id"}
        if geo:
            p["$where"] = f"within_box({geo}, {bbox[3]}, {bbox[0]}, {bbox[1]}, {bbox[2]})"
        batch = _ask("/".join(["https:", "", host, "resource", ds + ".json"]), p).json()
        rows += batch
        off += len(batch)
        if len(batch) < 5000:
            return rows
        if off >= PER_BOX:
            raise Bulk(f"over {PER_BOX} rows")


def _have(c, url, area):
    with _lock:
        r = c.execute("select fetched, n from item where url=? and area=?", (url, area)).fetchone()
    if r and (dt.date.today() - dt.date.fromisoformat(r[0])).days < DAYS:
        return r[1]
    return None


def _keep(c, url, area, n, blob):
    with _lock:
        c.execute("insert or replace into item values (?,?,?,?,?)", (url, area, dt.date.today().isoformat(), n, blob))
        c.commit()


def _say(c, s, area, layer, outcome, n=0, note=""):
    with _lock:
        c.execute("insert or replace into result values (?,?,?,?,?,?,?,?)",
                  (s["id"], s["inv_row"], area, layer, outcome, n, note[:200], dt.date.today().isoformat()))
        c.commit()


def _pack(obj):
    return gzip.compress(json.dumps(obj, separators=(",", ":"), default=str).encode())


def one_source(c, s, maps, big):
    url = s["url"].strip()
    areas = [a for a, (_, st) in maps.items() if s["state"] == "US" or s["state"] in st]
    fail = lambda a, layer, e: _say(c, s, a, layer, "refused" if isinstance(e, Refused) else "robots"
                                    if isinstance(e, Robots) else "bulk" if isinstance(e, Bulk) else "failed",
                                    note=str(e))
    try:
        if re.search(r"/d/\w{4}-\w{4}", url):
            for a in areas:
                n = _have(c, url, a)
                if n is None:
                    rows = read_socrata(url, maps[a][0])
                    n = len(rows)
                    _keep(c, url, a, n, _pack(rows))
                _say(c, s, a, url, "read", n)
            return
        if re.search(r"item\.html|/(Feature|Map)Server|/rest/services", url, re.I):
            lays = layers_of(url)
            if not lays:
                _say(c, s, "", url, "failed", note="no layer about access, trails, roads or closures")
                return
        else:
            lays = [(url, None, "file")]
    except Exception as e:               # noqa: BLE001
        fail("", url, e)
        return
    for lurl, _, what in lays:
        if what == "file":
            try:
                n = _have(c, lurl, "")
                if n is None:
                    data, text = read_file(lurl)
                    n = len(data)
                    _keep(c, lurl, "", n, gzip.compress(data))
                    if text is not None:
                        _keep(c, lurl + "#text", "", len(text), gzip.compress(text.encode()))
                _say(c, s, "", lurl, "read", n)
            except Exception as e:       # noqa: BLE001
                fail("", lurl, e)
            continue
        with _lock:
            got = c.execute("select coalesce(sum(n),0) from item where url=?", (lurl,)).fetchone()[0]
        for a in areas:
            try:
                if lurl in big:
                    raise Bulk(big[lurl])
                n = _have(c, lurl, a)
                if n is None:
                    feats = read_layer(lurl, maps[a][0], min(PER_BOX, PER_LAYER - got))
                    if feats is None:
                        _say(c, s, a, lurl, "no query")
                        continue
                    n = len(feats)
                    got += n
                    _keep(c, lurl, a, n, _pack({"type": "FeatureCollection", "source": lurl, "features": feats}))
                _say(c, s, a, lurl, "read", n)
            except Bulk as e:
                big[lurl] = str(e)
                fail(a, lurl, e)
            except (Refused, Robots) as e:
                fail(a, lurl, e)
                break                    # a refusal is not asked again for the next map
            except Exception as e:       # noqa: BLE001
                fail(a, lurl, e)


def run():
    c = db()
    maps = boxes()
    todo = list(csv.DictReader(open(os.path.join(HERE, "..", "data", "store_sources.csv"))))
    c.execute("create table if not exists done (id text primary key)")
    done = {r[0] for r in c.execute("select id from done")}
    todo = [s for s in todo if s["id"] not in done]
    hosts = {}
    for s in todo:
        hosts.setdefault(urlparse(s["url"]).netloc, []).append(s)
    print(f"store: {len(todo)} sources on {len(hosts)} servers, {len(maps)} maps", flush=True)
    big, count = {}, [0]

    def host_run(item):
        host, rows = item
        for s in rows:
            try:
                one_source(c, s, maps, big)
            except Exception as e:       # noqa: BLE001 (one source never stops the rest)
                _say(c, s, "", s["url"], "failed", note=str(e))
            with _lock:
                notes = c.execute("select note from result where id=? and outcome='failed'", (s["id"],)).fetchall()
                if not any(TRANSIENT.search(n) for n, in notes):
                    c.execute("insert or replace into done values (?)", (s["id"],))
                    c.commit()
            count[0] += 1
            print(f"{count[0]}/{len(todo)} {s['id']} {host}", flush=True)

    with ThreadPoolExecutor(HOSTS_AT_ONCE) as ex:
        list(ex.map(host_run, sorted(hosts.items(), key=lambda kv: len(kv[1]))))
    print("ALLDONE", outcomes(c))


def outcomes(c):
    return dict(c.execute("select outcome, count(*) from result group by outcome"))


if __name__ == "__main__":
    if "--list" in sys.argv:
        print(outcomes(db()))
    else:
        run()
