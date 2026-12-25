"""Layers stored.read() gave up on although their server answers (the unread layers of 2026-12-25), on a small fake server:
a field of binary data that makes every query for all fields fail; a layer with too many features in the box, or whose
server can't answer for the whole box; a layer that is only drawn; broken layers before good ones; a Socrata dataset."""
import os, sys, json, re
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import shapely, geopandas as gpd, requests
import stored, netfetch


class R:
    def __init__(self, js, code=200):
        self.js, self.status_code, self.ok, self.text = js, code, code < 400, json.dumps(js)

    def json(self):
        return self.js


def error(code=400, message="Failed to execute query."):
    return R({"error": {"code": code, "message": message, "details": []}})


netfetch.wait = lambda *a, **k: None
netfetch.note = notes = lambda m: said.append(m)
stored._kept = lambda name, fetch, what, also=(): fetch()
said, asked = [], []
reaches = gpd.GeoDataFrame({"sid": range(80)}, geometry=[shapely.LineString([(i * 100, 0), (i * 100 + 60, 0)])
                                                          for i in range(80)], crs=32611)
PTS = gpd.GeoSeries([shapely.Point(i * 100 + 30, 20 if i < 80 else 900) for i in range(400)], crs=32611).to_crs(4326)
shapes = stored.near_shapes(reaches)
near = lambda: shapes
BOX = tuple(PTS.total_bounds)
FIELDS = [dict(name="OBJECTID", type="esriFieldTypeOID"), dict(name="SHAPE", type="esriFieldTypeGeometry"),
          dict(name="HUC", type="esriFieldTypeString"), dict(name="GDB_DATA", type="esriFieldTypeBlob"),
          dict(name="AREA", type="esriFieldTypeDouble")]


rest = netfetch.rest


class Server:
    """An ArcGIS server's layers: {number: what is wrong with it}."""
    def __init__(self, layers, caps="Map,Query,Data", layer_caps=True):
        self.layers, self.caps, self.layer_caps, self.dead, self.unanswered = layers, caps, layer_caps, False, 0
        netfetch.rest = lambda u: setattr(self, "unanswered", 0)

    def __call__(self, method, url, **kw):
        d = {**(kw.get("params") or {}), **(kw.get("data") or {})}
        m = re.match(r"https://x/MapServer(?:/(\d+))?(/query)?$", url)
        n = int(m.group(1)) if m.group(1) else None
        if self.dead:
            raise requests.ConnectionError("reset")
        if self.unanswered >= 3:                    # netfetch's cool-off, after three questions without an answer
            raise netfetch.HostDown("x didn't answer 3 requests in a row")
        if n is None:
            return R({"capabilities": self.caps, "layers": [{"id": i} for i in self.layers]})
        bad = self.layers[n]
        if not m.group(2):
            return R(dict({"name": f"L{n}", "type": "Feature Layer", "fields": FIELDS, "objectIdField": "OBJECTID"},
                          **({"capabilities": self.caps} if self.layer_caps else {})))
        box = d.get("geometryType") == "esriGeometryEnvelope"
        asked.append((n, "count" if "returnCountOnly" in d else "ids" if "returnIdsOnly" in d else "near" if
                      d.get("geometryType") == "esriGeometryPolygon" else "page" if box else "object"))
        if bad == "down":
            self.dead = True
            raise requests.ConnectionError("reset")
        if bad == "heavy":                          # no answer to any question, after minutes
            clock[0] += min(300, kw.get("timeout") or 300)
            self.unanswered += 1
            raise requests.ReadTimeout("no answer")
        if bad == "broken":
            return error()
        if box and bad == "no box":
            return error()
        if box and bad == "slow box":               # an error, after longer than anyone waits
            clock[0] += 60
            return error()
        if bad == "dense" and (box or len(json.loads(d.get("geometry", '{"rings": []}'))["rings"]) > 6):
            clock[0] += 60                          # too much for its server, but for a few reaches at a time
            self.unanswered += 1
            raise requests.ReadTimeout("no answer")
        if "returnCountOnly" in d:
            return R({"count": len(PTS)})
        if bad == "weighty" and "returnIdsOnly" not in d:       # 200 KB a feature, but at 36 ft
            thin.append("maxAllowableOffset" in d)
            off = int(d["resultOffset"])
            r = R({"features": [{"type": "Feature", "id": i, "properties": {}, "geometry": shapely.geometry.mapping(PTS[i])}
                                for i in range(off, off + 100)], "exceededTransferLimit": off < 300})
            r.content = b"." * (2_000 if thin[-1] else 20_000_000)
            return r
        if bad in ("short", "again") and box and "returnIdsOnly" not in d:      # ArcGIS: a page of 100 rows, then what of
            off = 0 if bad == "again" else int(d["resultOffset"])               # it lies in the box
            return R({"features": [{"type": "Feature", "id": i, "properties": {}, "geometry": shapely.geometry.mapping(PTS[i])}
                                   for i in range(off, min(off + 100, 400)) if i % 100 not in OUT],
                      **({"exceededTransferLimit": True} if off + 100 < 400 else {})})
        if "returnIdsOnly" in d:
            return R({"objectIds": list(range(len(PTS)))})
        want = d["outFields"].split(",")
        if bad == "blob" and ("*" in want or "GDB_DATA" in want):
            return error()
        if bad == "flaky" and len(asked) % 2:
            return error(400, "Unable to complete operation.")
        if d.get("geometryType") == "esriGeometryPolygon":
            area = shapely.union_all([shapely.Polygon(r) for r in json.loads(d["geometry"])["rings"]])
            ids = [i for i, p in enumerate(PTS) if area.intersects(p)]
        elif "objectIds" in d:
            ids = [int(i) for i in d["objectIds"].split(",")]
        else:
            off = int(d.get("resultOffset", 0))
            ids = list(range(len(PTS)))[off:off + int(d["resultRecordCount"])]
        names = [f["name"] for f in FIELDS if f["name"] != "SHAPE" and ("*" in want or f["name"] in want)]
        return R({"features": [{"type": "Feature", "id": i, "properties": {k: i for k in names},
                                "geometry": shapely.geometry.mapping(PTS[i])} for i in ids],
                  "properties": {"exceededTransferLimit": bool(d.get("resultRecordCount")) and ids[-1:] != [len(PTS) - 1]}})


clock, thin = [0], []
stored.time.time = lambda: clock[0]


def read(layers, layer="0", near=near, **kw):
    srv = Server(layers, **kw)
    netfetch.get = lambda u, **k: srv("GET", u, **k)
    netfetch.post = lambda u, **k: srv("POST", u, **k)

    def fetch(m, u, **k):
        try:
            return srv(m, u, **k)
        except (requests.ConnectionError, requests.ReadTimeout) as e:
            raise e if isinstance(e, netfetch.FetchError) else netfetch.FetchError(str(e))
    netfetch.fetch = fetch
    asked.clear(), said.clear()
    return stored.read(dict(url="https://x/MapServer", layer=layer, where="", fields="", key="k"), BOX, near)


# a good layer: read by its pages, one count at most, all fields
g, why = read({0: None})
assert len(g) == 400 and why == "" and {"HUC", "GDB_DATA"} <= set(g.columns) and len(asked) <= 2, (len(g), why, asked)

# a short page isn't the last one when the server says more follow: all of them, each once
for OUT, n in (({7}, 396), ({7, 8, 50}, 388)):
    g, why = read({0: "short"})
    assert len(g) == n and why == "" and [a for _n, a in asked].count("page") == 5, (len(g), why, asked)
# hardly any of a page's rows in the box, or a server that sends its first page for ever: read by object id
for OUT, how in ((set(range(1, 100)), "short"), (set(), "again")):
    g, why = read({0: how})
    assert len(g) == 400 and why == "" and (0, "ids") in asked and len(asked) < 12, (len(g), why, asked)

# a field the server can't send: every feature, without that field only, and a note says so
g, why = read({0: "blob"})
assert len(g) == 400 and why == "" and "GDB_DATA" not in g and {"HUC", "AREA", "OBJECTID"} <= set(g.columns), (len(g), why)
assert any("read without GDB_DATA" in m for m in said), said

# more features in the box than MAX_FEATURES: known after one page and a count, then read along the reaches
stored.MAX_FEATURES, page = 300, stored._page
stored._page = lambda url, where, fields, bbox, size: page(url, where, fields, bbox, min(size, 100))
g, why = read({0: None})
assert len(g) == 80 and "400 features in the box, read along the reaches" in why, (len(g), why)
assert [a for _n, a in asked].count("page") == 1, asked
g, why = read({0: None}, near=None)                 # without reaches: the first ones, noted, as before
assert 300 <= len(g) < 400 and "kept to its first" in why, (len(g), why)
stored.MAX_FEATURES, stored._page = 400_000, page

# the server can't answer for the whole box, small requests it can: along the reaches, and soon
g, why = read({0: "slow box"})
assert len(g) == 80 and "the server can't answer for the whole box, read along the reaches" in why, (len(g), why)
assert len(asked) <= 8, asked

# a layer that is broken whichever way it is asked: a failure, after few requests
g, why = read({0: "broken"})
assert len(g) == 0 and "layer L0: BrokenLayerError" in why and len(asked) <= 4 and "near" not in [a for _n, a in asked], (why, asked)
# one that fails for the box as a whole only, at once: along the reaches
g, why = read({0: "no box"})
assert len(g) == 80 and "read along the reaches" in why, (len(g), why, asked)

# every second answer is an error: the layer is read whole
g, why = read({0: "flaky"})
assert len(g) == 400 and why == "", (len(g), why)

# three broken layers don't hide the good ones after them; three layers with no answer at all do
g, why = read({0: "broken", 1: "broken", 2: "broken", 3: "broken", 4: None}, layer="")
assert len(g) == 400 and set(g._layer) == {"L4"} and why.count("BrokenLayerError") == 4 and "not asked" not in why, why
g, why = read({0: "down", 1: "down", 2: "down", 3: "down", 4: None}, layer="")
assert len(g) == 0 and "the other 2 not asked" in why, why

# one layer too heavy for its server looks like an outage: the ones after it are asked and read all the same, but the
# minutes spent on such layers are bounded
g, why = read({0: "heavy", 1: None, 2: None}, layer="")
assert len(g) == 800 and set(g._layer) == {"L1", "L2"} and "layer L0: " in why and "not asked" not in why, (len(g), why)
t0 = clock[0]
g, why = read({**{i: "heavy" for i in range(9)}, 9: None}, layer="")
assert "minutes gave no usable answer" in why and "not asked" in why and clock[0] - t0 < 2.5 * stored.BUDGET_S, (why, clock[0] - t0)

# a layer of very large shapes: whole for its first 50 MB, then at 36 ft, and the log says so
g, why = read({0: "weighty"})
assert len(g) == 400 and thin == [False, False, False, True] and "kept at 36 ft" in said[0], (len(g), thin, said)

# a layer that only answers for a few reaches at a time: the pause after three unanswered questions doesn't end it
g, why = read({0: "dense"})
assert len(g) == 80 and "read along the reaches" in why, (len(g), why, asked)

# a layer the server only draws is never asked for its features, whether the layer says so or its service
for kw in (dict(caps="Map"), dict(caps="Map,TilesOnly,Tilemap", layer_caps=False)):
    g, why = read({0: None}, layer="", **kw)
    assert len(g) == 0 and "only draws it" in why and "not read" in why and not asked, (why, asked)

# a Socrata dataset: its rows in the box, by a place column, or by its latitude and longitude; the rows in pages
rows = [dict(firename=f"F{i}", lat_dd=str(44 + i / 100), long_dd="-122", spot={"type": "Point", "coordinates": [-122, 44 + i / 100]})
        for i in range(12)]
stored.SOCRATA_PAGE, params = 5, []


def socrata(cols):
    def fetch(m, u, **k):
        if "/api/views/" in u:
            return R({"name": "Fire starts", "columns": [dict(fieldName=c, dataTypeName=t) for c, t in cols]})
        assert u == "https://data.x.gov/resource/ab12-cd34.json", u
        params.append(k["params"])
        off = k["params"]["$offset"]
        return R([{c: r[c] for c, _t in cols} for r in rows[off:off + k["params"]["$limit"]]])
    netfetch.fetch = fetch
    params.clear()
    return stored.read(dict(url="https://data.x.gov/d/ab12-cd34", layer="", where="", fields="", key="k"), (-123, 43, -121, 45), near)


g, why = socrata([("firename", "text"), ("spot", "point")])
assert len(g) == 12 and why == "" and set(g._layer) == {"Fire starts"} and g.geometry[3].y == 44.03, (len(g), why)
assert params[0]["$where"] == "within_box(spot, 45, -123, 43, -121)" and [p["$offset"] for p in params] == [0, 5, 10], params
g, why = socrata([("firename", "text"), ("lat_dd", "number"), ("long_dd", "number")])
assert len(g) == 12 and g.geometry[3].y == 44.03 and "lat_dd between 43 and 45" in params[0]["$where"], (len(g), params)
rows = []
g, why = socrata([("firename", "text"), ("spot", "point")])
assert len(g) == 0 and why == "no feature inside the study area", why
netfetch.fetch = lambda m, u, **k: (_ for _ in ()).throw(netfetch.FetchError("HTTP 500"))
g, why = stored.read(dict(url="https://data.x.gov/d/ab12-cd34", layer="", where="", fields="", key="k"), BOX, near)
assert g is None and why.startswith("not read (FetchError"), why
# netfetch.rest: one host's unanswered questions set off its own cool-off and the network's; both are waited out, once, and
# not offline. A server that is still silent then is not there (no exception out of _alive)
netfetch.rest, slept = rest, []
netfetch.time.sleep = lambda s: (slept.append(s), clock.__setitem__(0, clock[0] + s))
for _ in range(max(netfetch.HOST_FAILS, netfetch.NET_FAILS)):
    netfetch._failed("x")
assert netfetch._out("x") and netfetch._out("y")
os.environ["NET_FAIL"] = "1"
rest("https://x/MapServer/3")
assert not slept
del os.environ["NET_FAIL"]
rest("https://x/MapServer/3"), rest("https://x/MapServer/3")
assert len(slept) == 1 and slept[0] <= netfetch.COOL_OFF + 1 and not netfetch._out("x") and not netfetch._out("y"), slept
for e in (netfetch.HostDown("x"), netfetch.NetworkDown("n"), netfetch.FetchError("f"), requests.ReadTimeout("t"), ValueError("v")):
    netfetch.get = lambda u, **k: (_ for _ in ()).throw(e)
    assert stored._alive("https://x/MapServer/3") is False
netfetch.get = lambda u, **k: R({"layers": []}) if u == "https://x/MapServer" else 1 / 0
assert stored._alive("https://x/MapServer/3") is True
print("test_stored_unread OK")
