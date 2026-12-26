"""stored.features() on a server that can't page: it reads by object id, whole or not at all (2026-12-23)."""
import os, sys, json
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import stored, netfetch


class R:
    def __init__(self, js, ok=True):
        self.js, self.ok, self.text, self.status_code = js, ok, json.dumps(js), 200 if ok else 500

    def json(self):
        return self.js


calls = []
bad_ids = set()                                     # ids whose batch fails unless asked for alone ("lone") or always
always = set()
whole_only_fails = set()                            # ids sent only simplified
esri_only = set()                                   # ids the server can't write as GeoJSON, only as its own JSON


def feat(i):
    return {"type": "Feature", "id": i, "geometry": None, "properties": {"OBJECTID": i}}


def get(url, **kw):
    calls.append("page")
    return R({"error": {"code": 400, "message": "Pagination is not supported.", "details": []}})


def post(url, **kw):
    d = kw["data"]
    if d.get("returnIdsOnly"):
        assert "resultRecordCount" not in d and "resultOffset" not in d
        return R({"objectIdFieldName": "OBJECTID", "objectIds": list(range(1, N + 1))})
    if d.get("returnCountOnly"):
        return R({"count": N})
    ids = [int(x) for x in d["objectIds"].split(",")]
    calls.append(len(ids))
    if set(ids) & whole_only_fails and "maxAllowableOffset" in d:
        assert len(ids) == 1
    elif set(ids) & whole_only_fails:
        return R({"error": {"code": 500, "message": "Error performing query operation"}})
    if set(ids) & esri_only and (len(ids) > 1 or d["f"] != "json"):
        return R({"error": {"code": 400, "message": "Failed to execute query."}})
    if set(ids) & always:
        return R({"error": {"code": 500, "message": "Error performing query operation"}})
    if d["f"] == "json":
        return R({"features": [{"attributes": {"OBJECTID": i}, "geometry": {"rings": [
            [[0, 0], [0, 4], [4, 4], [4, 0], [0, 0]], [[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]],
            [[10, 0], [10, 1], [11, 1], [11, 0], [10, 0]]]}} for i in ids]})
    if set(ids) & always or len(ids) > 1 and set(ids) & bad_ids:
        return R({"error": {"code": 500, "message": "Error performing query operation"}})
    return R({"type": "FeatureCollection", "features": [feat(i) for i in ids]})


netfetch.get, netfetch.post, netfetch.wait = get, post, lambda *a, **k: None
netfetch.note = lambda m: None
netfetch.fetch = lambda m, u, **kw: post(u, **kw) if m == "POST" else R({"type": "Feature Layer", "fields": [
    {"name": "OBJECTID", "type": "esriFieldTypeOID"}]})
stored._kept = lambda name, fetch, what, also=(): fetch()


def run():
    calls.clear()
    return [f.get("id", f["properties"]["OBJECTID"]) for f in stored.features("https://x/MapServer/0", "1=1", "*", (0, 0, 1, 1), "t")]


N = 620
assert run() == list(range(1, 621)) and calls.count("page") == 1, calls
bad_ids = {300}                                     # one feature that only answers alone: still every feature, once
assert run() == list(range(1, 621)), calls
bad_ids, whole_only_fails = set(), {7}
assert run() == list(range(1, 621)), calls
whole_only_fails = set()
netfetch.get = lambda url, **kw: R({"error": {"code": 500, "message": "Error performing query operation"}})
assert run() == list(range(1, 621)), "pages that fail: by object id"


def refused(url, **kw):
    raise netfetch.Refused("no")


keep, netfetch.get, stored.BUDGET_S = netfetch.get, refused, 0
try:
    run()
    raise SystemExit("a refusing host was read")
except netfetch.Refused:
    assert len(calls) == 0, calls
netfetch.get, stored.BUDGET_S = keep, 1200
assert stored.field_list({"fields": "PIN;LOT; ACRES"}) == "PIN,LOT,ACRES" and stored.field_list({"fields": ""}) == "*"
esri_only = {41}                                    # read in Esri's own JSON: outer rings, a hole, same order
assert run() == list(range(1, 621)), calls
g = stored._from_esri(post("u", data=dict(objectIds="41", f="json")).js["features"][0])
import shapely.geometry
sh = shapely.geometry.shape(g["geometry"])
assert g["properties"] == {"OBJECTID": 41} and abs(sh.area - 16) < 1e-9 and len(sh.geoms) == 2, sh.wkt
assert stored._from_esri({"attributes": {"a": 1}, "geometry": {"x": 1, "y": 2}})["geometry"]["coordinates"] == (1.0, 2.0)
assert stored._from_esri({"attributes": {}, "geometry": {"paths": [[[0, 0], [1, 1]]]}})["geometry"]["type"] == "MultiLineString"
assert stored._from_esri({"attributes": {}})["geometry"] is None
esri_only = set()
N = 0
assert run() == []
N, always = 620, {300}                              # one that never answers: no part of the layer is kept
try:
    run()
    raise SystemExit("a layer with a missing feature was returned")
except netfetch.FetchError as e:
    assert "of 620" in str(e), e
# a layer whose shapes would fill the memory is left out by name, judged from its first answers, never read to its end
# (2026-12-25: Virginia's subbasins, 15 GB of a Mac's 16 for hours); one that is only heavy is read whole at 36 ft
always, N = set(), 32531
class Big(R):
    kb = 100
    @property
    def content(self):
        return bytes(int(len(self.js.get("features", [])) * self.kb * 1000))
def heavy_get(url, **kw):
    p = kw["params"]; o, k = p["resultOffset"], min(p["resultRecordCount"], 250)
    calls.append(k)
    return Big({"features": [feat(i) for i in range(o + 1, min(o + k, N) + 1)], "exceededTransferLimit": o + k < N})
small_post = post
netfetch.post = lambda url, **kw: Big(small_post(url, **kw).js)
row = dict(key="va_x", url="https://x/MapServer/0", layer="", where="", fields="")
stored._layers = lambda u: [(u, "Subbasins", "Feature Layer")]
for how in (heavy_get, get):                    # by pages, and by object id
    netfetch.get = how
    calls.clear()
    g, why = stored.read(row, (0, 0, 1, 1), near=lambda: [])
    assert len(g) == 0 and "layer Subbasins: not read, its shapes come to about 3.3 GB" in why, why
    assert sum(c for c in calls if c != "page") <= 2000, (len(calls), "judged late")
Big.kb, N = 20, 5000                            # 100 MB: heavy, not too heavy
for how in (heavy_get, get):
    netfetch.get = how
    assert run() == list(range(1, 5001)), how
Big.kb, N, w = 1000, 4000, stored._Weight("u")  # along the reaches the number isn't known: stopped at the most a layer may weigh
try:
    for i in range(4000):
        w.add(Big({"features": [feat(i)]}), 1)
    raise SystemExit("no end")
except stored.TooHeavy as e:
    assert w.n == 1501 and "over 1.5 GB" in str(e), (w.n, e)
print("test_stored_paging OK")
