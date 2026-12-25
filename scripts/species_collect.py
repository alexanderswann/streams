"""Collect the agencies' fish records and range layers, every species, for the maps' states (the user, 2026-12-03:
"still collect data on all fish if we want to change in the future"; collecting is apart from showing: a map reads
troutdata.py's readers, which keep the salmonids and char). The inventory's rows (scripts/species_sources.csv: id,
state, what, type, url) are read as their agencies publish them (public pages and services only; nothing behind a
bot check or a login) and kept whole in data/raw/_national/species/<STATE>/<id>_<slug>/, with the day read.

  layer    one ArcGIS layer, paged: the features in the boxes of the maps that cover the state, or the whole table
  service  every layer of an ArcGIS service, each as a layer
  item     an ArcGIS Online item: the service it serves, its file, or the layers its web map or app holds
  doc      a PDF or web page: stored with its text, and the data files and services it links
  sb       a ScienceBase item: its data files up to MAX_MB each
  file     one direct download up to MAX_MB
  gbif     a GBIF dataset's occurrence records, paged
  ckan     a CKAN dataset's data files (California's open data portal)
  zenodo   a Zenodo record's files;  usgsdata  a usgs.gov data page: the ScienceBase item it links to

One request at a time, PAUSE seconds apart; every download through netfetch (its time limits and breaker); a source
that can't be read keeps its last file and is logged (NEEDS_USER: only a person can open it) (species/collect_log.csv: when, id, state, what, result). A file is
replaced only by a complete one at least 90 % as large.

    .venv/bin/python scripts/species_collect.py [id ...]        (default: every row of species_sources.csv)"""
import os, re, io, sys, csv, json, time, gzip, datetime as dt
import shutil, html, urllib.parse, urllib.robotparser
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netfetch
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/raw/_national/species"
SRC = f"{os.path.dirname(os.path.abspath(__file__))}/species_sources.csv"
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
PAUSE = 2.0
MAX_MB = 2000
ROW_SECONDS = 3600
MIN_FREE_GB = 30
MAX_LINKED = 12
TODAY = dt.date.today().isoformat()


class NeedsUser(Exception):
    """A source only a person can open (sign-in, form, bot check, robots.txt, app with no data link)."""


_ROBOTS, _LAST = {}, [0.0]
_DEADLINE = [None]


def pace():
    if _DEADLINE[0] and time.time() > _DEADLINE[0]:
        raise RuntimeError(f"row time limit ({ROW_SECONDS} s)")
    time.sleep(max(0, PAUSE - (time.time() - _LAST[0])))
    _LAST[0] = time.time()


# (the user's rule, 2026-12-15: a general robots.txt Disallow doesn't stop a read; a host that refuses Claude's agents
# by name is never read by a script of Claude's: it is a person's to open)
AGENTS = ("claude-user", "claudebot", "claude-web", "anthropic-ai")


def named_rules(text):
    """The robots.txt groups that name one of Claude's agents, as a robots.txt of their own."""
    out, agents, rules = [], [], []
    for line in text.splitlines() + ["User-agent: end"]:
        line = line.split("#", 1)[0].strip()
        k, _, v = line.partition(":")
        k = k.strip().lower()
        if k == "user-agent":
            if rules:
                named = [a for a in agents if a.lower() in AGENTS]
                out += [f"User-agent: {a}" for a in named] + (rules + [""] if named else [])
                agents, rules = [], []
            agents.append(v.strip())
        elif k in ("allow", "disallow"):
            rules.append(line)
    return out


def robots(url):
    u = urllib.parse.urlsplit(url)
    host = f"{u.scheme}://{u.netloc}"
    if host not in _ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        pace()
        r = netfetch.get(host + "/robots.txt", headers=UA, timeout=(15, 40))     # not read: nothing fetched
        if r.status_code >= 500:
            raise RuntimeError(f"robots.txt not readable ({r.status_code}): nothing fetched from {u.netloc}")
        rp.parse(named_rules(r.text) if r.status_code == 200 else [])
        _ROBOTS[host] = rp
    if not all(_ROBOTS[host].can_fetch(a, url) for a in AGENTS):
        raise NeedsUser(f"{u.netloc}/robots.txt refuses Claude's agents by name: open the URL and save the data")


def refused(r, url):
    t = r.headers.get("content-type", "")
    if r.status_code in (401, 403, 429) or ("html" in t and re.search(r"(?i)just a moment\.\.\.|request rejected|g-recaptcha|h-captcha|datadome|cf-chl", r.text[:20000]) and len(r.text) < 60000):
        raise NeedsUser(f"refused ({r.status_code}: sign-in, bot check or block; not gone around)")


def get(url, **kw):
    robots(url)
    pace()
    r = netfetch.get(url, headers=UA, timeout=(20, 180), **kw)
    refused(r, url)
    if r.url != url:
        robots(r.url)
    r.raise_for_status()
    return r


def js(url, **params):
    j = get(url, params=dict(params, f="json")).json()
    if isinstance(j, dict) and "error" in j:
        e = j["error"]
        if e.get("code") in (403, 498, 499):
            raise NeedsUser(f"the service asks for a sign-in token ({e.get('message', '')[:60]})")
        raise RuntimeError(str(e)[:160])
    return j


def bbox(state):
    """W, S, E, N (degrees, padded) over the outlines of the maps that cover the state."""
    import config, derive
    if state == "US":
        return [tuple(round(v, 4) for v in derive.outline_ll(e).bounds) for e in config.AREAS.values()]
    bs = []
    for a, e in config.AREAS.items():
        o = derive.outline_ll(e)
        if state in derive.states(o)[0]:
            bs.append(o.bounds)
    if not bs:
        return None
    return (min(b[0] for b in bs) - .05, min(b[1] for b in bs) - .05, max(b[2] for b in bs) + .05, max(b[3] for b in bs) + .05)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "x"


def keep(path, writer, size_of):
    """writer(tmp_path) writes the file; replaces `path` when complete and at least 90 % of the old file's size."""
    tmp = path + ".tmp"
    writer(tmp)
    new = size_of(tmp)
    if os.path.exists(path) and new < 0.9 * size_of(path):
        os.remove(tmp)
        return f"kept the earlier copy (new {new} < 90 % of old {size_of(path)})"
    os.replace(tmp, path)
    return None


def layer(url, bb, folder, name):
    j = js(url)
    geo = j.get("geometryType")
    boxes = (bb if isinstance(bb, list) else [bb]) if geo and bb else [None]
    qs = [dict(where="1=1") if b_ is None else dict(where="1=1", geometry=",".join(map(str, b_)), geometryType="esriGeometryEnvelope",
                                                     inSR=4326, spatialRel="esriSpatialRelIntersects") for b_ in boxes]
    ns = [js(f"{url}/query", returnCountOnly="true", **q).get("count") for q in qs]
    if any(x is None for x in ns):
        raise RuntimeError("no count")
    n = sum(ns)
    path = f"{folder}/{slug(name)}.geojsonl.gz"
    if os.path.exists(f"{folder}/{slug(name)}.geojson.gz"):
        return f"{n:,} features (kept earlier copy)"
    os.makedirs(folder, exist_ok=True)
    size = min(int(j.get("maxRecordCount") or 1000), 2000)
    paged = (j.get("advancedQueryCapabilities") or {}).get("supportsPagination")
    got, came = [0], [0]

    def pages():
        seen = set()
        step = size if paged else min(size, 200)
        for q, nq in zip(qs, ns):
            ids = None if paged else (js(f"{url}/query", returnIdsOnly="true", **q).get("objectIds") or [])
            off = 0
            while off < (nq if paged else len(ids)):
                p = dict(outFields="*", outSR=4326, returnGeometry="true" if geo else "false", geometryPrecision=6)
                if paged:
                    p.update(q, resultOffset=off, resultRecordCount=step)
                else:
                    p.update(objectIds=",".join(map(str, ids[off:off + step])))
                r = get(f"{url}/query", params=dict(p, f="geojson" if geo else "json")).json()
                if "error" in r:
                    r = get(f"{url}/query", params=dict(p, f="json")).json()
                if "error" in r:
                    raise RuntimeError(str(r["error"])[:160])
                fs = r.get("features", [])
                if not fs:
                    break
                came[0] += len(fs)
                off += len(fs) if paged else step
                if len(qs) > 1:       # boxes overlap: each feature once
                    keys = [json.dumps(x, sort_keys=True) for x in fs]
                    keys = [hash(k) for k in keys]
                    fs = [x for x, k in zip(fs, keys) if k not in seen]
                    seen.update(keys)
                yield fs

    def write(tmp):
        with gzip.open(tmp, "wt") as f:
            f.write(json.dumps(dict(name=j.get("name"), read=TODAY, url=url, count=n, geometryType=geo)) + "\n")
            for fs in pages():
                for x in fs:
                    f.write(json.dumps(x) + "\n")
                got[0] += len(fs)
        if came[0] < 0.98 * n:
            os.remove(tmp)
            raise RuntimeError(f"only {came[0]:,} of {n:,} features came")
    msg = keep(path, write, os.path.getsize)
    return msg or f"{got[0]:,} features"


def service(url, bb, folder, name):
    url = url.rstrip("/")
    j = js(url)
    out, bad = [], None
    for l_ in (j.get("layers") or []) + (j.get("tables") or []):
        if l_.get("subLayerIds"):
            continue
        try:
            out.append(f"{l_['name']}: " + layer(f"{url}/{l_['id']}", bb, folder, f"{l_['id']}_{slug(l_['name'])}"))
        except NeedsUser:
            raise
        except Exception as e:      # noqa: BLE001 (a raster or group layer: the others are still read)
            bad = e
            out.append(f"{l_['name']}: not queryable ({str(e)[:50]})")
    if bad is not None and all("not queryable" in o for o in out):
        os.makedirs(folder, exist_ok=True)
        json.dump(j, open(f"{folder}/service.json", "w"))
        raise NeedsUser(f"a picture-only service, no features can be queried ({str(bad)[:60]})")
    if not out:
        raise NeedsUser("the service lists no layers or tables")
    return "; ".join(out)


def arc_url(u, bb, folder, name):
    u = u.split("?")[0].rstrip("/")
    return layer(u, bb, folder, name) if re.search(r"/\d+$", u) else service(u, bb, folder, name)


SERVICE_RE = r"https?://[^\s\"'<>\\]+?/(?:Feature|Map)Server(?:/\d+)?"


def item(url, bb, folder, name, depth=0):
    """An ArcGIS Online item: its service; or its file; or the items and services its web map or app holds."""
    m = re.search(r"(?:id=|items/|/apps/[a-z]+(?:/[a-z]+)?/(?:index\.html\?appid=)?|experience/|dashboards/)([0-9a-f]{32})", url) or re.search(r"([0-9a-f]{32})", url)
    if not m:
        return doc(url, bb, folder, name)
    i = m.group(1)
    api = f"https://www.arcgis.com/sharing/rest/content/items/{i}"
    j = js(api)
    os.makedirs(folder, exist_ok=True)
    json.dump(j, open(f"{folder}/item_{i[:8]}.json", "w"))
    if j.get("url") and re.search(SERVICE_RE, j["url"]):
        return arc_url(j["url"], bb, folder, name)
    t = j.get("type", "")
    if re.search(r"(?i)csv|shapefile|geodatabase|excel|geojson|pdf|kml|geopackage|package|document", t):
        return download(f"{api}/data", folder, slug(j.get("name") or j.get("title") or i))
    data = get(f"{api}/data").text
    open(f"{folder}/item_{i[:8]}_data.json", "w").write(data)
    out = []
    for u in sorted(set(re.findall(SERVICE_RE, data)))[:MAX_LINKED]:
        if re.search(r"(?i)World_|/Basemap|tiles\.arcgis|utility\.arcgis|geocode", u):
            continue
        try:
            out.append(f"{u.split('/services/')[-1][:50]}: " + arc_url(u, bb, f"{folder}/{slug(u.split('/services/')[-1])}", u.split('/services/')[-1]))
        except Exception as e:      # noqa: BLE001
            out.append(f"{u[-50:]}: not read ({str(e)[:50]})")
    if not out and depth < 2:
        for k in sorted(set(re.findall(r'"(?:itemId|webmap|appid)"\s*:\s*"([0-9a-f]{32})"', data)) - {i})[:MAX_LINKED]:
            try:
                out.append(item(f"id={k}", bb, f"{folder}/{k[:8]}", name, depth + 1))
            except Exception as e:      # noqa: BLE001
                out.append(f"{k[:8]}: not read ({str(e)[:50]})")
    if not out or all("not read" in o for o in out):
        raise NeedsUser(f"an ArcGIS {t or 'item'} with no public data layer: open it and export the data")
    return "; ".join(out)


def download(url, folder, fname):
    robots(url)
    os.makedirs(folder, exist_ok=True)
    if shutil.disk_usage(folder).free < MIN_FREE_GB << 30:
        raise RuntimeError(f"less than {MIN_FREE_GB} GB free on the disk")
    path = f"{folder}/{fname}"
    if os.path.exists(path):
        return f"{os.path.getsize(path):,} bytes (kept earlier copy)"

    def write(tmp):
        pace()
        with netfetch.get(url, headers=UA, timeout=(20, 300), stream=True) as r:
            if r.status_code in (401, 403, 429):
                raise NeedsUser(f"download refused ({r.status_code}: sign-in or block; not gone around)")
            r.raise_for_status()
            n = 0
            with open(tmp, "wb") as f:
                for ch in r.iter_content(1 << 20):
                    n += len(ch)
                    if n > MAX_MB << 20:
                        raise RuntimeError(f"over {MAX_MB} MB")
                    f.write(ch)
    msg = keep(path, write, os.path.getsize)
    return msg or f"{os.path.getsize(path):,} bytes"


DATA_EXT = r"(?i)\.(csv|xlsx?|zip|geojson|kmz|kml|pdf)($|\?)"


def pdf_text(path):
    import pypdf
    t = "\n\f".join(p.extract_text() or "" for p in pypdf.PdfReader(path).pages)
    with gzip.open(path + ".txt.gz", "wt") as f:
        f.write(t)
    return len(t)


def doc(url, bb, folder, name):
    """A document or web page: the file as published (a PDF's text beside it), a page's text and tables, and the
    data files and map services it links."""
    r = get(url)
    os.makedirs(folder, exist_ok=True)
    ct = r.headers.get("content-type", "")
    if r.content[:5] == b"%PDF-":
        p = f"{folder}/{slug(name)}.pdf"
        open(p, "wb").write(r.content)
        n = pdf_text(p)
        if n < 200:
            return f"PDF stored ({len(r.content):,} bytes); scanned pages, no text layer"
        return f"PDF stored, text extracted ({n:,} characters)"
    if "html" not in ct and "text" not in ct:
        p = f"{folder}/{slug(name)}.dat"
        open(p, "wb").write(r.content)
        return f"file stored ({len(r.content):,} bytes, {ct[:30]})"
    h = r.text
    with gzip.open(f"{folder}/page.html.gz", "wt") as f:
        f.write(h)
    text = re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", h)
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    with gzip.open(f"{folder}/page.txt.gz", "wt") as f:
        f.write(text)
    links = [urllib.parse.urljoin(r.url, html.unescape(x)) for x in re.findall(r"""(?:href|src)=["']([^"'#]+)["']""", h)]
    site = urllib.parse.urlsplit(r.url).netloc.split(".")[-2:]
    files = [u for u in dict.fromkeys(links) if re.search(DATA_EXT, u) and urllib.parse.urlsplit(u).netloc.split(".")[-2:] == site]
    maps = list(dict.fromkeys(re.findall(SERVICE_RE, h)))
    out = []
    for u in files[:MAX_LINKED]:
        try:
            fn = slug(urllib.parse.unquote(u.split("?")[0].split("/")[-1]).rsplit(".", 1)[0]) + "." + re.search(DATA_EXT, u).group(1).lower()
            res = download(u, folder, fn)
            if fn.endswith(".pdf"):
                pdf_text(f"{folder}/{fn}")
            out.append(f"{fn}: {res}")
        except Exception as e:      # noqa: BLE001
            out.append(f"{u[-50:]}: not read ({str(e)[:50]})")
    for u in maps[:MAX_LINKED]:
        try:
            out.append(arc_url(u, bb, f"{folder}/{slug(u.split('/services/')[-1])}", u.split('/services/')[-1]))
        except Exception as e:      # noqa: BLE001
            out.append(f"{u[-50:]}: not read ({str(e)[:50]})")
    if len(text) < 600 and not out:
        raise NeedsUser("an app page with no text or data link: open it and export the data")
    more = f"; {len(files) - MAX_LINKED} more linked files not fetched" if len(files) > MAX_LINKED else ""
    return f"page stored ({len(text):,} characters of text), {len(out)} linked data files/services" + more + ("; " + "; ".join(out) if out else "")


def sb(url, bb, folder, name):
    i = re.search(r"item/([0-9a-f]{24})", url).group(1)
    j = get(f"https://www.sciencebase.gov/catalog/item/{i}", params=dict(format="json")).json()
    os.makedirs(folder, exist_ok=True)
    json.dump(j, open(f"{folder}/item.json", "w"))
    out = []
    for f in j.get("files", []):
        nm = f["name"]
        if re.search(r"(?i)\.(xml|html?|pdf|jpg|png)$|metadata", nm):
            continue
        if (f.get("size") or 0) > MAX_MB << 20:
            out.append(f"{nm}: not read ({f['size']/1e6:.0f} MB)")
            continue
        out.append(f"{nm}: " + download(f["url"], folder, slug(nm.rsplit('.', 1)[0]) + "." + nm.rsplit(".", 1)[-1]))
    if out:
        return "; ".join(out)
    return doc(f"https://www.sciencebase.gov/catalog/item/{i}?format=json", bb, folder, name)


def gbif(url, bb, folder, name):
    key = url.rstrip("/").split("/")[-1]
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/gbif_{key[:8]}.json.gz"
    def write(tmp):
        recs, off = [], 0
        while off < 100_000:
            r = get("https://api.gbif.org/v1/occurrence/search", params=dict(datasetKey=key, limit=300, offset=off)).json()
            recs += r["results"]
            off += 300
            if r.get("endOfRecords") or not r["results"]:
                break
        with gzip.open(tmp, "wt") as f:
            json.dump(recs, f)
    msg = keep(path, write, os.path.getsize)
    return msg or f"{os.path.getsize(path):,} bytes"


def ckan(url, bb, folder, name):
    slug_ = url.rstrip("/").split("/")[-1]
    host = re.match(r"https?://[^/]+", url).group(0)
    j = get(f"{host}/api/3/action/package_show", params=dict(id=slug_)).json()["result"]
    out = []
    for r in j.get("resources", []):
        if str(r.get("format", "")).lower() in ("csv", "xlsx", "xls", "zip", "json", "geojson") and r.get("url"):
            out.append(f"{r.get('name', 'file')}: " + download(r["url"], folder, slug(r.get("name") or "file") + "." + str(r["format"]).lower()))
    return "; ".join(out) or "no data files"


def zenodo(url, bb, folder, name):
    rid = url.rstrip("/").split("/")[-1]
    j = get(f"https://zenodo.org/api/records/{rid}").json()
    return "; ".join(f"{f['key']}: " + download(f["links"]["self"], folder, slug(f["key"].rsplit(".", 1)[0]) + "." + f["key"].rsplit(".", 1)[-1])
                     for f in j.get("files", []) if f.get("size", 0) <= MAX_MB << 20) or "no data files"


def usgsdata(url, bb, folder, name):
    """A usgs.gov/data page: the ScienceBase item it links to."""
    h = get(url).text
    m = re.search(r"sciencebase\.gov/catalog/item/([0-9a-f]{24})", h)
    if not m:
        return doc(url, bb, folder, name)
    return sb(f"https://www.sciencebase.gov/catalog/item/{m.group(1)}", bb, folder, name)


TYPES = dict(zenodo=zenodo, usgsdata=usgsdata, doc=doc, layer=layer, service=service, item=item, sb=sb, file=lambda u, b, f, n: download(u, f, slug(n) + ".dat"),
             gbif=gbif, ckan=ckan)


def main(ids):
    rows = list(csv.DictReader(open(SRC)))
    os.makedirs(OUT, exist_ok=True)
    log = f"{OUT}/collect_log.csv"
    new = not os.path.exists(log)
    with open(log, "a", newline="") as lf:
        w = csv.writer(lf)
        if new:
            w.writerow(["when", "id", "state", "what", "result"])
        for r in rows:
            if ids and r["id"] not in ids:
                continue
            folder = f"{OUT}/{r['state']}/{r['id']}_{slug(r['what'])}"
            try:
                bb = bbox(r["state"])
                _DEADLINE[0] = time.time() + ROW_SECONDS
                res = TYPES[r["type"]](r["url"], bb, folder, r["what"])
            except NeedsUser as e:
                res = f"NEEDS_USER: {e}"
            except netfetch.NetworkDown as e:
                res = f"network down: {e}"
            except Exception as e:      # noqa: BLE001 (a source not read is logged; the rest go on)
                res = f"ERROR: {str(e)[:200]}"
            w.writerow([dt.datetime.now().isoformat(timespec="minutes"), r["id"], r["state"], r["what"], res])
            lf.flush()
            print(r["id"], r["state"], r["what"][:50], "->", res[:140], flush=True)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
