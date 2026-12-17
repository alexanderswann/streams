"""Every stream-insect source the agency inventory lists that benthic.py's readers don't take samples from: stored, so
that each is read once and kept (the map shows only what has a use). One row of data/insect_sources.csv a source:
its inventory id, address, and how to read it (kind):

  page      one address saved as it answers (a hatch chart, a report page, a PDF, a data file, a landing page)
  nps       an NPS DataStore reference (its profile address or number): every file of it
  arcgis    an ArcGIS service or layer: each layer's rows inside the maps' boxes (a table: its rows), as JSON
  arcitem   an ArcGIS Online item: its description and data (a web map's layers are listed, not queried)
  dataone   a DataONE/KNB package: its metadata and data objects
  api       public JSON endpoints a site's own map loads: each saved as it answers

Files go to STORE/_stored/<id>/ (the external drive), kept DAYS days, the last good copy kept when a download fails
(netfetch); one request at a time, PACE seconds apart; no query beyond the maps' boxes. What each read gave is
STORE/_stored/manifest.json: {id: {when, ok, why, files: [[name, bytes]], rows: n}}; update() returns it.
A source that answers with a sign-in, a CAPTCHA or a block is recorded not ok with the reason, never worked around.
"""
import csv
import datetime as dt
import json
import os
import re
import time
import urllib.parse

import netfetch
from benthic_files import REFUSING

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
CAP = 300_000_000          # a file over this many bytes is listed, not downloaded
ROWS = 200_000             # rows of one layer in one box, at most
DENIED = {"nysl.ptfs.com"}   # 403 Access Denied, to its robots.txt too (2026-12-16): the user saves these by hand
BLOCK = re.compile(r"captcha|incapsula|imperva|access denied|are you a robot|enable javascript and cookies|"
                   r"not authorized|please sign in|login required", re.I)


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:120] or "file"


def _page(url, p, pace, binary_ok=True):
    """One address to file p; returns its bytes (raises when it isn't an answer worth keeping)."""
    if urllib.parse.urlparse(url).netloc in REFUSING:
        raise netfetch.FetchError("the file's host refuses Claude's agents by name")
    q = netfetch.fetch("GET", url, tries=3, timeout=300, headers=UA, ok=lambda r: r.ok)
    time.sleep(pace)
    head = q.content[:6000].decode("utf-8", "ignore") if "text" in q.headers.get("content-type", "") else ""
    if head and BLOCK.search(head) and len(q.content) < 20000:
        raise netfetch.FetchError(f"the page answers with a block or sign-in ({BLOCK.search(head).group(0)})")
    if not q.content:
        raise netfetch.FetchError("an empty answer")
    if not p.lower().endswith((".html", ".htm")) and q.content[:100].lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise netfetch.FetchError("a web page in place of the file")
    open(p + ".tmp", "wb").write(q.content)
    os.replace(p + ".tmp", p)
    return len(q.content)


def _ext(url, ctype):
    e = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
    if e in (".pdf", ".csv", ".xlsx", ".xls", ".zip", ".txt", ".json", ".xml", ".docx", ".doc", ".html", ".htm"):
        return e
    return ".pdf" if "pdf" in ctype else ".json" if "json" in ctype else ".csv" if "csv" in ctype else ".html"


def _json(url, pace, **kw):
    q = netfetch.fetch("GET", url, tries=3, timeout=120, headers=UA, **kw)
    time.sleep(pace)
    return q.json()


def read_page(row, d, pace):
    url = row["url"]
    h = netfetch.fetch("GET", url, tries=3, timeout=300, headers=UA, ok=lambda r: r.ok)
    time.sleep(pace)
    ct = h.headers.get("content-type", "")
    if "text" in ct and BLOCK.search(h.content[:6000].decode("utf-8", "ignore")) and len(h.content) < 20000:
        raise netfetch.FetchError("the page answers with a block or sign-in")
    p = os.path.join(d, "page" + _ext(url, ct))
    open(p, "wb").write(h.content)
    files = [[os.path.basename(p), len(h.content)]]
    if row.get("follow") == "1" and "html" in ct:
        # a landing page for a data file: the data files it links (not over CAP bytes; 20 at most), a GitHub "blob" as raw
        seen = []
        for href in re.findall(r'href="([^"]+)"', h.content.decode("utf-8", "ignore")):
            u = urllib.parse.urljoin(url, href.replace("&amp;", "&")).replace("github.com/", "github.com/", 1)
            u = re.sub(r"(github\.com/[^/]+/[^/]+)/blob/", r"\1/raw/", u)
            if re.search(r"\.(csv|xlsx|xls|zip|txt|json|pdf|docx)(\?|$)", u, re.I) and u not in seen:
                seen.append(u)
        seen.sort(key=lambda u: urllib.parse.urlparse(u).netloc in DENIED)
        for u in seen[:20]:      # one link that doesn't answer leaves the others read, and is listed as not read
            name = os.path.basename(urllib.parse.urlparse(u).path)
            if urllib.parse.urlparse(u).netloc in DENIED:
                files.append([name + " (not downloaded: the host denies this client)", 0])
                continue
            try:
                files += _files([(name, u, None)], d, pace)
            except netfetch.FetchError as e:
                files.append([f"{name} (not downloaded: {netfetch._short(e)[:80]})", 0])
    return files, None


def read_api(row, d, pace):
    """Each address of the url field (space-separated) saved as it answers; "POST:<url>" sends an empty JSON query."""
    out = []
    for k, u in enumerate(row["url"].split()):
        post = u.startswith("POST:")
        u = u[5:] if post else u
        kw = {"data": "{}", "headers": {**UA, "Content-Type": "application/json"}} if post else {"headers": UA}
        q = netfetch.fetch("POST" if post else "GET", u, tries=3, timeout=300, ok=lambda r: r.ok, **kw)
        time.sleep(pace)
        q.json()                                    # an API's answer: JSON or it is not one
        p = os.path.join(d, f"answer{k}.json")
        open(p + ".tmp", "wb").write(q.content)
        os.replace(p + ".tmp", p)
        out.append([os.path.basename(p), len(q.content)])
    return out, None


def _files(files, d, pace):
    out = []
    for name, url, size in files:
        p = os.path.join(d, _safe(name))
        if size and size > CAP:
            out.append([name + " (not downloaded: over the size cap)", size])
            continue
        n = _page(url, p, pace)
        out.append([os.path.basename(p), n])
    return out


def read_nps(row, d, pace):
    m = re.search(r"(?:Profile/|q=|Reference/)(\d{5,8})", row["url"]) or re.search(r"\b(\d{6,8})\b", row["url"])
    if not m:
        raise netfetch.FetchError("no NPS reference number in the address")
    j = _json(f"https://irmaservices.nps.gov/datastore/v7/rest/Profile?q={m.group(1)}", pace)
    if not j and os.path.exists(os.path.join(d, "profile.json")):
        j = [json.load(open(os.path.join(d, "profile.json")))]    # the API answered [] (2026-12-15): the kept profile
    if not j:
        raise netfetch.FetchError("NPS DataStore has no such reference")
    res = [(r.get("fileName"), r.get("downloadLink"), None) for r in j[0].get("linkedResources") or []] + \
          [(r.get("fileName"), r.get("url"), None) for r in j[0].get("filesAndLinks") or []]
    open(os.path.join(d, "profile.json"), "w").write(json.dumps(j[0]))
    return _files([r for r in res if r[1] and "DownloadFile" in r[1]], d, pace), None


def read_arcgis(row, d, pace, area, box):
    url = row["url"].split("?")[0].rstrip("/")
    m = re.match(r"(.*/(?:FeatureServer|MapServer))(?:/(\d+))?$", url)
    if not m:
        raise netfetch.FetchError("not an ArcGIS service address")
    base, one = m.group(1), m.group(2)
    info = _json(base + "?f=json", pace)
    if "error" in info:
        raise netfetch.FetchError(f"service: {info['error'].get('message')}")
    ids = [int(one)] if one else [x["id"] for x in info.get("layers", []) + info.get("tables", [])]
    files, rows = [], 0
    for i in ids:
        li = _json(f"{base}/{i}?f=json", pace)
        if "error" in li or li.get("type") not in (None, "Feature Layer", "Table"):
            continue
        geo = bool(li.get("geometryType"))
        page = min(int(li.get("maxRecordCount") or 1000), 2000)
        feats = []
        qs = [(None, None)] if not geo else [(area, box)]
        for area, b in qs:
            p = {"where": "1=1", "outFields": "*", "f": "json", "returnGeometry": "true" if geo else "false"}
            if geo:
                p.update(geometry=",".join(f"{v:.5f}" for v in b), geometryType="esriGeometryEnvelope", inSR=4326,
                         spatialRel="esriSpatialRelIntersects", outSR=4326)
            cnt = _json(f"{base}/{i}/query?" + urllib.parse.urlencode({**p, "returnCountOnly": "true"}), pace)
            if not isinstance(cnt, dict) or "count" not in cnt:      # an error reply is not an empty layer
                why = cnt.get("error", {}).get("message") if isinstance(cnt, dict) else "no count"
                raise netfetch.FetchError(f"layer {i}: {why}")
            n = cnt["count"]
            if not n:
                continue
            js = _json(f"{base}/{i}/query?" + urllib.parse.urlencode({**p, "resultOffset": 0,
                                                                    "resultRecordCount": page}), pace)
            if "error" in js and "agination" in str(js["error"].get("message")):
                # a layer that can't page: its object ids first, then the rows `page` ids at a time
                ids_ = _json(f"{base}/{i}/query?" + urllib.parse.urlencode({**p, "returnIdsOnly": "true"}), pace)
                oids = ids_.get("objectIds") or []
                for k in range(0, min(len(oids), ROWS), page):
                    js = _json(f"{base}/{i}/query?" + urllib.parse.urlencode(
                        {**p, "objectIds": ",".join(map(str, oids[k:k + page]))}), pace)
                    if "error" in js:
                        raise netfetch.FetchError(f"layer {i}: {js['error'].get('message')}")
                    feats += [dict(f, area=area) for f in js.get("features", [])]
                continue
            for off in range(0, min(n, ROWS), page):
                if off:
                    js = _json(f"{base}/{i}/query?" + urllib.parse.urlencode({**p, "resultOffset": off,
                                                                            "resultRecordCount": page}), pace)
                if "error" in js:
                    raise netfetch.FetchError(f"layer {i}: {js['error'].get('message')}")
                feats += [dict(f, area=area) for f in js.get("features", [])]
        if feats or not geo:
            p = os.path.join(d, f"layer{i}_{_safe(li.get('name', ''))}__{area}.json")
            json.dump({"layer": li.get("name"), "fields": [f["name"] for f in li.get("fields", [])],
                       "features": feats}, open(p, "w"), separators=(",", ":"))
            files.append([os.path.basename(p), os.path.getsize(p)])
            rows += len(feats)
    if not files:
        files = [["(no rows inside any map's box)", 0]]
    open(os.path.join(d, "service.json"), "w").write(json.dumps(info))
    return files, rows


def read_arcitem(row, d, pace):
    m = re.search(r"([0-9a-f]{32})", row["url"])
    if not m:
        raise netfetch.FetchError("no ArcGIS item id in the address")
    j = _json(f"https://www.arcgis.com/sharing/rest/content/items/{m.group(1)}?f=json", pace)
    if "error" in j:
        raise netfetch.FetchError(f"item: {j['error'].get('message')}")
    open(os.path.join(d, "item.json"), "w").write(json.dumps(j))
    files = [["item.json", os.path.getsize(os.path.join(d, "item.json"))]]
    try:
        dj = _json(f"https://www.arcgis.com/sharing/rest/content/items/{m.group(1)}/data?f=json", pace)
        open(os.path.join(d, "data.json"), "w").write(json.dumps(dj))
        files.append(["data.json", os.path.getsize(os.path.join(d, "data.json"))])
    except Exception:  # noqa: BLE001 (an item with no data: its description is what there is)
        pass
    return files, None


def read_dataone(row, d, pace):
    m = re.search(r"(doi:10\.\d+/[A-Za-z0-9._-]+|10\.\d+/[A-Za-z0-9._-]+)", urllib.parse.unquote(row["url"]))
    if not m:
        raise netfetch.FetchError("no identifier in the address")
    pid = m.group(1) if m.group(1).startswith("doi:") else "doi:" + m.group(1)
    j = _json("https://cn.dataone.org/cn/v2/query/solr/?" + urllib.parse.urlencode(
        {"q": f'id:"{pid}"', "fl": "documents,resourceMap", "wt": "json"}), pace)
    docs = (j["response"]["docs"] or [{}])[0].get("documents", [])
    files = []
    for oid in docs:
        if oid == pid:
            continue
        files += _files([(oid.replace(":", "_") + ".dat", "https://knb.ecoinformatics.org/knb/d1/mn/v2/object/"
                          + urllib.parse.quote(oid, safe=""), None)], d, pace)
    meta = _page("https://knb.ecoinformatics.org/knb/d1/mn/v2/object/" + urllib.parse.quote(pid, safe=""),
                 os.path.join(d, "metadata.xml"), pace)
    return files + [["metadata.xml", meta]], None


KINDS = dict(api=read_api, page=read_page, nps=read_nps, arcitem=read_arcitem, dataone=read_dataone)


def update(store, csv_path, days, pace, area, box, only=None):
    """Read every source of the CSV (or the ids in `only`) that is missing or older than `days` days: a page or file
    once, an ArcGIS service's rows inside `box` (W, S, E, N) of `area`; the manifest (key id, or id@area for a service)."""
    root = os.path.join(store, "_stored")
    os.makedirs(root, exist_ok=True)
    mp = os.path.join(root, "manifest.json")
    man = json.load(open(mp)) if os.path.exists(mp) else {}
    for row in csv.DictReader(open(csv_path)):
        i = row["id"]
        if only and i not in only:
            continue
        key = f"{i}@{area}" if row["kind"] == "arcgis" else i
        old = man.get(key)
        # a read is kept `days` days; one that failed is not tried again for a week (a dead address, a blocked page)
        if old and old["when"] > (dt.datetime.now() - dt.timedelta(days=days if old.get("ok") else 7)).isoformat() \
                and os.environ.get("REFRESH") != "1" and not only:
            continue
        d = os.path.join(root, i)
        os.makedirs(d, exist_ok=True)
        try:
            if row["kind"] == "arcgis":
                files, n = read_arcgis(row, d, pace, area, box)
            else:
                files, n = KINDS[row["kind"]](row, d, pace)
            man[key] = dict(when=dt.datetime.now().isoformat(timespec="seconds"), ok=True, why="", files=files, rows=n)
        except Exception as e:                      # noqa: BLE001 (this source goes unread; the last good copy stays)
            why = netfetch._short(e)[:300]
            print(f"NOTE: {key} not read ({why})")
            man[key] = dict(old, why_not=why) if old and old.get("ok") else dict(
                when=dt.datetime.now().isoformat(timespec="seconds"), ok=False, why=why, files=[], rows=None)
        tmp = mp + ".tmp"
        json.dump(man, open(tmp, "w"), indent=0)
        os.replace(tmp, mp)
    return man
