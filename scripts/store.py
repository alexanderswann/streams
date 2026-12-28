"""Read and keep the inventoried sources the maps don't use yet: access, trails, roads, closures, fish barriers and
waterfalls (the user's rule, 2026-12-10: every source is read and stored; docs/data-coverage-playbook.md "No skips"), without ever bulk-copying an
agency's database (rule 8).

data/store_sources.csv lists the sources (id, inv_row, state, kind, url, layers; "<id>#2" is a row's second address,
layers a name pattern that narrows a big service). Each
source is read for the maps whose states
it covers ("US": all), inside each map's box, and kept in one database, STORE_DIR/store.sqlite:
  ArcGIS layer                        all fields, the features inside the box, paged
  ArcGIS service, folder or item      its layers about access, trails, roads or closures (all of them when it has
                                      LAYERS_ALL or fewer); kinds barrier and waterfalls take every layer and table
                                      (only those matching the row's `layers` pattern where it has one; in a folder,
                                      the services about barriers or falls); a file item is the agency's published file; a group layer or web
                                      map also gives the layers it holds
  Socrata dataset                     the rows inside the box (the whole table when it has no location column)
  file or web page                    the file itself; a PDF's text as well
  an address with {w} {s} {e} {n}     read once per map with its box filled in
  osm:gorges                          gorges, canyons, unnamed rapids and potholes from Geofabrik's state extracts
                                      (osmsource.py), inside the box
Limits: a layer with more than PER_BOX features in one box, or PER_LAYER over all boxes, is not paged ("bulk": the
row goes to the user with the address). One request at a time per server, PAUSE apart. A host that refuses Claude's agents by name is not read. A refusal
(401, 403, 429, a bot check, a token) is not retried or got around. A source is settled for a map when it was read
less than DAYS ago (a refusal: for good); a new map has settled nothing, so it gets every source of its states.
A pipeline step (run_late.sh, run_refresh_late.sh): with AREA set it reads for that map only. It never fails the build,
draws nothing, and does nothing offline (NET_FAIL=1) or where no store folder is there (STORE_DIR, else the external
drive's).

Table result: one line per (source, layer, map): outcome read | bulk | refused | robots | failed | no query, the
features or bytes kept, and why.

Usage: [AREA=<map>] [STORE_DIR=<folder>] python store.py [--failed [id ...]] [--list]
  --failed   only the sources with a failed result, for the maps it failed on, however recent: after a fix of this reader
             (a failure that isn't an outage is settled for DAYS like any answer); with ids, only those of them
  --list     print the outcome counts
"""
import os, sys, re, csv, json, gzip, time, sqlite3, threading, subprocess
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVE = "/Volumes/Extreme/Claude/Fishing"            # the Mac's external drive
DAYS = 180
PAUSE = 1.0
BATCH = 500
HEAVY = 300_000         # bytes a feature: shapes this big are kept at 36 ft (322 fish stocks of Washington's were 370 MB)
THIN = dict(maxAllowableOffset=0.0001, geometryPrecision=6)          # 36 ft
PER_BOX = 20_000
PER_LAYER = 60_000
LAYERS_ALL = 4
LAYERS_NONE = 12          # a listed service whose layers' names say nothing of its subject is read whole up to this many
SPLIT_DEEP = 3            # a box a server can't answer for is asked in quarters, this many times over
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
# the layers wanted from a big service of a barrier or waterfalls row
ABOUT_BARRIERS = re.compile(r"(?i)dam|barrier|culvert|crossing|fall|passage|weir|diversion|screen|tide ?gate|tunnel|"
                            r"low.?head|obstruct|rapid|gorge|cascade|swim")
OSM_NAME = re.compile(r"(?i)\b(gorge|glen|flume|narrows|pothole|punch ?bowl|chasm)s?\b")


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
_tables = set()         # layers that are tables without shapes: kept once, under no map


def store_dir():
    """STORE_DIR, else the external drive's store when the drive is there; else None."""
    return os.environ.get("STORE_DIR") or (f"{DRIVE}/store" if os.path.isdir(DRIVE) else None)


def db():
    d = store_dir()
    os.makedirs(d, exist_ok=True)
    c = sqlite3.connect(f"{d}/store.sqlite", check_same_thread=False, timeout=60)
    c.execute("create table if not exists item (url text, area text, fetched text, n integer, data blob, "
              "primary key (url, area))")
    c.execute("create table if not exists result (id text, inv_row text, area text, layer text, outcome text, "
              "n integer, note text, day text, primary key (id, area, layer))")
    c.execute("create table if not exists done (id text primary key)")      # before 2026-12-16: all maps of that day
    c.execute("create table if not exists settled (id text, area text, day text, primary key (id, area))")
    return c


def boxes():
    """{map: ((w, s, e, n), {states})} for every visible map (each asked of its own config in its own process)."""
    from config import AREAS
    code = ("import accesspoints as A, json; print(json.dumps([list(A.area_bounds()), list(A.area_states())]))")
    out = {}
    for a, v in AREAS.items():
        if os.environ.get("AREA") not in (None, "", a) or v.get("hidden"):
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
    if re.search(r"/api/interpreter\b", url):       # an Overpass server refuses this project's reads for good
        raise Refused("an Overpass server: OpenStreetMap is read from Geofabrik's extracts instead")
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
    except netfetch.Refused as e:                # (the same rule, met on a redirect)
        raise Robots(str(e))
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


_caps = {}             # service address -> what it can do, for its layers that don't say


def _moved(u, e):
    """A layer whose number the service no longer has (`e`: its error), where the service has just one layer: that one
    (an ArcGIS Online layer published again gets a new number: Connecticut's dams, 2026-12-25). Else `e` again."""
    root = u.rsplit("/", 1)[0]
    try:
        j = _json(root)
        lays = [l["id"] for l in (j.get("layers") or []) + (j.get("tables") or [])]
    except Exception:            # noqa: BLE001 (the service doesn't answer either)
        raise e
    if len(lays) != 1 or str(lays[0]) == u.rsplit("/", 1)[1]:
        raise e
    return f"{root}/{lays[0]}"


def layers_of(url, about=ABOUT, folders=None, listed=True):
    """[(layer url or file url, name, 'layer' | 'file')] of an ArcGIS layer, service, folder or item address. `listed`:
    the address is a source's own, not one found in a folder, so a service with no layer named for the subject is about it
    all the same (PennDOT's winter road conditions: "impassable", "icy")."""
    u = url.split("?")[0].rstrip("/")
    m = re.search(r"item\.html\?id=([0-9a-f]{32})", url)
    if m:
        item = f"https://www.arcgis.com/sharing/rest/content/items/{m.group(1)}"
        j = _json(item)
        if j.get("url") and re.search(r"(Feature|Map)Server", j["url"]):
            return layers_of(j["url"], about, folders)
        held = []
        if j.get("type") in ("Group Layer", "Web Map"):
            d = _json(f"{item}/data")
            for l in d.get("operationalLayers") or d.get("layers") or []:
                if re.search(r"(Feature|Map)Server", l.get("url", "")):
                    held += layers_of(l["url"], about, folders)
        return held + [(f"{item}/data", j.get("name"), "file")]
    if re.search(r"/(Feature|Map)Server/\d+$", u, re.I):
        return [(u, None, "layer")]
    if re.search(r"/(Feature|Map)Server$", u, re.I):
        j = _json(u)
        _caps[u] = j.get("capabilities")
        lays = [(f"{u}/{l['id']}", l.get("name") or "", "layer") for l in j.get("layers") or [] if not l.get("subLayerIds")]
        lays += [(f"{u}/{t['id']}", t.get("name") or "", "layer") for t in j.get("tables") or []]
        if about is None or len(lays) <= LAYERS_ALL:
            return lays
        return [x for x in lays if about.search(x[1])] or \
            (lays if listed and about is ABOUT and len(lays) <= LAYERS_NONE else [])
    if re.search(r"/rest/services(/[^/]+)?$", u, re.I):
        j = _json(u)
        root = u.split("/rest/services")[0] + "/rest/services"
        out = []
        for s in j.get("services", []):
            if s.get("type") in ("MapServer", "FeatureServer") and (folders or about or ABOUT).search(s["name"]):
                out += layers_of(f"{root}/{s['name']}/{s['type']}", about, folders, False)
        return out
    m = re.search(r"(?i)^(.*/rest/services)/([^/]+)/([^/]+)$", u)      # a service without its /MapServer
    if m and not re.search(r"Server$", u):
        for s in _json(f"{m.group(1)}/{m.group(2)}").get("services") or []:
            if s.get("name") == f"{m.group(2)}/{m.group(3)}" and s.get("type") in ("MapServer", "FeatureServer"):
                return layers_of(f"{u}/{s['type']}", about, folders)
    return []


def _ids(lurl, q, bbox, room, deep=0):
    """The object ids of a layer in the box; a box the server can't answer for (a time-out over a huge layer: USGS's 3D
    hydrography) is asked in quarters. More than `room`: Bulk."""
    if bbox:
        q = dict(q, geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope", inSR=4326,
                 spatialRel="esriSpatialRelIntersects")
    try:
        ids = _json(f"{lurl}/query", q, post=True).get("objectIds") or []
    except OSError as e:
        if not bbox or deep >= SPLIT_DEEP or not re.search(r"(?i)\b50[0234]\b|timed? ?out|no complete answer", str(e)):
            raise
        w, s, e_, n = bbox
        x, y, ids = (w + e_) / 2, (s + n) / 2, set()
        for b in ((w, s, x, y), (x, s, e_, y), (w, y, x, n), (x, y, e_, n)):
            ids |= set(_ids(lurl, q, b, room, deep + 1))
            if len(ids) > room:
                raise Bulk(f"over {room} features in the box")
    if len(ids) > room:
        raise Bulk(f"{len(ids)} features in the box")
    return sorted(ids)


def _table(lurl, info, room):
    """The rows of a table that has no object ids: in pages, by its first field's order."""
    n = _json(f"{lurl}/query", dict(where="1=1", returnCountOnly="true"), post=True).get("count") or 0
    if n > room:
        raise Bulk(f"{n} rows")
    rows, step = [], min(BATCH, int(info.get("maxRecordCount") or BATCH))
    while len(rows) < n:
        page = _json(f"{lurl}/query", dict(where="1=1", outFields="*", orderByFields=info["fields"][0]["name"],
                                           resultOffset=len(rows), resultRecordCount=step), post=True).get("features") or []
        rows += page
        if not page:
            raise OSError(f"no usable answer: {len(rows)} of {n} rows")
    return rows


def read_layer(lurl, bbox, room):
    """The layer's features inside the box (a table: its rows) as GeoJSON features, or None where it can't be queried.
    More than `room` of them: Bulk, nothing paged."""
    lurl0 = lurl
    try:
        info = _json(lurl)
    except OSError as e:
        if not re.match(r"(400|404|500): ", str(e)):
            raise
        lurl = _moved(lurl, e)
        info = _json(lurl)
    can = info.get("capabilities") or _caps.get(lurl.rsplit("/", 1)[0]) or "Query"
    if info.get("type") in ("Raster Layer", "Group Layer") or "Query" not in str(can):
        return None
    fields = info.get("fields") or []
    if info.get("type") == "Table":             # (no shapes: whole for any map, so read and kept once)
        _tables.add(lurl0)
        room = PER_LAYER
    if info.get("type") == "Table" and fields and not any(f.get("type") == "esriFieldTypeOID" for f in fields):
        return _table(lurl, info, room)
    ids = _ids(lurl, dict(where="1=1", returnIdsOnly="true"), bbox if info.get("geometryType") else None, room)
    step = most = min(BATCH, int(info.get("maxRecordCount") or BATCH))
    feats, i, fmt, want, looked, simple, thin, size = [], 0, "geojson", "*", False, {}, {}, [0]

    def ask(n, **p):
        """(the answer's features or None, why). An error that comes at once is asked again, twice: some servers fail one
        request in two whatever its size (Vermont's stream crossings, 2026-12-25)."""
        for _ in range(3):
            t = time.time()
            try:
                a = _ask(f"{lurl}/query", dict(dict(objectIds=",".join(map(str, ids[i:i + n])), outFields=want,
                                                    outSR=4326, f=fmt), **p), post=True)
                j, size[0] = a.json(), len(a.content) / n
            except (ValueError, OSError) as e:       # (no JSON, or an error page: a smaller request may do)
                return None, str(e)
            if "features" in j:
                return j["features"], ""
            if time.time() - t > 2:
                break
        return None, str(j)[:120]
    while i < len(ids):
        got, err = ask(step, **{**thin, **simple})
        if got is None:
            if fmt == "geojson":
                fmt = "json"          # an old server without GeoJSON: its Esri JSON is kept as it comes
                continue
            if step > 1:
                step = max(1, step // 4)
                continue
            if not looked:            # one object by itself fails: for a field, or for the size of its shape?
                import netfetch
                looked, names = True, [f["name"] for f in fields if f.get("type") != "esriFieldTypeGeometry"]
                ok = lambda ns: ask(1, outFields=",".join(ns), returnGeometry="false")[0] is not None
                oid = next((f["name"] for f in fields if f.get("type") == "esriFieldTypeOID"), None)
                lost = netfetch.unsent(ok, names) if oid and ok([oid]) else None
                if lost and len(lost) < len(names):
                    want = ",".join(x for x in names if x not in lost)
                    fmt = fmt if feats else "geojson"       # (it wasn't the format)
                    print(f"  read without {', '.join(lost)} (the server can't send them)  {lurl}", flush=True)
                    continue
            if not simple and not thin:
                simple = THIN
                continue
            raise OSError(f"no usable answer: {err}")
        if size[0] > HEAVY and not thin and not simple:
            thin = THIN
            print(f"  shapes of {size[0] / 1e6:.1f} MB each: the layer is kept at 36 ft  {lurl}", flush=True)
            continue
        if simple:
            print(f"  object {ids[i]}: its shape simplified to 36 ft (the server can't send it whole)  {lurl}", flush=True)
        feats += got
        i += step
        step, simple = min(most, step * 2), {}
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


def _wanted_osm(t):
    n = t.get("name", "")
    if t.get("natural") in ("gorge", "canyon") or t.get("waterway") == "rapids":
        return True
    if t.get("natural") == "valley" and OSM_NAME.search(n):
        return True
    return bool(re.search(r"(?i)pothole|punch ?bowl", n)) and ("natural" in t or "waterway" in t)


def read_osm(bbox):
    """GeoJSON points (a way at its middle node) of the wanted OSM features in the box, two passes per state extract."""
    import osmium, osmsource
    w, s, e, n = bbox
    found = {}
    for region in osmsource.states_for(bbox):
        path = osmsource.state_file(region)
        ways, nodes = [], []
        tagged = osmium.filter.KeyFilter("natural", "waterway", "name")
        for o in osmium.FileProcessor(path, osmium.osm.NODE | osmium.osm.WAY).with_filter(tagged):
            t = dict(o.tags)
            if not _wanted_osm(t):
                continue
            if o.is_node():
                nodes.append((f"node/{o.id}", o.location.lon, o.location.lat, t))
            else:
                ways.append((f"way/{o.id}", o.nodes[len(o.nodes) // 2].ref, t))
        at = {}
        if ways:
            ids = osmium.filter.IdFilter({x[1] for x in ways})
            for o in osmium.FileProcessor(path, osmium.osm.NODE).with_filter(ids):
                at[o.id] = (o.location.lon, o.location.lat)
        for i, x, y, t in nodes + [(i, *at[r], t) for i, r, t in ways if r in at]:
            if w <= x <= e and s <= y <= n:
                found[i] = dict(type="Feature", geometry=dict(type="Point", coordinates=[x, y]), properties=dict(id=i, **t))
    return list(found.values())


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
        if url == "osm:gorges" or "{w}" in url:          # one read per map, for its box
            for a in areas:
                try:
                    n = _have(c, url, a)
                    if n is None:
                        if url == "osm:gorges":
                            feats = read_osm(maps[a][0])
                            n, blob = len(feats), _pack({"type": "FeatureCollection", "source": url, "features": feats})
                        else:
                            data, _ = read_file(url.format(**dict(zip("wsen", maps[a][0]))))
                            n, blob = len(data), gzip.compress(data)
                        _keep(c, url, a, n, blob)
                    _say(c, s, a, url, "read", n)
                except Exception as e:       # noqa: BLE001
                    fail(a, url, e)
            return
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
            barriers = s["kind"] in ("barrier", "waterfalls")
            about = re.compile(s["layers"], re.I) if s.get("layers") else None if barriers else ABOUT
            lays = []
            for u in re.split(r"\s+;\s+", url):         # (a row may name two addresses)
                lays += layers_of(u, about, ABOUT_BARRIERS if barriers else None)
            if not lays and re.search(r"/ImageServer/?$", url, re.I):
                _say(c, s, "", url, "no query", note="an image service: it has no features")
                return
            if not lays:
                _say(c, s, "", url, "failed", note=f"no layer about this row's subject ({s['kind']})")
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
            no = c.execute("select outcome, note from result where layer=? and outcome in ('refused', 'robots')",
                           (lurl,)).fetchone()
        if no:              # a layer refused on an earlier build is not asked again for another map
            for a in areas:
                _say(c, s, a, lurl, no[0], note=no[1])
            continue
        for a in areas:
            try:
                if lurl in big:
                    raise Bulk(big[lurl])
                n = _have(c, lurl, a)
                if n is None:
                    n = _have(c, lurl, "")
                if n is None:
                    feats = read_layer(lurl, maps[a][0], min(PER_BOX, PER_LAYER - got))
                    if feats is None:
                        _say(c, s, a, lurl, "no query")
                        continue
                    n = len(feats)
                    got += n
                    _keep(c, lurl, "" if lurl in _tables else a, n, _pack({"type": "FeatureCollection", "source": lurl, "features": feats}))
                _say(c, s, a, lurl, "read", n)
            except Bulk as e:
                big[lurl] = str(e)
                fail(a, lurl, e)
            except (Refused, Robots) as e:
                fail(a, lurl, e)
                break                    # a refusal is not asked again for the next map
            except Exception as e:       # noqa: BLE001
                fail(a, lurl, e)


def _age(day):
    return (dt.date.today() - dt.date.fromisoformat(day)).days


def settled(c, sid, area):
    """Whether the source needs no reading for this map: its address was refused (for good), or it was read less than
    DAYS ago."""
    if c.execute("select 1 from result where id=? and area='' and outcome in ('refused', 'robots')", (sid,)).fetchone():
        return True
    r = c.execute("select day from settled where id=? and area=?", (sid, area)).fetchone()
    if r:
        return _age(r[0]) < DAYS
    if not c.execute("select 1 from done where id=?", (sid,)).fetchone():
        return False
    days = [d for d, in c.execute("select day from result where id=? and area in (?, '')", (sid, area))]
    return bool(days) and _age(max(days)) < DAYS


def run(retry=False, only=()):
    if os.environ.get("NET_FAIL") == "1":
        print("store: offline (NET_FAIL=1); nothing read")
        return
    if not store_dir():
        print(f"store: no store folder (STORE_DIR unset, {DRIVE} not there); nothing read")
        return
    c = db()
    maps = boxes()
    rows = list(csv.DictReader(open(os.path.join(HERE, "..", "data", "store_sources.csv"))))
    todo, failed, only = [], {}, set(only)
    if retry:
        for i, a in c.execute("select id, area from result where outcome='failed'"):
            failed.setdefault(i, set()).add(a)
    for s in rows:
        want = {a: v for a, v in maps.items() if s["state"] == "US" or s["state"] in v[1]}
        if retry:                                # a failure under area '' is of the source itself: every map's
            f = failed.get(s["id"], set()) if not only or s["id"] in only else set()
            want = {a: v for a, v in want.items() if a in f or "" in f}
        else:
            want = {a: v for a, v in want.items() if not settled(c, s["id"], a)}
        if want:
            todo.append((s, want))
    hosts = {}
    for s, want in todo:
        hosts.setdefault(urlparse(s["url"]).netloc, []).append((s, want))
    print(f"store: {len(todo)} of {len(rows)} sources to read on {len(hosts)} servers, {len(maps)} maps", flush=True)
    big, count = {}, [0]

    def host_run(item):
        host, mine = item
        for s, want in mine:
            with _lock:
                c.execute("delete from result where id=? and area in (%s)" % ",".join("?" * (len(want) + 1)),
                          (s["id"], "", *want))
                c.executemany("insert into result values (?,?,?,?,?,?,?,?)",      # (what a run that is stopped leaves)
                              [(s["id"], s["inv_row"], a, "(being read)", "failed", 0, "the run was stopped: Connection",
                                dt.date.today().isoformat()) for a in want])
                c.commit()
            try:
                one_source(c, s, want, big)
            except Exception as e:       # noqa: BLE001 (one source never stops the rest)
                _say(c, s, "", s["url"], "failed", note=str(e))
            with _lock:
                c.execute("delete from result where id=? and layer='(being read)'", (s["id"],))
                for a in want:
                    said = c.execute("select outcome, note from result where id=? and area in (?, '')",
                                     (s["id"], a)).fetchall()
                    if said and not any(o == "failed" and TRANSIENT.search(n) for o, n in said):
                        c.execute("insert or replace into settled values (?,?,?)",
                                  (s["id"], a, dt.date.today().isoformat()))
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
        run("--failed" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("--")])
