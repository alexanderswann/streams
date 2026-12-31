#!/usr/bin/env python3
"""Every map x state (x county, for parcels) x data kind: a source read, or a recorded reason why not (2026-12-03).

Why: every miss so far came from a hand list or a first find standing in for "everything": the parcel layers (a hand
list of the first maps' counties), stocking (the first product an agency published, not its full and dated lists),
lidar (USGS's only, never a state's own), and six states inside the maps with no trout source at all. The user, the same
day: "every piece of data for every single state no exceptions what so ever". This check holds the maps to the data
inventory (data/agency_inventory.csv, docs/agency-data-inventory.md): what every state, federal, tribal and research
publisher offers, kind by kind, and what the pipeline reads of it.

Cells come from the outlines, never from a hand list:
  maps      config.py's AREAS and NEW_AREAS (a map being built is judged before its first build); never the archived
  states    derive.states(derive.outline_ll(entry)): the TIGER/Line 2024 state outlines the map's outline reaches into,
            any piece of 0.1 km2 or more, WITHOUT clip_state: a map cut at a state line in a boundary water (central
            Vermont at New York's line in Lake Champlain, southeastern Pennsylvania at New Jersey's in the Delaware)
            still counts that state, whose stocking, rules and access cover the boundary water; such a cell is
            marked "edge" and gates only for the water's kinds (EDGE_KINDS): its land is not drawn
  counties  derive.counties(outline) where the pipeline has it, else the TIGER/Line 2024 counties by the same rule, for
            the kinds kept by county (COUNTY_KINDS: parcels)
  kinds     KINDS, every kind of data the maps use or could use

A cell's status, from the inventory's rows that cover it (a state's rows; a federal row, state "US", covers the states
in its `covers`; a row whose `covers` names maps covers those maps only):
  read      a row covering it is read in full: read_by_pipeline "yes" means the NEWEST FULL product is read
  partial   none is read in full, but one is read in part, in an older release, as a fallback, or in progress
  missing   nothing covering it is read
A cell FAILS when any row covering it is not read in full (read_by_pipeline "no", "partial" or "in-progress") and
is not settled by an ALLOWED status (the playbook's "No skips", 2026-12-10): needs_user (the request is written on the
row: URL, what to click or ask, the inbox folder), or duplicate / superseded WITH EVIDENCE (what was compared, and the
numbers, in the row's `evidence`); catalogued settles a row only where no map covers it. "open" and the old reasons
(none published on a real product, terms forbid, blocked, user skipped) settle nothing; a "none found" record is not a
source and stands. A cell also fails when no row covers it at all (nobody looked). So a cell where one product is read
in full still fails while another, newer or fuller one goes unread: the "first product only" miss, which hid Vermont's
full stocking list behind its 2021 points and Pennsylvania's 15,107 insect samples behind the Water Quality Portal's copy.
The status letter is the cell's best product; the "!" says what still has to be read or given a reason.
The columns and words are the playbook's (docs/data-coverage-playbook.md, section 4); `kind` is one of KINDS, each in one
of the playbook's numbered groups (GROUP).
Parcels: scripts/parcelsrc.py (the parcel session's table of layers and recorded gaps) decides a county's status where
it is installed; else the inventory's parcel rows.

ROWS (2026-12-10): every row a map covers is also judged on its own, whatever the cells say: read; waiting on the user
(needs_user with its request); reasoned (duplicate / superseded with evidence); or failing: in a patch (read_by in-progress,
not installed), open, not allowed (an old reason word, or catalogued where a map covers the row), no evidence, no
request. The failing rows are counted per owner (the owner session of the row's kind, OWNERS) and listed in
coverage_rows.csv; the run fails on any of them.

FAILS (exit 1) on any failing cell or row, an inventory row with an unknown kind, read value or status, or a missing
inventory. COVERAGE_GATE=report prints and writes the same tables and exits 0. COVERAGE_GATE=known fails on what is not
in data/coverage_known.csv, the cells and rows that failed when the check was first set to stop a build (2026-12-25): a new
gap stops it, the listed ones are still counted, printed and to be settled. --known takes the settled ones off that list
(and makes it when there is none); it never adds one.

Writes AUDIT_TABLES/coverage_matrix.csv (one row per cell: map, state, county, kind, status, ok, read, partial,
unread, reasons, owners), coverage_rows.csv (the failing rows and the rows waiting on the user, with their owner) and
coverage_matrix.md (a map x kind grid per state, the open rows per owner, and the failing cells).
    .venv/bin/python audit/scripts/coverage_matrix.py [area ...]        (INVENTORY=<csv> for another inventory)
"""
import ast, csv, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import AREAS, NAMES, TABLES, ROOT, BROOT, SCR, _filled

sys.path.insert(0, f"{ROOT}/scripts")
INVENTORY = os.environ.get("INVENTORY", f"{ROOT}/data/agency_inventory.csv")
GATE = os.environ.get("COVERAGE_GATE", "fail")
KNOWN = os.environ.get("COVERAGE_KNOWN", f"{ROOT}/data/coverage_known.csv")


def read_known():
    if not os.path.exists(KNOWN):
        return None
    with open(KNOWN, newline="", encoding="utf-8") as f:
        return {(r["what"], r["key"]) for r in csv.DictReader(f)}


def write_known(now, areas):
    """The list with what is settled taken off; made from `now` when there is none. A run of some maps can't shrink it:
    the cells and rows of the others weren't looked at."""
    old = read_known()
    if set(areas) != set(NAMES):
        sys.exit("--known needs a run of every map")
    keep = now if old is None else old & now
    with open(KNOWN + ".tmp", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["what", "key"])
        w.writerows(sorted(keep))
    os.replace(KNOWN + ".tmp", KNOWN)
    print(f"{KNOWN}: {len(keep)} known gaps" + (f" ({len(old) - len(keep)} settled ones taken off)" if old is not None else " (new list)"))


# kind -> the playbook's group (section 3): one cell per kind, so a group read in one kind can't hide another's gap
GROUP = {"elevation": "1", "hydrography": "2", "flow": "3", "stocking": "4a", "designation": "4b", "survey": "4c",
         "species": "4d", "insects": "5", "temperature": "6", "waterquality": "6", "groundwater": "6", "springs": "6",
         "lakes": "7", "waterfalls": "8", "barrier": "8", "access": "9", "trails": "9", "roads": "9", "closures": "9",
         "land": "10", "parcels": "10", "fire": "11", "geology": "11", "soils": "11", "climate": "11", "snow": "11",
         "landcover": "11", "hazard": "11", "habitat": "4c", "other": "12"}
KINDS = tuple(GROUP)
COUNTY_KINDS = {"parcels"}
# a state the map reaches only across a boundary water (clip_state): these kinds are about the water itself
EDGE_KINDS = {"stocking", "designation", "survey", "species", "lakes", "access", "flow", "closures"}
READ = {"yes": "read", "partial": "partial", "in-progress": "partial", "no": "missing"}
# The playbook's statuses (section "No skips", 2026-12-10). "open" is a gap, never a reason.
ALLOWED = {"read", "open", "needs_user", "catalogued", "duplicate", "superseded"}
LEGACY = {"none published", "terms forbid", "blocked", "user skipped"}     # the old reasons: settle nothing on a covered row
NONE = "none found"        # looked for in the places the row names, and not found there: a record of a search, no source
STATUS = ALLOWED | LEGACY | {NONE}
PLACES = os.environ.get("INVENTORY_PLACES", f"{ROOT}/audit/inventory/places.csv")     # inventory_places.py: which maps a row has something on
OUTSIDE = f"{ROOT}/audit/inventory/outside_maps.csv"                                   # rows whose publisher's own box lies outside
INBOX = "/Users/mac/fishing-inbox/user-fetched/"          # where a needs_user source's file is put when it arrives
NEGATIVE = re.compile(r"(?i)^\s*(none (found|published)|no .{0,80}?\b(found|published|exist\w*|available|release)\b"
                      r"|nothing (found|published))")      # a "none found" record is not a source: nothing to read
OK_STATES = {"read", "needs_user", "reasoned"}
# the owner session of each kind (the overview, 2026-12-10); "other" is this inventory's own
OWNER_OF = {"designation": "salmon-species (local_17ba4524)", "species": "salmon-species (local_17ba4524)",
            "stocking": "stocked-score (local_550c1ba1)", "survey": "species-sources (local_88f34843)",
            "temperature": "watertemp-better (local_79984549)", "waterquality": "watertemp-better (local_79984549)",
            "groundwater": "watertemp-better (local_79984549)", "springs": "watertemp-better (local_79984549)",
            "fire": "research-trout-habitat (local_74755ad9)", "climate": "research-trout-habitat (local_74755ad9)",
            "snow": "research-trout-habitat (local_74755ad9)", "landcover": "research-trout-habitat (local_74755ad9)",
            "hazard": "research-trout-habitat (local_74755ad9)",
            "habitat": "research-trout-habitat (local_74755ad9)",
            "insects": "trout-calendar (local_aa33eb5d)", "flow": "flow (local_34b893c2)",
            "hydrography": "edges-and-floor (local_07c3c7ba)", "elevation": "lidar (local_adabe3da)",
            "access": "trails-roads (local_bdf05ec2)", "trails": "trails-roads (local_bdf05ec2)",
            "roads": "trails-roads (local_bdf05ec2)", "closures": "trails-roads (local_bdf05ec2)",
            "barrier": "falls-finder-v2 (local_dc4164e9)", "waterfalls": "falls-finder-v2 (local_dc4164e9)",
            "land": "owner-names (local_5625d74f)", "parcels": "owner-names (local_5625d74f)",
            "lakes": "hidden-rules-audit (local_c8779bfa)", "geology": "hidden-rules-audit (local_c8779bfa)",
            "soils": "hidden-rules-audit (local_c8779bfa)", "other": "data-inventory (local_e7cd8538)"}
assert set(OWNER_OF) == set(GROUP)
MIN_KM2 = 0.1                       # a piece of a state or county smaller than this doesn't count (derive.MIN_STATE_KM2)
COUNTIES_URL = "https://www2.census.gov/geo/tiger/TIGER2024/COUNTY/tl_2024_us_county.zip"
COUNTIES_ZIP = f"{ROOT}/audit/cache/tl_2024_us_county.zip"
LOWER48 = {"AL", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
           "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR",
           "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"}


def new_areas():
    """config.py's NEW_AREAS (maps being built, not yet published): judged too, before their first build."""
    for node in ast.parse(open(f"{SCR}/config.py").read()).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "NEW_AREAS":
            ns = {}
            exec(compile(ast.Module([node], []), "config_NEW_AREAS", "exec"), {"dict": dict}, ns)
            for k, v in ns["NEW_AREAS"].items():
                AREAS.setdefault(k, _filled(k, v))
                if k not in NAMES:
                    NAMES.append(k)


def outlines(areas):
    """{area: lon/lat polygon}: derive.outline_ll of each config entry. An outline outside the lower 48 (Alaska, whose
    build has its own sources) is read from its file the same way, without derive's lower-48 stop."""
    import geopandas as gpd, shapely
    import derive
    out = {}
    for a in areas:
        e = AREAS[a]
        try:
            out[a] = derive.outline_ll(e)
        except (SystemExit, OSError, ValueError) as ex:    # outside the lower 48, or the outline file is only in BROOT
            o = e.get("outline")
            if isinstance(o, str):
                p = o if os.path.isabs(o) else os.path.join(BROOT if os.path.exists(os.path.join(BROOT, o)) else ROOT, o)
                out[a] = shapely.make_valid(gpd.read_file(p).to_crs(4326).union_all())
            else:
                print(f"NOTE {a}: no outline ({ex}); left out")
    return out


def _equal_area(geom):
    return 3338 if geom.centroid.y > 50 and geom.centroid.x < -129 else 5070     # Alaska Albers, else CONUS Albers


def pieces(outline, polys, label):
    """{label value: km2} of the polygons the outline reaches into, any piece of MIN_KM2 or more."""
    import geopandas as gpd, shapely
    ea = _equal_area(outline)
    o = gpd.GeoSeries([outline.segmentize(0.01)], crs=4326).to_crs(ea).iloc[0]
    p = polys[polys.intersects(gpd.GeoSeries([outline], crs=4326).to_crs(polys.crs).iloc[0])].to_crs(ea)
    km2 = {v: shapely.intersection(g, o).area / 1e6 for v, g in zip(p[label], p.geometry)}
    return {k: round(v, 1) for k, v in sorted(km2.items(), key=lambda kv: -kv[1]) if v >= MIN_KM2}


def state_polys():
    import geopandas as gpd
    import derive
    if not os.path.exists(derive.STATES_ZIP):
        derive._state_outlines()                   # downloads TIGER's states once (data/raw/_national)
    return gpd.read_file(f"zip://{derive.STATES_ZIP}", columns=["STUSPS", "STATEFP"])


def county_polys(states):
    """TIGER/Line 2024 counties (and county equivalents: Connecticut's planning regions, Virginia's cities, Alaska's
    boroughs), named as 11c_land.py names them: "<NAMELSAD>, <state>". Downloaded once into audit/cache."""
    import geopandas as gpd
    import netfetch
    if not os.path.exists(COUNTIES_ZIP):
        os.makedirs(os.path.dirname(COUNTIES_ZIP), exist_ok=True)
        tmp = f"{COUNTIES_ZIP}.{os.getpid()}.tmp"
        netfetch.urlretrieve(COUNTIES_URL, tmp, read=120, limit=1800)
        os.replace(tmp, COUNTIES_ZIP)
    c = gpd.read_file(f"zip://{COUNTIES_ZIP}", columns=["STATEFP", "GEOID", "NAMELSAD"])
    fips = dict(zip(states.STATEFP, states.STUSPS))
    c["st"] = c.STATEFP.map(fips)
    c["county"] = c.NAMELSAD + ", " + c.st
    return c


def _covers(row, names):
    """(states, maps) a row covers: its own state (all its maps) unless `covers` names maps; a federal row (US) the
    states its `covers` gives ("all", "lower48", state codes; map names restrict it to those maps)."""
    toks = set(re.split(r"[\s,;]+", (row.get("covers") or "").strip().lower())) - {""}
    toks = {t.removeprefix("covers:") for t in toks} - {""}
    maps = {t for t in toks if t in names}
    st = row["state"].strip().upper()
    if st != "US":
        return {st}, maps or None
    codes = {t.upper() for t in toks if len(t) == 2 and t.isalpha()}
    if "lower48" in toks:
        codes |= LOWER48
    if "all" in toks or not (codes or maps):      # a federal row that gives no coverage is taken as national
        return None, maps or None
    return codes or None, maps or None


GAP = "no published source found:"      # a gap row: searched, no source exists; a recorded reason (2026-12-15)


def is_gap(ev):
    """True when the evidence records such a search: the words, then the places checked with their URLs and dates."""
    return ((ev.lower().startswith(GAP) or ev.lower().startswith("fully listed:")) and re.search(r"https?://\S{4,}", ev) is not None
            and re.search(r"\d{4}-\d{2}-\d{2}", ev) is not None)


def row_state(r):
    """One row on its own, from its status, read value and evidence: read | needs_user | reasoned (all settled) or in a
    patch | open | not allowed | no evidence | no request (all failing). A row a map covers must be one of the first
    three; `catalogued` is judged by the caller (it settles a row only where no map covers it)."""
    st, rd, ev = r.get("status", "").lower(), r.get("read_by_pipeline", "").lower(), r.get("evidence", "")
    if rd == "yes":
        return "read"
    if st == "catalogued" and is_gap(ev):
        return "reasoned"
    if st == "needs_user":       # the playbook: the exact URL, what to click or ask, where the file goes, what it adds
        return "needs_user" if INBOX in ev and ("http" in ev or r.get("url", "").startswith("http")) else "no request"
    if st in ("duplicate", "superseded"):
        return "reasoned" if re.search(r"\d", ev) else "no evidence"          # what was compared, and the numbers
    if st in (NONE, "none published") and NEGATIVE.match(r.get("product", "")):
        return "reasoned"
    if st in LEGACY:
        return "not allowed"
    if rd == "in-progress":
        return "stored" if st == "read" and KEPT.search(ev) else "in a patch"
    return "open"


KEPT = re.compile(r"(?i)\b(?:read and (?:stored|kept)|stored) by \w|\bstored in /Volumes/")     # a reader has it, and it lies in the store


def read_places():
    """{id: its line of places.csv}."""
    if not os.path.exists(PLACES):
        return {}
    with open(PLACES, newline="", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def on_maps(cell):
    """{map: "" or "box"} of the `on` cell of places.csv: "la 120; w_nc 3 (box)"."""
    return {m[1]: "box" if m[2] else "" for m in re.finditer(r"([a-z_]+) (?:[\d,]+|some)( \(box\))?", cell)}


def said_box(r, _kept={}):
    """The lon/lat box a row's publisher gives its data: in its evidence ("dataset extent lon a to b, lat c to d"), or in
    outside_maps.csv. None where neither says."""
    m = re.search(r"(?:extent|span) lon (-?[\d.]+) to (-?[\d.]+), lat (-?[\d.]+) to (-?[\d.]+)", r.get("evidence", ""))
    if m:
        w, e, s, n = map(float, m.groups())
        return w, s, e, n
    if not _kept and os.path.exists(OUTSIDE):
        with open(OUTSIDE, newline="", encoding="utf-8") as f:
            _kept.update({x["id"]: tuple(float(x[k]) for k in ("west", "south", "east", "north")) for x in csv.DictReader(f)})
    return _kept.get(r.get("id"))


def said_outside(r, names, outl):
    """Why no map holds anything of a row whose publisher gives its data a box, or ""."""
    b = said_box(r)
    if b is None:
        return ""
    from shapely.geometry import box
    g = box(min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3]))
    on = [a for a in names if a in outl and outl[a].intersects(g)]
    return "" if on else f"its publisher's own box ({b[0]:g}, {b[1]:g} to {b[2]:g}, {b[3]:g}) touches no map"


ZERO = (re.compile(r"returned 0 features in each of the \d+ boxes \(([a-z_, ]+)\)"), re.compile(r"inside the box of each of \d+ maps \(([a-z_, ]+)\): 0 features"),
        re.compile(r"counts 0 features on each of ([a-z_ ]+)"), re.compile(r"outside the box of each of ([a-z_ ]+)"))


def nothing_there(r, maps, places, names, outl):
    """Why a row has nothing on any of `maps` (the ones its state or area reaches), or "": counted by our readers or the
    server (places.csv), counted in words on the row, or its publisher's own box lies outside every map. A map added later
    is in none of the counts, so the row is open again on that day."""
    if not maps:
        return ""
    p = places.get(r.get("id"))
    if p and not (set(on_maps(p["on"])) & set(maps) and all(on_maps(p["on"]).get(m) == "box" for m in set(maps) & set(on_maps(p["on"])))):
        return f"0 on {', '.join(sorted(maps))} ({p['by']})" if not p["on"] and set(maps) <= set(p["none"].split()) else ""
    # (counted in the box round the map only: central Vermont's reaches over Lake Champlain into New York, where it draws nothing. The
    # row's own words, a count on the map itself, then say more; 2026-12-30)
    for rx in ZERO:
        m = rx.search(r.get("evidence", ""))
        if m and set(maps) <= set(re.split(r"[ ,]+", m[1].strip())):
            return f"0 on {', '.join(sorted(maps))}, by the row's own count"
    m = re.search(r"read for all (\d+) boxes .*?: 0 of its \d+ points lie inside", r.get("evidence", ""))
    if m and int(m[1]) >= len(names):
        return "0 in any map's box, by the row's own count"
    return said_outside(r, names, outl)


def state_names():
    """[(code, name)] of the states, as the census writes them."""
    import derive, geopandas as gpd
    if not os.path.exists(derive.STATES_ZIP):
        state_polys()
    t = gpd.read_file(f"zip://{derive.STATES_ZIP}", ignore_geometry=True)
    return list(zip(t.STUSPS, t.NAME))


def load_inventory(names):
    """The inventory's rows, checked; (rows, problems)."""
    if not os.path.exists(INVENTORY):
        return [], [f"no inventory at {INVENTORY}"]
    rows, bad = [], []
    with open(INVENTORY, newline="", encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            r = {k: (v or "").strip() for k, v in r.items() if k}
            k, rd, st_ = r.get("kind", ""), r.get("read_by_pipeline", "").lower(), r.get("status", "").lower()
            if k not in KINDS:
                bad.append(f"line {i}: kind {k!r} is not one of KINDS")
            if rd not in READ:
                bad.append(f"line {i}: read_by_pipeline {rd!r} is not one of {sorted(READ)}")
            if st_ not in STATUS:
                bad.append(f"line {i}: status {st_!r} is not one of {sorted(STATUS)}")
            if st_ == "read" and rd != "yes" and rd != "in-progress":
                bad.append(f"line {i}: status read needs read_by_pipeline yes (or in-progress, in a patch), not {rd!r}")
            r["status"] = st_
            r["_read"], r["_rs"], r["_line"] = READ.get(rd, "missing"), row_state(r), i
            r["_reason"] = st_ if r["_rs"] in ("needs_user", "reasoned") else ""
            r["_states"], r["_maps"] = _covers(r, names)
            rows.append(r)
    return rows, bad


def judge(cover, none=()):
    """(status, ok, read, partial, unread, reasons) of one cell from the rows covering it. none: the ids of the rows shown to
    have nothing on its map."""
    name = lambda r: f"{r.get('product', '?')} [{r.get('agency', '')}]".replace(" []", "")
    rd = [name(r) for r in cover if r["_read"] == "read"]
    pa = [name(r) for r in cover if r["_read"] == "partial"]
    un = [name(r) for r in cover if r["_rs"] not in OK_STATES | {"stored"} and r.get("id") not in none]       # read in part, a patch, catalogued: still unread
    why = sorted({r["_reason"] for r in cover if r["_reason"] and r["_read"] != "read"})
    status = "read" if rd else "partial" if pa else "missing"
    ok = bool(cover) and not un            # every product read in full, settled by an allowed status, or kept in the store
    return status, ok, rd, pa, un, why


def parcel_status(county, inv_rows, st):
    """Parcels: parcelsrc (the parcel session's sources and recorded gaps) where it is installed, else the inventory's
    parcel rows for the county or its whole state."""
    try:
        import parcelsrc
        srcs, gap = parcelsrc.sources(), parcelsrc.gaps()
        s, what = parcelsrc.status(county, srcs, gap)
        if s == "source":
            return "read", True, list(what), [], [], []
        if s == "gap":
            return "missing", True, [], [], [], [what["reason"]]
        return "missing", False, [], [], [f"no parcel layer and no recorded reason ({county})"], []
    except (ImportError, AttributeError, ValueError, OSError):
        cover = [r for r in inv_rows if r["kind"] == "parcels" and r["state"].upper() == st
                 and (not r.get("county") or county.lower() in r["county"].lower())]
        return judge(cover)


def cell_index(areas):
    """({area: outline}, cells): every map x state (x county, for parcels) x kind cell, from the outlines, not yet judged
    (the cell's map, state, county, kind, km2 and whether the state is an edge: a boundary water the map stops short of)."""
    import derive
    outl = outlines(areas)
    states = state_polys()
    try:
        counties = county_polys(states)
    except Exception as ex:                       # noqa: BLE001  (no network and no copy: parcels by state only)
        print(f"NOTE no county outlines ({type(ex).__name__}: {str(ex)[:80]}): parcels judged by state")
        counties = None
    cells = []
    for a, o in outl.items():
        sts = derive.states(o)[1]               # derive's own rule (TIGER 2024, 0.1 km2), without clip_state
        clip = AREAS[a].get("clip_state")
        clip = {clip} if isinstance(clip, str) else set(clip or ())
        cos = {}
        if counties is not None and hasattr(derive, "counties"):
            name = dict(zip(counties.GEOID, counties.county))
            cos = {name.get(str(g), str(g)): km2 for g, km2 in dict(derive.counties(o)[1]).items()}
        elif counties is not None:
            cos = pieces(o, counties, "county")
        for st in sts:
            edge = bool(clip) and st not in clip
            for k in KINDS:
                if k in COUNTY_KINDS and cos:
                    for c in [c for c in cos if c.endswith(f", {st}")]:
                        cells.append(dict(map=a, state=st, county=c, kind=k, km2=cos[c], edge=edge))
                    continue
                cells.append(dict(map=a, state=st, county="", kind=k, km2=sts[st], edge=edge))
    return outl, cells


def covering_maps(row, index):
    """The maps whose cells a row settles: its kind, its states (a federal row: the states it names), its maps, and for
    a county row its counties. An edge state counts for the water kinds only (its land is not drawn). A row no map covers
    can be `catalogued`. `index` is {(kind, state): [(map, county, edge)]} of the cells."""
    sts = row["_states"]
    out = set()
    for (k, st), cs in index.items():
        if k != row["kind"] or (sts is not None and st not in sts):
            continue
        for a, county, edge in cs:
            if (row["_maps"] is not None and a not in row["_maps"]) or (edge and k not in EDGE_KINDS):
                continue
            if row.get("county") and county and county.lower() not in row["county"].lower():
                continue
            out.add(a)
    return out


def cover_index(cells):
    idx = collections.defaultdict(list)
    for c in cells:
        idx[(c["kind"], c["state"])].append((c["map"], c["county"], c["edge"]))
    return idx


KNOWN_WRITE = False


def main(areas):
    names = set(NAMES)
    inv, bad = load_inventory(names)
    for b in bad:
        print(f"FAIL inventory: {b}")
    outl, base = cell_index(areas)
    cells, places = [], read_places()
    for c in base:
        a, st, k = c["map"], c["state"], c["kind"]
        if c["county"]:
            clip_edge = c["edge"]
            s, ok, rd, pa, un, why = parcel_status(c["county"], inv, st)
            cells.append(dict(c, status=s, ok=ok or clip_edge, read=rd, partial=pa, unread=un, reasons=why,
                              owners=[OWNER_OF["parcels"]]))
            continue
        cover = [r for r in inv if r["kind"] == k and (r["_states"] is None or st in r["_states"])
                 and (r["_maps"] is None or a in r["_maps"])]
        s, ok, rd, pa, un, why = judge(cover, {r["id"] for r in cover if r["status"] == "catalogued" and nothing_there(r, {a}, places, list(outl), outl)})
        cells.append(dict(c, status=s, ok=ok or (c["edge"] and k not in EDGE_KINDS), read=rd, partial=pa, unread=un,
                          stored=sum(r["_rs"] == "stored" for r in cover),
                          reasons=why, owners=sorted({r.get("owner", "") for r in cover if r.get("owner")})))
    # the rows, each on its own (the cells above can hide a row behind a read one)
    idx = cover_index(cells)
    by_owner = collections.defaultdict(collections.Counter)
    rowlist, uncovered = [], collections.Counter()
    for r in inv:
        maps = covering_maps(r, idx)
        if not maps:
            uncovered[r["status"] == "catalogued"] += 1
            continue
        rs = r["_rs"]
        if r["status"] == "catalogued" and rs in ("open", "in a patch"):
            # catalogued is for what no map covers: its state is covered, so the row has to show that nothing of it is on the maps
            rs = "reasoned" if nothing_there(r, maps, places, list(outl), outl) else "not allowed"
        owner = r.get("owner") or "(no owner)"
        by_owner[owner][rs] += 1
        if rs not in ("read", "reasoned"):
            rowlist.append(dict(id=r.get("id", ""), owner=owner, state=r["state"], kind=r["kind"], category=rs,
                                status=r["status"], read=r["read_by_pipeline"], maps=" ".join(sorted(maps)),
                                product=r.get("product", ""), url=r.get("url", ""), line=r["_line"]))
    FAILING = ("in a patch", "open", "not allowed", "no evidence", "no request")
    rowfails = [x for x in rowlist if x["category"] in FAILING]
    # read and kept, and used by no score, card or check (the user, 2026-12-28: a source is done when it is used): not read,
    # and no hole nobody knew of either, so COVERAGE_GATE=known counts them and stops no build for them
    kept = [x for x in rowlist if x["category"] == "stored"]
    keptcells = [c for c in cells if c["ok"] and c.get("stored") and c["status"] != "read"]
    os.makedirs(TABLES, exist_ok=True)
    with open(f"{TABLES}/coverage_matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["map", "state", "county", "kind", "km2", "edge", "status", "ok", "read", "partial", "unread",
                    "reasons", "owners"])
        for c in cells:
            w.writerow([c["map"], c["state"], c["county"], c["kind"], c["km2"], "edge" if c["edge"] else "", c["status"],
                        "ok" if c["ok"] else "FAIL",
                        " | ".join(c["read"]), " | ".join(c["partial"]), " | ".join(c["unread"]),
                        "; ".join(c["reasons"]), "; ".join(c["owners"])])
    with open(f"{TABLES}/coverage_rows.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["id", "owner", "state", "kind", "category", "status", "read", "maps", "product", "url", "line"])
        w.writeheader()
        w.writerows(sorted(rowlist, key=lambda x: (x["owner"], x["category"], x["state"], x["kind"], x["product"])))
    # the grid: one line per map and state, one letter per kind (parcels: the worst of its counties)
    mark = lambda c: {"read": "R", "partial": "p", "missing": "-"}[c["status"]] + ("" if c["ok"] else "!")
    worse = lambda c: (not c["ok"], {"read": 0, "partial": 1, "missing": 2}[c["status"]])
    grid, worst = collections.OrderedDict(), {}
    for c in cells:
        key = (c["map"], c["state"], c["kind"])
        if key not in worst or worse(c) > worse(worst[key]):
            worst[key] = c
    for (a, st, k), c in worst.items():
        grid.setdefault((a, st), {})[k] = mark(c)
    lines = ["| map | state | " + " | ".join(k[:5] for k in KINDS) + " |", "|" + "---|" * (len(KINDS) + 2)]
    edge = {(c["map"], c["state"]) for c in cells if c["edge"]}
    for (a, st), g in grid.items():
        lines.append(f"| {a} | {st}{' (edge)' if (a, st) in edge else ''} | " + " | ".join(g.get(k, "") for k in KINDS) + " |")
    fails = [c for c in cells if not c["ok"]]
    cols = ("read", "stored", "needs_user", "reasoned") + FAILING
    owner_tab = ["| owner | rows a map covers | " + " | ".join(cols) + " | failing |", "|" + "---|" * (len(cols) + 3)]
    tot = collections.Counter()
    for o in sorted(by_owner):
        c = by_owner[o]
        tot.update(c)
        owner_tab.append(f"| {o} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in cols) + f" | {sum(c[k] for k in FAILING)} |")
    owner_tab.append(f"| **all** | {sum(tot.values())} | " + " | ".join(str(tot[k]) for k in cols) + f" | {sum(tot[k] for k in FAILING)} |")
    out = ["# Coverage: map x state x kind", "",
           "R read (newest full product), p partial (older, subset, fallback or in progress), - nothing read: the cell's best "
           "product. ! fails: some product covering the cell is unread or read in part with no allowed status (or no "
           "inventory row). Parcels: the worst "
           "county. (edge): the map stops at that state's line (clip_state) in a boundary water, whose data counts.", ""] + lines
    out += ["", f"## Rows a map covers, by owner (failing rows: {len(rowfails)})", "",
            "read: read in full and used; stored: read and kept, used by no score, card or check yet (not done); needs_user: waiting on the user "
            "(request written on the row); reasoned: duplicate or superseded with evidence, looked for and not found, or shown to have nothing on a map. Failing: in a patch (not installed), open, not allowed (an old reason word, or catalogued where a "
            "map covers it), no evidence, no request. Rows no map covers: "
            f"{uncovered[True]} catalogued, {uncovered[False]} other (never failing).", ""] + owner_tab
    out += ["", f"## Failing cells ({len(fails)})", ""]
    for c in fails:
        where = c["county"] or c["state"]
        what = "; ".join(c["unread"]) or "no inventory row"
        out.append(f"- {c['map']} / {where} / {c['kind']}: {c['status']}; unread: {what}")
    with open(f"{TABLES}/coverage_matrix.md", "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    n = collections.Counter(c["status"] for c in cells)
    print("\n".join(lines))
    print("\n" + "\n".join(owner_tab))
    print(f"\n{len(cells)} cells on {len(outl)} map(s): {n['read']} read, {n['partial']} partial, {n['missing']} missing; "
          f"{len(fails)} failing; {len(rowfails)} failing rows (of {sum(tot.values())} a map covers; "
          f"{tot['needs_user']} waiting on the user); {len(kept)} rows read and kept but used by nothing, {len(keptcells)} cells rest on those alone; inventory {len(inv)} rows, {len(bad)} row problems -> {TABLES}/coverage_matrix.md")
    for c in fails[:40]:
        print(f"FAIL {c['map']} / {c['county'] or c['state']} / {c['kind']}: {c['status']}; unread: "
              f"{'; '.join(c['unread'])[:160] or 'no inventory row'}")
    if len(fails) > 40:
        print(f"... and {len(fails) - 40} more (coverage_matrix.md)")
    for x in rowfails[:20]:
        print(f"FAIL row {x['id'] or x['line']} [{x['owner']}] {x['state']} {x['kind']}: {x['category']}: {x['product'][:100]}")
    if len(rowfails) > 20:
        print(f"... and {len(rowfails) - 20} more failing rows (coverage_rows.csv)")
    now = {("cell", f"{c['map']}/{c['county'] or c['state']}/{c['kind']}") for c in fails} | {("row", x["id"] or x["line"]) for x in rowfails}
    now = {(w, str(k)) for w, k in now}
    # (a listed gap whose source is only kept in the store is not settled: it stays on the list)
    waits = {("cell", f"{c['map']}/{c['county'] or c['state']}/{c['kind']}") for c in cells if c.get("stored")} | {("row", x["id"] or str(x["line"])) for x in kept}
    if KNOWN_WRITE:
        write_known(now | waits, areas)
    failed = bool(fails or rowfails or kept or bad or not inv)
    if GATE == "known":
        known = read_known()
        if known is None:
            print(f"FAIL no {KNOWN}")
            return 1
        new = sorted(now - known)
        for w, k in new[:60]:
            print(f"FAIL new gap: {w} {k}")
        print(f"COVERAGE_GATE=known: {len(new)} new gap(s); {len((now | waits) & known)} known ones still open of {len(known)} listed; "
              f"{len(kept)} rows only kept in the store, used by nothing (not done; no build stops for them)")
        return 1 if new or bad or not inv else 0
    if failed and GATE == "report":
        print("COVERAGE_GATE=report: not failing the run")
        return 0
    return 1 if failed else 0


if __name__ == "__main__":
    KNOWN_WRITE = "--known" in sys.argv[1:]
    new_areas()
    sys.exit(main([a for a in sys.argv[1:] if a != "--known"] or NAMES))
