#!/usr/bin/env python3
"""What the failing rows of the data inventory still need read, as rows a reader could take (2026-12-25).

For every failing row a map covers whose address is an ArcGIS service, layer or item, a portal's page or a data file, this
lists each layer, table, image or file that no reader has read on all of the row's maps (inventory_settle.py's own
reading of the proof), and says of each: does it answer, what is it, how many of its features lie in each map's box
(inventory_ask.py's kept answers, one live question each). Nothing is read in and nothing is registered: the registry
rows are proposals, to be looked at and put into data/stored_layers.csv or data/store_sources.csv by hand.

    .venv/bin/python audit/scripts/inventory_propose.py --out DIR [--data ROOT] [--pending LIST ...] [ID ...]

Writes DIR/ask_{services,items,portals,counts,images,files}.txt (questions with no answer yet; ask them, then run this
again), DIR/proposed_layers.csv (one line per layer or file) and DIR/no_proposal.csv (the other failing rows, and why).

Columns of proposed_layers.csv:
  reader    stored  a row for data/stored_layers.csv (11g_stored.py: a layer with shapes, an image, tiles)
            store   a row for data/store_sources.csv (store.py: a table without shapes, a file or document kept whole)
  action    add     no registry row reads it
            again   a registry row names it, but its reading failed or was cut short (why says how)
  verdict   read it     features in a box, or a table or file that answers
            listed      the portal lists it beside the entry's first FILES_ASKED files; not asked itself
            big         a service of more than BIG layers not read: one line for all of them, not counted; or a file of
                        more than FILE_BIG bytes
            empty       the server counts none in any of the boxes: reading it settles the row, no map gets anything
            no answer   it did not answer the question
            keyed       the portal's own link to the files carries an access key of the agency's: not asked, a decision
  counts    "map n" for each map that has any
"""
import argparse, collections, csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inventory_ask as ask
import inventory_readers as readers
import inventory_settle as S
from inventory_readers import Unit, norm, split_layer

COLS = ["id", "reader", "action", "verdict", "kind", "state", "key", "states", "url", "layer", "how", "note", "type",
        "maps", "counts", "features", "bytes", "why", "asked"]
DATA = re.compile(r"(?i)\.(zip|csv|xlsx?|gdb|gpkg|geojson|json|km[lz]|shp|tiff?|txt|mdb|accdb|nc|dbf|7z|gz|tar|laz|pdf)(?:\.zip)?$")
SHAPES = re.compile(r"(?i)\.(zip|gpkg|geojson|kml)$")
BIG, FILES_ASKED, FILE_BIG = 60, 2, 2e9
TILES = re.compile(r"(?i)//(tiles\d*\.arcgis|services\.arcgisonline)\.com/")       # a cache of drawn tiles: nothing there can be counted
PICTURE = re.compile(r"(?i)raster|image|tile|annotation|scene|mosaic")
OUTAGE = re.compile(r"(?i)not read|Error|answer|cut short|refused|HTTP|kept to its first|bulk|over \d")


def readings(d, row, maps):
    """(units, why, proof) of a row, the readings of other rows and readers put in."""
    pf = S.Proof()
    S.stored_proof(d, row["id"], maps, pf)
    S.store_proof(d, row["id"], maps, pf)
    units, why = S.wanted(d, row, pf)
    for unit in units or []:
        for a in maps:
            if pf.units.get(unit, {}).get(a, Unit("not")).state not in ("read", "empty"):
                for u, by in d.ix.get(unit, a, row["state"]):
                    pf.add(unit, a, u, by)
        S.empty_check(d, unit, maps, pf, pf.units.get(unit, {}))
        S.asked_empty(d, unit, maps, pf)
    return units, why, pf


def files_of(d, row):
    """The data files a row's address names, or its portal page leads to: [(address, name)]; the page's own table
    ("d/xxxx-xxxx") counts as one."""
    out = []
    for u in re.findall(r"https?://[^\s;,<>\"]+", row["url"]):
        u = u.rstrip(").")
        if DATA.search(u.split("?")[0].split("#")[0]) and not S.SERVER.match(u):
            out.append((u, u.split("?")[0].rsplit("/", 1)[-1]))
    for page in ask.portal_pages(row["url"]):
        p = d.portals.get(page) or {}
        if p.get("own"):
            out.append((page, p.get("title", "")))
        for n, u in p.get("links", []):
            if ask.KEY.search(u):
                continue
            if DATA.search(u.split("?")[0].split("#")[0]) or re.search(r"(?i)/items/[0-9a-f]{32}/\w+\?.*layers=\d+|/DataStore/DownloadFile/\d+", u):
                out.append((u, n))
    seen, keep = set(), []
    for u, n in out:                         # one of each: the same table as CSV, JSON and KML is one
        k = S.file_key(u) or u
        if k not in seen:
            seen.add(k)
            keep.append((u, n))
    return keep


def keyed_files(d, row):
    """The names of the files behind links with an access key in them (inventory_ask.KEY), on a row's portal page."""
    return [n for page in ask.portal_pages(row["url"]) for n, u in (d.portals.get(page) or {}).get("links", [])
            if ask.KEY.search(u) and not re.search(r"(?i)\(HTML\)$", n)]


def kind_of(d, unit, url):
    """What a unit is by its server's own list: a layer's type, "Table", "Image Service"; None when not known yet."""
    if unit[0].endswith("imageserver"):
        return "Image Service"
    svc, lid = split_layer(url)
    li = d.services.get(svc)
    if li is None or "error" in li:
        one = d.services.get(url)
        return None if one is None else "error: " + one["error"][:120] if "error" in one else one.get("type") or "layer"
    for i, _nm, tp, _h in li.get("layers", []):
        if str(i) == lid:
            return tp or "Feature Layer"
    return "Table" if any(str(i) == lid for i, _n in li.get("tables", [])) else "not in its service's list"


def address(d, unit, row):
    """A unit's address as its server writes it."""
    if unit in d.ix.seen:
        return d.ix.seen[unit]
    for svc in list(d.svc_of.get(unit[0], ())):
        return f"{svc}/{unit[1]}" if unit[1] else svc
    return f"{unit[0]}/{unit[1]}" if unit[1] else unit[0]


def propose(d, rows, todo, files):
    """What is left to read under the rows `todo` ([(row, its maps)]; `rows`: the whole inventory, for how the addresses
    are written; `files`: the kept answers of the kind "files"): (questions to ask, lines, rows with no line)."""
    d.svc_of = collections.defaultdict(dict)                 # an address in lower case -> as it is written
    for r in rows:
        for svc, _l in S.addresses(r["url"])[0]:
            d.svc_of[norm(svc)][svc] = 1
    for svc in list(d.services) + [split_layer(i["url"])[0] for i in d.items.values() if S.SERVER.match(i.get("url") or "")]:
        d.svc_of[norm(split_layer(svc)[0])][split_layer(svc)[0]] = 1
    for p in d.portals.values():
        for _n, u in p.get("links", []):
            if m := S.SERVER.match(u):
                d.svc_of[norm(split_layer(m[0])[0])][split_layer(m[0])[0]] = 1
    asks, out, none, taken = collections.defaultdict(dict), [], [], {}
    for r, maps in todo:
        units, why, pf = readings(d, r, maps)
        if any("not known yet" in x for x in (why, *pf.notes)):
            for k, q in pf.ask:
                asks[k][q] = 1
        base = dict(id=r["id"], kind=r["kind"], state=r["state"], states=r["state"])
        regs, n0 = d.reg.get(r["id"], []), len(out)
        want = [u for u in units or [] if any(pf.units.get(u, {}).get(m, Unit("not")).state not in ("read", "empty") for m in maps)]
        if len(want) > BIG:
            tps = collections.Counter(kind_of(d, u, address(d, u, r)) or "?" for u in want)
            out.append(dict(base, reader="stored", action="add", verdict="big", maps=" ".join(maps), url=address(d, want[0], r).rsplit("/", 1)[0], layer="",
                            type=", ".join(f"{n} {t}" for t, n in tps.most_common()), note=r["product"][:100], _u=("big", want[0][0]),
                            why=f"{len(want)} of its {len(units)} layers and tables have no reader; {', '.join(S.name_of(d, pf, u, r) for u in want[:5])[:200]} ..."))
            continue
        drawn = set()
        for unit in want:
            us = pf.units.get(unit, {})
            miss = [m for m in maps if us.get(m, Unit("not")).state not in ("read", "empty")]
            url = address(d, unit, r)
            tp = kind_of(d, unit, url)
            if TILES.search(url) and unit[1]:
                if unit[0] in drawn:
                    continue                                      # one picture, however many layers were drawn into it
                drawn.add(unit[0])
                out.append(dict(base, reader="stored", action="again" if any(norm(x["url"]) == unit[0] for x in regs) else "add", verdict="read it", type="tiles",
                                how="tiles", maps=" ".join(miss), note=r["product"][:100], url=url.rsplit("/", 1)[0], layer="", _u=(unit[0], ""),
                                why="a cache of drawn tiles: no feature count"))
                continue
            if tp is None:
                asks["services"][url] = 1
                continue
            said = "; ".join(dict.fromkeys(u.why for m, u in us.items() if m in miss and u.why))[:200]
            mine = any(norm(x["url"]) == unit[0] and x["layer"] in ("", unit[1]) or norm(x["url"]) == f"{unit[0]}/{unit[1]}" for x in regs)
            line = dict(base, action="again" if mine and OUTAGE.search(said) else "add", type=tp, maps=" ".join(miss),
                        note=S.name_of(d, pf, unit, r)[:100], why=said or "no reader has it", url=url.rsplit("/", 1)[0] if unit[1] else url, layer=unit[1])
            full = url
            if tp.startswith("error") or tp == "not in its service's list":
                line.update(reader="stored", verdict="no answer", why=tp)
            elif tp == "Table":
                line.update(reader="store", url=url, layer="")
                q = d.counts.get(f"{full} *")
                if q is None:
                    asks["counts"][f"{full} *"] = 1
                line["_q"] = [("", q)]
            elif tp == "Image Service":
                line.update(reader="stored")
                q = d.images.get(full)
                if q is None:
                    asks["images"][full] = 1
                line["_i"] = q
            elif PICTURE.search(tp) and "Feature" not in tp:
                line.update(reader="stored", how="tiles" if re.search(r"(?i)//tiles\d*\.arcgis", full) else "colours", verdict="read it",
                            why=f"a picture ({tp}): no feature count; {line['why']}")
            else:
                line.update(reader="stored")
                line["_q"] = []
                for m in miss:
                    k = f"{full} {d.box(m)}"
                    q = d.counts.get(k)
                    if q is None:
                        asks["counts"][k] = 1
                    line["_q"].append((m, q))
            line["_u"] = unit
            out.append(line)
        if not units:
            asked = 0
            for u, n in files_of(d, r):
                if readers.page_key(u) in d.ix.docs or any(norm(x["url"]) == norm(u) for x in regs):
                    continue
                own = u in ask.portal_pages(u)
                line = dict(base, action="add", type="table of the portal" if own else "file", maps=" ".join(maps), note=(n or "")[:100], url=u,
                            layer="", why="no reader has it", _u=("file", S.file_key(u) or u))
                hub = re.search(r"/items/[0-9a-f]{32}/", u)
                if own or hub:
                    line.update(reader="store" if own else "stored", how="" if own else "file")
                    line["verdict"] = "read it"
                else:
                    shp = SHAPES.search(u.split("?")[0])
                    line.update(reader="stored" if shp else "store", how="file" if shp else "")
                    q = files.get(u)
                    if q is None and asked >= FILES_ASKED:
                        line["verdict"] = "listed"
                    else:
                        asked += 1
                        if q is None:
                            asks["files"][u] = 1
                        line["_f"] = q
                out.append(line)
            if keyed := keyed_files(d, r):
                out.append(dict(base, reader="store", action="add", verdict="keyed", type=f"{len(keyed)} files", maps=" ".join(maps), url=r["url"],
                                note=r["product"][:100], layer="", _u=("keyed", r["id"]), why="; ".join(keyed)[:200]))
        if len(out) == n0:
            none.append(dict(id=r["id"], state=r["state"], kind=r["kind"], status=r["status"], read=r["read_by_pipeline"], maps=" ".join(maps),
                             url=r["url"], product=r["product"][:120],
                             why=why if units is None else "all its layers are read" if units else "nothing named"))
    for ln in out:                                                         # the answers, put in
        if "_q" in ln:
            qs = ln.pop("_q")
            if any(q is None for _m, q in qs):
                ln["verdict"] = "not asked yet"
            else:
                bad = [q["error"] for _m, q in qs if "error" in q]
                got = [(m, q["n"]) for m, q in qs if q.get("n")]
                ln.update(verdict="read it" if got else "no answer" if bad else "empty", features=sum(n for _m, n in got),
                          counts=", ".join(f"{m} {n}" if m else f"{n} rows" for m, n in got), asked=max(q["day"] for _m, q in qs))
                if bad:
                    ln["why"] += f"; {len(bad)} of {len(qs)} counts failed ({bad[0][:80]})"
        if "_i" in ln:
            q = ln.pop("_i")
            ln.update(dict(verdict="not asked yet") if q is None else dict(verdict="no answer", why=q["error"][:120], asked=q["day"]) if "error" in q else
                      dict(verdict="read it", asked=q["day"], type=f"Image Service, {q.get('bands')} band(s), cell {q.get('cell')}"))
        if "_f" in ln:
            q = ln.pop("_f")
            ln.update(dict(verdict="not asked yet") if q is None else dict(verdict="no answer", why=q["error"][:120], asked=q["day"]) if "error" in q else
                      dict(verdict="read it", bytes=q.get("bytes") or "", type=q.get("type", ""), asked=q["day"]))
            if q and (q.get("bytes") or 0) > FILE_BIG:
                ln.update(verdict="big", why=f"{q['bytes'] / 1e9:,.0f} GB: not to be kept whole; a raster can be read by the maps' windows")
        k = f"{ln['id'].lower().replace('-', '_')}"
        ln["key"] = k + (f"_{ln['layer']}" if ln["layer"] else "") if ln["reader"] == "stored" else ""
        unit = ln.pop("_u")
        first = taken.setdefault(unit, ln["id"])
        if first != ln["id"]:
            ln["why"] = f"the same as under {first}; " + ln["why"]
    # a key of its own for each layer to add; a reading to make again keeps its registry row's key
    used = {r["key"] for rs in d.reg.values() for r in rs}
    for ln in out:
        if ln["reader"] == "stored" and ln["action"] == "again":
            u = norm(ln["url"])
            ln["key"] = next((r["key"] for r in d.reg[ln["id"]] if norm(r["url"]) in (u, f"{u}/{ln['layer']}")
                              and r["layer"] in ("", ln["layer"])), ln["key"])
        elif ln["key"]:
            k, n = ln["key"], 1
            while ln["key"] in used:
                n += 1
                ln["key"] = f"{k}_v{n}"
            used.add(ln["key"])
    return asks, out, none


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--data", default=S.ROOT)
    ap.add_argument("--store", default=S.STORE)
    ap.add_argument("--out", required=True)
    ap.add_argument("--inventory", default="")
    ap.add_argument("--pending", nargs="*", default=[])
    a = ap.parse_args()
    import coverage_matrix as cm
    cm.new_areas()
    names, idx = set(cm.NAMES), cm.cover_index(cm.cell_index(cm.NAMES)[1])
    os.makedirs(a.out, exist_ok=True)
    d = S.Data(a.data, a.store, pending=a.pending, heads=f"{a.out}/species_heads.json")
    with open(a.inventory or cm.INVENTORY, newline="", encoding="utf-8") as fh:
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]
    todo = []
    for r in rows:
        if not a.ids or r["id"] in a.ids:
            r["_states"], r["_maps"] = cm._covers(r, names)
            maps = sorted(cm.covering_maps(r, idx))
            if maps and cm.row_state(dict(r, status=r["status"].lower())) in S.FAILING:
                todo.append((r, maps))
    asks, out, none = propose(d, rows, todo, ask.load("files"))
    for name, rs, cs in (("proposed_layers.csv", out, COLS), ("no_proposal.csv", none, ["id", "state", "kind", "status", "read", "maps", "url", "product", "why"])):
        with open(f"{a.out}/{name}", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cs)
            w.writeheader()
            w.writerows(rs)
    for kind in ask.FILES:
        with open(f"{a.out}/ask_{kind}.txt", "w", encoding="utf-8") as fh:
            fh.write("".join(q + "\n" for q in sorted(asks[kind])))
    print(f"{len({x['id'] for x in out})} rows, {len(out)} layers or files:")
    for k, n in collections.Counter((x["reader"], x["action"], x["verdict"]) for x in out).most_common():
        print(f"{n:6,}  {' | '.join(k)}")
    print(f"{len(none)} rows with nothing to propose; to ask: " + ", ".join(f"{len(asks[k])} {k}" for k in ask.FILES))


if __name__ == "__main__":
    main()
