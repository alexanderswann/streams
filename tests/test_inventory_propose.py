"""inventory_propose.py: what the failing rows still need read, and what the servers said of it.

    .venv/bin/python tests/test_inventory_propose.py
"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
import inventory_propose as P
from test_inventory_settle import A, LISTING, MAPS, data, line_of, reg, row

L3, L4 = f"{A}/Rivers/MapServer/3", f"{A}/Rivers/MapServer/4"


def lines(d, *rows, files=None):
    rows = [dict(r, kind="land", read_by_pipeline="no", status="open") for r in rows]
    asks, out, none = P.propose(d, rows, [(r, MAPS) for r in rows], files or {})
    return {k: sorted(v) for k, v in asks.items() if v}, out, none


def main():
    with tempfile.TemporaryDirectory() as d:
        whole = row(url=f"{A}/Rivers/MapServer")
        both = lambda layer, a, b: {f"{layer} box-m1": a, f"{layer} box-m2": b}

        # a layer that was read on both maps is not proposed; the other is, once its features are counted in both boxes
        one = [reg("k1", "XX-1", f"{A}/Rivers/MapServer", "3")]
        man = [line_of("m1", 5), line_of("m2", 2)]
        asks, out, _ = lines(data(d, one, man, services=LISTING), whole)
        assert asks == dict(counts=[f"{L4} box-m1", f"{L4} box-m2"]) and [x["verdict"] for x in out] == ["not asked yet"], (asks, out)
        asks, (x,), _ = lines(data(d, one, man, services=LISTING, counts=both(L4, dict(n=9), dict(n=0))), whole)
        assert not asks and (x["verdict"], x["counts"], x["layer"], x["reader"], x["action"], x["key"]) == \
            ("read it", "m1 9", "4", "stored", "add", "xx_1_4"), x
        # none in any box; no answer is not the same as none
        _, (x,), _ = lines(data(d, one, man, services=LISTING, counts=both(L4, dict(n=0), dict(n=0))), whole)
        assert x["verdict"] == "empty", x
        _, (x,), _ = lines(data(d, one, man, services=LISTING, counts=both(L4, dict(n=0), dict(error="HTTP 500"))), whole)
        assert x["verdict"] == "no answer" and "1 of 2 counts failed" in x["why"], x

        # a reading that failed is to be made again, not added
        _, out, _ = lines(data(d, one, [line_of("m1", 5), line_of("m2", 0, "not read (HTTP 500)")], services=LISTING,
                               counts={f"{L3} box-m2": dict(n=4)}), row())
        assert [(x["action"], x["maps"], x["counts"], x["key"]) for x in out] == [("again", "m2", "m2 4", "k1")], out
        # a key is never used twice: one that is in the registry, or was given to another file of the entry, gets a number
        two = [reg("xx_1_4", "XX-9", f"{A}/Lakes/MapServer", "1")]
        _, (x,), _ = lines(data(d, two, services=LISTING, counts=both(L4, dict(n=9), dict(n=0))), row(url=L4))
        assert x["key"] == "xx_1_4_v2", x

        # a table has no box: its rows are counted, and it is the store's
        tab = {f"{A}/Rivers/MapServer": dict(layers=[], tables=[[9, "Visits"]])}
        asks, (x,), _ = lines(data(d, services=tab), whole)
        assert asks == dict(counts=[f"{A}/Rivers/MapServer/9 *"]) and x["reader"] == "store", (asks, x)

        # the same layer under two entries: the second says so
        _, out, _ = lines(data(d, services=LISTING, counts=both(L4, dict(n=9), dict(n=1))), row("XX-1", L4), row("XX-2", L4))
        assert [x["why"].startswith("the same as under XX-1") for x in out] == [False, True], out

        # a portal's page: its files, one of each; the first two are asked, the others listed; a link with an access key is
        # neither asked nor listed file by file, and nothing of the key is said
        page = "https://data.ca.gov/dataset/creeks"
        links = [["Creeks (CSV)", "https://f.gov/a/creeks.csv"], ["Creeks (JSON)", "https://f.gov/a/creeks.json"], ["b (ZIP)", "https://f.gov/b.zip"],
                 ["c (XLSX)", "https://f.gov/c.xlsx"], ["Traps (CSV)", "https://edi.org/1/2?key=abcdef12345"], ["About (HTML)", "https://edi.org/x?key=abcdef12345"]]
        dat = data(d, portals={page: dict(title="Creeks", own=False, links=links)})
        asks, out, _ = lines(dat, row(url=page), files={"https://f.gov/a/creeks.csv": dict(bytes=7, type="text/csv", day="2026-12-25")})
        got = [(x["verdict"], x["reader"], x["url"]) for x in out]
        assert got == [("read it", "store", "https://f.gov/a/creeks.csv"), ("not asked yet", "stored", "https://f.gov/b.zip"),
                       ("listed", "store", "https://f.gov/c.xlsx"), ("keyed", "store", page)], got
        assert asks == dict(files=["https://f.gov/b.zip"]) and "abcdef" not in str(out) and out[-1]["type"] == "1 files", (asks, out[-1])

        # nothing to propose is said with its reason
        _, out, none = lines(data(d), row(url="https://www.example.gov/about.html"))
        assert not out and none[0]["why"] == "its address is not a service", (out, none)
    print("inventory_propose: ok")


if __name__ == "__main__":
    main()
