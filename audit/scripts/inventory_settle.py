#!/usr/bin/env python3
"""Settle the data inventory's rows from the proof the readers left, never from what a row says of itself (2026-12-25).

The coverage check (coverage_matrix.py) judges a row by its own words: status, read_by_pipeline, evidence. This script
goes the other way: for every row a map covers it looks for what was read, and writes a hand-back for inventory_merge.py
only where the proof is there for every map the row covers, for everything the row's address names.

Proof (all read, never written):
  stored   output/<map>/stored_manifest.csv, the lines of the row's keys in data/stored_layers.csv (11g_stored.py)
  store    the tables `result` and `item` of store.sqlite, the row's sources in data/store_sources.csv (store.py)
  answers  audit/inventory/ (inventory_ask.py): what a service holds, what an ArcGIS Online item is, how many features
           a layer has in a map's box, where a portal's page leads; and files.csv, what was looked at one by one:
             read | partial | not   whether the downloaded file or page is the source
             address                the row's address and the registry's are the same source, and why
             more                   the row's address was read, but its entry names other sources that were not
  copies   audit/inventory/copies.csv, made by hand: which table of a map, or which kept copy, holds the row's source
           (troutdata.py's stock tables name the source of every row; netfetch.py keeps each download's last good copy
           under the name its reader gives the source; some readers write a catalogue of what they asked; `lidar` counts the
           reaches whose bed 05f_falls.py measured on a survey's tiles, `evidence` the fish records a map draws from a
           survey, `drive` benthic.py's files on the external drive, `gbif` its boxes of insect specimens, by dataset);
           the counts are
           taken from the maps' own files at each run, and every map the row covers must have it. An empty file is no
           proof; an empty answer of the server itself is one. `rest`: what the reader leaves out: the row stays partial
  readers  the other readers' own records (inventory_readers.py), by the address they read
  asked    no reader, only the server's own answer: "nothing there". counts.jsonl: every layer of the row was counted in
           each map's box and has 0 there, and the same question finds features elsewhere in the lower 48 (in Alaska
           for its rows; or the layer holds none at all). None in a box that holds the map's own is none in it. erddap.jsonl: a portal's page leads to data sets of an ERDDAP server (buoys, stations,
           cruises) whose own list of places puts each outside the box of every map. The evidence says which of the two

What counts as read, unit by unit (a unit is a layer, a table, an image service or a file; a row needs all of its units
on all of its maps):
  read       its features are in the manifest's line or the store
  empty      it was asked for a map's box and has none there. A layer with no feature on ANY of its maps counts only once
             the server itself says so (counts): a server that sends features without their shapes reads as empty too
  not read   raster and drawn-only layers a feature reader skips, errors, "kept to its first", refusals, bulk, tables
             the reader leaves out, layers of the service the reader did not take
A row with some units read and some not stays open, read_by_pipeline partial, and its evidence says which are missing.

    .venv/bin/python audit/scripts/inventory_settle.py --out DIR [--data ROOT] [--store DB] [--pending LIST ...] [ID ...]

  --data     the project folder whose output/ holds the manifests (default: this copy's own)
  --pending  a list of re-reads not finished ("map key key ..." a line): a line of it older than the list is not proof
Writes DIR/settled.csv (the hand-back: read rows and partly read rows), DIR/left.csv (every other failing row with a
reader's claim, and what is missing), DIR/contradicted.csv (rows counted as read whose proof says otherwise) and
DIR/ask_services.txt, DIR/ask_items.txt, DIR/ask_counts.txt (questions for inventory_ask.py; run it, then this again).
Then: .venv/bin/python audit/scripts/inventory_merge.py --dry DIR/settled.csv
"""
import argparse, collections, csv, datetime as dt, fnmatch, glob, gzip, json, os, re, sqlite3, sys
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import inventory_ask as ask
import inventory_readers as readers
from inventory_readers import Unit, norm, split_layer

STORE = "/Volumes/Extreme/Claude/Fishing/store/store.sqlite"
BY = "inventory_settle.py"
FAILING = ("in a patch", "open", "not allowed", "no evidence", "no request")
SERVER = re.compile(r"(?i)https?://(?:[^\s;,\"<>]+?|[^\s;,\"<>]+?/rest/services/(?:(?!https?://)[^;,\"<>])+?)/(?:Feature|Map|Image)Server(?:/\d+)?(?![A-Za-z])")
ITEM = re.compile(r"(?i)(?:item\.html\?id=|/items/|/maps/|[?&](?:id|webmap|appid)=)([0-9a-f]{32})")
DS = re.compile(r"(?i)\[?\bds(\d{1,4})\b")

# ---------------------------------------------------------------------------------------------- what was read


def day_of(p):
    return dt.date.fromtimestamp(os.path.getmtime(p)).isoformat()


def stock_table(p):
    """({(source, year, program): rows}, day written) of a map's stock_*.csv or stock_list.gpkg (troutdata.py)."""
    n = collections.Counter()
    if p.endswith(".gpkg"):
        c = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
        n.update({(src, "", ""): m for src, m in c.execute("select source, count(*) from stock_list group by 1")})
        c.close()
    else:
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                n[(r["source"], r.get("year") or "", r.get("program") or "")] += 1
    return n, day_of(p)


def longest(x):
    """How many records a kept answer holds: its list, or the longest list one or two steps inside it."""
    if isinstance(x, list):
        return len(x)
    if isinstance(x, dict):
        return max([longest(v) for v in x.values() if isinstance(v, (list, dict))] or [0])
    return 0


def kept_copy(p):
    with gzip.open(p, "rt") as f:
        j = json.load(f)
    x = j["data"]
    weekly = isinstance(x, dict) and x and all(isinstance(v, (int, float)) for v in x.values())     # a histogram: its records
    return sum(x.values()) if weekly else longest(x), str(j["fetched"])[:10]


def by_column(p, col):
    """({a value of the column: rows}, day) of a CSV kept on the drive."""
    csv.field_size_limit(1 << 30)
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        return collections.Counter(r.get(col) for r in csv.DictReader(f)), day_of(p)


def gbif_box(p):
    """({GBIF dataset: records}, day) of a box of insect specimens (benthic_files.gbif)."""
    with open(p, encoding="utf-8") as f:
        return collections.Counter(r[6] for r in json.load(f)), day_of(p)


def catalogue(p):
    with open(p, newline="", encoding="utf-8") as f:
        return {r["slug"]: r for r in csv.DictReader(f)}, ""


def fish_kinds(p):
    """({the survey a record names: records}, day) of a map's drawn fish records (11_context.py)."""
    with sqlite3.connect(f"file:{p}?mode=ro", uri=True) as c:
        t = c.execute("select table_name from gpkg_contents").fetchone()[0]
        return dict(c.execute(f'select kind, count(*) from "{t}" group by kind').fetchall()), day_of(p)


def beds(p):
    """({survey: reaches}, day) of 05f_falls.py's bed profiles: the survey each reach's bed was read from."""
    csv.field_size_limit(1 << 30)
    with gzip.open(p, "rt", encoding="utf-8", newline="") as f:
        n = collections.Counter(r["sv"] for r in csv.DictReader(f) if r["sv"] and float(r["lidar_m"] or 0) > 0)
    return n, day_of(p)


def count_file(p):
    """(records, day) of a file a step keeps beside a map: a GeoPackage's features, a table's rows, a JSON list."""
    if p.endswith(".gpkg"):
        c = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
        n = sum(c.execute(f'select count(*) from "{t}"').fetchone()[0] for t, in c.execute("select table_name from gpkg_contents").fetchall())
        c.close()
    elif p.endswith(".json"):
        with open(p, encoding="utf-8") as f:
            n = longest(json.load(f))
    else:
        with gzip.open(p, "rt", newline="", encoding="utf-8") if p.endswith(".gz") else open(p, newline="", encoding="utf-8", errors="replace") as f:
            n = sum(1 for _ in (f if p.endswith(".txt") else csv.reader(f))) - (not p.endswith(".txt"))
    return n, day_of(p)


def by_field(p, col):
    """({a value of the column: records}, day) of a file count_file() counts whole: GeoPackage or CSV. Of a raster: its
    cells that hold a value, under what its tag `col` says."""
    if p.endswith(".tif"):
        import rasterio
        with rasterio.open(p) as src:
            return collections.Counter({src.tags().get(col, ""): int((src.read_masks(1) > 0).sum())}), day_of(p)
    if p.endswith(".gpkg"):
        c = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
        out = collections.Counter()
        for t, in c.execute("select table_name from gpkg_contents").fetchall():
            if col in [x[1] for x in c.execute(f'pragma table_info("{t}")')]:
                out.update(dict(c.execute(f'select "{col}", count(*) from "{t}" group by 1')))
        c.close()
        return out, day_of(p)
    with gzip.open(p, "rt", newline="", encoding="utf-8") if p.endswith(".gz") else open(p, newline="", encoding="utf-8", errors="replace") as f:
        return collections.Counter(r.get(col) for r in csv.DictReader(f)), day_of(p)


def leaves(listing):
    """The layers of a service that hold data themselves: [(id, name, type)]."""
    return [(str(i), nm, tp) for i, nm, tp, holds in listing.get("layers", []) if not holds and tp != "Group Layer"]


NOT_READ = ("not read", "service not listed")


def said_of(note, name):
    """What a manifest note says of the layer `name` ("" when it says nothing)."""
    at = note.find(f"layer {name}: ")
    return note[at + len(name) + 8:].split("; ")[0] if at >= 0 else ""


def line_units(line, how, lays):
    """{layer id or "": Unit} of one manifest line. `lays`: the service's own layers [(id, name, type)], or None when the
    line is of one thing (a layer, an image, a file)."""
    note, day = str(line.get("note") or "").strip(), line.get("read", "")
    n = int(float(line.get("features") or 0))
    if note.startswith(NOT_READ):
        return {i: Unit("not", 0, note, day) for i in ([x[0] for x in lays] if lays else [""])}
    if how in ("tiles", "colours", "image"):
        if note.startswith("an overview picture"):      # stored.OVERVIEW: a zoomed-out copy of the layer beside it
            return {"": Unit("empty", 0, note, day)}
        if re.search(r"not decoded|^\d+$|Error", note):
            return {"": Unit("not", n, f"part of it failed: {note}", day)}
        return {"": Unit("read" if n else "empty", n, "", day)}
    if how == "raster":                                 # (rasterfiles.py: some of its grids not read, or of its bands)
        if re.search(r"rasters not read|only the first band of|Error", note):
            return {"": Unit("not", n, f"part of it not read: {note}"[:200], day)}
        if note.startswith("one value"):                 # how a fill value nobody named looks: looked at first
            return {"": Unit("not", n, f"{note}: a fill value, unless looked at", day)}
        return {"": Unit("read" if n else "empty", n, "", day)}
    if how == "erddap" and re.search(r"stations not read", note) or how in ("table", "ogc") and re.search("kept to its first|without a place", note):
        return {"": Unit("not", n, note[:200], day)}
    if how in ("file", "table", "ogc", "erddap"):
        some = re.search(r"([\d,]+) of its ([\d,]+) records without a usable place kept", note)     # (stored.read_table)
        if some and some[1] != some[2]:
            return {"": Unit("not", n, note[:200], day)}
        kept = "table without coordinates kept whole" in note or bool(some)
        return {"": Unit("read" if n or kept else "empty" if note else "none", n, note if kept else "", day)}
    got = line.get("layers") or ""
    if lays is None:
        lays = [("", None, "")]
    names = collections.Counter(nm for _i, nm, _t in lays)
    out = {}
    cut = re.search(r"FetchError: (?:\d+ layers in a row|\d+ minutes) gave no usable answer", note)
    for i, nm, _t in lays:
        said = said_of(note, nm) if nm is not None else re.sub(r"^layer .*?: ", "", note)
        if "not a feature layer" in said:
            out[i] = Unit("not", 0, said.split(" (")[0].replace(" Layer", " layer").lower()
                          if "Raster" in said or "Annotation" in said else said, day)
        elif "only draws it" in said:
            out[i] = Unit("not", 0, "its server only draws it", day)
        elif re.search(r"kept to its first", said):
            out[i] = Unit("not", n, said, day)
        elif re.search(r"read along the reaches", said):
            out[i] = Unit("read", n, "read along the reaches", day)
        elif said and said != "no feature inside the study area":
            out[i] = Unit("not", 0, said[:120], day)
        elif nm is None:
            out[i] = Unit("read", n, "", day) if n else Unit("none", 0, "", day)
        elif n and nm in got:
            sure = names[nm] == 1
            out[i] = Unit("read", n if len(lays) == 1 else 0, "" if sure else "one of several layers of this name", day)
        elif cut:
            out[i] = Unit("not", 0, "not asked: the server had stopped answering", day)
        else:
            out[i] = Unit("none", 0, "", day)
    return out


@dataclass
class Proof:
    """What is known of a row's units: {unit: {map: Unit}}, their names, and the readers that read them."""
    units: dict = field(default_factory=lambda: collections.defaultdict(dict))
    names: dict = field(default_factory=dict)
    by: dict = field(default_factory=lambda: collections.defaultdict(set))
    notes: list = field(default_factory=list)
    ask: list = field(default_factory=list)          # (kind, question) still to be answered
    kind: dict = field(default_factory=dict)         # unit -> tiles | image | colours | file (absent: a layer)
    same: str = ""                                   # why a file that was read is the row's own source
    docs: list = field(default_factory=list)         # addresses of files and tables read under another row
    got: set = field(default_factory=set)            # units some reader read
    others: list = field(default_factory=list)       # the data files of the row's portal entry that were not read
    counted: set = field(default_factory=set)        # the units whose 0 is the server's own count
    asked: dict = field(default_factory=dict)        # unit -> the maps no reader asked it for: the server counts none there

    def add(self, unit, area, u, by, name=""):
        """Keep the better of two readings of the same unit on the same map."""
        rank = {"read": 3, "empty": 2, "none": 1, "not": 0}
        old = self.units[unit].get(area)
        if old is None or rank[u.state] > rank[old.state] or rank[u.state] == rank[old.state] and u.n > old.n:
            self.units[unit][area] = u
        if u.state != "not" and unit not in self.got:                # named are the readers that read it, not those that didn't
            self.got.add(unit)
            self.by[unit].clear()
        if u.state != "not" or unit not in self.got:
            self.by[unit].add(by)
        if name:
            self.names.setdefault(unit, name)


# ------------------------------------------------------------------------------------------------- the sources


class Data:
    """Everything the proofs are read from, loaded once."""

    def __init__(self, root, store=STORE, answers=None, pending=(), repo=ROOT, heads=None):
        rd = lambda p: list(csv.DictReader(open(p, newline="", encoding="utf-8"))) if os.path.exists(p) else []
        self.root = root
        self.reg = collections.defaultdict(list)                    # inventory id -> its rows of stored_layers.csv
        for r in rd(f"{repo}/data/stored_layers.csv"):
            self.reg[r["id"]].append({k: (v or "").strip() for k, v in r.items()})
        self.src = collections.defaultdict(list)                    # inventory id -> its rows of store_sources.csv
        for r in rd(f"{repo}/data/store_sources.csv"):
            self.src[r["id"].split("#")[0]].append({k: (v or "").strip() for k, v in r.items() if k})
        old = {}                                                    # re-reads not finished: (map, key) -> list's day
        for p in pending:
            day = dt.date.fromtimestamp(os.path.getmtime(p)).isoformat()
            for ln in open(p, encoding="utf-8"):
                a, *ks = ln.split() or [""]
                old.update({(a, k): day for k in ks})
        self.man = collections.defaultdict(dict)                    # key -> {map: line}
        for p in sorted(glob.glob(f"{root}/output/*/stored_manifest.csv")):
            for r in rd(p):
                a = r["area"] or os.path.basename(os.path.dirname(p))
                if (a, r["key"]) in old and r["read"] < old[(a, r["key"])]:
                    r = dict(r, note="not read (cut short before 2026-12-25; its re-read is not finished)", features="0")
                self.man[r["key"]][a] = r
        self.res = collections.defaultdict(list)                    # store id -> its result lines
        if store and os.path.exists(store):
            c = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
            for i, a, l, o, n, note, day in c.execute("select id, area, layer, outcome, n, note, day from result"):
                self.res[i].append(dict(area=a, layer=l, outcome=o, n=n or 0, note=note or "", day=day))
            c.close()
        self.stored_ids = {i.split("#")[0] for i in self.res}
        self.services, self.items = ask.load("services", answers), ask.load("items", answers)
        self.counts = ask.load("counts", answers)
        self.erddap = {b: a.get("sets", {}) | {"": a.get("day")} for b, a in ask.load("erddap", answers).items()}
        self.unit_counts = collections.defaultdict(dict)     # a layer -> {box: (its address as asked, the answer)}
        for q, c in self.counts.items():
            url, b = q.split(" ")
            svc, lid = split_layer(url)
            self.unit_counts[norm(svc), lid][b] = (url, c)
        self.images, self.portals = ask.load("images", answers), ask.load("portals", answers)
        self.files = {r["id"]: r for r in rd(os.path.join(answers or ask.ANSWERS, "files.csv"))}
        self.copies, self._tables, self._asked, self._map_boxes = collections.defaultdict(list), {}, {}, None
        for r in rd(os.path.join(answers or ask.ANSWERS, "copies.csv")):
            self.copies[r["id"]].append(r)
        self.boxes = {}
        self.ix, self.pages, self.log = readers.index(root, repo, store, cache=heads)
        for rid, rs in self.reg.items():                            # the manifests' lines, by the layer's address
            for r in rs:
                if is_kind(r) == "layers":
                    self._lines(rid, r)

    def copy(self, area, c):
        """(rows, day) of a line of copies.csv on a map: what the map's own file holds of it. No day where it is not there."""
        where, name = c["where"], c["name"]
        if where == "asked":
            return self.asked(area, name)
        if where == "stored":                                       # a layer of stored_layers.csv, by its key: its manifest line
            ln, r = self.man.get(name, {}).get(area), next((r for rs in self.reg.values() for r in rs if r["key"] == name), None)
            u = line_units(ln, is_kind(r), None)[""] if ln is not None and r is not None else Unit("not")
            return (u.n, u.day) if u.state in ("read", "empty") else (0, "")
        if where == "catalogue":                                    # a reader's own list of what it asked: "file#slug"
            p, slug = name.split("#")
            r = self._table(f"{self.root}/data/raw/{area}/_shared/{p}", catalogue)[0].get(slug) or {}
            n = int(float(r.get("n_area") or r.get("n_kept") or 0))
            asked = r.get("status") == "read" and n or r.get("status") == "no_overlap" and float(r.get("n_source") or 0) > 0
            return (n, r["asof"]) if asked else (0, "")
        if where == "copy":                                         # netfetch.py's last good copies; a name may end in *
            ps = sorted(glob.glob(f"{self.root}/data/raw/{area}/_shared/netcache/{name}.json.gz"))
            got = [self._table(p, kept_copy) for p in ps]
            n = sum(n for n, _d in got)
            return n, min(d for _n, d in got) if n else ""
        if where == "drive":                                        # benthic.py's files on the drive, a folder a map
            ps = sorted(glob.glob(f"{readers.DRIVE}/downloads/benthic/{name.replace('{map}', area)}"))
            k, _, v = c["only"].partition("=")
            got = [self._table(p, lambda q: by_column(q, k), k) if k else self._table(p, count_file) for p in ps]
            n = sum(n[v] if k else n for n, _d in got)
            return n, min(d for _n, d in got) if n else ""
        if where == "gbif":                                         # the box of insect specimens that holds the map
            b = self.map_boxes().get(area)
            for p in glob.glob(f"{readers.DRIVE}/downloads/benthic/_files/gbif/box_*.json"):
                w, so, e, no = map(float, os.path.basename(p)[4:-5].split("_"))
                if b is not None and w <= b[0] and so <= b[1] and e >= b[2] and no >= b[3]:
                    got, day = self._table(p, gbif_box)
                    return (sum(got.values()) if name == "*" else got.get(name, 0)), day
            return 0, ""
        if where == "evidence":                                     # the map's drawn fish records, by the survey they name
            p = f"{self.root}/output/{area}/context/fish_evidence.gpkg"
            got, day = self._table(p, fish_kinds)
            return got.get(name, 0), day if name in got else ""
        if where == "lidar":                                        # reaches whose bed was measured on a survey's own tiles
            p = f"{self.root}/data/derived/{area}/_shared/bed_steps.csv.gz"
            got, day = self._table(p, beds)
            n = sum(n for sv, n in got.items() if fnmatch.fnmatchcase(sv, name))
            return n, day if n else ""
        if where == "file":
            ps = sorted(glob.glob(f"{self.root}/{name.replace('{map}', area)}"))
            # `only`: the records of one source, where a file holds several (field=value, or field~words the value holds)
            k, eq, v = re.match(r"([^=~]*)([=~]?)(.*)", c["only"]).groups()
            got = [self._table(p, lambda q: by_field(q, k), k) if k else self._table(p, count_file) for p in ps]
            n = sum((sum(m for x, m in n.items() if (v in str(x) if eq == "~" else str(x) == v)) if k else n) for n, _d in got)
            return n, min(d for _n, d in got) if n else ""
        p = f"{self.root}/output/{area}/context/stock_{where}." + ("gpkg" if where == "list" else "csv")
        rows, day = self._table(p, stock_table)
        k, _, v = c["only"].partition("=")
        n = sum(m for (src, y, prog), m in rows.items() if src == name and (not k or v == (y if k == "year" else prog)))
        return n, day if n else ""

    def asked(self, area, what):
        """(features, day) of the last answer netfetch.py kept on a map for a source it names `what` in the copy itself:
        an empty answer is an answer, kept with its day."""
        if area not in self._asked:
            ix = self._asked[area] = {}
            for p in glob.glob(f"{self.root}/data/raw/{area}/_shared/netcache/*.json.gz"):
                if re.match(r"(esri|land|feed|page|parcels|calendar)-", os.path.basename(p)):
                    with gzip.open(p, "rt", encoding="utf-8") as f:
                        m = re.match(r'\{"fetched": "[^"]*", "what": ("(?:[^"\\]|\\.)*")', f.read(500))
                    if m:
                        ix.setdefault(json.loads(m[1]), []).append(p)
        got = [kept_copy(p) for p in self._asked[area].get(what, [])]
        return (max(n for n, _d in got), max(d for _n, d in got)) if got else (0, "")

    def map_boxes(self):
        if self._map_boxes is None:
            self._map_boxes = readers.boxes(self.root)
        return self._map_boxes

    def _table(self, p, read, part=""):
        if (p, part) not in self._tables:
            self._tables[p, part] = read(p) if os.path.exists(p) else ({}, "")
        return self._tables[p, part]

    def _lines(self, rid, r):
        """The units of a registry row's manifest lines, in the index."""
        svc, lid = split_layer(r["url"] + (f"/{r['layer']}" if r["layer"] else ""))
        lays = None if lid else leaves(self.services.get(svc) or {})
        if lays == []:
            return
        for a, ln in self.man.get(r["key"], {}).items():
            for i, u in line_units(ln, "layers", lays).items():
                self.ix.add(svc, lid or i, a, "", u, "11g_stored.py")

    def sources(self, rid):
        """The ids store.py knows the row by: "<id>#2" is its second address; some were read before data/store_sources.csv
        was made and stand in the store's results only."""
        return sorted({s["id"] for s in self.src.get(rid, ())} | {i for i in self.res if i.split("#")[0] == rid} if rid in self.stored_ids
                      else {s["id"] for s in self.src.get(rid, ())})

    def box(self, area):
        """The box 11g_stored.py asks for: the map's reaches and 3 km around, "w,s,e,n". Before a map's first build: the
        boxes its config lays out and 3 km around them, which hold every reach it can get (Kenai, 2026-12-28)."""
        if area not in self.boxes and not glob.glob(f"{self.root}/output/{area}/*/streams_scored.gpkg"):
            import coverage_matrix as cm, geopandas as gpd
            from shapely.geometry import box
            cm.new_areas()
            g = gpd.GeoSeries([box(*r["bbox"]) for r in cm.AREAS[area]["ranges"].values()], crs=cm.AREAS[area]["crs"])
            self.boxes[area] = ",".join(f"{v:.4f}" for v in g.buffer(3000).to_crs(4326).total_bounds)
        if area not in self.boxes:
            import geopandas as gpd, pyogrio
            from shapely.geometry import box
            b, crs = [], None
            for p in glob.glob(f"{self.root}/output/{area}/*/streams_scored.gpkg"):
                info = pyogrio.read_info(p, force_total_bounds=True)
                b.append(info["total_bounds"])
                crs = info["crs"]
            lo, hi = [min(x[i] for x in b) for i in (0, 1)], [max(x[i] for x in b) for i in (2, 3)]
            g = gpd.GeoSeries([box(*lo, *hi)], crs=crs)
            far = g.to_crs(4326).total_bounds[1] > 50           # Alaska: the lower 48's projection turns and stretches it there
            w = g.to_crs(3338 if far else 5070).buffer(3000).to_crs(4326).total_bounds     # (never in the file's own, which
            # is degrees: 3,000 of them around Kenai asked the servers for the whole world, and 11 empty layers stood open)
            self.boxes[area] = ",".join(f"{v:.4f}" for v in w)
        return self.boxes[area]


    def count(self, unit, box):
        """(features, day) of the server's own count of a layer in a box, or None. None in a larger box is none in this one."""
        said = self.unit_counts.get(unit, {})
        if box in said:
            c = said[box][1]
            return (c["n"], c["day"]) if "n" in c else None
        me = corners(box)
        for b, (_u, c) in said.items():
            if me and c.get("n") == 0 and (it := corners(b)) and it[0] <= me[0] and it[1] <= me[1] and it[2] >= me[2] and it[3] >= me[3]:
                return 0, c["day"]
        return None


def corners(box):
    """[west, south, east, north] of a box as it is asked, "w,s,e,n"; None for "*", every feature."""
    return [float(v) for v in box.split(",")] if box.count(",") == 3 else None


LOWER48 = "-125,24,-66,50"
ALASKA = "-180,51,-129,72"                  # the state east of 180, as derive.py's in_alaska() takes it


def elsewhere(d, areas):
    """The box a layer's features are looked for in, to show that the question finds them at all: the lower 48, or Alaska
    for a row of Alaska's maps."""
    return ALASKA if areas and all((corners(d.box(a)) or [0, 0])[1] > 50 for a in areas) else LOWER48


def is_kind(r):
    if r.get("how") in ("tiles", "colours", "file", "table", "ogc", "raster", "erddap"):
        return r["how"]
    return "image" if re.search(r"(?i)/ImageServer/?$", r["url"]) else "layers"


def stored_proof(d, rid, maps, pf):
    """The manifest's lines of the row's keys, unit by unit."""
    for r in d.reg.get(rid, ()):
        kind = is_kind(r)
        by = "11g_stored.py"
        if kind != "layers":
            unit = (norm(r["url"]), r["where"] if kind in ("ogc", "erddap") else r["layer"])      # (a table: as its service lists it)
            pf.kind[unit] = kind
            for a in maps:
                ln = d.man.get(r["key"], {}).get(a)
                if ln is not None:
                    pf.add(unit, a, line_units(ln, kind, None)[""], by, r["note"] or r["key"])
            pf.units[unit]
            pf.names.setdefault(unit, r["note"] or r["key"])
            continue
        svc, lid = split_layer(r["url"] + (f"/{r['layer']}" if r["layer"] else ""))
        if lid:
            listing = d.services.get(svc, {})
            nm = {i: n for i, n, _t in leaves(listing)}.get(lid, r["note"] or lid)
            for a in maps:
                ln = d.man.get(r["key"], {}).get(a)
                if ln is not None:
                    pf.add((norm(svc), lid), a, line_units(ln, "layers", None)[""], by, nm)
            pf.units[(norm(svc), lid)]
            pf.names.setdefault((norm(svc), lid), nm)
            continue
        listing = d.services.get(svc)
        if listing is None:
            pf.ask.append(("services", svc))
            pf.notes.append("what its service holds is not known yet")
            continue
        if "error" in listing:
            pf.notes.append(f"its service did not list its layers when asked: {listing['error'][:100]}")
            continue
        lays = leaves(listing)
        for i, nm, _t in lays:
            pf.units[(norm(svc), i)]
            pf.names[(norm(svc), i)] = nm
        for a in maps:
            ln = d.man.get(r["key"], {}).get(a)
            if ln is not None:
                for i, u in line_units(ln, "layers", lays).items():
                    pf.add((norm(svc), i), a, u, by)
        for i, nm in listing.get("tables", []):
            pf.units[(norm(svc), str(i))]
            pf.names[(norm(svc), str(i))] = f"{nm} (a table)"


def store_proof(d, rid, maps, pf):
    """The store's result lines of the row's sources, layer by layer; the layers of the service it left out."""
    for sid in d.sources(rid):
        lines = d.res.get(sid, [])
        if not lines:
            pf.notes.append(f"store.py has no result for {sid}")
            continue
        svcs = set()
        for ln in lines:
            svc, lid = split_layer(ln["layer"])
            unit = (norm(svc), lid)
            if lid:
                svcs.add(svc)
            for a in (maps if ln["area"] == "" else [ln["area"]]):
                pf.add(unit, a, readers.store_says(ln["outcome"], ln["n"], ln["note"], ln["day"]), "store.py")
            if ln["area"] == "" and not lid and ln["outcome"] == "read":
                pf.names[unit] = "file"
        for svc in svcs:
            listing = d.services.get(svc)
            if listing is None:
                pf.ask.append(("services", svc))
                pf.notes.append("what its service holds is not known yet")
                continue
            for i, nm, _t in leaves(listing):
                pf.names.setdefault((norm(svc), i), nm)
            for i, nm in listing.get("tables", []):
                pf.names.setdefault((norm(svc), str(i)), f"{nm} (a table)")


# --------------------------------------------------------------------------------------------- what a row names


def addresses(url):
    """The ArcGIS addresses a row's url field names, and its items: ([(service, layer)], [item ids]). "/2, /3" after an
    address names two more layers of the same service."""
    out = []
    for m in SERVER.finditer(url):
        svc, lid = split_layer(m.group(0).replace(" ", "%20"))
        out.append((svc, lid))
        rest = url[m.end():]
        while lid and (mm := re.match(r"\s*(?:,|and|&|;|\+)\s*/?(\d+)(?=\s*(?:,|and|&|;|\+|\)|$))", rest)):
            out.append((svc, mm.group(1)))
            rest = rest[mm.end():]
    return list(dict.fromkeys(out)), list(dict.fromkeys(ITEM.findall(url)))


def file_key(u):
    """What a download address names, whatever its format: ("hub", item, layer), ("view", a Socrata view), ("npsfile", id)
    or ("file", its name without the ending); None where it is no data file."""
    u = re.sub(r"#\.\w+$|#$", "", u.strip())
    if m := re.search(r"(?i)/items/([0-9a-f]{32})/\w+\?(?:.*&)?layers=(\d+)", u):
        return ("hub", m[1].lower(), m[2])
    if m := re.search(r"(?i)/(?:resource|geospatial|d|views)/(\w{4}-\w{4})(?=[./?]|$)", u):
        return ("view", m[1].lower())
    if m := re.search(r"(?i)/DownloadFile/(\d+)", u):
        return ("npsfile", m[1])
    name = u.split("?")[0].rstrip("/").rsplit("/", 1)[-1].lower()
    m = re.match(r"(.+?)\.(?:zip|csv|xlsx?|gdb|geojson|json|km[lz]|shp|tiff?|txt|gpkg|mdb|accdb|nc|dbf|7z|gz)(?:\.zip)?$", name)
    return ("file", m[1]) if m else None


def portal(d, row, url, pf):
    """What the open-data portal's pages in a row's address lead to: ([(service, layer)], why). Where a file that was read
    is the entry's own, pf.same says so and pf.others the entry's data files that were not."""
    adrs, keys, own = [], {}, []
    for page in ask.portal_pages(url):
        a = d.portals.get(page)
        if a is None:
            pf.ask.append(("portals", page))
            return [], "what its portal page leads to is not known yet"
        if "error" in a:
            return [], f"its portal page did not answer: {a['error'][:80]}"
        if a["own"]:
            keys[("view", page.rsplit("/", 1)[-1].lower())] = a["title"]
        links = [u for _n, u in a["links"]]
        lays = {x or y for x, y in re.findall(r"[?&]layers=(\d+)|/datasets/[0-9a-f]{32}_(\d+)", " ".join(links))}
        svcs = list(dict.fromkeys(split_layer(m.group(0)) for u in links for m in SERVER.finditer(u)))
        if len(lays) == 1 and len(svcs) == 1 and not svcs[0][1] and not svcs[0][0].lower().endswith("imageserver"):
            svcs = [(svcs[0][0], lays.pop())]                       # the entry is one layer of the service
        adrs += svcs
        for n, u in a["links"]:
            if k := file_key(u):
                keys.setdefault(k, n or u.rsplit("/", 1)[-1][:60])
    was = [r["url"] for r in d.reg.get(row["id"], ())] + [l["layer"] for i in d.sources(row["id"]) for l in d.res.get(i, ()) if l["outcome"] == "read"]
    mine = {file_key(u) for u in was} - {None}
    if mine & set(keys):
        pf.same = "the file its portal entry leads to" if not any(k[0] == "view" for k in mine) else "the rows its portal entry holds"
        items = {k[1] for k in mine if k[0] == "hub"}
        pf.others = [n for k, n in keys.items() if k not in mine and k[0] != "hub" and not items]
        return [], pf.same
    # a file or table of the entry read under another row, or by a reader that keeps no row ids
    links = [u for page in ask.portal_pages(url) for _n, u in d.portals[page]["links"]] + [p for p in ask.portal_pages(url)]
    hit = {file_key(u) or ("page", u): u for u in links if readers.page_key(u) in d.ix.docs}
    if hit and not adrs:
        pf.docs = list(hit.values())
        pf.same = "the file or table its portal entry leads to"
        pf.others = [n for k, n in keys.items() if k not in hit and k[0] != "hub"]
        return [], pf.same
    # a Hub page without a service link: the item it stands for, and its layer
    for u in links:
        if not adrs and (m := re.search(r"/datasets/([0-9a-f]{32})(?:_(\d+))?", u)):
            it = d.items.get(m[1])
            if it is None:
                pf.ask.append(("items", m[1]))
                return [], "what its portal page's item is is not known yet"
            if SERVER.match(it.get("url") or ""):
                svc, lid = split_layer(it["url"].replace(" ", "%20"))
                adrs.append((svc, lid or m[2] or ""))
    return adrs, "" if adrs else "its portal entry leads to no service, and not to what was read"


def wanted(d, row, pf):
    """(the units the row's address names, or None where the address is not one that can be compared; why)."""
    said = d.files.get(row["id"], {}).get("address", "")            # looked at by hand: the page names this service
    adrs, items = addresses(said or row["url"])
    files = {norm(x) for x in said.split(" ; ")} if said and not adrs else set()          # ... or a file the registry reads
    if mine := [u for u in pf.units if u[0] in files]:
        return mine, ""
    if not adrs and not items and ask.portal_pages(said or row["url"]):
        adrs, why = portal(d, row, said or row["url"], pf)
        if not adrs:
            return None, why
    for i in items:
        it = d.items.get(i)
        if it is None:
            pf.ask.append(("items", i))
            return None, "what its item is is not known yet"
        if "error" in it:
            return None, f"its item did not answer: {it['error'][:80]}"
        if SERVER.match(it.get("url") or ""):
            adrs.append(split_layer(it["url"]))
        elif it.get("holds"):
            adrs += [split_layer(u) for u in it["holds"]]
        else:
            return None, f"its item is a {it['type']}, not a service"
    if not adrs:
        return None, "its address is not a service"
    units = []
    for svc, lid in dict.fromkeys(adrs):
        if lid or re.search(r"(?i)/ImageServer$", svc):
            units.append((norm(svc), lid))
            continue
        listing = d.services.get(svc)
        if listing is None:
            pf.ask.append(("services", svc))
            return None, "what its service holds is not known yet"
        if "error" in listing:
            return None, f"its service did not list its layers when asked: {listing['error'][:100]}"
        for i, nm, _t in leaves(listing):
            units.append((norm(svc), i))
            pf.names.setdefault((norm(svc), i), nm)
        for i, nm in listing.get("tables", []):
            units.append((norm(svc), str(i)))
            pf.names.setdefault((norm(svc), str(i)), f"{nm} (a table)")
    return list(dict.fromkeys(units)), ""


def same_source(d, row, regs):
    """Whether the registry's address is the row's source where the two addresses differ in form: the same CDFW dataset
    number, or the same address. Returns why, or ""."""
    ds = set(DS.findall(row["product"] + " " + row["url"]))
    for r in regs:
        m = re.search(r"(?i)\bbios_?ds(\d+)|\bds(\d+)\b", r["url"] + " " + r["note"])
        if ds and m and (m.group(1) or m.group(2)) in ds:
            continue
        if norm(r["url"]) in norm(row["url"]) or norm(row["url"]) and norm(row["url"]) in norm(r["url"]):
            continue
        return ""
    return "the same dataset number" if ds else "the same address"


# --------------------------------------------------------------------------------------------------- the verdict


def empty_check(d, unit, areas, pf, us):
    """A layer with no feature on any of its maps: the server's own counts. Sets each Unit to empty, or to not read where
    the server counts features there."""
    if any(u.state == "read" for u in us.values()):          # it sends its features on another map: none here is none
        for u in us.values():
            if u.state == "none":
                u.state = "empty"
        return
    url = d.ix.seen.get(unit)
    for a, u in us.items():
        if u.state != "none":
            continue
        if url is None or pf.kind.get(unit, "layers") != "layers":
            u.state, u.why = "empty", ""
            continue
        q = f"{url} {d.box(a)}"
        c = d.counts.get(q)
        if c is None and (z := d.count(unit, d.box(a))) is not None:
            c = dict(n=z[0])
        if c is None:
            pf.ask.append(("counts", q))
        elif "error" in c:
            u.state, u.why = "not", f"0 features came, and the server gave no count when asked ({c['error'][:60]})"
        elif c["n"]:
            u.state, u.why = "not", f"0 features kept, but the server counts {c['n']:,} in the box: our reader lost them (no shape, or its own fault)"
        else:
            u.state = "empty"
            pf.counted.add(unit)


def asked_empty(d, unit, areas, pf, more=False):
    """A layer no reader has a record of on a map: the server's own count in the map's box (inventory_ask.py counts). None
    there is an answer as good as a reader's, once the same question does find the layer's features elsewhere in the lower
    48 (or in Alaska), or the layer holds none at all; a layer whose features have no place answers 0 to every box. False
    where a map stays open; `more`: ask what is missing for it."""
    said, whole = d.unit_counts.get(unit, {}), True
    n = lambda box: (d.count(unit, box) or (None,))[0]
    for a in areas:
        u = pf.units.get(unit, {}).get(a)
        if u is not None and u.state in ("read", "empty"):
            continue
        if not said or n("*") != 0 and n(d.box(a)) != 0:
            whole = False
            continue
        if n("*") != 0 and not n(LOWER48) and not n(ALASKA):
            far = elsewhere(d, areas)
            q = far if far not in said else "*" if "*" not in said else ""
            whole &= bool(q)
            if q and more:
                pf.ask.append(("counts", f"{next(iter(said.values()))[0]} {q}"))
            elif not q and n("*") and u is not None:
                u.why = f"its server counts {n('*'):,} features and finds none of them by place"
            continue
        pf.units[unit][a] = Unit("empty", 0, "", d.count(unit, "*" if n("*") == 0 else d.box(a))[1])
        pf.asked.setdefault(unit, set()).add(a)
    return whole


def stations(d, row, maps):
    """(verdict, text) of a portal's page that leads to data sets of an ERDDAP server (a buoy, a station, a cruise): the
    server's own list says where each lies; outside the box of every map is no row there. None: another kind of page."""
    sets = {m.groups() for pg in ask.portal_pages(row["url"]) for _n, u in (d.portals.get(pg) or {}).get("links", [])
            if (m := ask.ERDDAP.match(u.strip()))}
    if not sets:
        return None
    lie = {}
    for base, i in sorted(sets):
        if base not in d.erddap:
            return "unknown", f"not known yet where the data sets of {base} lie", ("erddap", base)
        if i not in d.erddap[base]:
            return "unknown", f"{base} gives no place for its data set {i}", None
        lie[base, i] = d.erddap[base][i]
    for a in maps:
        w, s, e, n = map(float, d.box(a).split(","))
        for (base, i), (w2, s2, e2, n2) in lie.items():
            if min(w2, e2) <= e and w <= max(w2, e2) and min(s2, n2) <= n and s <= max(s2, n2):
                return "unknown", f"a data set of {base} inside the box of {a}, not read: {i}", None
    (base, i), b = next(iter(lie.items()))
    at = f"at {b[0]:.3f}, {b[1]:.3f}" if b[0] == b[2] and b[1] == b[3] else f"within {b[0]:.2f} to {b[2]:.2f}, {b[1]:.2f} to {b[3]:.2f}"
    return "read", (f"its server was asked where it lies (inventory_ask.py erddap, kept in audit/inventory/erddap.jsonl): {base}'s own list has the data set "
                    f"{i} {at}{f' and {len(lie) - 1} more' if len(lie) > 1 else ''}, outside the box of each of {' '.join(maps)}: 0 of its rows there; "
                    f"nothing there to read or store; asked {d.erddap[base]['']}"), None


def one_of_many(d, rid, pf):
    """{unit: why} of the row's image services that hold more than the one picture 11g_stored.py reads of them."""
    out = {}
    for r in d.reg.get(rid, ()):
        if is_kind(r) not in ("tiles", "image"):
            continue
        a = d.images.get(r["url"].rstrip("/"))
        if a is None:
            pf.ask.append(("images", r["url"].rstrip("/")))
        elif a.get("many"):
            vs = [f"{v} x {' x '.join(str(n) for _k, n in dims)}" if dims else v for v, dims in a.get("variables", [])]
            out[(norm(r["url"]), r["layer"])] = (f"its first slice only, of a stack ({len(vs)} variables: {', '.join(vs[:4])}"
                                                 f"{' ...' if len(vs) > 4 else ''})")
        elif (a.get("bands") or 1) > 1:
            out[(norm(r["url"]), r["layer"])] = f"its first band only, of {a['bands']}"
    return out


def page_verdict(d, row):
    """(verdict, why, words) of a row whose source is a page or file looked at by hand (files.csv), or None."""
    rid = row["id"]
    fv = d.files.get(rid)
    if fv is None or fv["verdict"] in ("address", "more"):
        return None
    pg = d.pages.get(rid)
    words = ""
    if pg and pg["ok"]:
        words = (f"read and stored by insect_store.py: {len(pg['files'])} file{'s' if len(pg['files']) != 1 else ''}, "
                 f"{sum(b for _n, b in pg['files']):,} bytes, kept whole for every map (benthic/_stored/{rid}/); read {pg['day']}")
    sid = species_id(d, row)
    if not words and sid:
        ln = d.log[sid]
        words = (f"read and stored by species_collect.py (source {sid}): {ln['result'][:160]}; kept whole for every map of its state "
                 f"(species-collect/{ln['state']}/); read {ln['when'][:10]}; no map draws it")
    return fv["verdict"], fv["why"], words


def species_id(d, row):
    m = (re.search(r"_national/species/[A-Z]{2}/((?:[A-Z]{2}-)?[0-9a-f]+)_", row["evidence"])
         or re.search(r"species_collect\.py \(source ([\w-]+)\)", row["evidence"]))             # this script's own words
    rid = row["id"]
    return m.group(1) if m and m.group(1) in d.log else rid if rid in d.log else ""


def doc_units(d, row, maps, pf):
    """The units of a row whose address is a file, a table or a document that a reader read (pf.docs, or the address field
    itself: every address in it counts)."""
    urls = pf.docs or d.ix.rowdocs.get(row["id"]) or [u.rstrip(").") for u in re.findall(r"https?://[^\s;,<>\"]+", row["url"])]
    keys = {readers.page_key(u): u for u in urls}
    if not any(k in d.ix.docs for k in keys):
        return None
    for k, u in keys.items():
        unit = ("doc", k)
        pf.units[unit]
        pf.kind[unit] = "file"
        pf.names[unit] = u.split("?")[0].rstrip("/").rsplit("/", 1)[-1][:60]
        for area, _st, got, by in d.ix.docs.get(k, ()):
            for a in (maps if area == "" else [area] if area in maps else []):
                pf.add(unit, a, Unit(got.state, got.n, got.why, got.day), by)
    return [("doc", k) for k in keys]


def doc_words(maps, pf, units, how):
    """What was read of files and tables: bytes where the file is kept whole, rows where it was asked box by box."""
    out, days = [], set()
    for unit in units:
        us = {a: u for a, u in pf.units[unit].items() if a in maps and u.state in ("read", "empty")}
        if not us:
            continue
        by = " and ".join(sorted(pf.by[unit]))
        days |= {u.day for u in us.values() if u.day}
        ns = {u.n for u in us.values()}
        if any(u.why == readers.WHOLE for u in us.values()):
            out.append(f"{pf.names[unit]}: {max(ns):,} bytes kept whole by {by}")
        else:
            out.append(f"{pf.names[unit]}: read by {by}, rows " + ", ".join(f"{a} {u.n:,}" for a, u in sorted(us.items())))
    ds = sorted(days)
    return ("read and stored: " + "; ".join(out[:4]) + (f"; and {len(out) - 4} more" if len(out) > 4 else "")
            + (f"; read {ds[0]}" + (f" to {ds[-1]}" if ds[-1] != ds[0] else "") if ds else "") + (f"; {how}" if how else ""))


def from_copies(d, row, maps):
    """The verdict of a row of copies.csv: every line of it on every map, and nothing left out by hand."""
    good, bad, rest = [], [], []
    for c in d.copies[row["id"]]:
        got = {a: d.copy(a, c) for a in maps}
        have = {a: n for a, (n, day) in got.items() if day}
        what = (f"'{c['name'].replace('data/raw/{map}/', '')}'" + (f" ({c['only'].replace('=', ' ')})" if c["only"] else "")
                + {"copy": " in netfetch.py's kept copies", "file": "", "catalogue": "", "evidence": " in context/fish_evidence.gpkg", "drive": " in benthic.py's files on the drive",
                   "gbif": " in the GBIF boxes on the drive", "lidar": " (reaches whose bed was measured on its tiles)", "asked": " (its server's kept answer)",
                   "stored": " in stored_manifest.csv"}.get(c["where"], f" in context/stock_{c['where']}"))
        if have:
            ns = sorted(set(have.values()))
            each = f"{ns[0]:,} on each" if len(ns) == 1 and len(have) > 1 else ", ".join(f"{a} {n:,}" for a, n in have.items())
            days = sorted({got[a][1] for a in have})
            good.append(f"{what}: {each if len(have) > 1 and len(ns) == 1 else 'rows ' + each}"
                        f"{' of ' + ' '.join(have) if len(have) > 1 and len(ns) == 1 else ''}, kept {days[0]}" + (f" to {days[-1]}" if days[-1] != days[0] else ""))
        if len(have) < len(maps):
            bad.append(f"{what} on {' '.join(a for a in maps if a not in have)}")
        if c["rest"]:
            rest.append(c["rest"])
    if not good:
        return "not", f"no row of it on any of its maps: {'; '.join(bad)}"
    who = sorted({c.get("by") or "troutdata.py" for c in d.copies[row["id"]]})
    says = f"read and kept by {' and '.join(who)}: {'; '.join(good)}"
    if bad or rest:
        return "partial", says + ". NOT READ: " + "; ".join(rest + ["no row of " + b for b in bad])
    return "read", says


def judge(d, row, maps):
    """(verdict, text) of a row: read | partial | not | unknown, and its evidence in words."""
    pf = Proof()
    if d.copies.get(row["id"]):
        return *from_copies(d, row, maps), pf
    stored_proof(d, row["id"], maps, pf)
    store_proof(d, row["id"], maps, pf)
    claimed = bool(pf.units or pf.notes)
    units, why = wanted(d, row, pf)
    how, words = "", ""
    if units is None and not claimed and (st := stations(d, row, maps)):
        if st[2]:
            pf.ask.append(st[2])
        return st[0], st[1], pf
    if units is None:
        fv = page_verdict(d, row)
        if fv is not None:
            verdict, how, words = fv
            if verdict == "not":
                return "not", how, pf
            if verdict == "partial":
                return "partial", f"{words + '. ' if words else ''}NOT THE WHOLE SOURCE: {how}", pf
            if words:
                return "read", f"{words}; {how}", pf
            if gone := [i for i in d.sources(row["id"]) if not d.res.get(i)]:            # judged whole, and a file of it never came
                came = any(u.state == "read" for us in pf.units.values() for u in us.values())
                return "partial" if came else "not", f"NOT READ: store.py has no result for {', '.join(gone[:5])}", pf
        elif pf.same and not pf.docs:
            how = pf.same
        elif not (claimed and any(u.state in ("read", "empty") for us in pf.units.values() for u in us.values())) and (docs := doc_units(d, row, maps, pf)):
            units, how = docs, pf.same
        elif t := d.ix.taken.get(readers.page_key(row["url"])):
            return "partial", (f"{sum(n for n, _f in t):,} rows of its species tables are in {', '.join(f'data/survey_pdf/{f}' for _n, f in t[:3])}, which every "
                               "map of its state reads (surveyfiles.py). NOT THE WHOLE SOURCE: the document itself was not kept, so what was left out is on no record"), pf
        elif re.search(r"not known yet", why):
            return "unknown", why, pf
        elif d.reg.get(row["id"]) and not d.sources(row["id"]):
            how = same_source(d, row, d.reg[row["id"]])
            if not how:
                return "unknown", f"{why}; the registry reads {', '.join(r['url'] for r in d.reg[row['id']][:3])}", pf
        elif pf.units and all(u.state == "not" for us in pf.units.values() for u in us.values()):
            units, how = list(pf.units), ""                 # nothing of it came: the reasons are the readers'
        elif d.sources(row["id"]):
            return "unknown", f"{why}; store.py kept {', '.join(sorted({l['layer'] for s in d.sources(row['id']) for l in d.res.get(s, ())}))[:200]}", pf
        else:
            return "unknown", why, pf
        units = units or list(pf.units)
    elif d.files.get(row["id"], {}).get("address"):
        how = d.files[row["id"]]["why"]
    under = collections.defaultdict(set)
    for unit in units:                                       # the same layer, read under another row or by another reader
        for a in maps:
            if pf.units.get(unit, {}).get(a, Unit("not")).state in ("read", "empty"):
                continue
            for u, by in d.ix.get(unit, a, row["state"]):
                before = pf.units[unit].get(a)
                pf.add(unit, a, Unit(u.state, u.n, u.why, u.day), by)
                if pf.units[unit][a] is not before and u.state != "not":
                    under[by].add(unit)
    if not units:
        return "unknown", "; ".join(dict.fromkeys(pf.notes)) or "nothing read", pf
    had = any(pf.units.get(u) for u in units)                # some reader's own record of one of them
    known = claimed or had
    if all([asked_empty(d, unit, maps, pf) for unit in units]):
        for unit in units:
            asked_empty(d, unit, maps, pf, more=True)
    if not known and not all(set(maps) <= pf.asked.get(u, set()) for u in units):
        return "unknown", "no reader has a record of it", pf
    bad, good = [], []
    days, by = set(), set()
    some = one_of_many(d, row["id"], pf)
    for unit in units:
        us = pf.units.get(unit, {})
        empty_check(d, unit, maps, pf, us)
        miss = [a for a in maps if a not in us]
        nots = {a: u for a, u in us.items() if a in maps and u.state in ("not", "none")}
        nm = name_of(d, pf, unit, row)
        if not us or miss or nots:
            whys = collections.OrderedDict()
            for a, u in nots.items():
                whys.setdefault(u.why or "0 features came; the server's own count not asked yet", []).append(a)
            if miss:
                whys["not read" if not us else "no line for it"] = miss
            bad.append((nm, whys))
        elif unit in some:
            bad.append((nm, {some[unit]: list(maps)}))
        else:
            good.append(nm)
        for a, u in us.items():
            if a in maps and u.state in ("read", "empty"):
                days.add(u.day)
                by |= pf.by[unit]
    if any(k == "counts" for k, _q in pf.ask) and any("not asked yet" in w for _n, ws in bad for w in ws):
        return "unknown", "0 features came; the server's own count not asked yet", pf
    if bad and not had or not good and not any(u.state == "read" for us in pf.units.values() for u in us.values()):
        return "not", say_bad(bad, maps), pf
    if not had and not bad:                                  # (a layer the registry names, on a map not built yet, too)
        seen = asked_words(d, units, maps)
    elif units and all(u[0] == "doc" for u in units):
        seen = doc_words(maps, pf, units, how)
    else:
        seen = proof_words(d, row, maps, pf, units, days, by, how, under)
    if pf.others and not bad:
        return "partial", (f"{seen}. NOT THE WHOLE ENTRY: {len(pf.others)} other data file{'s' if len(pf.others) > 1 else ''} of it "
                           f"not read ({', '.join(pf.others[:4])[:200]})"), pf
    if bad:
        return "partial", f"{seen}. READ IN FULL: {len(good)} of {len(units)} layers and tables. NOT READ: {say_bad(bad, maps)}", pf
    fv = d.files.get(row["id"], {})
    if fv.get("verdict") == "more":                          # looked at by hand: the entry names sources beside its address
        return "partial", f"{seen}. NOT THE WHOLE ENTRY: {fv['why']}", pf
    return "read", seen, pf


def name_of(d, pf, unit, row):
    nm = pf.names.get(unit) or ""
    if not nm or nm.isdigit():
        svc = d.ix.seen.get(unit, "").rsplit("/", 1)[0]
        listing = d.services.get(svc) or {}
        nm = {str(i): n for i, n, *_ in listing.get("layers", []) + listing.get("tables", [])}.get(unit[1], "")
    return nm or (f"layer {unit[1]}" if unit[1] else unit[0].rsplit("/", 2)[-2] if unit[0].endswith("server") else row["product"][:60])


def say_bad(bad, maps):
    out = []
    groups = collections.OrderedDict()
    for nm, whys in bad:
        for w, a in whys.items():
            groups.setdefault((w, tuple(sorted(a))), []).append(nm)
    for (w, a), nms in groups.items():
        where = "" if set(a) == set(maps) else f" on {' '.join(a)}"
        out.append(f"{len(nms)} layer{'s' if len(nms) > 1 else ''}{where} ({', '.join(nms[:4])[:150]}{' ...' if len(nms) > 4 else ''}): {w}")
    return "; ".join(out[:5]) + (f"; and {len(out) - 5} more" if len(out) > 5 else "")


def asked_words(d, units, maps):
    """A row no reader took: its server was asked, layer by layer, and has nothing in any of the maps' boxes."""
    all_ = [d.unit_counts[u] for u in units]
    day = min(a["day"] for said in all_ for _u, a in said.values() if "day" in a)
    none = sum(said.get("*", ("", {}))[1].get("n") == 0 for said in all_)
    away, ak = (sum(said.get(b, ("", {}))[1].get("n") or 0 for said in all_) for b in (LOWER48, ALASKA))
    s = (f"its server was asked for the box of each map (inventory_ask.py counts, kept in audit/inventory/counts.jsonl) and counts 0 features on each of "
         f"{' '.join(maps)}, in {'its one layer' if len(units) == 1 else f'all {len(units)} of its layers and tables'}")
    if away:
        s += f"; the same question finds {away:,} features in the lower 48 states"
    if ak:
        s += f"; the same question finds {ak:,} features in Alaska"
    if none:
        s += f"; {none} of them hold{'s' if none == 1 else ''} no feature at all" if len(units) > 1 else "; it holds no feature at all"
    return f"{s}; nothing there to read or store; asked {day}"


def proof_words(d, row, maps, pf, units, days, by, how, under):
    """Which reader, how many features on which maps, when."""
    rid = row["id"]
    per = collections.Counter()
    regs, srcs = d.reg.get(rid, ()), d.sources(rid)
    kinds = {is_kind(r) for r in regs}
    for r in regs:
        for a in maps:
            ln = d.man.get(r["key"], {}).get(a)
            if ln is not None:
                per[a] += int(float(ln["features"] or 0))
    file_bytes = 0
    for s in srcs:
        for ln in d.res.get(s, ()):
            if ln["outcome"] == "read":
                if ln["area"]:
                    per[ln["area"]] += ln["n"]
                elif split_layer(ln["layer"])[1] == "":
                    file_bytes += ln["n"]
    alone = not regs and not srcs                            # nothing of its own: the numbers of the layers as others read them
    whole = False
    if alone:
        for unit in units:
            for a, u in pf.units.get(unit, {}).items():
                per[a] += u.n
            whole |= pf.by[unit] == {"species_collect.py"}
    keys = [r["key"] for r in regs]
    who = " and ".join(sorted(by)) or "11g_stored.py"
    what = "reaches with a value" if kinds and kinds <= {"tiles", "image", "colours", "raster"} else "features"
    s = f"read and stored by {who}"
    if keys:
        s += f" ({'key' if len(keys) == 1 else f'{len(keys)} keys'} {', '.join(keys[:3])}{' ...' if len(keys) > 3 else ''})"
    if alone:
        s += ", the row's own address read under another entry"
    elif under:
        s += f" ({sum(map(len, under.values()))} of its layers read under another entry of the same address)"
    if file_bytes:
        s += f": the file or page itself, {file_bytes:,} bytes, kept whole for every map"
    if whole and per:
        s += f": {max(per.values()):,} features inside the boxes of the maps of its state together ({' '.join(sorted(maps))}); no map draws them"
    elif per or not file_bytes:
        s += f": {what} " + ", ".join(f"{a} {per[a]:,}" for a in sorted(maps))
    if len(units) > 1:
        s += f"; all {len(units)} layers and tables of its address looked at"
    days = sorted(x for x in days if x)
    if days:
        s += f"; read {days[0]}" + (f" to {days[-1]}" if days[-1] != days[0] else "")
    zero = [u for u in units if u in pf.counted]
    if zero:
        s += f"; {len(zero)} of its layers empty in every box by the server's own count"
    if pf.asked:
        on = sorted({a for u in units for a in pf.asked.get(u, ())})
        s += f"; {sum(u in pf.asked for u in units)} of its layers not taken by a reader on {' '.join(on)}, where the server itself counts none"
    return s + (f"; {how}" if how else "")


# ---------------------------------------------------------------------------------------------------- the run


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.environ.get("AUDIT_BUILD_ROOT", ROOT))
    ap.add_argument("--store", default=STORE)
    ap.add_argument("--inventory", default="")
    ap.add_argument("--pending", nargs="*", default=[])
    ap.add_argument("--open", action="store_true", help="also ask for the open rows no reader has touched")
    a = ap.parse_args()
    import coverage_matrix as cm
    cm.new_areas()
    names = set(cm.NAMES)
    idx = cm.cover_index(cm.cell_index(cm.NAMES)[1])
    os.makedirs(a.out, exist_ok=True)
    d = Data(a.data, a.store, pending=a.pending, heads=f"{a.out}/species_heads.json")
    today, kept = dt.date.today().isoformat(), set(d.ix.docs) | set(d.ix.taken)
    settled, left, contra, asks, tally = [], [], [], collections.defaultdict(dict), collections.Counter()
    with open(a.inventory or cm.INVENTORY, newline="", encoding="utf-8") as fh:
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]
    for r in rows:
        if a.ids and r["id"] not in a.ids:
            continue
        mine = "[checked 20" in r["evidence"]                      # settled by this script before: looked at again
        own = bool(d.reg.get(r["id"]) or d.sources(r["id"]) or mine)
        if not own and not (addresses(r["url"])[0] or addresses(r["url"])[1] or r["id"] in d.files or r["id"] in d.copies or ask.portal_pages(r["url"])
                            or r["id"] in d.ix.rowdocs or any(readers.page_key(u.rstrip(").")) in kept for u in re.findall(r"https?://[^\s;,<>\"]+", r["url"]))):
            continue
        r["_states"], r["_maps"] = cm._covers(r, names)
        maps = sorted(cm.covering_maps(r, idx))
        if not maps:
            continue
        state = cm.row_state(dict(r, status=r["status"].lower()))
        if state not in FAILING and not own:
            continue
        verdict, text, pf = judge(d, r, maps)
        if own or state != "open" or a.open:
            for kind, q in pf.ask:
                asks[kind][q] = 1
        tally[(state, verdict)] += 1
        row = dict(id=r["id"], state=r["state"], kind=r["kind"], was=state, verdict=verdict, maps=" ".join(maps),
                   url=r["url"], product=r["product"][:120], why=text)
        if state not in FAILING:
            if state == "read" and verdict in ("partial", "not"):
                contra.append(row)
            continue
        if verdict == "read":
            settled.append(dict(id=r["id"], status="read", read_by_pipeline="yes", kind="",
                                evidence=f"{text} [checked {today}]", by=BY))
        elif verdict == "partial":
            same = re.sub(r" \[checked [\d-]+\].*", "", r["evidence"], flags=re.S) == f"partly read: {text}"
            left.append(row)
            if same:
                continue                                          # said already
            settled.append(dict(id=r["id"], status="open", read_by_pipeline="partial", kind="",
                                evidence=f"partly read: {text} [checked {today}]", by=BY))
        else:
            left.append(row)
    cols = ["id", "state", "kind", "was", "verdict", "maps", "url", "product", "why"]
    for name, rs, cs in (("settled.csv", settled, ["id", "status", "read_by_pipeline", "kind", "evidence", "by"]),
                         ("left.csv", left, cols), ("contradicted.csv", contra, cols)):
        with open(f"{a.out}/{name}", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cs)
            w.writeheader()
            w.writerows(rs)
    for kind in ask.FILES:
        with open(f"{a.out}/ask_{kind}.txt", "w", encoding="utf-8") as fh:
            fh.write("".join(q + "\n" for q in sorted(asks[kind])))
    for (s, v), n in sorted(tally.items()):
        print(f"{n:6,}  {s:12s} -> {v}")
    print(f"settled.csv {len(settled)} records ({sum(x['status'] == 'read' for x in settled)} read, "
          f"{sum(x['status'] == 'open' for x in settled)} partly read); left {len(left)}; contradicted {len(contra)}; "
          "to ask: " + ", ".join(f"{len(asks[k])} {k}" for k in ask.FILES))


if __name__ == "__main__":
    main()
