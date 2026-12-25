"""Shared bits of the fetch desk: where things are, the card list built from the inventory's needs_user rows, URL matching.
Paths come from the environment so a test can run in a scratch folder: FD_DOWNLOADS (~/Downloads), FD_INBOX (~/fishing-inbox),
USER_FETCHED (scripts/userfiles.py: ~/fishing-inbox/user-fetched)."""
import os, re, csv, json, hashlib, base64
from urllib.parse import urlparse, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DOWNLOADS = os.environ.get("FD_DOWNLOADS") or os.path.expanduser("~/Downloads")
INBOX = os.environ.get("FD_INBOX") or os.path.expanduser("~/fishing-inbox")
FETCHED = os.environ.get("USER_FETCHED") or os.path.join(INBOX, "user-fetched")
STATE = os.path.join(INBOX, ".fetchdesk")
ARRIVALS = os.path.join(INBOX, "arrivals.csv")
DECISIONS_DIR = os.path.join(INBOX, "decisions")
DESK = os.path.join(INBOX, "fetch-desk.html")
INVENTORY = os.path.join(REPO, "data", "agency_inventory.csv")
KINDS = ("click", "signin", "email", "terms", "savepage")
ARRIVAL_COLS = ["when", "file", "how", "ids", "dest", "bytes", "sha256", "processed"]


def norm_url(u):
    """host + path (no scheme, www, query, fragment, trailing slash), lower case: what two addresses of one download share."""
    u = (u or "").strip()
    p = urlparse(u if "://" in u else "http://" + u)
    host = p.netloc.lower().removeprefix("www.")
    return host + unquote(p.path).rstrip("/").lower()


def first_urls(cell):
    return [x for x in re.split(r"\s+;\s+|\s+", (cell or "").strip()) if x.startswith("http")]


def classify(row):
    """What the user has to do for a needs_user row: click | signin | email | terms | savepage."""
    e = (row["evidence"] + " " + row.get("product", "")).lower()
    if re.search(r"decide on (the )?terms|terms (of use|of service|forbid|need|must)|licen[cs]e (agreement|terms)|eula|data use agreement", e) and \
            not re.search(r"captcha|bot check", e):
        return "terms"
    if re.search(r"e-?mail (a |the )?(request|to)|request (form|by e-?mail|from)|data request|order form|write to|mailto:|send (a )?request", e):
        return "email"
    if re.search(r"sign.?in|log.?in|password|api key|token|register|account", e) and not re.search(r"captcha|bot check", e):
        return "signin"
    if re.search(r"save (the |this )?(web )?page|web page|no file|html page", e) and not re.search(r"download|\.zip|\.csv|\.gdb|\.shp|\.pdf|file", e):
        return "savepage"
    return "click"


def load_miles(notes):
    """adds_miles by id from the notes folder's needs_user.csv, when there is one."""
    out = {}
    p = os.path.join(notes or "", "needs_user.csv")
    if notes and os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            try:
                out[r["id"]] = float(r.get("adds_miles") or 0)
            except ValueError:
                pass
    return out


WEIGHT = {"missing": 3.0, "partial": 2.0, "read": 1.0}


def cell_values(matrix=os.path.join(REPO, "audit", "tables", "coverage_matrix.csv")):
    """{(map, state, kind): (weight, number of unread products)} for every cell the coverage matrix fails: a cell nobody read
    counts 3, a partly read one 2, one read but for a product still unread 1; the weight is shared between the products
    still unread there (one card fills only its share)."""
    csv.field_size_limit(10**9)
    out = {}
    if not os.path.exists(matrix):
        return out
    for c in csv.DictReader(open(matrix, encoding="utf-8")):
        if c["ok"] != "FAIL":
            continue
        n = max(1, len([x for x in (c.get("unread") or "").split(" | ") if x.strip()]))
        out[(c["map"], c["state"], c["kind"])] = (WEIGHT.get(c["status"], 1.0), n)
    return out


def row_cells(r, cv):
    """The failing cells (map, state, kind) a needs_user row would fill: its maps x its states (a US row: the states it covers) x its kind."""
    maps = [m for m in re.split(r"[,; ]+", r.get("maps") or "") if m]
    sts = [r["state"]] if r["state"] != "US" else re.findall(r"\b[A-Z]{2}\b", (r.get("covers") or "").split("(")[0])
    return {(m, s, r["kind"]) for m in maps for s in sts if (m, s, r["kind"]) in cv}


def cards(notes=None, inventory=INVENTORY):
    """One card per download: rows sharing one address are one card. Sorted by kind, then miles added, then maps."""
    miles = load_miles(notes)
    groups = {}
    allrows = list(csv.DictReader(open(inventory, encoding="utf-8")))
    known = {m for r in allrows if re.fullmatch(r"[a-z_0-9]+(, ?[a-z_0-9]+)*", r.get("maps") or "") for m in re.split(r", ?", r["maps"])}
    for r in allrows:
        if r["status"] != "needs_user":
            continue
        urls = first_urls(r["url"]) or first_urls(r["evidence"])
        if not urls:
            continue
        key = norm_url(urls[0])
        g = groups.setdefault(key, {"key": hashlib.sha1(key.encode()).hexdigest()[:10], "ids": [], "rows": [], "urls": []})
        g["ids"].append(r["id"]); g["rows"].append(r)
        for u in urls:
            if u not in g["urls"]:
                g["urls"].append(u)
    out = []
    cv = cell_values()
    for g in groups.values():
        r = g["rows"][0]
        cells = set().union(*[row_cells(x, cv) for x in g["rows"]])
        value = round(sum(cv[c][0] / cv[c][1] for c in cells), 2)
        kinds = [classify(x) for x in g["rows"]]
        kind = next((k for k in KINDS if k in kinds), "click")
        maps = sorted({m for x in g["rows"] for m in re.split(r"[,; ]+", x.get("maps") or "") if m in known})
        what = re.sub(r"\s+", " ", r.get("holds") or r["product"])[:220]
        mail = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", " ".join(x["evidence"] for x in g["rows"]))
        out.append({"key": g["key"], "kind": kind, "ids": g["ids"], "states": sorted({x["state"] for x in g["rows"]}),
                    "title": r["product"][:160], "host": urlparse(g["urls"][0]).netloc, "url": g["urls"][0], "urls": g["urls"][:4],
                    "what": what, "miles": max([miles.get(i, 0) for i in g["ids"]] or [0]), "maps": maps,
                    "value": value, "cells": len(cells), "cellmaps": len({c[0] for c in cells}),
                    "email": mail.group(0) if mail else "", "note": re.sub(r"\s+", " ", r["evidence"])[:400],
                    "folders": [f"{x['state'].lower()}/{x['id']}" for x in g["rows"]]})
    out.sort(key=lambda c: (KINDS.index(c["kind"]), -c["value"], -c["cellmaps"], -len(c["maps"]), c["title"]))
    return out


def url_index(cs):
    """normalized address -> card, for every address of every card."""
    idx = {}
    for c in cs:
        for u in c["urls"]:
            idx.setdefault(norm_url(u), c)
    return idx


def match_url(u, idx):
    """The card an address belongs to: the same host+path, else the longest card address that is a prefix of it."""
    n = norm_url(u)
    if n in idx:
        return idx[n]
    best = None
    for k, c in idx.items():
        if n.startswith(k + "/") and (best is None or len(k) > len(best[0])):
            best = (k, c)
    return best[1] if best else None


def page_name_url(fn):
    """The address a bookmarklet-saved page was taken from (fetchdesk-page__<base64url>.html), or None."""
    m = re.match(r"fetchdesk-page__([A-Za-z0-9_-]+)(?: \(\d+\))?\.html?$", fn)
    if not m:
        return None
    s = m.group(1); s += "=" * (-len(s) % 4)
    try:
        return base64.urlsafe_b64decode(s).decode("utf-8", "ignore")
    except Exception:
        return None


def read_arrivals():
    if not os.path.exists(ARRIVALS):
        return []
    return list(csv.DictReader(open(ARRIVALS, encoding="utf-8")))


# ---- the downloads the build already has a reader for (ready.csv): a file goes to the folder its reader looks in
def ready():
    with open(os.path.join(HERE, "ready.csv"), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _item(u):
    """What names a source in an address: a ScienceBase item id (its page and its file addresses differ), else host+path (+ query)."""
    m = re.search(r"sciencebase\.gov/catalog/(?:item|file/get)/([0-9a-f]{24})", u or "")
    return m.group(1) if m else norm_url(u) + "?" + urlparse(u or "").query


def plain_name(fn):
    """A browser's " (1)" before the extension taken off."""
    return re.sub(r" ?\(\d+\)(?=\.[A-Za-z0-9.]+$)", "", fn)


def falls_state(path):
    """The state (two letters) of a World Waterfall Database list: every state's file is named waterfalls.kmz and says no
    state, so it is the one most of its points lie in. None for any other .kmz, and without the Census's state file."""
    import collections, zipfile
    shp = next((p for r in (REPO, "/Users/mac/Fishing") if os.path.exists(p := f"{r}/data/raw/_national/tl_2024_us_state.zip")), None)
    try:
        with zipfile.ZipFile(path) as z:
            k = z.read("doc.kml").decode("utf-8", "replace")
    except (KeyError, OSError, zipfile.BadZipFile):
        return None
    xy = [(float(a), float(b)) for a, b in re.findall(r"<coordinates>\s*(-?\d+\.?\d*),(-?\d+\.?\d*)", k)]
    if "worldwaterfalldatabase.com/waterfall/" not in k or not xy or not shp:
        return None
    import geopandas as gpd, shapely
    st = gpd.read_file(shp)[["STUSPS", "geometry"]].to_crs(4326)
    n = collections.Counter(st.STUSPS.values[shapely.STRtree(st.geometry.values).query(shapely.points(xy), predicate="within")[1]])
    top = n.most_common(1)
    return top[0][0] if top and top[0][1] > len(xy) / 2 else None


def match_ready(fn, froms, rows, path=None):
    """The ready.csv row a downloaded file belongs to, else None. `names` (and `extra`: kept with it, not needed) is a
    pattern of the file's own name: it counts when the file came from the row's host (a browser may record no more than
    "https://www.sciencebase.gov/"), or when no web address was recorded (a link opened from the start page: "file:///").
    `any` (a file type) counts only when the file came from the row's own page. A waterfall list goes by its points."""
    name, froms = plain_name(fn), [u for u in froms if u.startswith("http")]
    items, hosts = {_item(u) for u in froms}, {norm_url(u).split("/")[0] for u in froms}
    for r in rows:
        if r["any"] and _item(r["url"]) in items and name.lower().endswith("." + r["any"]):
            return r
        if any(x and re.fullmatch(x, name) for x in (r["names"], r["extra"])) and (not froms or norm_url(r["url"]).split("/")[0] in hosts):
            return r
    if path and re.fullmatch(r"waterfalls\.kmz", name):
        st = falls_state(path)
        return next((r for r in rows if st and r["key"] == "wwd_" + st.lower()), None)
    return None


def arrived(r):
    """Whether all the files a ready.csv row needs (n) are in its reader's folder: those its pattern or type names."""
    d = os.path.join(FETCHED, r["folder"])
    return os.path.isdir(d) and sum(1 for f in os.listdir(d) if f == r["as"] or (r["names"] and re.fullmatch(r["names"], f)) or
                                    (r["any"] and f.lower().endswith("." + r["any"]))) >= int(r["n"])
