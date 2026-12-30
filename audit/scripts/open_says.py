"""No "open" without a source (2026-12-30): the cards that tell a visitor "open", "open to the public", "no closure" or "car OK" though no record behind
them says it, per map and kind. An agency's word, its field, or a mapper's tag is a record; a rule of thumb, a default or a list of names is none.

  land     a piece the layer's key calls "open to everyone" or "open to the public" though its own record says that access is unknown, restricted or closed;
           a card that reads "Open to the public" or "Open on foot" and names no source (since the layer names its sources)
  access   an access site, trailhead or lot whose line says "open" on the word of OpenStreetMap or of a list that only names places (accesssites.LIST), and
           any that says "no closure" on its card: nobody told us so
  water    a lake whose card says "official public access (On site)" and has no line On site
  trail    "Open to bikes" by a rule of thumb (a fire road outside the wilderness), and "Open to: hikers ..." without the agency whose list it is
  gated    a forest road closed to vehicles whose card says "open on foot": the record only closes it to cars
  road     "car OK when dry" with no surface, smoothness, track grade or upkeep level 3 to 5 on record (that cars may use it says nothing of what gets
           through); "Closed to cars, open to bikes" where the record speaks of cars alone (a cycle path is its own record)

FAILS: land, access and water fail the check, and with it the publish gate (run_all.sh). Trails and roads are counted until their repairs are in (branches
trails-late and roads-late): set their switch below, or OPEN_SAYS_FAIL="trail gated road", then they fail too.
    .venv/bin/python audit/scripts/open_says.py [area ...]       (SITE_DIR, TABLES_DIR: common.py)
Writes open_says.csv: map, kind, the words, how many, an example."""
import collections, csv, os, re, sqlite3, sys
import shapely
import sitefile
from common import BROOT, NAMES, SCR, TABLES
from drawnmap import ACCESS, CLASSES, Map, label, line, reads_open
sys.path.insert(0, SCR)
import accesssites as S

FAILS = {"land": True, "access": True, "water": True, "trail": False, "gated": False, "road": False}        # a switch a kind
FAILS.update(dict.fromkeys(os.environ.get("OPEN_SAYS_FAIL", "").split(), True))
KEY_OPEN = re.compile(r"(?i)^open to (?:everyone|the public|all)")
OPEN = re.compile(r"(?i)\bopen (?:to (?:the public|everyone|all)|all year|year[- ]?round|daily|24)|^open\b|\bno (?:known )?closures?\b")
RULE_OF_THUMB = re.compile(r"(?i)outside (?:the )?wilderness|no bike restriction on record|as the rest of this trail|^$")
COLS = ["map", "kind", "words", "n", "example"]


def key_words(page):
    """What the map's own key says of its classes of land (map_land.js, in the page): {class: words}."""
    out = {}
    for c, name in enumerate(CLASSES[:2]):
        m = re.search(rf't: "{name}", w: "([^"]*)"', page)
        if m:
            out[c] = m[1]
    return out


def at(p):
    """A place on a piece of land, to find it on the map."""
    q = shapely.make_valid(shapely.Polygon(line(p["r"][0][0]))).representative_point()
    return f"{q.y:.4f}, {q.x:.4f}"


def land(L, key):
    """[(words, example)]"""
    out, named = [], "t" in L
    for p in L["f"]:
        opened = reads_open(L, p)
        if p.get("a") == "L":                      # (the lake's own card says whose it is)
            continue
        if p["c"] in key and KEY_OPEN.search(key[p["c"]]) and not opened and not p.get("x"):
            own = "flagged: " + L["g"][p["g"][0]][0] if p.get("g") else "restricted" if p.get("a") == "RA" else ACCESS.get(p.get("a"), "nothing on its access").lower()
            out.append((f"the key says \"{key[p['c']]}\", its record: {own}", p))
        elif opened and named and p.get("s") is None:
            out.append(("the card says open and names no source", p))
    return [(w, f"at {at(p)}") for w, p in out]              # (never a name: some holdings are called by a private person's)


def access(m):
    out = []
    for p, g in m.layer("parking"):
        srcs = [s for s in str(p.get("src") or "").split(", ") if s]
        told = [s for s in srcs if s not in ("OSM", "OpenStreetMap") and s not in S.LIST]
        for k in ("ow", "se", "hr", "no"):
            t = str(p.get(k) or "")
            hit = OPEN.search(t)
            if hit and (re.match(r"(?i)no ", hit[0]) or not told):
                out.append((f"\"{hit[0].lower()}\" from {S.src0(p.get('src')) or 'no source'}", f"{p.get('n') or 'no name'} at {g['coordinates'][1]:.5f}, {g['coordinates'][0]:.5f}"))
    return out


def water(m):
    return [("official public access (On site), and no line On site", label(p)[:80]) for p, _ in m.layer("lakes")
            if "official public access (On site)" in (p.get("html") or "") and "<td>On site</td>" not in p["html"]]


def spot(g):
    c = g["coordinates"]
    while isinstance(c[0], list):
        c = c[len(c) // 2]
    return f"{c[1]:.5f}, {c[0]:.5f}"


def trails(m):
    bikes, gated = [], []
    for p, g in m.layer("trails"):
        if p.get("cl"):
            continue
        ex = lambda: f"{p.get('n') or 'no name'} at {spot(g)}"
        if p.get("b") == "yes" and p.get("br") is None and RULE_OF_THUMB.search(str(p.get("bw") or "")):
            bikes.append((f"Open to bikes ({p.get('bw') or 'no reason given'})", ex()))
        if p.get("us") and not p.get("of") and not p.get("wi"):
            bikes.append(("Open to: ..., and no agency named", ex()))
        if p.get("g") and not p.get("us") and not p.get("of"):
            gated.append(("closed to public vehicles, open on foot", ex()))
    return bikes, gated


def cycleways(area):
    """The roads drawn for bikes that are cycle paths by OpenStreetMap, by name; from the table the roads are drawn from."""
    p = f"{BROOT}/data/raw/{area}/_shared/access_roads.gpkg"
    if not os.path.exists(p):
        return set()
    with sqlite3.connect(f"file:{p}?mode=ro", uri=True) as db:
        table = db.execute("select table_name from gpkg_contents where data_type = 'features'").fetchone()[0]
        return {n for n, in db.execute(f"select name from \"{table}\" where cls = 'bike' and highway in ('cycleway', 'path') and name is not null")}


def roads(m, path=frozenset()):
    out = []
    for p, g in m.layer("roads"):
        ex = lambda: f"{p.get('n') or 'no name'} at {spot(g)}"
        words = " ".join(str(p.get(k) or "") for k in ("mv", "cw", "ac", "ln", "od"))
        if p.get("c") == "graded" and not any(p.get(k) for k in ("sf", "tt", "sm")) and str(p.get("lv") or "0")[:1] not in "345" and "passenger" not in words:
            out.append(("car OK when dry" + (", only that cars may use it" if p.get("mv") else ", nothing on record"), ex()))
        if p.get("c") == "bike" and "bike" not in words.lower() and "bicycle" not in words.lower() and p.get("n") not in path:
            out.append(("Closed to cars, open to bikes", ex()))
    return out


def one(area, m=None):
    """{kind: [(words, example)]} of a map."""
    m = m or Map(area)
    if not m.there:
        return None
    page = f"{m.folder}/stream_map.html"
    key = key_words(sitefile.read_text(page)) if sitefile.exists(page) else {}
    bikes, gated = trails(m)
    return dict(land=land(m.land, key) if m.land else [], access=access(m), water=water(m), trail=bikes, gated=gated, road=roads(m, cycleways(area)))


def main(areas):
    rows, bad = [], collections.Counter()
    for a in areas or NAMES:
        got = one(a)
        if got is None:
            continue
        print(f"  {a}: " + ", ".join(f"{k} {len(v):,}" for k, v in got.items()))
        for k, v in got.items():
            n, first = collections.Counter(w for w, _ in v), {}
            for w, ex in v:
                first.setdefault(w, ex)
            bad[k] += len(v)
            for w, c in n.most_common():
                rows.append([a, k, w, c, first[w]])
                print(f"    {'BROKEN' if FAILS[k] else 'counted'} {k}: {c:,} say {w}; the first: {first[w]}")
    with open(f"{TABLES}/open_says.csv", "w", newline="") as f:
        csv.writer(f).writerows([COLS, *rows])
    failed = {k: n for k, n in bad.items() if n and FAILS[k]}
    print("open_says: " + ", ".join(f"{k} {n:,}{'' if FAILS[k] else ' (counted, no failure yet)'}" for k, n in bad.items()) + (f". FAILED: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
