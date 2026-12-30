#!/usr/bin/env python3
"""On which maps a row of the data inventory really has something: audit/inventory/places.csv, from our own files.

The inventory's `maps` column was written by hand while the rows were found, and mostly left empty: 2,417 rows had
something on a map and named none, 510 named a map that holds nothing of them (2026-12-29). This writes down what
the readers' files prove, so inventory_claims.py can hold the column to it on any machine:

  a layer 11g_stored.py read      its reaches with something of it (stored_manifest.csv), else its features against the outline
  a layer store.py read           output of that map's box, each feature against the map's outline
  a layer species_collect.py read the features of the state's maps together, each against each map's outline
  a layer another reader read     that reader's count for the map
  a layer nobody read             the server's own count in the map's box (inventory_ask.py counts, audit/inventory/counts.jsonl)

A map's box is a rectangle: a feature in it may lie outside the map, so a count in a box alone is marked (box). A row whose
source has no place of its own (a file, a page, a table) is not in the table. The maps a row is asked for are the ones its state
or its `covers` reaches, as coverage_matrix.py counts them; a national row is asked for all.

places.csv, a line a row: id, on (the maps with something of it: "la 120; w_nc 3 (box); jackson some" where how many
was not written down), none (the maps where every layer of it was read or counted and has nothing), unknown (maps not
looked at), by (the readers), day (the latest), whole (yes: a reader read every layer of it on every map)

    .venv/bin/python audit/scripts/inventory_places.py [--data ROOT] [--store DB] [--cache FOLDER] [--out CSV]
Reads the readers' files (the Mac's data folder and the drive); asks no server.
"""
import argparse, collections, csv, glob, gzip, json, os, re, sqlite3, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inventory_settle as settle
import inventory_readers as readers
from inventory_settle import ROOT, norm, split_layer

OUT = f"{ROOT}/audit/inventory/places.csv"
GEOM = re.compile(rb'"geometry": ?(\{[^{}]*\}|null)')
XY = re.compile(rb'(?:\[|"x": ?)(-?\d[\d.eE+-]*), ?(?:"y": ?)?(-?\d[\d.eE+-]*)')
STEP = 1 << 24


def texts(raw):
    """The unpacked text of a gzip stream, piece by piece, never whole: one layer's lines are 450 MB packed."""
    z = zlib.decompressobj(31)
    for i in range(0, len(raw), STEP):
        yield z.decompress(raw[i:i + STEP])
    yield z.flush()


def geometries(raw):
    """Each feature's geometry, as text."""
    rest = b""
    for t in texts(raw):
        rest += t
        end = 0
        for m in GEOM.finditer(rest):
            end = m.end()
            if m[1] != b"null":
                yield m[1]
        rest = rest[end:]


def inside(raw, outl):
    """{map: True where some feature of the layer lies on or in the map's outline}. Stops once every map has one."""
    import numpy as np, shapely
    left, got = dict(outl), {a: False for a in outl}
    at = {a: (g.bounds, g.representative_point()) for a, g in outl.items()}
    for t in geometries(raw):
        p = np.array(XY.findall(t), dtype="S32").astype(float)
        if not len(p):
            continue
        lo, hi = p.min(0), p.max(0)
        for a in list(left):
            (w, s, e, n), mid = at[a]
            if lo[0] > e or hi[0] < w or lo[1] > n or hi[1] < s:
                continue
            some = p[::max(1, len(p) // 2000)]
            on = bool(shapely.contains_xy(left[a], some[:, 0], some[:, 1]).any())
            if not on and len(p) > 1:                         # a line across it or an area round it, with no corner inside
                try:
                    on = bool(shapely.from_geojson(t).intersects(left[a]))
                except (shapely.errors.ShapelyError, ValueError):
                    on = lo[0] <= mid.x <= hi[0] and lo[1] <= mid.y <= hi[1]
            if on:
                got[a] = True
                del left[a]
        if not left:
            break
    return got


class Places:
    """What the kept files say of each layer: at[(service, layer)][map] = True (something inside) or False (nothing)."""

    def __init__(self, d, outl, store, cache=""):
        self.d, self.outl, self.at, self.cache = d, outl, collections.defaultdict(dict), cache
        self.tables = set()                                   # units kept whole that have no place: a table's rows are on no map
        self.leaves = {norm(v): i for v, l in d.services.items() if (i := {x[0] for x in settle.leaves(l)})}
        self.kept = {}
        if cache and os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                self.kept = json.load(f)
        self.stored()
        self.store(store)
        self.species()
        self.save()

    def save(self):
        if self.cache:
            with open(self.cache + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.kept, f)
            os.replace(self.cache + ".tmp", self.cache)

    def add(self, unit, a, on):
        self.at[unit][a] = self.at[unit].get(a, False) or on

    def stored(self):
        """11g_stored.py: a reach with something of the layer lies on the map. Where no reach has, its own file says."""
        import pyogrio, shapely
        for rid, regs in self.d.reg.items():
            for r in regs:
                if settle.is_kind(r) == "file":
                    continue
                svc, lid = split_layer(r["url"] + (f"/{r['layer']}" if r["layer"] else ""))
                units = [(norm(svc), lid)]
                if not lid and settle.is_kind(r) == "layers":
                    units = [(norm(svc), i) for i, _n, _t in settle.leaves(self.d.services.get(svc) or {})]
                for a, ln in self.d.man.get(r["key"], {}).items():
                    n, touched = int(float(ln["features"] or 0)), int(float(ln.get("reaches_touched") or 0))
                    if a not in self.outl or not n or ln["note"].startswith(settle.NOT_READ):
                        continue                                 # (nothing came: only the server's own count says there is none)
                    on = touched > 0 or n > 0 and settle.is_kind(r) != "layers"
                    if n and not on:
                        p = f"{self.d.root}/output/{a}/context/stored/{r['key']}.gpkg"
                        if not os.path.exists(p):
                            continue
                        k = f"{p} {os.path.getsize(p)}"
                        if k not in self.kept:
                            g = shapely.from_wkb(pyogrio.raw.read(p, columns=[])[2])
                            crs = pyogrio.read_info(p)["crs"]
                            if crs and "4326" not in crs:
                                import geopandas as gpd
                                g = gpd.GeoSeries(g, crs=crs).to_crs(4326).values
                            self.kept[k] = bool(shapely.intersects(g, self.outl[a]).any())
                        on = self.kept[k]
                    for u in units:
                        if len(units) == 1 or not on:             # a service's layers in one file: which one it was is not said
                            self.add(u, a, on)
                    if len(units) != 1 and on:
                        self.at["service", norm(svc)][a] = True

    def store(self, path):
        if not (path and os.path.exists(path)):
            return
        c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        todo = c.execute("select url, area, n, length(data) from item where area <> '' and n > 0").fetchall()
        plain = collections.defaultdict(list)
        for i, (url, a, n, size) in enumerate(todo):
            if a not in self.outl:
                continue
            k = f"{url} {a} {n} {size}"
            if k not in self.kept:
                raw = c.execute("select data from item where url = ? and area = ?", (url, a)).fetchone()[0]
                self.kept[k] = inside(raw, {a: self.outl[a]})[a]
            svc, lid = split_layer(url)
            if not self.kept[k] and f"{k} drawn" not in self.kept:      # (sent without their places: in the box is all that is known)
                raw = c.execute("select data from item where url = ? and area = ?", (url, a)).fetchone()[0]
                self.kept[f"{k} drawn"] = next(geometries(raw), None) is not None
            if self.kept[k] or self.kept[f"{k} drawn"]:
                self.add((norm(svc), lid), a, self.kept[k])
            else:
                plain[norm(svc), lid].append(n)
            if i % 200 == 0:
                print(f"  store {i:,} of {len(todo):,}", flush=True)
                self.save()
        kinds = {(norm(v), x[0]): x[2] for v, l in self.d.services.items() for x in settle.leaves(l)}
        for u, ns in plain.items():                               # a table asked for a box sends all its rows, whatever the box
            if "table" in str(kinds.get(u, "")).lower() or len(ns) > 1 and len(set(ns)) == 1:
                self.tables.add(u)
        for url, n, size in c.execute("select url, n, length(data) from item where area = '' and n > 0").fetchall():
            svc, lid = split_layer(url)
            if not lid:
                continue
            k = f"{url} table {n} {size}"
            if k not in self.kept:
                raw = c.execute("select data from item where url = ? and area = ''", (url,)).fetchone()[0]
                self.kept[k] = next(geometries(raw), None) is None
            if self.kept[k]:
                self.tables.add((norm(svc), lid))
        c.close()

    def species(self):
        root = f"{readers.DRIVE}/species-collect"
        for p in sorted(glob.glob(f"{root}/*/*/**/*.geojsonl.gz", recursive=True)):
            k = f"{os.path.relpath(p, root)} {os.path.getsize(p)}"
            if k not in self.kept:
                with open(p, "rb") as f:
                    raw = f.read()
                try:
                    url = json.loads(gzip.open(p, "rt", encoding="utf-8").readline()).get("url", "")
                except (OSError, ValueError, EOFError):
                    url = ""
                self.kept[k] = dict(url=url, at=inside(raw, self.outl) if url else {})
            u = self.kept[k]
            svc, lid = split_layer(u["url"])
            for a, on in u["at"].items():
                if on:                                                # (it asked the maps of one state only: no here is no word)
                    self.add((norm(svc), lid), a, True)


def of_row(d, pl, row, maps):
    """({map: (features, how)}, readers, latest day) of a row: how is "" (inside the map), "box" (a count in its box alone),
    or None where nothing of it was read there; a map with no word is left out. None where the row has no layer with a place."""
    pf = settle.Proof()
    settle.stored_proof(d, row["id"], maps, pf)
    settle.store_proof(d, row["id"], maps, pf)
    own = [u for u in pf.units if pf.units[u]]
    units, _why = settle.wanted(d, row, pf)
    units = list(dict.fromkeys([*own, *(units or [])]))
    units = [u for u in units if pf.kind.get(u, "layers") != "file" and (u[1] or u[0].endswith("imageserver") or pf.kind.get(u) in ("tiles", "colours", "image"))]
    units = [u for u in units if u not in pl.tables]
    if not units:
        return None
    # a service read as one: its layers' features came as one number, and where it is only known that some lie on the map
    full = {s for s in {u[0] for u in units} if s in pl.leaves and pl.leaves[s] <= {u[1] for u in units if u[0] == s}}
    out, by, days, whole = {}, set(), set(), True
    for a in maps:
        n, how, blank, heard, shared = 0, None, True, False, {}
        for u in units:
            got = pf.units.get(u, {}).get(a)
            best = got if got is not None and got.state in ("read", "empty") else None
            for x, who in d.ix.get(u, a, row["state"]):
                if x.state in ("read", "empty") and (best is None or x.n > best.n) and who != "species_collect.py":
                    best = x
                    by.add(who)
            if got is not None and best is got:
                by |= pf.by[u]
            whole &= best is not None
            on = pl.at.get(u, {}).get(a)
            said = d.unit_counts.get(u, {})
            c = said[d.box(a)][1].get("n") if d.box(a) in said else 0 if said.get("*", ("", {}))[1].get("n") == 0 else None
            if c is None and got is not None and got.state == "none" and any(x.state == "read" for x in pf.units[u].values()):
                c = 0                                            # it sends its features on another map: none here is none
            if best is None and on is None and c is None:
                blank = False
                continue
            heard = True
            if best is not None:
                days.add(best.day)
            m = max(best.n if best is not None else 0, 0 if best is not None else c or 0)
            if best is not None and best.of and not best.n and on is not False:
                shared[u[0]] = best.of
                there = "" if u[0] in full and pl.at.get(("service", u[0]), {}).get(a) else "box"
                how = there if how is None else how and there
            if on:
                n, how = n + m, ""
                if best is None:
                    by.add("species_collect.py")
            elif m and on is None:
                n, how = n + m, how or "box" if how is None else how
            if best is None and c is not None:
                by.add("inventory_ask.py")
        if how is not None:
            out[a] = (n + sum(shared.values()) if set(shared) <= full else n, how)
        elif heard and blank:
            out[a] = (0, None)
    return out, by, max(days, default=""), whole


def say(got, maps):
    on = "; ".join(f"{a} " + (f"{n:,}" if n else "some") + (" (box)" if how else "") for a, (n, how) in got.items() if how is not None)
    return on, " ".join(a for a, (_n, how) in got.items() if how is None), " ".join(a for a in maps if a not in got)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.environ.get("AUDIT_BUILD_ROOT", ROOT))
    ap.add_argument("--store", default=settle.STORE)
    ap.add_argument("--cache", default="")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    import coverage_matrix as cm
    cm.new_areas()
    names = list(cm.NAMES)
    outl, cells = cm.cell_index(names)
    idx = cm.cover_index(cells)
    if a.cache:
        os.makedirs(a.cache, exist_ok=True)
    d = settle.Data(a.data, a.store, heads=f"{a.cache}/species_heads.json" if a.cache else None)
    pl = Places(d, {k: v for k, v in outl.items() if k in names}, a.store, f"{a.cache}/places.json" if a.cache else "")
    with open(cm.INVENTORY, newline="", encoding="utf-8") as fh:
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]
    out = []
    for r in rows:
        r["_states"], r["_maps"] = cm._covers(r, set(names))
        maps = names if r["state"] == "US" else sorted(cm.covering_maps(dict(r, _maps=None), idx))
        if not maps:
            continue
        got = of_row(d, pl, r, maps)
        if not got or not got[0]:
            continue
        on, none, unknown = say(got[0], maps)
        out.append(dict(id=r["id"], on=on, none=none, unknown=unknown, by=" ".join(sorted(got[1])), day=got[2], whole="yes" if got[3] else ""))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["id", "on", "none", "unknown", "by", "day", "whole"])
        w.writeheader()
        w.writerows(out)
    print(f"{len(out):,} rows with a place -> {a.out}")


if __name__ == "__main__":
    main()
