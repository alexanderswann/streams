"""get.py against invented answers (requests_mock comes with sciencebasepy): nothing is asked of ScienceBase.
    local/sciencebase-env/bin/python tools/sciencebase/selftest.py"""
import csv, hashlib, io, os, re, sys, tempfile, contextlib
from types import SimpleNamespace as NS
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests_mock, get
from sciencebasepy import SbSession

get.PAUSE = 0; get.time.sleep = lambda s: None; get.OUT = tempfile.mkdtemp(); get.shutil.disk_usage = lambda p: NS(free=FREE)
FREE = 500e9; B = "https://www.sciencebase.gov/catalog/"; A, C, D = "a" * 24, "c" * 24, "d" * 24
md5 = lambda b: {"type": "MD5", "value": hashlib.md5(b).hexdigest()}
f = lambda n, b, **k: {"name": n, "url": f"{B}file/get/{n.replace('/', '-')}", "size": len(b), **k}
one, two = b"site,temp\n1,61\n", b"x" * 5000


def run(**k):
    s = SbSession(); s._session.headers["User-Agent"] = get.AGENT; out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = get.main(NS(**{"list": False, "id": [], "items": "", **k}), s)
    return rc, out.getvalue()


led = lambda: list(csv.DictReader(open(os.path.join(get.OUT, "files.csv"), encoding="utf-8")))
with requests_mock.Mocker() as m:                                       # any address not named here raises: no request leaves
    J = {"headers": {"content-type": "application/json;charset=UTF-8"}}
    m.get(f"{B}item/{A}", json={"id": A, "hasChildren": True, "files": [f("t.csv", one, checksum=md5(one)), f("../../evil.csv", one), f("big.tif", b"") | {"size": 900_000_000},
          f("bad.csv", one, checksum=md5(two)), f("gone.csv", one), f("page.csv", one), {"name": "cloud.csv", "size": 9, "pathOnDisk": "__s3__", "url": "https://sciencebase.usgs.gov/manager/item/x/file/y"}], "facets": [{"files": [f("shape.zip", two), f("t.csv", one)]}]}, **J)
    m.get(f"{B}items/", json={"items": [{"id": C}]}, **J); m.get(f"{B}items", json={"items": [{"id": C}]}, **J)
    m.get(f"{B}item/{C}", json={"id": C, "files": [f("child.csv", two)]}, **J)
    for n, b in (("t.csv", one), ("..-..-evil.csv", one), ("bad.csv", one), ("shape.zip", two), ("child.csv", two)):
        m.get(f"{B}file/get/{n}", content=b)
    m.get(f"{B}file/get/gone.csv", status_code=404); m.get(f"{B}file/get/page.csv", text="<!DOCTYPE html><title>Sign in</title>")
    rc, o = run(list=True, id=[A]); assert rc == 0 and "900.0 MB  big.tif" in o and "child.csv" in o and not os.path.exists(os.path.join(get.OUT, A)), o
    rc, o = run(id=[A]); r = {(x["item"], x["file"]): x for x in led()}; assert rc == 0 and "DONE" in o, o
    assert {k[1] for k, x in r.items() if x["result"] == "saved"} == {"t.csv", "evil.csv", "shape.zip", "child.csv"}
    assert r[A, "cloud.csv"]["result"] == "by hand" and "cloud.csv   https://www.sciencebase.gov/catalog/item/" + A in o      # not asked for: requests_mock has no such address
    assert r[A, "bad.csv"]["result"] == "saved, not as listed: checksum" and "page in place" in r[A, "page.csv"]["result"]
    assert r[A, "big.tif"]["result"] == "too large" and "404" in r[A, "gone.csv"]["result"]
    assert sorted(os.listdir(os.path.join(get.OUT, A))) == ["bad.csv", "evil.csv", "item.json", "shape.zip", "t.csv"] and os.listdir(os.path.join(get.OUT, C)).count("child.csv") == 1
    assert all(q.headers["User-Agent"] == get.AGENT for q in m.request_history)
    n = sum("file/get" in q.url for q in m.request_history); rc, o = run(id=[A]); again = [q.url for q in m.request_history if "file/get" in q.url][n:]
    assert "Saved 0 files" in o and all(re.search("page|gone", u) for u in again), again                  # only what is not here is asked again
    m.get(f"{B}item/{D}", status_code=403); k = m.call_count; rc, o = run(id=[D, A]); assert rc == 1 and "said no: 403" in o and m.call_count == k + 1      # one no: no further request
    m.get(f"{B}item/{D}", text="<html>Just a moment", headers={"content-type": "text/html"}); rc, o = run(id=[D, A]); assert rc == 1 and "a page in place of data" in o
    m.get(f"{B}item/{D}", json={"id": D, "files": [f("t.csv", one)]}, **J); FREE = 1e9; rc, o = run(id=[D]); assert rc == 1 and "GB free" in o and not os.path.exists(os.path.join(get.OUT, D, "t.csv"))
    assert run(id=["xyz"])[0] == 2
    FREE = 500e9; L = os.path.join(get.OUT, "list.csv"); open(L, "w").write(f"item,what,max_mb\n{D},a big one,900\n"); big = f("big.csv", two) | {"size": 700_000_000}
    m.get(f"{B}item/{D}", json={"id": D, "files": [big]}, **J); m.get(big["url"], content=two)
    rc, o = run(items=L); assert rc == 0 and "a big one" in o and led()[-1]["result"] == "saved, not as listed: size", o      # its row lets a larger file in
    open(L, "w").write(f"item,what,max_mb\n{D},a big one,\n"); os.remove(os.path.join(get.OUT, D, "big.csv")); rc, o = run(items=L); assert led()[-1]["result"] == "too large", o
it = list(csv.DictReader(open(os.path.join(os.path.dirname(get.__file__), "items.csv"), encoding="utf-8")))
assert len(it) == len({x["item"] for x in it}) and all(re.fullmatch("[0-9a-f]{24}", x["item"]) for x in it) and [x["group"] for x in it] == sorted(x["group"] for x in it)
print("sciencebase selftest: OK,", len(it), "items in the list")
