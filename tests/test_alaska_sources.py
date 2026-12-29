"""Alaska's own readers when a server is out (2026-12-25): a unit USGS hasn't published is left out of the flow table with
a NOTE, but a failed download stops the step (it used to leave a whole unit's creeks without flows); a glacier or ADF&G
host that is down is said in the log and the build goes on; a drop of the real network stops the step, which the driver
runs once more. Run: .venv/bin/python tests/test_alaska_sources.py  (no network; writes only to a temporary folder)."""
import contextlib, io, json, os, sys, tempfile, types, zipfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ.update(AREA="kenai_test", AREAS_FILE=os.path.join(R, "tests", "new_areas.json"), AREA_SETUP="1")
os.environ.pop("NET_FAIL", None)
sys.path.insert(0, os.path.join(R, "scripts"))
os.chdir(sys.path[0])
import geopandas as gpd, shapely
import config
if "None" in str(getattr(config, "CRS", None)):            # a checkout where kenai_test was never set up ("EPSG:None")
    config.CRS = "EPSG:26905"
import akflow, agencyfalls, netfetch, troutdata

HOST = netfetch.HostDown("a.host didn't answer 3 requests in a row; not tried again before 23:44:07")
NET = netfetch.NetworkDown("the network didn't answer 5 requests in a row; a.host not tried again before 23:44:10")
tmp = tempfile.mkdtemp(prefix="alaska_sources_")


def said(f):
    """(what f returned, or the exception; what it printed)"""
    b = io.StringIO()
    with contextlib.redirect_stdout(b), contextlib.redirect_stderr(b):
        try:
            got = f()
        except BaseException as e:                       # noqa: BLE001
            got = e
    return got, b.getvalue()


def server(answers):
    """netfetch.fetch: each unit's answer (an exception, or an HTTP status and body), judged by the caller's own ok()."""
    def fetch(method, url, ok=None, **kw):
        a = next(v for k, v in answers.items() if k in url)
        if isinstance(a, Exception):
            raise a
        r = types.SimpleNamespace(ok=a[0] < 400, status_code=a[0], content=a[1], raise_for_status=lambda: None)
        if not (ok(r) if ok else r.ok):
            raise netfetch.FetchError(f"HTTP {a[0]}")
        return r
    return fetch


z = io.BytesIO()
with zipfile.ZipFile(z, "w") as f:
    f.writestr("NHDPLUS.gpkg", b"the unit")
akflow.NATIONAL = tmp
akflow.hu8s = lambda: ["19020301", "19020999"]
real = netfetch.fetch

# a unit not published (404, or S3's 403) is left out and said; the other is kept
for code in (404, 403):
    netfetch.fetch = server({"19020301": (200, z.getvalue()), "19020999": (code, b"")})
    got, log = said(akflow._unit_files)
    assert [os.path.basename(p) for p in got] == ["NHDPLUS_H_19020301_HU8_GPKG.gpkg"], got
    assert "no NHDPlus HR for unit 19020999" in log and str(code) in log, log
# a server error, a host down, the network down: the step stops, never a map with a unit's flows missing
for bad in ((500, b""), HOST, NET):
    netfetch.fetch = server({"19020999": bad})
    got, log = said(akflow._unit_files)
    assert isinstance(got, Exception), f"{bad}: a unit was left out ({got}, {log})"

# the glacier outlines: GLIMS down is a NOTE (NHD's ice masses stand in); the network down stops the step
g = f"{tmp}/hu8.gpkg"
gpd.GeoDataFrame(geometry=[shapely.box(-151, 60, -150, 61)], crs=4326).to_file(g, layer="WBDHU8", driver="GPKG")
akflow.unit_files = lambda: [g]
netfetch.fetch = server({"": HOST})
got, log = said(akflow.rgi_outlines)
assert got is None and "NOTE" in log and "ice masses" in log, (got, log)
netfetch.fetch = server({"": NET})
got, log = said(akflow.rgi_outlines)
assert isinstance(got, netfetch.NetworkDown), (got, log)
netfetch.fetch = real

# ADF&G's natural barriers, the same way
for e, stops in ((HOST, False), (NET, True)):
    def gdb(e=e):
        raise e
    troutdata.awc_gdb = gdb
    got, log = said(lambda: agencyfalls.adfg_barriers((-151, 60, -150, 61)))
    assert isinstance(got, netfetch.NetworkDown) if stops else (got == [] and "natural barriers not read" in log), (got, log)

# ADF&G's Freshwater Fish Inventory: one record a site; resident trout and char are trout finds, a site with salmon alone
# is the species filter's, one without fish or trout is no sign of no trout; the year only where the permit number has one
import pandas as pd
rows = [("A", "rainbow trout", "09071"), ("A", "coho salmon", "09071"), ("A", "sculpin-unspecified", "09071"),
        ("B", "Dolly Varden", "SF2022-032"), ("C", "sockeye salmon", "HABKEN"), ("D", "no fish collected or observed", "HABKEN"),
        ("E", "no collection effort", "HABKEN"), ("F", "threespine stickleback", "HABKEN")]
troutdata.fetch = lambda key, url, **kw: gpd.GeoDataFrame(
    pd.DataFrame(rows, columns=["site", "species", "projectCode"]),
    geometry=[shapely.Point(ord(r[0]) * 1000, 0) for r in rows], crs=troutdata.CRS)
del troutdata._fish[:], troutdata._sal_ev[:]
(trout,), waters = troutdata._ak_affi()
assert waters == [] and trout.trout.all() and list(trout.label) == [
    "ADF&G Freshwater Fish Inventory (no date given): coho salmon, rainbow trout",
    "ADF&G Freshwater Fish Inventory 2022: Dolly Varden"], list(trout.label)
assert pd.isna(trout.year.iloc[0]) and trout.year.iloc[1] == 2022
assert [len(x) for x in troutdata._sal_ev] == [1] and "sockeye salmon" in troutdata._sal_ev[0].label.iloc[0]
f = troutdata._fish[0]
assert sorted(f.species) == ["", "coho salmon, rainbow trout, sculpin", "dolly varden", "sockeye salmon", "threespine stickleback"], list(f.species)
assert not f.full.any()

# a table keyed by NHDPlus V2 COMID isn't asked for NHDPlus HR's ids (Alaska's `comid`): no request, and the catalogue says why
import flowstats
flowstats._get = flowstats.netfetch = None
v2 = lambda *c: dict(v2=pd.DataFrame(dict(comid=c)), area="kenai_test")
assert flowstats._comids(v2(75004300000123, 8318793)) == [8318793] and flowstats._comids(dict(v2=None)) == []
got = flowstats.read_streamcat({}, v2(75004300000123))
assert got["status"] == "read" and got["n_box"] == 0 and "NHDPlus HR" in got["note"], got

# every stored layer registered for Alaska is a service this map's outline reads, never one with owners' names
import csv, re
rows = [r for r in csv.DictReader(open(f"{R}/data/stored_layers.csv", encoding="utf-8")) if r["states"] == "AK"]
assert rows and not [r["id"] for r in rows if re.search(r"(?i)redacted_parcels", r["url"])]
assert not [r["key"] for r in rows if re.search(r"(?i)owner(last|first)name|contact|phone|e_?mail|crew|driller|observer\d|"
                                               r"observer_|biologist|surveyor\d|collectors", r["fields"])]
print(f"test_alaska_sources: ok ({len(rows)} stored layers)")
