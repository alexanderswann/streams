"""stored._by_ids reads on in Esri's own JSON where a server writes no GeoJSON (VTrans' highways, 2026-12-25), and
stored._gdf takes places sent with four numbers a point. No network."""
import json
import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "central_vt")
import netfetch  # noqa: E402
import stored  # noqa: E402

asked = []
no_geojson = [True]


def answer(method, url, **kw):
    d = kw.get("data") or kw.get("params") or {}
    r = requests.Response()
    r.status_code, r.url = 200, url
    if d.get("returnIdsOnly") == "true":
        js = {"objectIdFieldName": "OBJECTID", "objectIds": list(range(1, 601))}
    else:
        ids = [int(x) for x in d["objectIds"].split(",")]
        asked.append((d["f"], len(ids)))
        if d["f"] == "geojson" and no_geojson[0]:
            js = {"error": {"code": 400, "message": "Failed to execute query.", "details": []}}
        elif d["f"] == "geojson":
            js = {"features": [{"type": "Feature", "properties": {"OBJECTID": i}, "geometry":
                                {"type": "LineString", "coordinates": [[0, 0, 0, 1.5], [1, i, 0, 2.5]]}} for i in ids]}
        else:
            js = {"features": [{"attributes": {"OBJECTID": i}, "geometry": {"paths": [[[0, 0], [1, i]]]}} for i in ids]}
    r._content = json.dumps(js).encode()
    return r


netfetch.request = answer
netfetch.post = lambda url, **kw: answer("POST", url, **kw)
netfetch.get = lambda url, **kw: answer("GET", url, **kw)
netfetch.wait = lambda *a, **k: None
U = "https://example.com/arcgis/rest/services/x/MapServer/0"
fe = stored._by_ids(U, "1=1", "*", (-1, -1, 700, 700))
assert [f["properties"]["OBJECTID"] for f in fe] == list(range(1, 601))
assert asked == [("geojson", 250), ("json", 250), ("json", 250), ("json", 100)], asked        # one refusal, then none
g = stored._gdf(fe)
assert len(g) == 600 and g.total_bounds.tolist() == [0, 0, 1, 600]

asked.clear()
no_geojson[0] = False
fe = stored._by_ids(U, "1=1", "*", (-1, -1, 700, 700))
assert {a for a, _ in asked} == {"geojson"} and len(fe) == 600
g = stored._gdf(fe)                                              # x, y, height, measure
assert g.total_bounds.tolist() == [0, 0, 1, 600] and not g.has_z.any()
deep = [{"type": "Feature", "properties": {}, "geometry": {"type": "MultiPolygon", "coordinates":
         [[[[0, 0, 0, 0], [1, 0, 0, 0], [1, 1, 0, 0], [0, 0, 0, 0]]]]}}, {"type": "Feature", "properties": {}, "geometry": None}]
g = stored._gdf(deep)
assert g.geometry[0].area == 0.5 and g.geometry[1] is None
import pandas as pd  # noqa: E402
assert stored.whole(pd.Series(["2013.0", "49.0 2011", "7.5", "Route 5.0 a", "2025", "", "A 2.0"])).tolist() \
    == ["2013", "49 2011", "7.5", "Route 5.0 a", "2025", "", "A 2.0"]
print("ok: test_stored_esri")

# an agency's own column named "geometry" (Virginia's median nutrient stations, 2026-12-25) doesn't take the shape's place
_f = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-76.6, 37.6]}, "properties": {"n": 1, "geometry": "-76.6,37.6"}},
      {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-76.5, 37.5]}, "properties": {"n": 2, "geometry": None}}]
_g = stored._gdf(_f)
assert list(_g.geometry.x) == [-76.6, -76.5] and list(_g.n) == [1, 2] and _g.geometry_.iat[0] == "-76.6,37.6", _g
assert _f[0]["properties"]["geometry"] == "-76.6,37.6"         # (what was read stays as it was)
print("test_stored_esri: a column named geometry ok")
