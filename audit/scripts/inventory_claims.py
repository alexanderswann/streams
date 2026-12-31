#!/usr/bin/env python3
"""What the rows of the data inventory claim, held against what our own files show.

An outside audit of samples (2026-12-28) found 230 wrong claims in data/agency_inventory.csv. They were of a few kinds, and
each kind can be looked for in every row, because the proof is in the project: the row's own words, the readers' records
(audit/inventory/places.csv, made by inventory_places.py), the code that reads the sources, the maps' outlines. The kinds:

  state       the row's state is another one's code: it names Virginia, and its code is VI, the Virgin Islands
  outside     called superseded, though nothing replaces it: it lies outside every map (-> catalogued)
  nothing     called read (or left open), though it has nothing on any map its state reaches (-> catalogued)
  covered     set aside because no map covers its state, though one does (-> open)
  zero        its evidence says 0 features on a map where our readers have some of it (the number is put right), or it is
              called read by a reader that got 0 features of a file and did not keep the file: nobody knows what it holds (-> open)
  pointer     a duplicate that names no row, names it by its old place in the list, or a row that is itself a copy
  nobody      copies that point at each other, or one that points at itself: nobody keeps the source (-> one is kept)
  superseded  called superseded, though its own words say it is the same address as another row (-> duplicate)
  twins       two rows kept for one address, one kind and one place (-> the second is a duplicate)
  stored      called read by the pipeline, though what is read of it only lies in the store: no score, card or check uses it
              (-> read_by_pipeline in-progress, the user's rule of 2026-12-28)
  used        called unread or "no map draws it", though a step of the build reads that very layer
  published   called "none published": all that is known is that it was not found where somebody looked (-> none found)
  needs_user  waiting for the user, though one of our readers has read all of it, or reads it at the site's address for
              programs, or though only our own network was down when it was asked
  refused     open, though its host, or the host its DOI leads to, refuses Claude's agents by name (-> needs_user)
  maps        the `maps` column is empty, names a map where the source has nothing, or leaves out one where it has something

    .venv/bin/python audit/scripts/inventory_claims.py [--fix] [--list DIR] [--kind K ...]
Prints how many rows of each kind there are and exits 1 where there is any. --list DIR writes each kind's rows. --fix writes
the corrections into the inventory: the old words stay in `evidence`, `checked` says what was corrected and when.
What it cannot correct by rule it only lists ("by hand"). Asks no server.
"""
import argparse, collections, csv, datetime as dt, glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coverage_matrix as cm
from coverage_matrix import ROOT

SCRIPTS = f"{ROOT}/scripts"
ID = re.compile(r"\b[A-Z]{2}-[0-9a-f]{8}\b")
GONE = {"duplicate", "superseded"}
NOT_KEPT = GONE | {"none published", "none found"}
BY = "inventory_claims.py"

# ------------------------------------------------------------------------------- which of our steps only keep what they read
# reader -> its output, as a script would name it. None of these is opened by a step that scores, draws or checks
# (tests/test_inventory_claims.py looks through the scripts: the day one is, the reader comes off this list).
KEEPERS = {"11g_stored": r"context/stored|stored_reach|stored_manifest", "store": r"store\.sqlite", "species_collect": r"species-collect|_national/species|NATIONAL\}/species",
           "insect_store": r"benthic/_stored|_stored/", "tables": r"_shared/tables|SHARED\}/tables", "rights": r"_shared/rights|SHARED\}/rights",
           "arcgislayers": r"_shared/layers|SHARED\}/layers", "storedsets": r"_shared/flood|SHARED\}/flood", "hydromet": r"hydromet_daily", "spkreports": r"spk_hourly",
           "flowmodels": r"nss_estimates|nss_equations", "nwm": r"nwm_summer", "stock_collect": r"stock_collect/"}
KEEPERS["stored"] = KEEPERS["11g_stored"]
KEEPERS["flowfiles"] = KEEPERS["arcgislayers"]
# the tables those readers take their addresses from, and the lists of what is not used
NOT_USE = {"stored_layers.csv", "store_sources.csv", "species_sources.csv", "insect_sources.csv", "table_sources.csv", "rights_sources.csv", "arcgis_layers.csv",
           "stored_sets.csv", "permanence_sets.csv", "flow_stats.csv", "parcel_gaps.csv", "credits.py", "permanence.py", "flowstats.py", "add12.py", "dups.py"}
READ_BY = re.compile(r"(?i)^(?:partly read: )?read(?: and (?:stored|kept))? by (.*?)(?:,|:|;| \(|$)")


def norm(u):
    """An address as compared: without the protocol, a page's anchor, and what only says how to send it."""
    u = re.sub(r"^https?://(www\.)?", "", u.strip().lower()).split("#")[0].rstrip("/")
    return re.sub(r"[?&](f=(pjson|json|html)|usp=\w+)$", "", u)


SERVICE = re.compile(r"(?i)https?://([^/\s\"']+)/([^\s\"'<>;,]*?)/((?:Map|Feature|Image)Server)(?:/(\d+))?(?![A-Za-z])")
EXACT = re.compile(r"/(map|feature|image)server(/\d+)?$|id=[0-9a-f]{32}$|\.(pdf|csv|zip|xlsx?|json|kmz|kml|gdb|tif)$|/\w{4}-\w{4}$|/datasets?/[^/]+$|/catalog/item/\w+$|10\.\d{4,}/\S+$")


def code_only(p):
    """A script's text without its comments and docstrings: an address named in one is not read."""
    import ast, io, tokenize
    with open(p, encoding="utf-8") as f:
        t = f.read()
    lines = t.split("\n")
    for n in ast.walk(ast.parse(t)):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
            for k in range(n.body[0].lineno - 1, n.body[0].end_lineno):
                lines[k] = ""
    for tok in tokenize.generate_tokens(io.StringIO(t).readline):
        if tok.type == tokenize.COMMENT and lines[tok.start[0] - 1]:
            lines[tok.start[0] - 1] = lines[tok.start[0] - 1][:tok.start[1]]
    return "\n".join(lines)


YEARLY = re.compile(r"(?=.*[A-Za-z]{3})[\w-]+\?[\w-]+")        # a name with one part left open: f"PMTW_{kind}_2026"


def built(tree, given):
    """The texts a script puts together: f"{BASE}/{service}/FeatureServer/0" with BASE a constant of its own or of another
    script of ours (`given`) and `service` going through a list written in the code. What can't be known is left out."""
    import ast, copy
    out = []

    def ways(n):
        """An expression with "a if x else b" in it, once with each (at most 8)."""
        todo, done = [n], []
        while todo and len(todo) + len(done) < 8:
            x = todo.pop()
            ifs = next((c for c in ast.walk(x) if isinstance(c, ast.IfExp)), None)
            if ifs is None:
                done.append(x)
                continue
            for part in ("body", "orelse"):
                class Take(ast.NodeTransformer):
                    def visit_IfExp(self, c):
                        return getattr(c, part)                    # (every one in it the same way: enough for an address)
                todo.append(Take().visit(copy.deepcopy(x)))
        return done or [n]

    def value(n, env):
        """The text of an expression, or None."""
        if isinstance(n, ast.Constant):
            return str(n.value) if isinstance(n.value, (str, int)) else None
        if isinstance(n, ast.Name):
            v = env.get(n.id)
            return v if isinstance(v, str) else None
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            v = given.get(n.value.id, {}).get(n.attr)
            return v if isinstance(v, str) else None
        if isinstance(n, ast.JoinedStr):
            ps = [value(p.value if isinstance(p, ast.FormattedValue) else p, env) for p in n.values]
            return "".join("?" if p is None else p for p in ps) if any(p for p in ps) else None
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            a, b = value(n.left, env), value(n.right, env)
            return (a or "?") + (b or "?") if a or b else None
        return None

    def items(n, env):
        """The elements of a list, tuple or dict written in the code (or a constant's), as nodes."""
        if isinstance(n, ast.Name) and isinstance(env.get(n.id), ast.AST):
            n = env[n.id]
        if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
            return n.elts
        if isinstance(n, ast.Dict):
            return [k for k in n.keys if k is not None]      # ({**other}: no key)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "items":
            d = env.get(n.func.value.id) if isinstance(n.func.value, ast.Name) else n.func.value
            return [ast.Tuple([k, v]) for k, v in zip(d.keys, d.values) if k is not None] if isinstance(d, ast.Dict) else []      # ({**other}: no key)
        return []

    def bind(target, node, env):
        if isinstance(target, ast.Name):
            v = value(node, env)
            env[target.id] = v if v is not None else node
        elif isinstance(target, (ast.Tuple, ast.List)):
            for t, x in zip(target.elts, items(node, env)):
                bind(t, x, env)

    def visit(n, env):
        if isinstance(n, (ast.FunctionDef, ast.Lambda)):
            env = dict(env)
        if isinstance(n, ast.Assign) and len(n.targets) == 1:
            visit(n.value, env)
            bind(n.targets[0], n.value, env)
            return
        loops = [n] if isinstance(n, ast.For) else n.generators if isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)) else []
        if loops and (xs := items(loops[0].iter, env)):
            for x in xs[:400]:
                e = dict(env)
                bind(loops[0].target, x, e)
                visit(x, env)
                for c in (n.body if isinstance(n, ast.For) else [n.key, n.value] if isinstance(n, ast.DictComp) else [n.elt]):
                    visit(c, e)
            return
        if isinstance(n, (ast.JoinedStr, ast.BinOp)) and any(isinstance(c, ast.IfExp) for c in ast.walk(n)):
            out.extend(v for w in ways(n) if (v := value(w, env)) and "/" in v)
        if isinstance(n, ast.JoinedStr) and (v := value(n, env)) and YEARLY.fullmatch(v):
            out.append(v)
        if isinstance(n, (ast.JoinedStr, ast.BinOp)) and (v := value(n, env)) and "/" in v or isinstance(n, ast.Constant) and isinstance(v := n.value, str) and "://" in v and " " not in v:
            out.append(v)                                          # (a constant written in pieces is one here)
        for c in ast.iter_child_nodes(n):
            visit(c, env)
    visit(tree, {})
    return out


class Code:
    """The addresses the steps read whose work reaches a score, a card or a check."""

    def __init__(self, scripts=SCRIPTS, data=f"{ROOT}/data"):
        self.text = {}
        self.checks = {os.path.basename(p): open(p, encoding="utf-8").read() for p in glob.glob(f"{os.path.dirname(os.path.abspath(scripts))}/audit/scripts/*.py")}
        import ast
        trees = {}
        for p in glob.glob(f"{scripts}/*.py"):
            with open(p, encoding="utf-8") as f:
                trees[os.path.basename(p)[:-3]] = ast.parse(f.read())
        given = {m: {n.targets[0].id: n.value.value for n in t.body if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                     and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)} for m, t in trees.items()}
        for p in glob.glob(f"{scripts}/*.py") + glob.glob(f"{scripts}/*.csv") + glob.glob(f"{data}/*_sources.csv"):
            b = os.path.basename(p)
            if b not in NOT_USE and b.removesuffix(".py") not in KEEPERS:
                self.text[b] = (code_only(p) + "\n" + "\n".join(dict.fromkeys(built(trees[b[:-3]], given))) if b.endswith(".py") else open(p, encoding="utf-8").read()).lower()
        self.specs = {}                                 # a survey surveyfiles.py reads: its record reaches troutdata.py's evidence
        p = f"{data}/survey_sources.json"
        if os.path.exists(p):
            import json
            with open(p, encoding="utf-8") as f:
                for s in json.load(f):
                    if not any(s.get(k) for k in ("station_only", "habitat_only", "metrics_only", "sites_only", "needs_user")):
                        for u in (s.get("layer_url"), s.get("file_url")):
                            if u:
                                self.specs[norm(u)] = s["key"]
        import inventory_ask as ask
        self.items = {q: a["url"] for q, a in ask.load("items").items() if a.get("url")}     # an ArcGIS item's page -> its service

    def layer(self, host, path, typ, lid):
        """The step that reads a layer. A service without a layer number counts where the step names the service's; a layer
        only where the step names that one. A MapServer and a FeatureServer of one name are one service."""
        name = path.lower().split("/")[-1]
        key = f"{name}/{typ.lower()}"
        rx = re.compile(r"([^\s\"',;]*?)(?<![\w-])" + re.escape(name) + ("/(?:map|feature)server" if typ.lower() != "imageserver" else "/imageserver") + r"(?![a-z])")
        near = ".".join(host.lower().split(".")[-3:]) if host.count(".") > 2 else ""      # (gis.dcnr.pa.gov and maps.dcnr.pa.gov, with the whole path)
        for b, t in self.text.items():
            if host.lower() not in t:
                if near and re.search(re.escape(near) + r"/[^\s\"']*(?<![\w-])" + re.escape(path.lower()) + "/(?:map|feature)server" + (f"/{lid}(?!\\d)" if lid else ""), t) and "/" in path:
                    return f"{b} ({key}, at another name of its host)"
                continue
            if any(re.fullmatch(re.escape(y).replace(r"\?", r"\w+"), name) for y in re.findall(r"^[\w-]+\?[\w-]+$", t, re.M)):
                return f"{b} ({key}, of a name it puts together)"
            hits = list(rx.finditer(t)) if name in t else []
            whole = [m for m in hits if "://" in m[1]]              # (the address in one piece says its host; a piece of one does not)
            at = [m.end() for m in whole or hits if not whole or host.lower() in m[1]]
            if not at:
                continue
            lids = {m[1] for i in at if (m := re.match(r"/(\d+)", t[i:i + 5]))}
            if not lid or lid in lids:
                return f"{b} ({key}{'/' + lid if lid else ', layer ' + ', '.join(sorted(lids, key=int)) if lids else ''})"
        return ""

    def use(self, row):
        """Which step reads the row's own address, or ""."""
        said = re.match(r"used: (\w+)\.py", row.get("evidence", ""))        # looked up by hand: the step and what it does with it
        if said and f"{said[1]}.py" in self.text:
            return f"{said[1]}.py"
        check = re.search(r"used by the check audit/scripts/(\w+\.py)", row.get("evidence", ""))        # (a check names the rows it holds against ours)
        if check and row["id"] in self.checks.get(check[1], ""):
            return f"the check {check[1]}"
        item = re.search(r"\bid=([0-9a-f]{32})\b", row["url"].lower())
        for m in SERVICE.finditer((self.items.get(item[1], "") if item else row["url"]).replace(" ", "%20")):
            got = self.layer(*m.groups()) or self.specs.get(norm(m[0]))
            if got:
                return got if "(" in got else f"surveyfiles.py ({got})"
        for i in re.findall(r"(?<![0-9a-f])(?:[0-9a-f]{32}|[0-9a-f]{24})(?![0-9a-f])", row["url"].lower()):
            for b, t in self.text.items():
                if i in t:
                    return f"{b} (item {i})"
        for m in re.finditer(r"(?i)https?://([^/\s]+)/(?:[^\s\"']*/)?(\w{4}-\w{4})(?=[./?\s;,)]|$)", row["url"]):
            for b, t in self.text.items():
                if re.search(r"\d", m[2]) and m[2].lower() in t:
                    return f"{b} ({m[2]})"
        u = norm(row["url"])
        if re.search(r"/.{8,}", u) and " " not in u and "server" not in u:
            if u in self.specs:
                return f"surveyfiles.py ({self.specs[u]})"
            for b, t in self.text.items():
                if re.search(re.escape(u) + r"(?![\w/-])", t):
                    return f"{b} (its address)"
        return ""


# ------------------------------------------------------------------------------------------------------------- the rows


class Inventory:
    def __init__(self, path=None, places=None, code=None, areas=None):
        self.path = path or cm.INVENTORY
        with open(self.path, newline="", encoding="utf-8") as f:
            rd = csv.DictReader(f)
            self.cols, self.rows = rd.fieldnames, [dict(r) for r in rd]
        cm.new_areas()
        self.names = list(areas or cm.NAMES)
        self.outl, cells = cm.cell_index(self.names)
        self.idx = cm.cover_index(cells)
        self.cross = collections.defaultdict(set)       # state -> the maps it reaches, and those that stop at its line
        self.edge = collections.defaultdict(set)
        for c in cells:
            (self.edge if c["edge"] else self.cross)[c["state"]].add(c["map"])
        self.places = places if places is not None else cm.read_places()
        self.code = code or Code()
        self.scripts = {os.path.basename(p)[:-3] for p in glob.glob(f"{SCRIPTS}/*.py")}
        self.tally = collections.Counter()
        self.reset()

    def reset(self):
        self.by = {r["id"]: r for r in self.rows}
        self.at = collections.defaultdict(list)
        for r in self.rows:
            if r["url"].strip():
                self.at[norm(r["url"])].append(r["id"])

    def maps_of(self, r):
        """The maps the row's state, kind and `covers` reach (coverage_matrix.py's own rule)."""
        p = dict(r)
        p["_states"], p["_maps"] = cm._covers(p, set(self.names))
        return cm.covering_maps(p, self.idx)

    def nothing(self, r):
        return cm.nothing_there(r, self.maps_of(r), self.places, self.names, self.outl)

    def grounds(self, i, seen=()):
        """Who keeps the source of a duplicate or superseded row: the id of a kept row, "words" where the row (or the one it
        points to) gives a reason of its own, or "" where nobody does."""
        r = self.by.get(i)
        if r is None or i in seen:
            return ""
        if r["status"] not in GONE:
            return i
        named = self.named(r)
        for x in named:
            if g := self.grounds(x, (*seen, i)):
                return g
        if re.search(r"\d", r["evidence"]) and (not named or i not in named and re.search(r"\b\w+\.(?:py|csv)\b", r["evidence"])):
            return "words"                                         # (a table or step of ours it names has the source)
        return "words" if GAP_SAYS.match(r["evidence"].strip() or r["gap_size"]) and not self.maps_of(r) else ""

    def named(self, r):
        """The rows a row's evidence points to, by id or by their place in the list (from 0: rows are only ever added at its
        end, so the place still holds)."""
        out = [x for x in ID.findall(r["evidence"]) if x in self.by]
        for m in PLACE.finditer(r["evidence"]):
            for a, b in re.findall(r"(?<![\w-])(\d{2,5})\b(?:-(\d{2,5})\b)?", m[2]):
                for n in range(int(a), int(b or a) + 1):
                    if n < len(self.rows):
                        out.append(self.rows[n]["id"])
        return list(dict.fromkeys(out))


PLACE = re.compile(r"(?i)(?<!hand )(?<!candidate )(?<!\.csv )(?<!\d )\b(rows?) #?((?:[A-Z]{2}-[0-9a-f]{8} and )?\d{2,5}(?:(?:/|-|, |(?<=\d) and (?!\d+ [a-z]))\d{2,5}(?![\d-]*\d))*)(?=[\s,.:;)'’/]|$)(?! (?:of|features|reaches|rows)\b)(?!-)")
GAP_SAYS = re.compile(r"(?i)(?:duplicate|superseded)\b\W+\w+")       # the reason, written in the wrong column


def by_id(inv, r):
    """The evidence with the rows it names by their place named by their id."""
    def one(m):
        t = re.sub(r"(?<=\d)-(?=\d{2,5}\b)", " to ", re.sub(r"[A-Z]{2}-[0-9a-f]{8}", lambda x: x[0].replace("-", "~"), m[2]))
        if any(int(n) >= len(inv.rows) for n in re.findall(r"(?<![\w~])\d{2,5}\b", t)):
            return m[0]
        return f"{m[1]} " + re.sub(r"(?<![\w~])\d{2,5}\b", lambda n: inv.rows[int(n[0])]["id"], t).replace("~", "-")
    return PLACE.sub(one, r["evidence"])


# ------------------------------------------------------------------------------------------------------------ the kinds
# each: (row, why, {column: new value} or None where a person has to look)


def state(inv):
    names = dict(cm.state_names())
    names["VI"] = "Virgin Islands"
    rx = re.compile(r"(?i)(?<![a-z])(" + "|".join(sorted(map(re.escape, names.values()), key=len, reverse=True)) + r")(?![a-z])")
    code = {n.lower(): c for c, n in names.items()}
    said = lambda r: {code[m.lower()] for m in rx.findall(r["agency"] + " " + r["product"] + " " + re.sub(r"[-_./]", " ", re.sub(r"(?i)westvirginia", "west virginia", r["url"])))}
    codes = collections.defaultdict(list)
    for r in inv.rows:
        codes[r["state"]].append(r)
    for c, rs in codes.items():
        if c == "US" or c not in names or any(c in said(r) for r in rs):
            continue
        n = collections.Counter(x for r in rs for x in said(r))
        if not n:
            continue
        true, k = n.most_common(1)[0]
        for r in rs:
            yield r, f"no row of state {c} names {names[c]}; {k} of its {len(rs)} name {names[true]}", dict(state=true)


def outside(inv):
    for r in inv.rows:
        if r["status"] == "superseded" and not ID.search(r["evidence"]) and (why := inv.nothing(r) or cm.said_outside(r, inv.names, inv.outl)):
            yield r, why, dict(status="catalogued", read_by_pipeline="no", evidence=f"nothing of it on any map: {r['evidence']}" if not r["evidence"].startswith("nothing of it") else r["evidence"])


def nothing(inv):
    for r in inv.rows:
        if r["status"] in ("read", "open", "needs_user") and inv.maps_of(r) and (why := inv.nothing(r)):
            boxed = (own_words(r, inv.names) or {}).get("on")      # (a count of its own that is not 0 is of the map's box)
            yield r, why, dict(status="catalogued", read_by_pipeline="no", evidence=f"nothing of it on any map{' (the counts here are of the boxes round the maps)' if boxed else ''}: {r['evidence']}")


UNCOVERED = re.compile(r"(?i)no map covers [A-Z]{2}\b|\blies outside every map\b|under none of the \d+ maps|state mislabelled")


def covered(inv):
    """Set aside because no map covers its state, though one does."""
    for r in inv.rows:
        if r["status"] == "catalogued" and UNCOVERED.search(r["evidence"]) and (m := inv.maps_of(r)) and not inv.nothing(r):
            yield r, f"{', '.join(sorted(m))} covers {r['state']}", dict(status="open", evidence=f"{', '.join(sorted(m))} covers it (set aside until 2026-12-29 because \"{r['evidence'][:90]}\")")


NUM = r"\d+(?:,\d{3})*"
COUNTS = re.compile(rf"\b(?:features|rows|reaches with a value) ([a-z_]+ {NUM}(?:, [a-z_]+ {NUM})*)(?![\w,]\w)")
UNKEPT = "0 features came of the file and the file was not kept"
FILE = re.compile(r"^read and stored by 11g_stored\.py \(\w+ \w+\): .*; the (?:same address|file its portal entry leads to)\b")


def own_words(r, names):
    """The place line a row's words amount to where places.csv has none: "features la 0, s_sierra 14" in its evidence, or
    "(63 in ne_ct)" and "in boxes la 593, s_sierra 207" where it says what the source holds."""
    on, none = [], []
    for m in re.finditer(rf"({NUM}) (?:[a-z]+ )?in (?:the )?([a-z_]+)( box| envelope)?\b", r["holds"]):
        if m[2] in names and m[1] != "0":
            on.append(f"{m[2]} {m[1]}{' (box)' if m[3] else ''}")
    for m in re.finditer(rf"\b(?:in|inside) (?:the )?box(?:es)?:? ([a-z_]+ {NUM}(?:, [a-z_]+ {NUM})*)", r["holds"]):
        on += [f"{a} {n} (box)" for a, n in re.findall(rf"([a-z_]+) ({NUM})", m[1]) if a in names and n != "0"]
    for m in COUNTS.finditer(r["evidence"]):
        for a, n in re.findall(rf"([a-z_]+) ({NUM})", m[1]):
            if a in names:
                if int(n.replace(",", "")):
                    on.append(f"{a} {n}")
                elif UNKEPT not in r["evidence"]:
                    none.append(a)
    return dict(on="; ".join(dict.fromkeys(on)), none=" ".join(none), by="the row's own count") if on or none else None


def zero(inv):
    for r in inv.rows:
        p, w = inv.places.get(r["id"]), own_words(r, inv.names)
        if not w:
            continue
        have = dict(re.findall(rf"([a-z_]+) ({NUM}|some)\b", p["on"])) if p else {}
        wrong = [a for a in w["none"].split() if a in have]
        if wrong:
            ev = COUNTS.sub(lambda m: re.sub(r"([a-z_]+) 0\b", lambda x: f"{x[1]} {have.get(x[1], '0')}", m[0]), r["evidence"], count=1)
            yield r, f"says 0 on {', '.join(wrong)}, where {p['by']} has {', '.join(have[a] for a in wrong)}", dict(evidence=ev)
        elif r["status"] == "read" and not p and not w["on"] and FILE.match(r["evidence"]):
            yield r, "0 features came of a file that was not kept: what it holds is on no record", dict(
                status="open", read_by_pipeline="no", evidence=f"NOT READ: {UNKEPT}, so what it holds is on no record. {r['evidence']}")


STALE = re.compile(r"; note: (\S+) is itself marked duplicate/superseded and no kept row has this address")


def pointer(inv):
    """A duplicate says of which row, by its id, and that row (or the last of the chain) keeps the source."""
    for r in inv.rows:
        ev, why = r["evidence"], []
        new = by_id(inv, r)
        if r["status"] not in GONE:
            if new != ev:
                yield r, "names a row by its place in the list", dict(evidence=new)
            continue
        if new != ev and r["id"] not in ID.findall(new):
            why.append("names its row by its place in the list")
        else:
            new = ev
        g = inv.grounds(r["id"])
        first = [x for x in ID.findall(new) if x != r["id"]]
        if (m := STALE.search(new)) and inv.grounds(m[1]):
            why.append(f"says that {m[1]} is a copy that nobody keeps: {inv.grounds(m[1]) if inv.grounds(m[1]) != 'words' else m[1]} is kept")
            new = STALE.sub("", new)
        if g not in ("", "words") and first and g != first[0] and inv.by[first[0]]["status"] in GONE and not new.startswith(f"kept as {g}"):
            why.append(f"points to {first[0]}, itself a copy; {g} keeps the source")
            new = f"kept as {g}; {new}"
        if not first and g in ("", "words") and not re.search(r"\d", ev):
            kept = [i for i in inv.at[norm(r["url"])] if i != r["id"] and inv.by[i]["status"] not in NOT_KEPT] if r["url"].strip() else []
            if kept and EXACT.search(norm(r["url"])):
                why.append("names no row")
                new = f"identical address as {kept[0]}: {r['url']}" + (f"; {ev}" if ev else "")
            elif g == "words" and ev.strip():
                pass
            elif g == "words":
                why.append("gives its reason in another column")
                new = r["gap_size"].strip()
                if re.search(r"\d", new):
                    new += " (a number in it is of the first lists, which are not kept)"
            elif not (r["url"].strip() and len([i for i in inv.at[norm(r["url"])] if inv.by[i]["status"] in GONE]) > 1):
                why.append("names no row and no reason")
                yield r, "; ".join(why), dict(status="open" if inv.maps_of(r) else "catalogued", evidence=ev or f"was called a {r['status']} without a word of what; to be read when a map covers it")
                continue
        if why:
            yield r, "; ".join(why), dict(evidence=new)


def nobody(inv):
    """Copies without an original: one is kept. The one the others point to, or the first."""
    done = set()
    cites = collections.defaultdict(list)
    for r in inv.rows:
        if r["status"] in GONE:
            for x in inv.named(r):
                cites[x].append(r["id"])
    for r in inv.rows:
        if r["status"] not in GONE or r["id"] in done or inv.grounds(r["id"]):
            continue
        if not inv.named(r) and sum(inv.by[i]["status"] in GONE for i in inv.at.get(norm(r["url"]), ())) < 2:
            continue                                               # (it names nothing and has no copy: `pointer`)
        group, todo = [], [r["id"]]
        while todo:
            i = todo.pop()
            if i in group or inv.by[i]["status"] not in GONE:
                continue
            group.append(i)
            todo += inv.named(inv.by[i]) + [x for x in cites[i] if not inv.grounds(x)]
            if inv.by[i]["url"].strip():
                todo += [x for x in inv.at[norm(inv.by[i]["url"])] if not inv.grounds(x)]
        cited = collections.Counter(x for i in group for x in inv.named(inv.by[i]))
        order = {x["id"]: k for k, x in enumerate(inv.rows) if x["id"] in set(group)}
        keep = min(group, key=lambda i: (-cited[i], inv.by[i]["evidence"] == "", order[i]))
        done |= set(group)
        k = inv.by[keep]
        use = inv.code.use(k)
        reads = re.search(r"\(read by (\w+)\.(\w+)\)|\bread by (\w+)\.(?:py|\w+)", k["evidence"])
        step = reads and (reads[1] or reads[3])
        fix = dict(status="open" if inv.maps_of(k) else "catalogued", read_by_pipeline="no")
        if step and step in inv.scripts and step not in KEEPERS:
            fix = dict(status="read", read_by_pipeline="yes")
        elif use:
            fix = dict(status="read", read_by_pipeline="yes", evidence=f"used: {use} reads its address; {k['evidence']}".rstrip("; "))
        elif (p := inv.places.get(keep)) and p["whole"] and inv.maps_of(k):
            fix = dict(status="read", read_by_pipeline="in-progress", evidence=f"read and stored by {p['by']}: features {p['on'] or 'none'}; read {p['day']}{KEPT_ONLY}; {k['evidence']}".rstrip("; "))
        yield k, f"{len(group)} row(s) at this address are copies of each other and none is kept", fix
        for i in group:
            if i != keep:
                yield inv.by[i], f"copy of a copy: {keep} is kept now", dict(evidence=f"kept as {keep}; {by_id(inv, inv.by[i])}")


SAME = re.compile(r"(?i)\bidentical (?:URL|address)\b|\bsame (?:address|URL|item)\b|served at the identical URL")


def superseded(inv):
    for r in inv.rows:
        if r["status"] == "superseded" and SAME.search(r["evidence"]) and ID.search(r["evidence"]):
            yield r, "its own words: the same address, not a newer edition", dict(status="duplicate")


def words(s):
    return set(re.findall(r"[a-z]{4,}", re.sub(r"([a-z])([A-Z])", r"\1 \2", s).lower().replace("_", " ")))


def address(inv, u):
    """A row's address, an ArcGIS item's page as the service it leads to (audit/inventory/items.jsonl), and a service of one
    layer as that layer: one source may stand on the list under all three."""
    if not hasattr(inv, "one"):
        import inventory_ask as ask
        inv.one = {norm(q): str(a["layers"][0][0]) for q, a in ask.load("services").items() if len(a.get("layers", ())) == 1 and not a.get("tables")}
    m = re.search(r"\bid=([0-9a-f]{32})\b", u.lower())
    a = norm(inv.code.items.get(m[1], u) if m else u)
    return f"{a}/{inv.one[a]}" if a in inv.one else a


RANK = {"read": 0, "needs_user": 1, "open": 2, "catalogued": 3}


def twins(inv):
    """One address, one kind, one place, the same thing by its name: two rows kept. An address that lists many products (a
    lidar index) is no twin of itself."""
    groups = collections.defaultdict(list)
    for r in inv.rows:
        u = address(inv, r["url"])
        if r["status"] in RANK and EXACT.search(u) and not re.search(r"\s", r["url"].strip()) and not re.search(r"index/|project_status", u) and not cm.NEGATIVE.match(r["product"]):
            groups[u, r["kind"], r["state"], r["county"]].append(r)
    for (u, *_k), rs in groups.items():
        if len(rs) < 2:
            continue
        rs = sorted(rs, key=lambda r: (RANK[r["status"]], r["read_by_pipeline"] != "yes", -len(words(r["product"]))))   # the one that names more is kept
        a = words(rs[0]["product"])
        for r in rs[1:]:
            b = words(r["product"])
            alike = len(a & b) >= 0.34 * max(1, min(len(a), len(b)))
            if RANK[r["status"]] > RANK[rs[0]["status"]] and re.search(r"NOT READ|NOT THE WHOLE|partly read", r["evidence"]):
                continue                                           # (a part of it is still to be read: the other row does not say so)
            if not (alike or b <= words(r["url"].split("/services/")[-1]) or a <= words(r["url"].split("/services/")[-1])):
                continue
            yield r, f"the same address, kind and place as {rs[0]['id']}, which is kept too", dict(
                status="duplicate", read_by_pipeline="no", evidence=f"identical address as {rs[0]['id']}: 1 of 1 service/item address; {r['evidence']}".rstrip("; "))


def readers_of(inv, ev):
    """The scripts of ours an evidence says read the row, or None where it names none."""
    m = READ_BY.match(ev)
    if m:
        got = set(re.findall(r"(\w+)\.py", m[1]))
        return got | ({"store"} if "agencies' store" in m[1] else set()) or None
    return None


KEPT_ONLY = "; used by no score, card or check yet"


def stored(inv):
    """What is read of it is only kept. The words of the row name the reader; a step that uses it would name its address."""
    for r in inv.rows:
        if r["status"] != "read" or r["read_by_pipeline"] != "yes":
            continue
        who = readers_of(inv, r["evidence"])
        if not who and re.search(r"stored in /Volumes/Extreme/Claude/Fishing/downloads/benthic/_stored", r["evidence"]):
            who = {"insect_store"}
        if not who or who - set(KEEPERS) or inv.code.use(r):
            continue
        yield r, f"read by {', '.join(sorted(who))} only, which keeps it; no step that scores, draws or checks names its address", dict(
            read_by_pipeline="in-progress", evidence=r["evidence"] if KEPT_ONLY in r["evidence"] else (re.sub(r"; no map draws (?:it|them)", "", r["evidence"]).replace(" [checked ", f"{KEPT_ONLY} [checked ", 1)
                                                                                                         if " [checked " in r["evidence"] else r["evidence"] + KEPT_ONLY))


NOT_DRAWN = re.compile(r"; (?:no map draws (?:it|them)|used by no score, card or check yet)")


def used(inv):
    for r in inv.rows:
        said = NOT_DRAWN.search(r["evidence"])
        kept = r["status"] == "read" and r["read_by_pipeline"] == "in-progress"
        if not (said and r["read_by_pipeline"] == "yes" or kept) or not inv.maps_of(r) or re.search("next rebuild|no reach carries it", r["evidence"]):
            continue                                               # (a step names the source, but its file never came; or a file the user fetched is on a map once that map is built again)
        use = inv.code.use(r)
        if not use:
            continue
        ev = NOT_DRAWN.sub("", r["evidence"]).replace(KEPT_ONLY, "")
        yield r, f"{use} reads its address", dict(read_by_pipeline="yes", evidence=ev if ev.startswith("used: ") else f"used: {use} reads its address; {ev}")


def published(inv):
    for r in inv.rows:
        if r["status"] == "none published":
            yield r, "nobody can know that: it was looked for in the places the row names", dict(status="none found")


def asks(r):
    """The evidence of a row that asked the user for a file, without the asking."""
    m = re.search(r"Adds: (.*)$", r["evidence"])
    return f"It would add: {m[1]}" if m else ""


# DOI prefixes whose addresses forward to one host (USGS's data releases: each of the seven asked on 2026-12-29 did)
LEADS = {"doi.org/10.5066/": "www.sciencebase.gov"}


def needs_user(inv):
    """Nothing is left for the user to fetch: a reader read all of it on every map, or the site that refuses us serves the
    same records at an address of its own for programs, which our steps read (www.gbif.org and api.gbif.org), or the reason
    was ours (our network was down: the host was never asked)."""
    for r in inv.rows:
        p = inv.places.get(r["id"])
        if r["status"] != "needs_user":
            continue
        api = "api." + re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", r["url"].strip().lower())
        steps = [b for b, t in inv.code.text.items() if f"://{api}/" in t] if "answers 403" in r["evidence"] else []
        step = max(steps, key=lambda b: sum(w in b for w in words(r["product"]) | {"fish"} if len(w) > 3), default="")   # (gbiffish.py for the fish)
        if step and r["read_by_pipeline"] in ("in-progress", "partial"):
            yield r, f"{step} reads it at {api}", dict(status="read", read_by_pipeline="yes", evidence=f"read and used by {step}: the site's page refuses programs, {api} serves the same records to them")
            continue
        if step or "network down" in r["evidence"]:
            why = f"{api} serves its records to programs" if step else "our own network was down when it was asked: the host never refused"
            yield r, why, dict(status="open", evidence=f"{why}. {asks(r)}")
            continue
        if not p or p["unknown"] or not p["whole"] or not p["on"] or "inventory_ask.py" in p["by"].split():
            continue
        if re.search(r"(?i)terms|permission|licen[cs]e|request|the whole layer as a file|species counts", r["evidence"]):
            continue
        yield r, f"read by {p['by']}: {p['on'] or 'nothing there'}", dict(status="read", read_by_pipeline="in-progress", evidence=f"read and stored by {p['by']}: features {p['on']}; read {p['day']}{KEPT_ONLY}")


def refused(inv):
    import inventory_merge as im
    for r in inv.rows:
        if r["status"] != "open" or not inv.maps_of(r):
            continue
        host = re.match(r"https?://([^/]+)", next((f"https://{h}" for d, h in LEADS.items() if d in r["url"].lower()), r["url"].lower()))
        if host and host[1] in im.CLAUDE_BLOCKED and not re.search(r"(?i)partly read", r["evidence"]):
            slug = re.sub(r"[^a-z0-9]+", "-", r["product"].lower())[:40].strip("-")
            yield r, f"{host[1]} refuses Claude's agents by name", dict(status="needs_user", evidence=(
                f"{r['url']} : {host[1]} refuses Claude's agents by name. Open the address in a browser and save the file or page into "
                f"{cm.INBOX}{r['state']}/{slug}/. Adds: {r['product'][:160]}. {r['evidence']}").strip())


# ------------------------------------------------------------------------------------------------------- the maps column

ALL = re.compile(r"(?i)^all(?: maps| \d+| conus maps| lower-?48 maps)?$")


def said_maps(text, names):
    """The maps a `maps` cell names: {map}, all of them for "all"; empty for "none ...". Words in brackets say more of the
    map before them: "jackson (none inside)" names none."""
    t = text.strip()
    if ALL.match(t):
        return set(names)
    if re.match(r"(?i)none\b|not counted\b", t):
        return set()
    out = set()
    for m in re.finditer(r"([a-z_]+)(\s*\([^)]*\))?", t):
        if m[1] in names and not re.search(r"(?i)none inside|0 inside|archived", m[2] or ""):
            out.add(m[1])
    return out


def none_words(inv, r):
    st = r["state"]
    if st == "US":
        return "none"
    if inv.cross[st]:
        return "none"
    if inv.edge[st]:
        return f"none ({', '.join(sorted(inv.edge[st]))} stop{'s' if len(inv.edge[st]) == 1 else ''} at the {st} line)"
    return "none (no map in the state)"


def maps(inv):
    after = {}                                                     # id -> the cell as it will be
    for r in sorted(inv.rows, key=lambda r: r["status"] in GONE):  # (a copy takes the maps of the row that is kept)
        t, p = r["maps"].strip(), inv.places.get(r["id"]) or own_words(r, inv.names)
        said, cover = said_maps(t, inv.names), inv.maps_of(r)
        new, why = t, ""
        g = inv.grounds(r["id"]) if r["status"] in GONE and not p and (not said or "(as " in t) else ""
        if p:
            on, zero = cm.on_maps(p["on"]), set(p["none"].split())
            missing, wrong = set(on) - said, said & zero
            if missing or wrong or not t:
                keep = [a for a in inv.names if a in on or a in said - zero]
                new = ", ".join(a + (" (its box)" if on.get(a) == "box" else "") for a in keep) or ("none" + (f" (0 on {', '.join(sorted(zero))})" if zero and r["state"] != "US" else ""))
                why = ("names no map, and has something on " + ", ".join(sorted(missing)) if missing and not said else
                       "names a map that holds nothing of it: " + ", ".join(sorted(wrong)) if wrong else
                       "leaves out " + ", ".join(sorted(missing)) if missing else "names no map: it has nothing on " + (", ".join(sorted(zero)) or "a map"))
        elif said and inv.nothing(r):
            new, why = "none", f"names a map though it has nothing there: {', '.join(sorted(said))}"
        elif g in inv.by and (its := said_maps(after.get(g, ""), inv.names) & (cover or set())):
            new, why = f"{', '.join(a for a in inv.names if a in its)} (as {g})", f"names no map; {g}, the same source, has it on {', '.join(sorted(its))}"
        elif not t and (r["status"] in (cm.NONE, "none published") or cm.NEGATIVE.match(r["product"])):
            new, why = "none (a search that found nothing)", "names no map: it is a search, not a source"
        elif not t or t.startswith("not counted") or "no map in the state" in t and cover or "(as " in t:
            if cover and cm.nothing_there(r, cover, inv.places, inv.names, inv.outl) or not cover and cm.said_outside(r, inv.names, inv.outl):
                new, why = "none", "names no map: it lies outside every map"
            elif cover:
                new, why = f"not counted (its state or area reaches {', '.join(sorted(cover))})", "names no map: nobody counted"
            else:
                new, why = none_words(inv, r), "names no map: its state reaches none"
        after[r["id"]] = new
        if new != t:
            yield r, why, dict(maps=new)


KINDS = dict(state=state, outside=outside, nothing=nothing, covered=covered, zero=zero, pointer=pointer, nobody=nobody, superseded=superseded, twins=twins, needs_user=needs_user, refused=refused,
             stored=stored, used=used, published=published, maps=maps)


def run(inv, kinds=None, fix=False):
    """{kind: [(id, why, fix)]}; with `fix` each kind's corrections are made before the next kind is looked at."""
    out, today = collections.OrderedDict(), dt.date.today().isoformat()
    for k in kinds or KINDS:
        out[k] = [(r["id"], why, new) for r, why, new in KINDS[k](inv)]
        if not fix:
            continue
        for i, _why, new in out[k]:
            r = inv.by[i]
            if new and any(r[c] != v for c, v in new.items()):
                if k != "maps":                                   # (9,900 rows had none: the column speaks for itself)
                    was = f" (was {r['status']})" if new.get("status", r["status"]) != r["status"] else ""
                    r["checked"] = (r["checked"] + " | " if r["checked"] else "") + f"{today} {BY} {k}: {new.get('status', r['status'])}{was}"
                r.update(new)
        inv.reset()
    return out


def save(inv):
    tmp = f"{inv.path}.{os.getpid()}.tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, inv.cols, lineterminator="\n")
        w.writeheader()
        w.writerows(inv.rows)
    os.replace(tmp, inv.path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--list", default="")
    ap.add_argument("--kind", nargs="*", choices=list(KINDS), default=[])
    ap.add_argument("--inventory", default="")
    a = ap.parse_args()
    inv = Inventory(a.inventory or None)
    got = run(inv, a.kind, a.fix)
    if a.list:
        os.makedirs(a.list, exist_ok=True)
        for k, rs in got.items():
            with open(f"{a.list}/{k}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["id", "why", "new"])
                w.writerows([i, why, "" if new is None else "; ".join(f"{c}={v}" for c, v in new.items())] for i, why, new in rs)
    for k, rs in got.items():
        left = sum(new is None for _i, _w, new in rs)
        print(f"{'FAIL ' if rs and not a.fix else ''}{k}: {len(rs):,} rows" + (f" ({left} by hand)" if left else "") + (f", e.g. {rs[0][0]}: {rs[0][1][:120]}" if rs and not a.fix else ""))
    if a.fix:
        save(inv)
        return 0
    return 1 if any(got.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
