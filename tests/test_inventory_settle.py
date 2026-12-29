"""inventory_settle.py: a row is read only where the readers' own records say so, for all it names, on all its maps.

    .venv/bin/python tests/test_inventory_settle.py
"""
import csv, gzip, json, os, sqlite3, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
import inventory_ask as ask, inventory_readers as R, inventory_settle as S
from inventory_readers import Unit, norm, split_layer

A = "https://gis.example.gov/arcgis/rest/services"
MAPS = ["m1", "m2"]
S.Data.box = lambda self, a: f"box-{a}"
S.readers.DRIVE = "/nowhere"


def table(p, cols, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def answers(folder, kind, **said):
    ask.save(kind, {q: dict(q=q, day="2026-12-25", **a) for q, a in said.items()}, folder)


def data(d, reg=(), man=(), res=(), sources=(), files=(), pending=(), **said):
    """A project folder with only these records in it."""
    table(f"{d}/data/stored_layers.csv", ["key", "id", "kind", "states", "url", "layer", "how", "where", "note"], reg)
    table(f"{d}/data/store_sources.csv", ["id", "url", "states"], sources)
    for m in MAPS:
        table(f"{d}/output/{m}/stored_manifest.csv", ["area", "key", "features", "layers", "read", "note"], [r for r in man if r[0] == m])
    table(f"{d}/ans/files.csv", ["id", "verdict", "why", "address", "day"], files)
    db = f"{d}/store.sqlite"
    if os.path.exists(db):
        os.remove(db)
    c = sqlite3.connect(db)
    c.execute("create table result(id, inv_row, area, layer, outcome, n, note, day)")
    c.executemany("insert into result values(?,?,?,?,?,?,?,?)", res)
    c.commit()
    c.close()
    for kind in ask.FILES:
        answers(f"{d}/ans", kind, **said.get(kind, {}))
    S.readers.species.__defaults__ = (None,)
    old = S.readers.index
    S.readers.index = lambda root, repo, store, cache=None: old(root, repo, store, drive="/nowhere")
    try:
        return S.Data(d, db, f"{d}/ans", pending, repo=d)
    finally:
        S.readers.index = old


def row(i="XX-1", url=f"{A}/Rivers/MapServer/3", product="Rivers", evidence="", state="XX"):
    return dict(id=i, state=state, url=url, product=product, evidence=evidence)


def reg(key, i, url, layer="", how="", note=""):
    return [key, i, "land", "XX", url, layer, how, "", note]


def line_of(m, n, note="", key="k1", layers="", day="2026-12-20"):
    """A line of a map's stored_manifest.csv."""
    return [m, key, str(n), layers, day, note]


LISTING = {f"{A}/Rivers/MapServer": dict(layers=[[0, "All", "Group Layer", True], [3, "Rivers", "Feature Layer", False],
                                                 [4, "Lakes", "Feature Layer", False]], tables=[])}


def main():
    # ---- one manifest line, layer by layer
    lays = [("3", "Rivers", "Feature Layer"), ("4", "Lakes", "Feature Layer"), ("5", "Relief", "Raster Layer")]
    u = S.line_units(dict(features="7", layers="Rivers", read="2026-12-20",
                          note="layer Lakes: no feature inside the study area; layer Relief: not a feature layer (Raster Layer)"), "layers", lays)
    assert (u["3"].state, u["4"].state, u["5"].state) == ("read", "none", "not"), u
    assert S.line_units(dict(features="0", read="d", note="not read (HTTP 500)"), "layers", None)[""].state == "not"
    assert S.line_units(dict(features="2000", read="d", note="layer Rivers: kept to its first 2,000 features"), "layers", None)[""].state == "not"
    assert S.line_units(dict(features="0", read="d", note=""), "layers", None)[""].state == "none"
    assert S.line_units(dict(features="12", read="d", note=""), "tiles", None)[""].state == "read"

    # ---- the addresses a row names
    got, items = S.addresses(f"{A}/Rivers/MapServer/3, /4 and https://www.arcgis.com/home/item.html?id=" + "ab" * 16)
    assert got == [(f"{A}/Rivers/MapServer", "3"), (f"{A}/Rivers/MapServer", "4")] and items == ["ab" * 16], (got, items)
    assert norm("https://WWW.X.gov/a/") == "x.gov/a" and split_layer(f"{A}/R/MapServer/12?f=json") == (f"{A}/R/MapServer", "12")

    with tempfile.TemporaryDirectory() as d:
        L3, L4 = f"{A}/Rivers/MapServer/3", f"{A}/Rivers/MapServer/4"
        one = [reg("k1", "XX-1", f"{A}/Rivers/MapServer", "3")]
        line = line_of
        say = lambda dat, r=None, maps=MAPS: S.judge(dat, r or row(), maps)

        # read on both maps; on one of the two only; an error on one
        v, t, _ = say(data(d, one, [line("m1", 5), line("m2", 0)], services=LISTING))
        assert v == "read" and "m1 5, m2 0" in t and "k1" in t, (v, t)
        v, t, _ = say(data(d, one, [line("m1", 5)], services=LISTING))
        assert v == "partial" and "m2" in t, (v, t)
        v, t, _ = say(data(d, one, [line("m1", 5), line("m2", 0, "not read (HTTP 500)")], services=LISTING))
        assert v == "partial" and "HTTP 500" in t, (v, t)

        # no feature on any map: the server is asked; its own 0 is a reading, its own count of some is a layer without shapes
        nil = [line("m1", 0), line("m2", 0)]
        v, t, pf = say(data(d, one, nil, services=LISTING))
        assert v == "unknown" and pf.ask == [("counts", f"{L3} box-m1"), ("counts", f"{L3} box-m2")], (v, t, pf.ask)
        v, t, _ = say(data(d, one, nil, services=LISTING, counts={f"{L3} box-m1": dict(n=0), f"{L3} box-m2": dict(n=0)}))
        assert v == "read" and "server's own count" in t, (v, t)
        v, t, _ = say(data(d, one, nil, services=LISTING, counts={f"{L3} box-m1": dict(n=9), f"{L3} box-m2": dict(n=0)}))
        assert v == "not" and "our reader lost them" in t, (v, t)

        # a row that names the whole service: the layer that was not taken keeps it partial; so does a table
        whole = row(url=f"{A}/Rivers/MapServer")
        v, t, _ = say(data(d, one, [line("m1", 5), line("m2", 2)], services=LISTING), whole)
        assert v == "partial" and "Lakes" in t and "1 of 2" in t, (v, t)
        tab = {f"{A}/Rivers/MapServer": dict(layers=[[3, "Rivers", "Feature Layer", False]], tables=[[9, "Visits"]])}
        v, t, _ = say(data(d, [reg("k1", "XX-1", f"{A}/Rivers/MapServer")], [line("m1", 5, layers="Rivers"), line("m2", 2, layers="Rivers")], services=tab), whole)
        assert v == "partial" and "Visits (a table)" in t, (v, t)

        # ... and the layer another row's reading holds completes it, whatever reader made it
        v, t, _ = say(data(d, one, [line("m1", 5), line("m2", 2)], services=LISTING,
                           res=[("YY-9", "", m, L4, "read", 3, "", "2026-12-21") for m in MAPS]), whole)
        assert v == "read" and "store.py" in t and "another entry" in t, (v, t)
        v, t, _ = say(data(d, services=LISTING, res=[("YY-9", "", m, L3, "read", 3, "", "2026-12-21") for m in MAPS]))
        assert v == "read" and "read under another entry" in t, (v, t)
        v, t, _ = say(data(d, services=LISTING, res=[("YY-9", "", m, L3, "bulk", 0, "99999 features in the box", "2026-12-21") for m in MAPS]))
        assert v == "not" and "too large" in t, (v, t)

        # no reader took it, and its server counts nothing in any map's box: settled once the same question is known to find
        # its features elsewhere, or it holds none; features without a place answer 0 to every box; one map is not enough
        L48, zero = f"{L3} {S.LOWER48}", {f"{L3} box-m1": dict(n=0), f"{L3} box-m2": dict(n=0)}
        v, t, pf = say(data(d, services=LISTING, counts=zero))
        assert v == "unknown" and set(pf.ask) == {("counts", L48)}, (v, t, pf.ask)
        v, t, _ = say(data(d, services=LISTING, counts={**zero, L48: dict(n=70)}))
        assert v == "read" and "counts 0 features on each of m1 m2" in t and "finds 70 features" in t, (v, t)
        v, t, pf = say(data(d, services=LISTING, counts={**zero, L48: dict(n=0)}))
        assert v == "unknown" and set(pf.ask) == {("counts", f"{L3} *")}, (v, t, pf.ask)
        assert say(data(d, services=LISTING, counts={**zero, L48: dict(n=0), f"{L3} *": dict(n=0)}))[0] == "read"
        assert say(data(d, services=LISTING, counts={**zero, L48: dict(n=0), f"{L3} *": dict(n=8)}))[0] == "unknown"
        assert say(data(d, services=LISTING, counts={**zero, L48: dict(error="HTTP 500")}))[0] == "unknown"
        assert say(data(d, services=LISTING, counts={f"{L3} box-m1": dict(n=0), L48: dict(n=70)}))[0] == "unknown"
        assert say(data(d, services=LISTING, counts={**zero, L48: dict(n=70)}), whole)[0] == "unknown"          # Lakes is not known
        v, t, _ = say(data(d, one, [line("m1", 5), line("m2", 2)], services=LISTING,
                           counts={**{k.replace("/3 ", "/4 "): n for k, n in zero.items()}, f"{L4} {S.LOWER48}": dict(n=2)}), whole)
        assert v == "read" and "1 of its layers not taken by a reader" in t, (v, t)                             # it completes a row

        # Alaska's maps: its layers are looked for in Alaska, not in the lower 48; none in a box around the map's own is none
        # in it (a map asked before its first build, by the larger boxes of its config), never the other way round
        old, S.Data.box = S.Data.box, lambda self, a: "-151.5,60.0,-149.0,60.8"
        wide, small, ak = f"{L3} -152.0,59.6,-148.7,60.9", f"{L3} -151.0,60.2,-150.0,60.5", f"{L3} {S.ALASKA}"
        v, t, pf = say(data(d, services=LISTING, counts={wide: dict(n=0)}))
        assert v == "unknown" and set(pf.ask) == {("counts", ak)}, (v, t, pf.ask)
        v, t, _ = say(data(d, services=LISTING, counts={wide: dict(n=0), ak: dict(n=70)}))
        assert v == "read" and "finds 70 features in Alaska" in t and "lower 48" not in t, (v, t)
        assert say(data(d, services=LISTING, counts={small: dict(n=0), ak: dict(n=70)}))[0] == "unknown"
        assert say(data(d, services=LISTING, counts={wide: dict(n=5), ak: dict(n=70)}))[0] == "unknown"
        # ... a registered layer of a map not built yet: the server's word, not a reader's; one layer with features and no
        # line keeps the row from being called read in part
        v, t, _ = say(data(d, one, services=LISTING, counts={wide: dict(n=0), ak: dict(n=70)}))
        assert v == "read" and "server was asked" in t and "11g_stored" not in t, (v, t)
        wide4, ak4 = wide.replace("/3 ", "/4 "), ak.replace("/3 ", "/4 ")
        v, t, _ = say(data(d, [reg("k1", "XX-1", f"{A}/Rivers/MapServer")], services=LISTING,
                           counts={wide: dict(n=0), ak: dict(n=70), wide4: dict(n=9), ak4: dict(n=9)}), whole)
        assert v == "not" and "Lakes" in t, (v, t)
        S.Data.box = old

        # nothing read it: never settled
        v, t, _ = say(data(d, services=LISTING), row(evidence="read by the build, all good"))
        assert v == "unknown" and "no reader" in t, (v, t)

        # a re-read that is not finished: the older line is no proof
        with open(f"{d}/A.lst", "w") as f:
            f.write("m1 k1\n")
        os.utime(f"{d}/A.lst", (1766600000 + 31536000,) * 2)            # a day in December 2026
        v, t, _ = say(data(d, one, [line("m1", 5), line("m2", 5)], services=LISTING, pending=[f"{d}/A.lst"]))
        assert v == "partial" and "not finished" in t, (v, t)

        # an image service that is a stack: one slice is not the source
        img = f"{A}/Heat/ImageServer"
        im = [reg("t1", "XX-1", img, how="tiles")], [line(m, 40, key="t1") for m in MAPS]
        r = row(url=img)
        v, t, _ = say(data(d, *im, images={img: dict(bands=1, many=False)}), r)
        assert v == "read" and "reaches with a value" in t, (v, t)
        v, t, _ = say(data(d, *im, images={img: dict(bands=1, many=True, variables=[["heat", [["StdTime", 150]]]])}), r)
        assert v == "partial" and "first slice only" in t, (v, t)

        # a page looked at by hand is not the source, whatever the store says of its bytes
        pg = row(url="https://example.gov/trails")
        kept = [("XX-1", "", "", "https://example.gov/trails", "read", 108, "", "2026-12-21")]
        v, t, _ = say(data(d, res=kept, files=[["XX-1", "not", "a notice that the file is being made", "", "2026-12-25"]]), pg)
        assert v == "not", (v, t)
        v, t, _ = say(data(d, res=kept), pg)
        assert v == "unknown", (v, t)
        v, t, _ = say(data(d, res=kept, files=[["XX-1", "read", "the table itself", "", "2026-12-25"]]), pg)
        assert v == "read" and "108 bytes" in t, (v, t)

        # an open-data portal's page: the layer it leads to, or the file, and the files of the entry that were left
        page, at = "https://data.ca.gov/dataset/rivers", row(url="https://data.ca.gov/dataset/rivers")
        ten = [line("m1", 5), line("m2", 2)]
        v, t, pf = say(data(d, one, ten, services=LISTING), at)
        assert v == "unknown" and pf.ask[0] == ("portals", page), (v, t)
        v, t, _ = say(data(d, one, ten, services=LISTING, portals={page: dict(title="Rivers", own=False, links=[
            ["GeoService", f"{A}/Rivers/MapServer"], ["CSV", "https://hub.example.gov/api/download/v1/items/" + "ab" * 16 + "/csv?layers=3"]])}), at)
        assert v == "read", (v, t)
        z = "https://files.example.gov/a/rivers.zip"
        f1, m1 = [reg("k1", "XX-1", z, how="file")], ten
        v, t, _ = say(data(d, f1, m1, portals={page: dict(title="Rivers", own=False, links=[["zip", z], ["old", "https://files.example.gov/a/lakes_1990.zip"]])}), at)
        assert v == "partial" and "old" in t, (v, t)
        v, t, _ = say(data(d, f1, m1, portals={page: dict(title="Rivers", own=False, links=[["zip", z], ["csv", z.replace("zip", "csv")]])}), at)
        assert v == "read", (v, t)
        v, t, _ = say(data(d, f1, m1, portals={page: dict(title="Rivers", own=False, links=[["x", "https://files.example.gov/a/other.zip"]])}), at)
        assert v == "unknown", (v, t)

        # a page of an open-data hub without a service link: the item it stands for, and its layer
        hub = dict(title="Rivers", own=False, links=[["Explore", "https://data.example.gov/datasets/" + "ab" * 16 + "_3"]])
        v, t, pf = say(data(d, one, ten, services=LISTING, portals={page: hub}), at)
        assert v == "unknown" and ("items", "ab" * 16) in pf.ask, (v, t, pf.ask)
        v, t, _ = say(data(d, one, ten, services=LISTING, portals={page: hub}, items={"ab" * 16: dict(title="Rivers", type="Feature Service", url=f"{A}/Rivers/MapServer")}), at)
        assert v == "read", (v, t)

        # an entry that names more than its address: read, but not all of it
        v, t, _ = say(data(d, one, ten, services=LISTING, files=[["XX-1", "more", "the lakes were not read", "", "2026-12-25"]]), row())
        assert v == "partial" and "NOT THE WHOLE ENTRY: the lakes were not read" in t and "m1 5" in t, (v, t)

    # ---- files and tables that readers without row ids read, by their address
    with tempfile.TemporaryDirectory() as d:
        t0 = f"{d}/data/raw/m1/_shared/tables"
        table(f"{d}/data/agency_inventory.csv", ["id"], [["XX-0"], ["XX-1"]])
        table(f"{d}/scripts/table_sources.csv", ["row", "slug", "url"], [["1", "report", "https://x.gov/pub/1.pdf"]])
        table(f"{t0}/sources.csv", ["row", "slug", "fetched", "status", "terms_hint", "bytes", "tables"], [["1", "report", "2026-12-17", "read", "", "900", "3"]])
        table(f"{t0}/raw/1.pdf", ["x"], [])
        docs = row(url="https://x.gov/pub/1")
        v, t, _ = say(data(d), docs)
        assert v == "partial" and "900 bytes kept whole by tables.py" in t and "m2" in t, (v, t)        # one map's folder only
        sv, view = f"{d}/data/raw/_national/survey_files", "https://data.wa.gov/resource/aaaa-bbbb.json"
        os.makedirs(sv)
        with open(f"{d}/data/survey_sources.json", "w") as f:
            json.dump([dict(key="counts", type="socrata", file_url=view)], f)
        for n, want in ((640, "read"), (1000, "not")):                         # 1,000 rows: the server's first page, not the table
            with open(f"{sv}/counts.json", "w") as f:
                json.dump([dict(a=1)] * n, f)
            v, t, _ = say(data(d), row("XX-5", url=view))
            assert v == want and (n == 640 or "first 1,000 rows" in t), (v, t)
        assert R.page_key("https://data.wa.gov/d/aaaa-bbbb") == R.page_key(view) != R.page_key("https://data.wa.gov/d/aaaa-cccc")
        assert R.page_key("https://x.gov/a?id=1&f=json") != R.page_key("https://x.gov/a?id=2")

    # ---- rasters read as files, a service's tables, ERDDAP stations (2026-12-28): the manifest proves them, files.csv says
    #      that what was read is the row's own source
    for how, note, n, want in (("raster", "", 9, "read"), ("raster", "", 0, "empty"), ("raster", "1 of 12 rasters not read (a: OSError)", 9, "not"),
                               ("raster", "only the first band of 4", 9, "not"), ("raster", "one value, 0, on 95 of 96 points", 96, "not"),
                               ("raster", "not read (FetchError: x)", 0, "not"), ("raster", "no value inside the study area", 0, "empty"),
                               ("table", "", 5, "read"), ("table", "no record inside the study area", 0, "empty"),
                               ("table", "table without coordinates kept whole: 87 rows x 5 columns (Year)", 0, "read"),
                               ("table", "48 of its 48 records without a usable place kept as a table; no record inside the study area", 0, "read"),
                               ("table", "20,000 of its 48,000 records without a usable place kept as a table; ", 9, "not"),
                               ("table", "kept to its first 400,000 records of 1,042,002; ", 400000, "not"), ("table", "not read (FetchError: x)", 0, "not"),
                               ("ogc", "", 7, "read"), ("ogc", "kept to its first 400,000 records; ", 400000, "not"), ("ogc", "3 records without a place left out; ", 7, "not"),
                               ("erddap", "monthly means of 2 stations, 40 values", 2, "read"), ("erddap", "1 stations not read (a X); monthly", 2, "not")):
        got = S.line_units(dict(features=str(n), layers="", read="2026-12-20", note=note), how, None)[""]
        assert got.state == want, (how, note, got)
    with tempfile.TemporaryDirectory() as d:
        z = "https://x.gov/data/swe.zip"
        looked = [["XX-1", "read", "the archive its page links", "", "2026-12-28"]]
        rr = [["k1", "XX-1", "snow", "XX", z, r"swe_\d+", "raster", "", ""]]
        two = [line_of("m1", 9), line_of("m2", 8)]
        page = row(url="https://portal.x.gov/snow")
        v, t, _ = say(data(d, rr, two, files=looked), page)
        assert v == "read" and "reaches with a value" in t, (v, t)
        assert say(data(d, rr, two), page)[0] == "unknown"                                  # nobody said the file is the page's
        v, t, _ = say(data(d, rr, two[:1], files=looked), page)
        assert v == "partial" and "m2" in t, (v, t)                                         # one map's only
        v, t, _ = say(data(d, rr, [two[0], line_of("m2", 8, "one value, 0, on 8 of 8 points")], files=looked), page)
        assert v == "partial" and "one value, 0" in t, (v, t)
        # files store.py keeps, judged whole: one it was never asked for, or that didn't come, keeps the row open
        two_src = [["XX-1", "https://x.gov/map.csv", "XX"], ["XX-1#2", "https://x.gov/report.pdf", "XX"]]
        kept = lambda i, u, how="read": [i, "", "", u, how, 90 if how == "read" else 0, "" if how == "read" else "timed out", "2026-12-20"]
        whole = [["XX-1", "read", "the map and its report", "", "2026-12-28"]]
        r1, r2 = kept("XX-1", "https://x.gov/map.csv"), kept("XX-1#2", "https://x.gov/report.pdf")
        assert say(data(d, res=[r1, r2], sources=two_src, files=whole), page)[0] == "read"
        v, t, _ = say(data(d, res=[r1], sources=two_src, files=whole), page)
        assert v == "partial" and "no result for XX-1#2" in t, (v, t)
        assert say(data(d, res=[r1, kept("XX-1#2", "https://x.gov/report.pdf", "failed")], sources=two_src, files=whole), page)[0] == "partial"
        assert say(data(d, sources=two_src, files=whole), page)[0] == "not"
        # a service's table, read as a table: the unit its service lists
        svc = f"{A}/Rivers/MapServer"
        lst = {svc: dict(layers=[[3, "Rivers", "Feature Layer", False]], tables=[[7, "Species"]])}
        both = [reg("k1", "XX-1", svc), reg("k2", "XX-1", svc, "7", "table")]
        man = [line_of(m, 4, layers="Rivers") for m in MAPS]
        v, t, _ = say(data(d, both[:1], man, services=lst), row(url=svc))
        assert v == "partial" and "Species" in t, (v, t)
        v, t, _ = say(data(d, both, man + [line_of(m, 12, key="k2") for m in MAPS], services=lst), row(url=svc))
        assert v == "read", (v, t)
    # ---- copies.csv: the row's source under its reader's own name for it, in a map's own files
    with tempfile.TemporaryDirectory() as d:
        def copies(*lines):
            table(f"{d}/ans/copies.csv", ["id", "where", "only", "name", "rest", "by"], [["XX-1", *x] for x in lines])
            return say(data(d))[:2]

        def kept(m, name, what, x):
            os.makedirs(f"{d}/data/raw/{m}/_shared/netcache", exist_ok=True)
            with gzip.open(f"{d}/data/raw/{m}/_shared/netcache/{name}.json.gz", "wt") as f:
                json.dump(dict(fetched="2026-12-20T10:00:00", what=what, data=x), f)
        plan = ["plans", "year=2026", "State stocking schedule", "", ""]
        for m, src in zip(MAPS, ("State stocking schedule", "Another list")):
            table(f"{d}/output/{m}/context/stock_plans.csv", ["source", "year", "program"], [[src, "2026", ""], [src, "2025", ""]])
        v, t = copies(plan)
        assert v == "partial" and "rows m1 1" in t and "on m2" in t, (v, t)                         # not in m2's table
        table(f"{d}/output/m2/context/stock_plans.csv", ["source", "year", "program"], [["State stocking schedule", "2026", ""]] * 4)
        v, t = copies(plan)
        assert v == "read" and "m1 1, m2 4" in t and "troutdata.py" in t, (v, t)
        v, t = copies(plan[:3] + ["the years before", ""])
        assert v == "partial" and "NOT READ: the years before" in t, (v, t)
        assert copies(["plans", "year=2024", "State stocking schedule", "", ""])[0] == "not"
        # the server's kept answer: an empty one is an answer; none kept is not
        ask_ = ["asked", "", "Rivers/3", "", "x.py"]
        kept("m1", "esri-1", "Rivers/3", [dict(type="Feature")] * 3)
        v, t = copies(ask_)
        assert v == "partial" and "m1 3" in t, (v, t)
        kept("m2", "esri-2", "Rivers/3", dict(type="FeatureCollection", features=[]))
        v, t = copies(ask_)
        assert v == "read" and "m1 3, m2 0" in t and "by x.py" in t, (v, t)
        # a file with a header only is no proof; a reader's catalogue: read, asked with nothing there, wants a person
        for m, n, st in (("m1", 2, "read"), ("m2", 0, "no_overlap")):
            os.makedirs(f"{d}/data/raw/{m}/_shared", exist_ok=True)
            with gzip.open(f"{d}/data/raw/{m}/_shared/r.csv.gz", "wt") as f:
                f.write("a\n" + "1\n" * n)
            table(f"{d}/data/raw/{m}/_shared/cat.csv", ["slug", "status", "n_source", "n_area", "asof"], [["w", st, 9, n, "2026-12-20"], ["p", "needs_user", "", "", ""]])
        v, t = copies(["file", "", "data/raw/{map}/_shared/r.csv.gz", "", "x.py"])
        assert v == "partial" and "m1 2" in t and "on m2" in t, (v, t)
        assert copies(["catalogue", "", "cat.csv#w", "", "x.py"])[0] == "read" and copies(["catalogue", "", "cat.csv#p", "", "x.py"])[0] == "not"
        # a layer of the registry beside a reader's own file: its line of the manifest
        def with_reg(*lines, man):
            table(f"{d}/ans/copies.csv", ["id", "where", "only", "name", "rest", "by"], [["XX-1", *x] for x in lines])
            return say(data(d, [["k9", "XX-1", "flow", "XX", "https://x.gov/c/visits", "", "ogc", "", ""]], man))[:2]
        k9 = ["stored", "", "k9", "", "11g_stored.py"]
        v, t = with_reg(k9, man=[line_of("m1", 7, key="k9"), line_of("m2", 0, "no feature inside the study area", key="k9")])
        assert v == "read" and "m1 7, m2 0" in t, (v, t)
        assert with_reg(k9, man=[line_of("m1", 7, key="k9"), line_of("m2", 0, "not read (FetchError: x)", key="k9")])[0] == "partial"
        # `only` on a file: the records of one source, where a step merges several into one
        import geopandas as gpd
        from shapely.geometry import Point
        for m, srcs in (("m1", ["ADF&G", "ADF&G", "OSM"]), ("m2", ["OSM"])):
            gpd.GeoDataFrame(dict(src=srcs), geometry=[Point(0, i) for i in range(len(srcs))], crs=4326).to_file(f"{d}/data/raw/{m}/_shared/falls.gpkg", driver="GPKG")
        v, t = copies(["file", "src=ADF&G", "data/raw/{map}/_shared/falls.gpkg", "", "02f_known_falls.py"])
        assert v == "partial" and "m1 2" in t and "on m2" in t, (v, t)
        assert copies(["file", "src=OSM", "data/raw/{map}/_shared/falls.gpkg", "", "x.py"])[0] == "read"
        assert copies(["file", "src~S", "data/raw/{map}/_shared/falls.gpkg", "", "x.py"])[0] == "read"
        v, t = copies(["file", "src~DF&", "data/raw/{map}/_shared/falls.gpkg", "", "x.py"])
        assert v == "partial" and "m1 2" in t, (v, t)
        assert copies(["file", "nothing=OSM", "data/raw/{map}/_shared/falls.gpkg", "", "x.py"])[0] == "not"
        import numpy as np, rasterio
        for m, tag in (("m1", "NLCD_2016"), ("m2", "NLCD_2011")):          # a raster: the cells with a value, by its own tag
            with rasterio.open(f"{d}/data/raw/{m}/_shared/c.tif", "w", driver="GTiff", width=3, height=2, count=1, dtype="uint8", nodata=255, crs="EPSG:3338") as r_:
                r_.write(np.array([[[1, 2, 255], [0, 5, 6]]], "uint8"))
                r_.update_tags(layer=tag)
        v, t = copies(["file", "layer=NLCD_2016", "data/raw/{map}/_shared/c.tif", "", "11_context.py"])
        assert v == "partial" and "m1 5" in t and "on m2" in t, (v, t)
        # a lidar survey: the reaches measured on it, not the ones it was only picked for
        for m, n in (("m1", 120), ("m2", 0)):
            os.makedirs(f"{d}/data/derived/{m}/_shared", exist_ok=True)
            with gzip.open(f"{d}/data/derived/{m}/_shared/bed_steps.csv.gz", "wt") as f:
                f.write(f"key,sv,steps,lidar_m\na,ST_One_1_D23,[],{n}\nb,ST_One_2_D23,[],0\nc,Other,[],50\n")
        v, t = copies(["lidar", "", "ST_One_?_D23", "", "05f_falls.py"])
        assert v == "partial" and "m1 1" in t and "on m2" in t, (v, t)
        # benthic.py's files on the drive: one organisation's rows of them; the insect specimens' box that holds a map
        S.readers.DRIVE, boxes = f"{d}/drive", S.readers.boxes
        S.readers.boxes = lambda root: dict(m1=(-75, 40, -74, 41), m2=(-85, 35, -84, 36))
        try:
            for m, orgs in (("m1", ["A", "A", "B"]), ("m2", ["B"])):
                table(f"{d}/drive/downloads/benthic/{m}/wqp_result_1.csv", ["OrganizationIdentifier", "x"], [[o, 1] for o in orgs])
            v, t = copies(["drive", "OrganizationIdentifier=A", "{map}/wqp_result_*.csv", "", "benthic.py"])
            assert v == "partial" and "m1 2" in t and "on m2" in t, (v, t)
            v, t = copies(["drive", "", "{map}/wqp_result_*.csv", "", "benthic.py"])
            assert v == "read" and "m1 3, m2 1" in t, (v, t)
            os.makedirs(f"{d}/drive/downloads/benthic/_files/gbif")
            with open(f"{d}/drive/downloads/benthic/_files/gbif/box_-76_39_-73_42.json", "w") as f:
                json.dump([[1, 2, 3, 4, 5, 6, "key-1", 8]] * 3, f)
            v, t = copies(["gbif", "", "key-1", "", "benthic_files.py"])
            assert v == "partial" and "m1 3" in t and "on m2" in t, (v, t)                          # no box holds m2
        finally:
            S.readers.DRIVE, S.readers.boxes = "/nowhere", boxes

    # ---- a portal's page that leads to a station of an ERDDAP server: read only when it lies outside every map's box
    class Places:
        base = "https://erddap.maracoos.org/erddap"
        portals = {"https://catalog.data.gov/dataset/buoy": dict(links=[["csv", base + "/tabledap/OUT_1.csv"], ["", "https://a.gov/readme"]]),
                   "https://catalog.data.gov/dataset/both": dict(links=[["csv", base + "/tabledap/OUT_1.csv"], ["csv", base + "/tabledap/IN_1.csv"]]),
                   "https://catalog.data.gov/dataset/gone": dict(links=[["csv", base + "/tabledap/GONE.csv"]]),
                   "https://catalog.data.gov/dataset/page": dict(links=[["", "https://a.gov/readme"]])}
        erddap = {base: {"": "2026-12-25", "OUT_1": [-70.0, 40.0, -70.0, 40.0], "IN_1": [-76.5, 39.5, -76.5, 39.5]}}

        def box(self, area):
            return dict(m1="-77,39,-76,40", m2="-80,39,-79,40")[area]
    pl = Places()

    def at(name, *maps):
        return S.stations(pl, dict(url="https://catalog.data.gov/dataset/" + name), list(maps))
    assert at("buoy", "m1", "m2")[0] == "read" and "outside the box of each of m1 m2" in at("buoy", "m1", "m2")[1]
    assert at("both", "m2")[0] == "read" and at("both", "m1", "m2")[0] == "unknown", "one set inside one map's box"
    assert at("gone", "m1")[0] == "unknown" and at("page", "m1") is None
    pl.erddap = {}
    assert at("buoy", "m1")[0] == "unknown" and at("buoy", "m1")[2] == ("erddap", Places.base), "a server not asked yet is a question"

    # ---- the questions: answered once, errors kept, a dead host left after four failures in a row
    with tempfile.TemporaryDirectory() as d:
        seen = []

        def fake(q):
            seen.append(q)
            if "dead" in q:
                raise ConnectionError("no")
            if "busy" in q:
                raise ValueError("HTTP 429")
            if "bad" in q:
                raise ValueError("the server's error")
            return dict(n=1)
        qs = ["https://a.gov/1", "https://a.gov/bad"] + [f"https://dead.gov/{i}" for i in range(9)]
        kept = ask.run("counts", qs, folder=d, ask=fake)
        assert kept["https://a.gov/1"]["n"] == 1 and "error" in kept["https://a.gov/bad"], kept
        assert sum("dead" in q for q in seen) == 4 and "https://dead.gov/8" not in kept, seen
        n = len(seen)
        ask.run("counts", qs[:2], folder=d, ask=fake)
        assert len(seen) == n, "asked again"
        ask.run("counts", qs[:2], again=True, folder=d, ask=fake)
        assert len(seen) == n + 1, "only the one with an error"
        kept = ask.run("counts", [f"https://busy.gov/{i}" for i in range(9)], folder=d, ask=fake)
        assert sum("busy" in q for q in seen) == 1 and not any("busy" in q for q in kept), "a host that says too many requests is left at once"
        # an access key in an address is neither kept nor used
        n = len(seen)
        ask.run("files", ["https://a.gov/f.csv?x=1&key=abcdef12345"], folder=d, ask=fake)
        assert len(seen) == n, "an address with an access key was asked"
        ask.save("portals", {"https://a.gov/p": dict(q="https://a.gov/p", links=[["csv", "https://b.org/1?key=abcdef12345&y=2"]])}, folder=d)
        with open(os.path.join(d, "portals.jsonl"), encoding="utf-8") as f:
            said = f.read()
        assert "abcdef" not in said and "?key=KEY-NOT-KEPT&y=2" in said, said
    print("inventory_settle: ok")


if __name__ == "__main__":
    main()
