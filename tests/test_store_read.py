"""store.py on what made 116 of its reads fail (December 2026), against a small fake server: a box the server can't answer
for, a field or a shape it can't send, a table without object ids, a layer whose number changed, a service only drawn, two
addresses in one row, a refusal met on a redirect, an Overpass server, and --failed, which asks again for those only."""
import os, sys, json, re, gzip, tempfile, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import requests
import netfetch, store

store.PAUSE = 0
BOX = (-80.0, 40.0, -76.0, 42.0)
asked = []


class R:
    def __init__(self, js, code=200):
        self.js, self.status_code, self.text, self.ok = js, code, json.dumps(js), code < 400
        self.content = self.text.encode()

    def json(self):
        if self.js is None:
            raise ValueError("Expecting value")
        return self.js


def err(code, message=""):
    return R({"error": {"code": code, "message": message}})


F = [dict(name="OBJECTID", type="esriFieldTypeOID"), dict(name="NAME", type="esriFieldTypeString"),
     dict(name="Tier", type="esriFieldTypeInteger"), dict(name="KM", type="esriFieldTypeDouble")]
PTS = {i: (-79.9 + 0.039 * i, 40.05 + 0.019 * i) for i in range(100)}          # object id -> lon, lat
SERVICES = {                                # service address -> (its JSON, {layer: its fault})
    "https://a/rest/services/Big/FeatureServer": (dict(layers=[dict(id=50, name="Flowlines")]), {50: "big box"}),
    "https://a/rest/services/Field/FeatureServer": (dict(layers=[dict(id=1, name="Crossings")]), {1: "field"}),
    "https://a/rest/services/Shape/MapServer": (dict(layers=[dict(id=8, name="Rivers")]), {8: "shape"}),
    "https://a/rest/services/Table/MapServer": (dict(layers=None, tables=[dict(id=7, name="Lookup")]), {7: "table"}),
    "https://a/rest/services/Moved/FeatureServer": (dict(layers=[dict(id=3, name="Dams")]), {3: ""}),
    "https://a/rest/services/Moved2/FeatureServer": (dict(layers=[dict(id=3, name="Dams"), dict(id=4, name="Weirs")]), {3: "", 4: ""}),
    "https://a/rest/services/Drawn/MapServer": (dict(layers=[dict(id=0, name="Tunnels")], tables=None,
                                                     capabilities="Map,TilesOnly"), {0: "drawn"}),
    "https://a/rest/services/Moody/MapServer": (dict(layers=[dict(id=0, name="Crossings")]), {0: "moody"}),
    "https://a/rest/services/Stocks/MapServer": (dict(layers=[dict(id=1, name="Stocks")]), {1: "heavy"}),
    "https://a/rest/services/Winter/MapServer": (dict(layers=[dict(id=i, name=n) for i, n in enumerate(
        ("impassable", "icy", "snowpacked", "slush", "wet"))]), {i: "" for i in range(5)}),
}


def server(method, url, d):
    m = re.match(r"(.*?/(?:Map|Feature)Server)(?:/(\d+))?(/query)?$", url)
    if not m:
        return R(dict(services=[dict(name="Folder/Closures", type="MapServer")])) if url.endswith("/services/Folder") else R(None)
    root, n, query = m.groups()
    if root == "https://a/rest/services/Folder/Closures/MapServer":
        root = "https://a/rest/services/Field/FeatureServer"
    if root not in SERVICES:
        return err(404, "Service not found")
    js, layers = SERVICES[root]
    if n is None:
        return R(js)
    if int(n) not in layers:
        return err(400, "")
    bad = layers[int(n)]
    if not query:
        table = bad == "table"
        return R(dict(dict(name="L", type="Table" if table else "Feature Layer", maxRecordCount=30,
                           fields=F[1:] if table else F), **({} if table else {"geometryType": "esriGeometryPoint"}),
                      **({} if bad == "drawn" else {"capabilities": "Query"})))
    assert bad != "drawn", "a drawn service was asked for its features"
    if bad == "table":
        if "returnIdsOnly" in d or "orderByFields" not in d and "returnCountOnly" not in d:
            return err(400, "Failed to execute query.")
        off = int(d.get("resultOffset", 0))
        return R(dict(count=77)) if "returnCountOnly" in d else \
            R(dict(features=[dict(attributes={"NAME": i}) for i in range(off, min(off + int(d["resultRecordCount"]), 77))]))
    if "returnIdsOnly" in d:
        w, s, e, n_ = map(float, d["geometry"].split(","))
        if bad == "big box" and e - w > 1.5:
            return err(504, "Your request has timed out.") if e - w < 3 else R(None, 504)
        return R(dict(objectIds=[i for i, (x, y) in PTS.items() if w <= x <= e and s <= y <= n_]))
    ids = [int(i) for i in d["objectIds"].split(",")]
    want = d["outFields"].split(",")
    if bad == "moody" and len(asked) % 3:                    # two requests in three fail, whatever they ask
        return err(400, "Failed to execute query.")
    if bad == "field" and ("*" in want or "Tier" in want):
        return err(400, "Cannot perform query. Invalid query parameters.")
    if bad == "shape" and 41 in ids and "maxAllowableOffset" not in d and d.get("returnGeometry") != "false":
        return R(None, 500)
    names = [f["name"] for f in F if "*" in want or f["name"] in want]
    return R(dict(type="FeatureCollection", features=[dict(type="Feature", id=i, properties={k: i for k in names},
                                                           simple="maxAllowableOffset" in d,
                                                           shape="." * (350_000 if bad == "heavy" and "maxAllowableOffset" not in d else 0))
                                                      for i in ids]))


def request(method, url, params=None, data=None, **kw):
    if "robots.txt" in url:
        return R(None, 404)
    asked.append(url)
    if "blocked" in url:
        raise netfetch.Refused("b/robots.txt names claudebot and disallows /: not fetched")
    if "down" in url:
        raise requests.ConnectionError("Max retries exceeded")
    return server(method, url, {**(params or {}), **(data or {})})


netfetch.get = lambda u, **kw: request("GET", u, **kw)
netfetch.post = lambda u, **kw: request("POST", u, **kw)
A = "https://a/rest/services/"
read = lambda u, room=1000: (asked.clear(), store.read_layer(u, BOX, room))[1]
ids = lambda fe: sorted(f["id"] for f in fe)

assert ids(read(A + "Big/FeatureServer/50")) == list(range(100)) and len(asked) < 30, asked     # quarters, each object once
try:
    read(A + "Big/FeatureServer/50", 40)
    raise SystemExit("more than the limit was read")
except store.Bulk:
    pass
fe = read(A + "Field/FeatureServer/1")                                          # without the one field
assert ids(fe) == list(range(100)) and set(fe[0]["properties"]) == {"OBJECTID", "NAME", "KM"}, fe[0]
fe = read(A + "Shape/MapServer/8")                                              # one shape simplified, the others whole
assert ids(fe) == list(range(100)) and [f["id"] for f in fe if f["simple"]] == [41], [f["id"] for f in fe if f["simple"]]
fe = read(A + "Stocks/MapServer/1")                                             # huge shapes: all of them at 36 ft
assert ids(fe) == list(range(100)) and all(f["simple"] for f in fe) and len(asked) < 9, len(asked)
fe = read(A + "Moody/MapServer/0")                                              # asked again as it is: nothing cut or simplified
assert ids(fe) == list(range(100)) and not any(f["simple"] for f in fe) and len(asked) <= 14, len(asked)
assert len(read(A + "Table/MapServer/7")) == 77
assert ids(read(A + "Moved/FeatureServer/0")) == list(range(100))                # the service's only layer, renumbered
for u in ("Moved2/FeatureServer/0", "Gone/FeatureServer/0"):                    # which of two isn't known: still a failure
    try:
        read(A + u)
        raise SystemExit(f"{u} was read")
    except OSError as e:
        assert re.match("40[04]: ", str(e)), e
lays = store.layers_of(A + "Drawn/MapServer")
assert len(lays) == 1 and read(lays[0][0]) is None                              # only drawn: no query
assert len(store.layers_of(A + "Winter/MapServer")) == 5                        # listed for this subject, names say nothing
assert store.layers_of(A + "Winter/MapServer", re.compile("icy")) == [(A + "Winter/MapServer/1", "icy", "layer")]
assert store.layers_of(A + "Winter/MapServer", re.compile("gate")) == []        # a row's own pattern is kept to
assert store.layers_of(A + "Winter/MapServer", listed=False) == []              # and a folder's services to the subject
assert [x[0] for x in store.layers_of(A + "Folder/Closures")] == [A + "Folder/Closures/MapServer/1"]        # no /MapServer in it

# whole sources, and --failed
with tempfile.TemporaryDirectory() as d:
    os.environ.update(STORE_DIR=d), os.environ.pop("NET_FAIL", None)
    store.boxes = lambda: {"m1": (BOX, {"PA"}), "m2": (BOX, {"PA", "NY"})}
    c = store.db()
    src = lambda i, url, kind="trails": dict(id=i, inv_row="", state="PA", kind=kind, url=url, layers="")
    said = lambda i: c.execute("select area, outcome, n, note from result where id=? order by area", (i,)).fetchall()
    maps = store.boxes()
    store.one_source(c, src("two", A + "Moved/FeatureServer/3 ; " + A + "Field/FeatureServer"), maps, {})
    assert [x[1:3] for x in said("two")] == [("read", 100)] * 4, said("two")
    asked.clear()                                           # a table has no shapes: read once, kept once, said of each map
    store.one_source(c, dict(src("tab", A + "Table/MapServer/7"), layers="."), maps, {})
    assert [x[:3] for x in said("tab")] == [("m1", "read", 77), ("m2", "read", 77)], said("tab")
    assert c.execute("select area, n from item where url like '%Table/MapServer/7'").fetchall() == [("", 77)]
    store.one_source(c, src("img", "https://a/rest/services/X/ImageServer"), maps, {})
    assert said("img")[0][1] == "no query", said("img")
    store.one_source(c, src("bot", "https://b/blocked"), maps, {})
    assert said("bot")[0][1] == "robots", said("bot")
    asked.clear()
    store.one_source(c, src("osm", "https://overpass-api.de/api/interpreter"), maps, {})
    assert said("osm")[0][1] == "refused" and not asked, (said("osm"), asked)

    rows = [src("good", A + "Moved/FeatureServer/3"), src("late", A + "Late/FeatureServer/0"), src("down", "https://a/down")]
    reader, store.csv.DictReader = csv.DictReader, lambda f: rows
    store.run()
    assert said("late")[0][1] == "failed" and said("down")[0][1] == "failed" and said("good")[0][1] == "read"
    asked.clear(), store.run()                              # a failure that is an answer is settled; an outage is asked again
    assert not any("Late" in u for u in asked) and any("down" in u for u in asked), asked
    SERVICES[A + "Late/FeatureServer"] = (dict(layers=[dict(id=0, name="Trails")]), {0: ""})
    asked.clear(), store.run(retry=True, only=["late"])
    assert [x[1:3] for x in said("late")] == [("read", 100)] * 2 and all("Late" in u for u in asked), (said("late"), asked)
    asked.clear(), store.run(retry=True)                    # only what still fails
    assert asked and all("down" in u for u in asked), asked
    one = store.one_source
    store.one_source = lambda *a: sys.exit("stopped")       # a run that is stopped: what it was reading is still on the list
    try:
        store.run(retry=True)
    except SystemExit:
        pass
    store.one_source = one
    assert said("down") and {x[1] for x in said("down")} == {"failed"}, said("down")
    asked.clear(), store.run(retry=True)
    assert asked and [x[1] for x in said("down")] == ["failed"] and "stopped" not in said("down")[0][3], said("down")
    store.csv.DictReader = reader
print("test_store_read OK")
