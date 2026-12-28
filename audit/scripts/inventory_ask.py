#!/usr/bin/env python3
"""The questions the inventory's proofs need answered by the servers, and their kept answers (2026-12-25).

inventory_settle.py takes a row as read only when what was read is all the row names. Two things a manifest line does not
say, and the server is asked for them, once each:

  services   what a service holds: its layers and its tables (11g_stored.py reads layers and never says it left a table;
             store.py reads the layers whose names are about the row's subject)
  items      what an ArcGIS Online item is: the service or file it leads to, or the layers its map holds
  images     what an image service holds: its bands, and whether it is a stack of many slices (years, scenarios), of
             which 11g_stored.py reads the first
  counts     how many features a layer has inside a map's box, where the manifest has none of them: a server that sends
             its features without their shapes gives a layer that reads as empty
  portals    what an open-data portal's page leads to (data.gov, a state's CKAN or Socrata site): the addresses of the
             dataset's services and files, so that a row whose address is the page can be compared with what was read
  files      whether a data file answers, its size and type; its first bytes only, the file is not taken
  erddap     where every data set of an ERDDAP server lies (buoys, stations, cruises): one question a server, its own list

Answers are kept in audit/inventory/ (committed: the proof of the rows they settle), one JSON line per question with the
day it was asked; a question answered before is not asked again (--again asks the ones that got an error). Every request
goes through scripts/netfetch.py: one at a time per host, PAUSE apart, HOSTS hosts at once; a host that refuses Claude's
agents by name is refused there.

    .venv/bin/python audit/scripts/inventory_ask.py services|items|images|counts|portals|files|erddap FILE [--again] [--pause S]
    (FILE: one question a line; S: seconds between two questions to one host, for a host with a low limit)
"""
import datetime as dt, html, json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, f"{ROOT}/scripts")
ANSWERS = f"{ROOT}/audit/inventory"
PAUSE, HOSTS, TIMEOUT = 1.0, 8, 40
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
FILES = dict(services="services.jsonl", items="items.jsonl", images="images.jsonl", counts="counts.jsonl",
             portals="portals.jsonl", files="files.jsonl", erddap="erddap.jsonl")
_lock = threading.Lock()
# An access key inside an address. California's portals print one of EDI's in every link to an EDI file (542 links,
# 2026-12-25): it is the agency's, so it is never kept here, and an address that needs one is not asked.
KEY = re.compile(r"(?i)([?&;](?:key|api_?key|token|access_token|sig|signature|password|pwd|x-amz-[a-z-]+|awsaccesskeyid|"
                 r"subscription-key|client_secret)=)[^&;\s\"\\]+")
NO_KEY = "KEY-NOT-KEPT"


def keyless(text):
    """A text with the access keys taken out of its addresses."""
    return KEY.sub(r"\1" + NO_KEY, text)


def load(kind, folder=None):
    """{question: answer} of the kept answers."""
    p = os.path.join(folder or ANSWERS, FILES[kind])
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return {a["q"]: a for a in map(json.loads, map(keyless, f))}


def save(kind, answers, folder=None):
    p = os.path.join(folder or ANSWERS, FILES[kind])
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        for q in sorted(answers):
            f.write(keyless(json.dumps(answers[q], ensure_ascii=False, separators=(",", ":"))) + "\n")
    os.replace(p + ".tmp", p)


def _json(url, post=False, **p):
    import netfetch
    p.setdefault("f", "json")
    r = (netfetch.post(url, data=p, headers=UA, timeout=TIMEOUT) if post
         else netfetch.get(url, params=p, headers=UA, timeout=TIMEOUT))
    if r.status_code == 429:
        raise ValueError("HTTP 429")
    try:
        js = r.json()
    except ValueError:
        raise ValueError(f"HTTP {r.status_code}, no JSON")
    if isinstance(js, dict) and js.get("error"):
        raise ValueError(f"the server's error {json.dumps(js['error'])[:160]}")
    return js


def ask_service(url):
    """A service's layers [[id, name, type, holds others]] and tables [[id, name]]; an address with a layer number: that
    layer's own name and type."""
    js = _json(url)
    if re.search(r"/\d+$", url):
        return dict(name=js.get("name", ""), type=js.get("type", ""), geometry=js.get("geometryType") or "")
    if "layers" not in js and "tables" not in js:
        raise ValueError("no layer list in its answer")
    return dict(layers=[[l["id"], str(l.get("name", "")), l.get("type", ""), bool(l.get("subLayerIds"))]
                        for l in js.get("layers") or []],
                tables=[[l["id"], str(l.get("name", ""))] for l in js.get("tables") or []])


def ask_item(i):
    """An ArcGIS Online item: its type and address, and for a map or app the services its layers are."""
    base = f"https://www.arcgis.com/sharing/rest/content/items/{i}"
    js = _json(base)
    out = dict(type=js.get("type", ""), title=js.get("title", ""), url=js.get("url") or "", access=js.get("access", ""))
    if out["type"] in ("Web Map", "Web Mapping Application", "Web Experience", "Dashboard", "StoryMap", "Hub Page",
                       "Hub Site Application", "Web Scene"):
        time.sleep(PAUSE)
        try:
            t = json.dumps(_json(f"{base}/data"))
            out["holds"] = sorted(set(re.findall(r"https?://[^\s\"'\\]+?/(?:Feature|Map|Image)Server(?:/\d+)?", t)))
            out["maps"] = sorted(set(re.findall(r'"(?:webmap|itemId|mapItemId)": ?"([0-9a-f]{32})"', t)) - {i})
        except ValueError as e:
            out["holds"], out["note"] = [], str(e)[:120]
    return out


def ask_image(url):
    """An image service: bands, slices (a multidimensional service: its variables and how many slices), cell size."""
    js = _json(url)
    if "pixelType" not in js and "bandCount" not in js:
        raise ValueError("no image description in its answer")
    out = dict(name=js.get("name", ""), bands=js.get("bandCount"), cell=js.get("pixelSizeX"), can=js.get("capabilities"),
               many=bool(js.get("hasMultidimensions")), time=bool(js.get("timeInfo")))
    if out["many"]:
        time.sleep(PAUSE)
        try:
            v = (_json(f"{url}/multiDimensionalInfo").get("multidimensionalInfo") or {}).get("variables") or []
            out["variables"] = [[x.get("name"), [[y.get("name"), len(y.get("values") or [])] for y in x.get("dimensions") or []]]
                                for x in v]
        except ValueError as e:
            out["note"] = str(e)[:120]
    return out


def ask_count(q):
    """`<layer address> <w,s,e,n>`: how many of the layer's features lie in the box; `<address> *`: how many rows it has."""
    url, box = q.split(" ")
    here = {} if box == "*" else dict(geometry=box, geometryType="esriGeometryEnvelope", inSR=4326, returnGeometry="false",
                                      spatialRel="esriSpatialRelIntersects")
    js = _json(f"{url}/query", post=True, where="1=1", returnCountOnly="true", **here)
    if js.get("count") is None:
        raise ValueError("no count in its answer")
    return dict(n=int(js["count"]))


CKAN = r"data\.ca\.gov|publish\.data\.ca\.gov|data\.cnra\.ca\.gov|data\.virginia\.gov|catalog\.data\.gov"
SOCRATA = r"opendata\.maryland\.gov|data\.cityofnewyork\.us|datahub\.transportation\.gov|data\.(?:ct|delaware|ny|nj|oregon|wa|pa|texas|ri|vermont|medicaid|bayareametro)\.gov"
PORTAL = re.compile(rf"(?i)https?://(?:({CKAN})/(?:[a-z]+/)?dataset/([^/?#\s;,)]+)|({SOCRATA})/(?:d/|resource/|[\w%-]+/[\w%-]+/)(\w{{4}}-\w{{4}}))\b")


def portal_pages(url):
    """The portal pages an address field names, in the one form they are asked in."""
    return list(dict.fromkeys(f"https://{m[1].lower()}/dataset/{m[2]}" if m[1] else f"https://{m[3].lower()}/d/{m[4]}"
                              for m in PORTAL.finditer(url)))


def ask_portal(url):
    """A portal's page of a dataset: its title, the addresses it leads to [[name, address]], whether the portal holds the
    rows itself (own) and, from data.gov, the box it says the data lie in (place: west, south, east, north)."""
    host, _, key = url.split("/", 2)[2].partition("/")
    key = key.split("/")[-1]
    if host == "catalog.data.gov":              # its own API is gone since 2026: the page's links
        import netfetch
        r = netfetch.get(url, headers=UA, timeout=TIMEOUT)
        if r.status_code != 200:
            raise ValueError(f"HTTP {r.status_code}")
        got = [html.unescape(h) for h in re.findall(r'href="(https?://[^"]+)"', r.text)]
        t = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", r.text)
        site = r"(?i)//([\w.-]+\.)?(data\.gov|gsa\.gov|gsaig\.gov|usa\.gov|cloudflare\.com|performance\.gov)/|github\.com/GSA"
        w = re.search(r'(?is)<th scope="row">spatial</th>\s*<td>\s*' + r",\s*".join([r"(-?[\d.]+)"] * 4) + r"\s*</td>", r.text)
        return dict(title=re.sub(r"<[^>]+>|\s+", " ", t[1]).strip()[:200] if t else "", own=False,
                    place=[float(x) for x in w.groups()] if w else None,
                    links=[["", h] for h in dict.fromkeys(got) if not re.search(site, h + "/")])
    if re.fullmatch(CKAN, host):
        js = _json(f"https://{host}/api/3/action/package_show", id=key)["result"]
        return dict(title=str(js.get("title") or "")[:200], own=False,
                    links=[[f"{x.get('name') or ''} ({x.get('format') or ''})"[:120], x["url"]] for x in js.get("resources") or [] if x.get("url")])
    js = _json(f"https://{host}/api/views/{key}.json")
    meta, links = js.get("metadata") or {}, []
    for x in meta.get("additionalAccessPoints") or []:
        links += [[str(x.get("title") or "")[:120], u] for u in (x.get("urls") or {}).values() if u]
    links += [["", u] for u in (meta.get("accessPoints") or {}).values() if u]
    return dict(title=str(js.get("name") or "")[:200], own=js.get("viewType") in ("tabular", "geo"), links=links)


def ask_file(url):
    """A data file: its size and type by its headers and first bytes."""
    import netfetch
    r = netfetch.get(url, headers=dict(UA, Range="bytes=0-1023"), timeout=TIMEOUT, stream=True)
    try:
        if r.status_code not in (200, 206):
            raise ValueError(f"HTTP {r.status_code}")
        head = next(r.iter_content(1024), b"")
    finally:
        r.close()
    n = r.headers.get("Content-Range", "").rpartition("/")[2] if r.status_code == 206 else r.headers.get("Content-Length", "")
    tp = r.headers.get("Content-Type", "").split(";")[0]
    if head.lstrip()[:15].lower().startswith((b"<!doctype html", b"<html")) and not re.search(r"(?i)\.html?$", url.split("?")[0]):
        raise ValueError("a web page came, not the file")
    return dict(bytes=int(n) if n.isdigit() else None, type=tp, head=head[:4].decode("latin-1"))


ERDDAP = re.compile(r"(?i)(https?://[^/\s]+/(?:[\w-]+/)*erddap)/(?:tabledap|griddap)/([\w.-]+?)(?:\.\w+)?(?:\?.*)?$")


def ask_erddap(base):
    """`https://<host>/erddap`: {data set: [west, south, east, north]} of its table allDatasets, for the sets the portals'
    pages lead to (a server lists up to 24,000); a set with no place is left out."""
    ours = {m[2] for a in load("portals").values() for _n, u in a.get("links", []) if (m := ERDDAP.match(u.strip())) and m[1] == base}
    t = _json(f"{base}/tabledap/allDatasets.json?datasetID,minLongitude,minLatitude,maxLongitude,maxLatitude", f=None)["table"]
    return dict(sets={i: b for i, *b in t["rows"] if None not in b and i in ours})


ASK = dict(erddap=ask_erddap, files=ask_file, portals=ask_portal, services=ask_service, items=ask_item, images=ask_image, counts=ask_count)


def host_of(kind, q):
    return "www.arcgis.com" if kind == "items" else urlsplit(q).netloc


BUSY = re.compile(r"\bHTTP 429\b|\"code\": 429\b")


def run(kind, questions, again=False, folder=None, ask=None, every=100, stop_after=4, pause=PAUSE):
    """Ask what has no answer yet. A host is left for this run, its other questions unasked, when it fails `stop_after`
    times in a row, and at once when it says there were too many requests (HTTP 429): that is no answer, and is not kept.
    (2026-12-25: catalog.data.gov said so 719 times in one run, and this went on asking.)"""
    kept = load(kind, folder)
    keyed = [q for q in questions if KEY.search(q)]
    if keyed:
        print(f"{kind}: {len(keyed)} addresses carry an access key; not asked", flush=True)
        questions = [q for q in questions if not KEY.search(q)]
    todo = [q for q in dict.fromkeys(questions) if q not in kept or again and "error" in kept[q]]
    by = {}
    for q in todo:
        by.setdefault(host_of(kind, q), []).append(q)
    ask, done = ask or ASK[kind], [0]
    print(f"{kind}: {len(todo)} questions to {len(by)} hosts ({len(questions) - len(todo)} answered before)", flush=True)

    def one_host(host):
        bad = 0
        for q in by[host]:
            t0 = time.time()
            try:
                a = ask(q)
                bad = 0
            except Exception as e:           # noqa: BLE001 (the answer to this question is that there was none)
                if BUSY.search(str(e)):
                    print(f"  {host}: too many requests, it says (HTTP 429); left alone", flush=True)
                    return
                a = dict(error=f"{type(e).__name__}: {str(e)[:200]}")
                bad = 0 if isinstance(e, ValueError) else bad + 1
            a = dict(q=q, day=dt.date.today().isoformat(), **a)
            with _lock:
                kept[q] = a
                done[0] += 1
                if done[0] % every == 0 or pause > 3 and done[0] % 20 == 0:
                    save(kind, kept, folder)
                    print(f"  {done[0]} of {len(todo)}", flush=True)
            if bad >= stop_after:
                print(f"  {host}: {bad} questions in a row without an answer; the rest not asked", flush=True)
                return
            time.sleep(max(0, pause - (time.time() - t0)) if ask in ASK.values() else 0)
    with ThreadPoolExecutor(HOSTS) as ex:
        list(ex.map(one_host, sorted(by, key=lambda h: -len(by[h]))))
    save(kind, kept, folder)
    print(f"{kind}: {done[0]} asked, {sum('error' in kept[q] for q in todo if q in kept)} with an error", flush=True)
    return kept


if __name__ == "__main__":
    args, pause = [a for a in sys.argv[1:] if a != "--again"], PAUSE
    if "--pause" in args:
        i = args.index("--pause")
        pause = max(PAUSE, float(args[i + 1]))
        del args[i:i + 2]
    if len(args) != 2 or args[0] not in ASK:
        sys.exit(__doc__)
    with open(args[1], encoding="utf-8") as fh:
        run(args[0], [ln.strip() for ln in fh if ln.strip()], again="--again" in sys.argv, pause=pause)
