"""Tables from PDF reports and web pages (2026-12-10, the agency-data inventory's gap #12, the "tables" family).

Many agencies publish what the pipeline wants only as a report or a web page: low-flow equations, release calendars,
reservoir tables, licence conditions. scripts/table_sources.csv lists them (row, url, kind pdf/html, scope: the states
a map must reach, "all", or "none"). Per source and run ONE document is fetched (a page that names its day's PDF is
followed once: kind "html>link:<text of the link>"); nothing is crawled.

Before a source is read: robots.txt of its host (wildcards, longest match; an `Allow`/`Disallow` for "*" or this
client), and the page's own text for a ban on automated access, are checked. A refusal, a 403, a form or a CAPTCHA
makes it needs_user: nothing is fetched or solved (the table's user_action/dest/adds say what the user fetches).

What is stored (data/raw/<area>/_shared/tables/):
  index.csv          one line per table found: row, slug, table, page, rows, cols, header, kind (table / text)
  cells.csv.gz       every cell, long: row, table, r, c, text            (the whole table, nothing dropped)
  join.csv           where a table row names a place: row, table, r, how, key, name, dist_m
                     how = site_no (a gauge id in the row), latlon (a lat/lon pair within JOIN_M of a gauge), gauge_name
                     (the stream part of a gauge's name in the row's text), reach (an NHD GNIS name = a cell)
  sources.csv        per source run: row, slug, status, http, bytes, pages, tables, terms_hint, fetched
  raw/<row>.<ext>    the fetched document (kept: a failed fetch leaves the earlier copy)
PDF text comes from pypdf (layout mode): a table is a run of lines that split into 3+ cells at gaps of 2+ spaces.
A page without a <table> keeps its text lines (kind text), so narrative pages are stored too.
No score or display uses these tables.
"""
import os, re, io, csv, gzip, json, time, datetime as dt, urllib.parse
from html.parser import HTMLParser
import numpy as np, pandas as pd
import netfetch
from config import SHARED, AREA_STATES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{SHARED}/tables"
CACHE_DAYS = 30            # a fetched document is kept this long (REFRESH=1 fetches again)
MAX_PAGES = 120            # PDF pages read when the row gives none
MAX_TEXT = 3000            # text lines kept of a page with no table
JOIN_M = 500.0             # a table's lat/lon within this of a gauge is that gauge
MIN_NAME = 5               # shortest stream name matched in text
HDR = {**netfetch.UA, "Accept": "text/html,application/pdf,*/*"}
BAN = re.compile(r"(?:automated|scrap\w*|crawl\w*|robots?|spiders?|bots?)\b[^.]{0,80}\b(?:prohibit\w*|not (?:permitted|allowed)|"
                 r"may not|forbidden|not be used)|(?:prohibit\w*|not (?:permitted|allowed)|may not|forbidden)[^.]{0,80}"
                 r"\b(?:automated|scrap\w*|crawl\w*|robots?|spiders?)\b", re.I)


def sources():
    with open(os.path.join(HERE, "table_sources.csv"), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


def in_scope(s, states=AREA_STATES):
    sc = s["scope"].strip()
    return sc == "all" or (sc != "none" and bool(set(sc.split(";")) & set(states)))


# ---- robots.txt ----
def _robots(host_url):
    p = urllib.parse.urlparse(host_url)
    def get():
        r = netfetch.get(f"{p.scheme}://{p.netloc}/robots.txt", headers=HDR, timeout=30)
        return {"status": r.status_code, "text": r.text if r.status_code == 200 else ""}
    return netfetch.last_good("robots-" + netfetch.key(p.netloc), get, f"robots.txt of {p.netloc}")


def robots_allows(url):
    """False when the host's robots.txt disallows this path for every robot or for this client (longest matching
    rule wins; * and $ in rules; a BOM before the first line is ignored). A host with no robots.txt allows."""
    rb = _robots(url)
    if rb["status"] != 200:
        return True
    path = urllib.parse.urlparse(url).path or "/"
    if urllib.parse.urlparse(url).query:
        path += "?" + urllib.parse.urlparse(url).query
    me = netfetch.UA["User-Agent"].split("/")[0].lower()
    groups, cur, last_ua = [], None, False
    for ln in rb["text"].lstrip("﻿").splitlines():
        ln = ln.split("#")[0].strip()
        if ":" not in ln:
            continue
        k, v = (x.strip() for x in ln.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if not last_ua:
                cur = {"uas": [], "rules": []}
                groups.append(cur)
            cur["uas"].append(v.lower())
            last_ua = True
        elif k in ("allow", "disallow") and cur is not None:
            last_ua = False
            if v:
                cur["rules"].append((k == "allow", v))
        else:
            last_ua = False
    mine = [g for g in groups if any(u != "*" and u in me for u in g["uas"])] or [g for g in groups if "*" in g["uas"]]
    best = (-1, True)
    for g in mine:
        for allow, pat in g["rules"]:
            rx = re.escape(pat).replace(r"\*", ".*")
            rx = rx[:-2] + "$" if rx.endswith(r"\$") else rx
            if re.match(rx, path) and (len(pat), allow) > best:
                best = (len(pat), allow)
    return best[1]


# ---- HTML ----
class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack, self.skip, self.text, self.cell, self.links = [], [], 0, [], None, []
        self.row = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1
        elif tag == "table":
            self.stack.append([])
        elif tag == "tr" and self.stack:
            self.row = []
        elif tag in ("td", "th") and self.stack is not None and self.row is not None:
            self.cell = []
        elif tag == "a":
            self.links.append([dict(attrs).get("href"), []])
        elif tag in ("br", "p", "div", "li", "h1", "h2", "h3", "h4") and self.cell is None:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None and self.stack:
            if any(self.row):
                self.stack[-1].append(self.row)
            self.row = None
        elif tag == "table" and self.stack:
            t = self.stack.pop()
            if t:
                self.tables.append(t)

    def handle_data(self, d):
        if self.skip:
            return
        if self.cell is not None:
            self.cell.append(d)
        else:
            self.text.append(d)
        if self.links and self.links[-1][1] is not None:
            self.links[-1][1].append(d)


def html_tables(raw):
    """(tables, text_lines, links): tables as lists of rows of cell texts; links as (href, text)."""
    p = _Page()
    p.feed(raw.decode("utf-8", "replace"))
    lines = [re.sub(r"\s+", " ", x).strip() for x in "".join(p.text).split("\n")]
    return p.tables, [x for x in lines if len(x) > 2], [(h, " ".join("".join(t).split())) for h, t in p.links if h]


# ---- PDF ----
def pdf_tables(raw, max_pages):
    """[(page, rows)]: runs of 3+ consecutive text lines of 3+ cells (cells split at gaps of 2+ spaces)."""
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(raw))
    out = []
    for i, pg in enumerate(rd.pages[:max_pages], 1):
        try:
            tx = pg.extract_text(extraction_mode="layout") or ""
        except Exception:                      # noqa: BLE001 (one unreadable page)
            continue
        run, gap = [], 0
        for ln in tx.splitlines() + [""]:
            cells = [c for c in re.split(r"\s{2,}", ln.strip()) if c]
            if len(cells) >= 3:
                run.append(cells)
                gap = 0
            elif run and not ln.strip() and gap == 0:
                gap = 1
            else:
                if len(run) >= 3:
                    out.append((i, run))
                run, gap = [], 0
    if not out:                                # a chart or a narrative: its text lines
        lines = [[" ".join(x.split())] for p in rd.pages[:max_pages]
                 for x in (p.extract_text() or "").splitlines() if x.strip()]
        out = [(1, lines[:MAX_TEXT])] if lines else []
    return out, len(rd.pages)


# ---- fetch ----
def _fetch(url, path):
    """Download once to `path` (the earlier copy stays when it fails). Returns (status, content type)."""
    box = {}
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < CACHE_DAYS * 86400 and not os.environ.get("REFRESH"):
        return box                              # these documents change rarely: not asked again for a month
    def one():
        r = netfetch.get(url, headers=HDR, timeout=120)
        box["s"], box["ct"] = r.status_code, r.headers.get("content-type", "")
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        with open(path + ".tmp", "wb") as f:
            f.write(r.content)
        os.replace(path + ".tmp", path)
    try:
        netfetch.keep_old(path, one, url)
    except Exception as e:                      # noqa: BLE001
        box.setdefault("s", 0)
        box["err"] = str(e)[:100]
    return box


def read_source(s):
    """Fetch and parse one source: (status, info, tables) tables as [(page, rows, kind)]; status read/needs_user/open."""
    url, kind = s["url"], s["kind"]
    follow = None
    if ">link:" in kind:
        kind, follow = kind.split(">link:")
    if not robots_allows(url):
        return "needs_user", "robots.txt disallows the path", []
    os.makedirs(f"{OUT}/raw", exist_ok=True)
    if kind == "arcgis":                        # a layer's attribute table: one query
        url += "/query?where=1%3D1&outFields=*&returnGeometry=false&f=json"
    ext = {"pdf": "pdf", "arcgis": "json"}.get(kind, "html")
    path = f"{OUT}/raw/{s['row']}.{ext}"
    b = _fetch(url, path)
    if not os.path.exists(path):
        why = "403 forbidden to automated clients" if b.get("s") in (401, 403) else b.get("err", "no answer")
        return ("needs_user" if b.get("s") in (401, 403) else "open"), why, []
    raw = open(path, "rb").read()
    info = {"http": b.get("s", "cached"), "bytes": len(raw)}
    if kind == "arcgis":
        js = json.loads(raw)
        ft = [f["attributes"] for f in js.get("features", [])]
        if not ft:
            return "open", f"the layer gave no features ({str(js.get('error'))[:80]})", []
        rows = [list(ft[0])] + [["" if v is None else str(v) for v in a.values()] for a in ft]
        return "read", info, [(1, rows, "table")]
    if kind == "pdf" or raw[:4] == b"%PDF":
        tabs, n = pdf_tables(raw, int(s["pages"] or MAX_PAGES))
        info["pages"] = n
        return "read", info, [(pg, rows, "table" if len(rows[0]) > 1 else "text") for pg, rows in tabs]
    tabs, lines, links = html_tables(raw)
    txt = " ".join(lines)
    m = BAN.search(txt)
    if m:
        return "needs_user", f"the page's own terms bar automated access: \"{m.group(0)[:80]}\"", []
    if re.search(r"captcha|cf-turnstile|are you a robot", raw.decode("utf-8", "replace")[:300000], re.I) and not tabs and len(txt) < 1500:
        return "needs_user", "a CAPTCHA or bot check stands before the content", []
    out = [(1, t, "table") for t in tabs]
    if not tabs:
        out = [(1, [[x] for x in lines[:MAX_TEXT]], "text")] if lines else []
    if follow:
        hit = next((h for h, t in links if re.search(follow, h + " " + t, re.I)), None)
        u2 = urllib.parse.urljoin(url, hit) if hit else None
        if u2 and robots_allows(u2):
            p2 = f"{OUT}/raw/{s['row']}-followed"
            _fetch(u2, p2)
            if os.path.exists(p2):
                r2 = open(p2, "rb").read()
                info["followed"] = u2
                if r2[:4] == b"%PDF":
                    t2, info["pages"] = pdf_tables(r2, int(s["pages"] or MAX_PAGES))
                    out += [(pg, rows, "table" if len(rows[0]) > 1 else "text") for pg, rows in t2]
                else:
                    out += [(1, t, "table") for t in html_tables(r2)[0]]
    return "read", info, out


# ---- join ----
def _gauges():
    """[(id, name, lon, lat, source)] of the area's gauges: USGS (gauge_sites.gpkg) and other operators (op_sites)."""
    import geopandas as gpd
    out = []
    for f, idc, nmc in (("gauge_sites.gpkg", "site_no", "station_nm"), ("op_sites.gpkg", "site_id", "name")):
        p = f"{SHARED}/flow/{f}"
        if not os.path.exists(p):
            continue
        g = gpd.read_file(p).to_crs(4326)
        if idc not in g.columns:
            idc = next((c for c in ("site_no", "id", "site") if c in g.columns), None)
        if nmc not in g.columns:
            nmc = next((c for c in ("station_nm", "name", "title") if c in g.columns), None)
        for i, r in g.iterrows():
            out.append((str(r[idc]) if idc else str(i), str(r[nmc]) if nmc else "", r.geometry.x, r.geometry.y, f))
    return out


def _stream_part(nm):
    """The stream of a gauge name: 'FALL RIVER NR SQUIRREL ID' -> 'fall river'."""
    s = re.split(r"\b(?:nr|near|at|bl|blw|below|ab|abv|above|bel|ab\.|at\.|in|abv\.)\b", nm.lower())[0]
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(s.split())


def _reach_names():
    p = f"{SHARED}/flow/nhdplus_v2.gpkg"
    if not os.path.exists(p):
        return {}
    import geopandas as gpd
    g = gpd.read_file(p, columns=["comid", "gnis_name"])
    g = g[g.gnis_name.notna() & (g.gnis_name.str.len() >= MIN_NAME)]
    d = {}
    for c, n in zip(g.comid, g.gnis_name):
        d.setdefault(n.lower(), []).append(int(c))
    return d


def join(cells, idx, by_place=()):
    """Rows of join.csv for a long cell table (DataFrame row, table, r, c, text) against the area's gauges and reaches.
    by_place: the sources matched by gauge id and position only (no "names" in table_sources.csv's `join`): a report on
    one valley names creeks that other valleys have too (SIR 2014-5151's Trail Creek at Ketchum is no Trail Creek of the
    jackson map, some 165 miles east: all 108 of its name matches there were wrong)."""
    gs, names = _gauges(), _reach_names()
    out = []
    if not len(cells):
        return pd.DataFrame(columns=["row", "table", "r", "how", "key", "name", "dist_m"])
    ids = {g[0]: g for g in gs if re.fullmatch(r"\d{8,15}", g[0])}
    gname = {}
    for g in gs:
        sp = _stream_part(g[1])
        if len(sp) >= MIN_NAME:
            gname.setdefault(sp, []).append(g)
    rx_name = re.compile(r"\b(" + "|".join(re.escape(n) for n in sorted(set(gname) | set(names), key=len, reverse=True)) + r")\b") \
        if (gname or names) else None
    gx, gy = (np.array([g[2] for g in gs]), np.array([g[3] for g in gs])) if gs else (np.zeros(0), np.zeros(0))
    for (row, tb, r), grp in cells.groupby(["row", "table", "r"], sort=False):
        texts = list(grp.text.astype(str))
        line = " ".join(texts)
        for m in re.findall(r"\b\d{8,15}\b", line):
            if m in ids:
                out.append((row, tb, r, "site_no", m, ids[m][1], 0))
        hd = idx.get((row, tb), [])
        lat = lon = None
        for c, t in zip(grp.c, texts):
            h = (hd[c] if c < len(hd) else "").lower()
            try:
                v = float(t.replace(",", ""))
            except ValueError:
                continue
            if re.search(r"\blat", h) and 20 < v < 72:
                lat = v
            elif re.search(r"\blon|\blng", h) and 60 < abs(v) < 180:
                lon = -abs(v)
        if lat is not None and lon is not None and len(gs):
            d = np.hypot((gx - lon) * 111320 * np.cos(np.radians(lat)), (gy - lat) * 110570)
            j = int(d.argmin())
            if d[j] <= JOIN_M:
                out.append((row, tb, r, "latlon", gs[j][0], gs[j][1], int(d[j])))
        if rx_name and row not in by_place:
            for n in dict.fromkeys(rx_name.findall(line.lower())):
                for g in gname.get(n, []):
                    out.append((row, tb, r, "gauge_name", g[0], g[1], ""))
                for c in names.get(n, [])[:50]:
                    out.append((row, tb, r, "reach", c, n, ""))
    return pd.DataFrame(out, columns=["row", "table", "r", "how", "key", "name", "dist_m"]).drop_duplicates()


def run(only=None, states=AREA_STATES, force_all=False):
    """Read the sources in scope of the area's states (or `only` rows); write the tables under _shared/tables/.
    Returns the per-source status table."""
    os.makedirs(OUT, exist_ok=True)
    srcs = [s for s in sources() if (only is None or s["row"] in only) and (force_all or in_scope(s, states))]
    idx, cells, stat, hdrs = [], [], [], {}
    for s in srcs:
        base = dict(row=s["row"], slug=s["slug"], fetched=f"{dt.date.today()}")
        if s["mode"] != "read":
            stat.append(dict(base, status=s["mode"], terms_hint=s["terms"]))
            continue
        try:
            st, info, tabs = read_source(s)
        except Exception as e:                  # noqa: BLE001 (one source never stops the step)
            st, info, tabs = "open", str(e)[:120], []
        if st != "read":
            print(f"tables: {s['slug']}: {st} ({info})")
            stat.append(dict(base, status=st, terms_hint=str(info)))
            continue
        for k, (pg, rows, kind) in enumerate(tabs):
            w = max(len(r) for r in rows)
            hdrs[(s["row"], k)] = rows[0] if kind == "table" else []
            idx.append(dict(row=s["row"], slug=s["slug"], table=k, page=pg, rows=len(rows), cols=w, kind=kind,
                            header=" | ".join(rows[0])[:200]))
            cells += [(s["row"], k, i, c, t) for i, r in enumerate(rows) for c, t in enumerate(r)]
        stat.append(dict(base, status="read", http=info.get("http"), bytes=info.get("bytes"), pages=info.get("pages"),
                         tables=len(tabs), terms_hint=s["terms"]))
        print(f"tables: {s['slug']}: {len(tabs)} tables ({info.get('bytes')} bytes)")
    ci = pd.DataFrame(cells, columns=["row", "table", "r", "c", "text"])
    ci["row"] = ci.row.astype(str)
    for old, name in (("index", pd.DataFrame(idx)), ("sources", pd.DataFrame(stat))):
        name.to_csv(f"{OUT}/{old}.csv", index=False)
    with gzip.open(f"{OUT}/cells.csv.gz", "wt", newline="") as f:
        ci.to_csv(f, index=False)
    j = join(ci, hdrs if len(ci) else {}, {s["row"] for s in srcs if "names" not in s["join"].split(";")})
    j.to_csv(f"{OUT}/join.csv", index=False)
    print(f"tables: {len(idx)} tables, {len(ci)} cells, {len(j)} joins ({j.how.value_counts().to_dict() if len(j) else {}})")
    return pd.DataFrame(stat)


if __name__ == "__main__":
    import sys
    a = [x for x in sys.argv[1:] if x != "--all"]
    run(only=set(a) or None, force_all="--all" in sys.argv)
