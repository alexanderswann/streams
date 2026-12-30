#!/usr/bin/env python3
"""What each reader has read, address by address, for inventory_settle.py (2026-12-25).

A row of the data inventory is one address; the same layer is often read under another row's id, or by a reader that
keeps no row ids at all. index() gathers every reader's own record into one table, keyed by the layer's address:

  11g_stored.py       output/<map>/stored_manifest.csv through data/stored_layers.csv (inventory_settle.py adds these)
  store.py            store.sqlite, table `result` (the address of every layer it asked, per map)
  agencystore         data/raw/<map>/_shared/store/manifest.csv (the 2026-12-10 per-map copies: address, features, day)
  arcgislayers.py     data/raw/<map>/_shared/layers/catalogue.csv (service, layer, status, features kept, day)
  insect_store.py     downloads/benthic/_stored/: manifest.json (per source and map) and one file per layer with rows
  species_collect.py  species-collect/<STATE>/<source>/: one file per layer, its first line the address and the count;
                      each was asked for the boxes of all maps of its state
  rights.py           data/raw/<map>/_shared/rights/catalogue.csv: layers, and tables and files by their address
  tables.py           data/raw/<map>/_shared/tables/sources.csv: the document kept whole, with its tables
  surveyfiles.py      data/raw/_national/survey_files/: data/survey_sources.json's files whole, its layers per map box;
                      data/survey_pdf/*.csv: the species tables taken out of reports (never the whole document)

Only what a reader kept counts. A record of a failure is kept as `not` with its reason; a layer a reader passed over
leaves no record, and the row stays unsettled.
"""
import csv, glob, gzip, json, os, re, sqlite3
from dataclasses import dataclass

DRIVE = "/Volumes/Extreme/Claude/Fishing"


@dataclass
class Unit:
    """One thing read or not on one map. state: read | empty | none (no feature anywhere, not yet asked) | not."""
    state: str
    n: int = 0
    why: str = ""
    day: str = ""
    of: int = 0                     # features came for several layers at once, this many together: how many are its own is not said


def norm(u):
    """An address as compared: no scheme, query, case or closing slash."""
    u = re.sub(r"(?i)^https?://(www\.)?", "", u.strip()).split("?")[0].rstrip("/").lower()
    return u.replace("%28", "(").replace("%29", ")").replace("%20", " ")


def split_layer(u):
    """(service address, layer number or "") of an ArcGIS address."""
    m = re.match(r"(?i)^(.*/(?:Feature|Map|Image)Server)(?:/(\d+))?/?$", u.strip().split("?")[0])
    return (m.group(1), m.group(2) or "") if m else (u.strip(), "")


def rows_of(p):
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in r.items() if isinstance(v, (str, type(None))) and k} for r in csv.DictReader(ln for ln in f if not ln.startswith("# "))]


class Index:
    """at[(service, layer)] = [(map or "", state or "", Unit, reader)]; a record without a map holds for every map of
    its state ("US": for all). seen[(service, layer)] = the address as written (for a question to its server)."""

    def __init__(self):
        self.at, self.seen = {}, {}
        self.docs = {}                          # page_key(address) = [(map or "", state or "US", Unit, reader)]
        self.rowdocs = {}                       # inventory id = [addresses tables.py read for that row]
        self.taken = {}                         # page_key(address) = [(rows, file)]: tables taken out of a document

    def add(self, url, layer, area, state, unit, by):
        svc, lid = split_layer(url.strip().replace(" ", "%20"))
        lid = lid or str(layer or "")
        if not re.search(r"(?i)/(Feature|Map|Image)Server$", svc) or not lid.isdigit() and not svc.lower().endswith("imageserver"):
            return
        self.at.setdefault((norm(svc), lid), []).append((area, state, unit, by))
        self.seen.setdefault((norm(svc), lid), f"{svc}/{lid}" if lid else svc)

    def get(self, key, area, row_state):
        """The records of a layer that hold for `area` in a row of `row_state`."""
        return [(u, by) for a, st, u, by in self.at.get(key, ()) if a == area or a == "" and st in ("US", row_state)]


OUTCOME = {"bulk": "too large for the store", "refused": "refused", "robots": "robots.txt", "failed": "failed",
           "no query": "the server answers no query for it"}


def store_says(outcome, n, note, day):
    """The Unit of one result line of store.py. Its n is the number of ids the server gave, so its 0 is the server's own."""
    if outcome == "read":
        return Unit("read" if n else "empty", n or 0, "", day)
    return Unit("not", 0, f"{OUTCOME.get(outcome, outcome)}: {note or ''}"[:140].rstrip(": "), day)


WHOLE = "kept whole"        # a file or table read once, not box by box: its Unit's n counts bytes, not rows


def page_key(u):
    """The address of a file or table as compared: with its query, without what only says how to send it."""
    if m := re.search(r"(?i)://([\w.-]+)/(?:[^?\s]*/)?(\w{4}-\w{4})(?=[./?]|$)", u):
        return f"{m[1].lower()} {m[2].lower()}"                        # a Socrata table, whatever its page or format
    base, _, q = u.strip().partition("#")[0].partition("?")
    q = "&".join(x for x in q.split("&") if x and not re.match(r"(?i)\$?(limit|offset|f|format|inline|outsr|usp)(=|$)", x)).lower()
    return norm(base) + (f"?{q}" if q else "")


DATA_FILE = re.compile(r"(?i)\.(zip|csv|xlsx?|gdb|geojson|json|km[lz]|shp|tiff?|txt|gpkg|mdb|accdb|nc|dbf|7z|gz|pdf|docx?)(\?|#|$)")


def store_results(ix, store):
    c = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
    for a, l, o, n, note, day in c.execute("select area, layer, outcome, n, note, day from result where area <> ''"):
        ix.add(l, "", a, "", store_says(o, n, note, day), "store.py")
    for a, l, o, n, note, day in c.execute("select area, layer, outcome, n, note, day from result"):
        if not split_layer(l)[1] and (re.search(r"/\w{4}-\w{4}([./?]|$)", l) or DATA_FILE.search(l)):
            u = store_says(o, n, note, day)
            ix.docs.setdefault(page_key(l), []).append((a, "US", Unit(u.state, u.n, u.why or ("" if a else WHOLE), u.day), "store.py"))
    c.close()


def agency_store(ix, root):
    for p in glob.glob(f"{root}/data/raw/*/_shared/store/manifest.csv"):
        a = p.split("/data/raw/")[1].split("/")[0]
        for r in rows_of(p):
            if r["features"].isdigit():
                n = int(r["features"])
                # its reader left a layer without shapes at 0 as well: a 0 is a question to the server
                ix.add(r["url"], "", a, "", Unit("read" if n else "none", n, "", r["read"]), "the agencies' store of 2026-12-10")


def arcgis_layers(ix, root):
    for p in glob.glob(f"{root}/data/raw/*/_shared/layers/catalogue.csv"):
        a = p.split("/data/raw/")[1].split("/")[0]
        for r in rows_of(p):
            ok = r["status"] == "read" or r["status"].startswith("empty")
            kept, box = int(r["n_kept"] or 0), int(r["n_box"] or 0)
            u = Unit("read" if kept else "empty", kept, "", r["asof"]) if ok else Unit("not", 0, r["status"][:120], r["asof"])
            if ok and not kept and box:
                u = Unit("empty", 0, f"{box} in the box, none by the map's reaches", r["asof"])
            ix.add(r["service"], r["layer"], a, "", u, "arcgislayers.py")


def rights(ix, root):
    for p in glob.glob(f"{root}/data/raw/*/_shared/rights/catalogue.csv"):
        a = p.split("/data/raw/")[1].split("/")[0]
        for r in rows_of(p):
            s, box, kept = r["status"], int(r["n_box"] or 0), int(r["n_kept"] or 0)
            if s.startswith(("read", "empty")):
                u = Unit("read" if kept else "empty", kept, "" if kept else f"{box} in the box, none inside the map" if box else "", r["asof"])
            else:
                u = Unit("not", 0, s[:120], r["asof"])
            if r["method"] == "arcgis":
                ix.add(r["url"], "", a, "", u, "rights.py")
            elif r["method"] in ("socrata", "agol_csv", "xlsx", "kmz", "zipshp"):
                ix.docs.setdefault(page_key(r["url"]), []).append((a, "", u, "rights.py"))


def documents(ix, root, repo):
    """tables.py: the document of a row, kept whole beside its tables, for each map its states reach. table_sources.csv
    names the row by its place in the inventory (from 0; rows are only ever added at its end) or by its id."""
    src, inv = {}, [r["id"] for r in rows_of(f"{repo}/data/agency_inventory.csv")]
    for r in rows_of(f"{repo}/scripts/table_sources.csv"):
        src.setdefault((r["row"], r["slug"]), r)
        i = inv[int(r["row"])] if r["row"].isdigit() and int(r["row"]) < len(inv) else r["row"]
        m = re.fullmatch(r"([a-z]{2})_([0-9a-f]{8})", r["slug"])
        if not m or i == f"{m[1].upper()}-{m[2]}":                     # a slug that is an id must be that row's
            ix.rowdocs.setdefault(i, []).append(r["url"])
    for p in glob.glob(f"{root}/data/raw/*/_shared/tables/sources.csv"):
        a = p.split("/data/raw/")[1].split("/")[0]
        for r in rows_of(p):
            s = src.get((r["row"], r["slug"]))
            if s is None or r["status"] not in ("read", "needs_user", "refused", "failed", "open"):
                continue
            size = int(float(r.get("bytes") or 0))
            ok = r["status"] == "read" and size and glob.glob(f"{os.path.dirname(p)}/raw/{r['row']}.*")
            u = Unit("read", size, WHOLE, r["fetched"]) if ok else Unit("not", 0, (r["terms_hint"] or r["status"])[:120], r["fetched"])
            ix.docs.setdefault(page_key(s["url"]), []).append((a, "", u, "tables.py"))


def boxes(repo):
    """{map: the box troutdata.py asks its surveys for}, the same arithmetic."""
    import sys
    sys.path.insert(0, f"{repo}/scripts")
    try:
        import config, geopandas as gpd
        from shapely.geometry import box
    except ImportError:
        return {}
    out = {}
    for a, A in {**config.AREAS, **getattr(config, "NEW_AREAS", {})}.items():
        A = {**config.worked_out(a), **A}
        if A.get("crs") and A.get("ranges"):
            g = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in A["ranges"].values()], crs=f"EPSG:{A['crs']}")
            out[a] = g.to_crs(4326).total_bounds
    return out


# troutdata.py's _wa_more: data.wa.gov tables paged to their end into one file each
WA_WHOLE = {"cfma-aqzr": "wa_rmis_releases", "dpqw-kc2b": "wa_creel_summary_counts_all",
            "9q4e-xhag": "wa_hatchery_adult_salmon_returns_all", "65me-p2av": "wa_salmonid_population_indicators_all"}


def surveys(ix, root, repo):
    import datetime as dt
    d = f"{root}/data/raw/_national/survey_files"
    day = lambda p: dt.date.fromtimestamp(os.path.getmtime(p)).isoformat()
    specs = []
    if os.path.exists(f"{repo}/data/survey_sources.json"):
        with open(f"{repo}/data/survey_sources.json", encoding="utf-8") as f:
            specs = json.load(f)
    at = {}
    if os.path.isdir(d) and any(s["type"] == "arcgis" for s in specs):
        bs = boxes(repo)
        import netfetch
        at = {a: netfetch.key(*(round(float(v), 3) for v in b)) for a, b in bs.items()}
    for s in specs:
        if s["type"] == "arcgis":
            if (s.get("where") or "1=1").replace(" ", "") != "1=1":
                continue
            for a, k in at.items():
                p = f"{d}/{s['key']}-{k}.json"
                if os.path.exists(p):
                    with open(p, encoding="utf-8") as f:
                        n = len(json.load(f))
                    ix.add(s["layer_url"], "", a, "", Unit("read" if n else "empty", n, "", day(p)), "surveyfiles.py")
            continue
        if s["type"] == "socrata":        # the whole table, read page by page under its own filter (since 2026-12-25)
            kept = f"{d}/{s['key']}" + (f"-r{s['rev']}" if s.get("rev") else "") + "-all.json.gz"
            if os.path.exists(kept):
                with gzip.open(kept, "rt", encoding="utf-8") as f:
                    n = len(json.load(f))
                part = (s.get("where") or "1=1").replace(" ", "") != "1=1"        # (the rows of the waters on our maps)
                for u in {s["file_url"], s.get("url") or ""} - {""}:
                    if u == s["file_url"] or page_key(u) == page_key(s["file_url"]):
                        ix.docs.setdefault(page_key(u), []).append(("", "US", Unit(
                            "read", n if part else os.path.getsize(kept), f"its rows where {s['where']}" if part else WHOLE, day(kept)), "surveyfiles.py"))
                continue
        for p in glob.glob(f"{d}/{s['key']}.*"):
            if s.get("file_url") and not p.endswith(".tmp") and os.path.getsize(p):
                n = 0
                if s["type"] == "socrata" and p.endswith(".json"):
                    with open(p, encoding="utf-8") as f:
                        n = len(json.load(f))
                # surveyfiles.py asked a Socrata table once until 2026-12-25: no $limit and no $where, so the first 1,000 rows
                got = (Unit("not", n, "only the server's first 1,000 rows were kept (the copy from before surveyfiles.py paged)", day(p))
                       if n and n % 1000 == 0 else Unit("read", os.path.getsize(p), WHOLE, day(p)))
                for u in {s["file_url"], s.get("url") or ""} - {""}:
                    if u == s["file_url"] or page_key(u) == page_key(s["file_url"]):
                        ix.docs.setdefault(page_key(u), []).append(("", "US", got, "surveyfiles.py"))
    for view, name in WA_WHOLE.items():
        p = f"{root}/data/raw/_national/{name}.csv.gz"
        if os.path.exists(p):
            ix.docs.setdefault(f"data.wa.gov {view}", []).append(("", "US", Unit("read", os.path.getsize(p), WHOLE, day(p)), "troutdata.py"))
    for p in glob.glob(f"{repo}/data/survey_pdf/*.csv"):
        got = {}
        for r in rows_of(p):
            if r.get("source_url"):
                got[page_key(r["source_url"])] = got.get(page_key(r["source_url"]), 0) + 1
        for k, n in got.items():
            ix.taken.setdefault(k, []).append((n, os.path.basename(p)))


def insects(ix, drive, repo):
    """{id: what its manifest line says} of the sources that are no service; the services go to the index."""
    d = f"{drive}/downloads/benthic/_stored"
    if not os.path.exists(f"{d}/manifest.json"):
        return {}
    with open(f"{d}/manifest.json", encoding="utf-8") as f:
        man = json.load(f)
    src, pages = {r["id"]: r for r in rows_of(f"{repo}/data/insect_sources.csv")}, {}
    for key, m in man.items():
        rid, _, area = key.partition("@")
        r = src.get(rid)
        if r is None:
            continue
        day = m["when"][:10]
        if not area:
            pages[rid] = dict(ok=m["ok"], why=m["why"], day=day, files=[x for x in m["files"] if x[1]], url=r["url"], kind=r["kind"])
            continue
        svc, lid = split_layer(r["url"])
        if not m["ok"]:
            if lid:
                ix.add(svc, lid, area, "", Unit("not", 0, m["why"][:120], day), "insect_store.py")
            continue
        got = {re.match(r"layer(\d+)_", n).group(1): b for n, b in m["files"] if re.match(r"layer(\d+)_", n)}
        for i in got:
            ix.add(svc, i, area, "", Unit("read", m["rows"] or 0 if len(got) == 1 else 0, "", day, m["rows"] or 0 if len(got) > 1 else 0), "insect_store.py")
        try:
            with open(f"{d}/{rid}/service.json", encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = {}
        for l in info.get("layers", []) + info.get("tables", []):
            i = str(l["id"])
            if i not in got and (not lid or i == lid):
                ix.add(svc, i, area, "", Unit("none", 0, "", day), "insect_store.py")
    return pages


def species(ix, drive, repo, cache=None):
    """{source id: its last line in the collector's log}; every layer file's first line goes to the index."""
    root = f"{drive}/species-collect"
    log = {}
    for r in rows_of(f"{root}/collect_log.csv"):
        log[r["id"]] = r
    src = {r["id"]: r for r in rows_of(f"{repo}/scripts/species_sources.csv")}
    heads = {}
    if cache and os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            heads = json.load(f)
    fresh = {}
    for p in glob.glob(f"{root}/*/*/**/*.geojson*.gz", recursive=True):
        rel = os.path.relpath(p, root)
        size = os.path.getsize(p)
        old = heads.get(rel)
        if old and old["size"] == size:
            fresh[rel] = old
            continue
        h = {}
        if p.endswith("l.gz"):
            try:
                with gzip.open(p, "rt", encoding="utf-8") as f:
                    h = json.loads(f.readline())
            except (OSError, ValueError, EOFError):
                h = {}
        fresh[rel] = dict(size=size, url=h.get("url", ""), count=h.get("count"), read=h.get("read", ""))
    if cache:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(fresh, f)
    for rel, h in fresh.items():
        st, folder, name = rel.split("/")[0], rel.split("/")[1], rel.rsplit("/", 1)[-1]
        url, n = h["url"], h["count"]
        if not url:                      # an earlier copy without its own first line: the address from the source's row,
            sid = folder.split("_")[0]   # the layer's number from the file's name, the count from the log
            s, m = src.get(sid, {}), re.match(r"(\d+)_", name)
            svc, lid = split_layer(s.get("url", ""))
            if s.get("type") not in ("service", "layer") or rel.count("/") != 2:
                continue
            lid = lid or (m.group(1) if m else "")
            said = re.findall(r"(?:^|; )(?:[^;]*?: )?([\d,]+) features \(kept earlier copy\)", log.get(sid, {}).get("result", ""))
            url, n = f"{svc}/{lid}", int(said[0].replace(",", "")) if len(said) == 1 else None
        if n is None and h["size"] < 400:
            continue
        ix.add(url, "", "", st, Unit("read" if n or n is None else "empty", n or 0, "", h["read"] or log.get(folder.split("_")[0], {}).get("when", "")[:10]),
               "species_collect.py")
    return log


def index(root, repo, store, drive=DRIVE, cache=None):
    """(Index, the insect pages, the species log)."""
    ix = Index()
    if store and os.path.exists(store):
        store_results(ix, store)
    agency_store(ix, root)
    arcgis_layers(ix, root)
    rights(ix, root)
    documents(ix, root, repo)
    surveys(ix, root, repo)
    pages = insects(ix, drive, repo)
    log = species(ix, drive, repo, cache)
    return ix, pages, log


if __name__ == "__main__":
    import collections, sys
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ix, pages, log = index(sys.argv[1] if len(sys.argv) > 1 else here, here, f"{DRIVE}/store/store.sqlite", cache=sys.argv[2] if len(sys.argv) > 2 else None)
    c = collections.Counter((by, u.state) for v in ix.at.values() for _a, _s, u, by in v)
    for k, n in sorted(c.items()):
        print(n, *k)
    c = collections.Counter((by, u.state) for v in ix.docs.values() for _a, _s, u, by in v)
    for k, n in sorted(c.items()):
        print(n, *k, "(files and tables)")
    print(len(ix.docs), "files and tables;", len(ix.taken), "documents with tables taken out;")
    print(len(ix.at), "layers;", len(pages), "insect pages;", len(log), "species log lines")
