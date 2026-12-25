"""stored.read() on a layer with more features in the box than MAX_FEATURES: it is read along the reaches, whole, in
halves where the server cuts an answer short or fails; never a part (2026-12-23)."""
import os, sys, json
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import shapely, geopandas as gpd
import requests
import stored, netfetch


class R:
    def __init__(self, js):
        self.js, self.ok, self.text, self.status_code = js, True, json.dumps(js), 200

    def json(self):
        return self.js


# 200 reaches in a row, 100 m apart, each 60 m long; one point beside each, one shared by two neighbours, far ones
reaches = gpd.GeoDataFrame({"sid": range(200)}, geometry=[shapely.LineString([(i * 100, 0), (i * 100 + 60, 0)])
                                                           for i in range(200)], crs=32611)
pts = [shapely.Point(i * 100 + 30, 20) for i in range(200)] + [shapely.Point(80, 0)] + \
      [shapely.Point(i * 100 + 30, 400) for i in range(200)]
PTS = gpd.GeoSeries(pts, crs=32611).to_crs(4326)
LIMIT, calls, fail_over, dead, PAGES = 1000, [], 10 ** 9, False, True


def fetch(method, url, **kw):
    d = kw["data"]
    rings = json.loads(d["geometry"])["rings"]
    assert d["geometryType"] == "esriGeometryPolygon" and all(not shapely.LinearRing(r).is_ccw for r in rings)
    area = shapely.union_all([shapely.Polygon(r) for r in rings])
    calls.append(len(rings))
    if dead or len(rings) > fail_over:
        raise netfetch.FetchError("HTTP 500")
    hit = [i for i, p in enumerate(PTS) if area.intersects(p)]
    off = int(d.get("resultOffset", 0))
    if off and not PAGES:
        raise netfetch.FetchError("Pagination is not supported")
    return R({"type": "FeatureCollection", "exceededTransferLimit": len(hit) > off + LIMIT,
              "features": [{"type": "Feature", "id": i, "properties": {"OBJECTID": i},
                            "geometry": shapely.geometry.mapping(PTS[i])} for i in hit[off:off + LIMIT]]})


netfetch.fetch, netfetch.note = fetch, lambda m: None
stored._kept = lambda name, fetch_, what, also=(): fetch_()
shapes = stored.near_shapes(reaches)
assert len(shapes) == 200


def ids():
    calls.clear()
    return sorted(f["id"] for f in stored.features_near("https://x/MapServer/0", "1=1", "*", shapes, "t"))


want = list(range(201))                             # every point beside a reach once (the shared one too), no far one
assert ids() == want and len(calls) == 5, calls     # 200 reaches, 40 a request
LIMIT = 7                                           # the server cuts answers short: halves until whole
assert ids() == want and len(calls) > 5, calls
PTS = gpd.GeoSeries(pts + [shapely.Point(530 + i, 10) for i in range(30)], crs=32611).to_crs(4326)
want2 = want + list(range(401, 431))                # 31 points beside one reach, 7 an answer: its further pages
assert ids() == want2, calls
PAGES = False                                       # a server without pages: that reach's first 7, the rest whole
got = ids()
assert set(want) - {5} <= set(got) and len(got) == len(want2) - 24, got
PAGES, PTS = True, gpd.GeoSeries(pts, crs=32611).to_crs(4326)
LIMIT, fail_over = 1000, 12                         # big requests fail: halves
assert ids() == want
fail_over, dead = 10 ** 9, True                     # nothing answers: an error, never a part
try:
    ids()
    raise SystemExit("a part of the layer was returned")
except netfetch.FetchError as e:
    assert "along the reaches" in str(e), e
dead = False

# read(): a layer at the cap goes along the reaches; without reaches, or when that read fails, the first ones stay, noted
stored.MAX_FEATURES = 50
stored._layers = lambda u: [("https://x/MapServer/0", "Parcels", "Feature Layer")]
stored.features = lambda *a: [{"type": "Feature", "id": i, "properties": {}, "geometry": shapely.geometry.mapping(PTS[i])}
                              for i in range(250, 300)]
row = dict(url="https://x/MapServer", layer="0", where="", fields="", key="k")
g, why = stored.read(row, (0, 0, 1, 1), lambda: shapes)
assert len(g) == 201 and "read along the reaches" in why, (len(g), why)
g, why = stored.read(row, (0, 0, 1, 1))
assert len(g) == 50 and "kept to its first 50" in why, why
dead = True
g, why = stored.read(row, (0, 0, 1, 1), lambda: shapes)
assert len(g) == 50 and "kept to its first 50" in why and "FetchError" in why, why

# a service that answers nothing: after 3 layers in a row its other layers are not asked; one good layer starts the count again
asked = []
stored._layers = lambda u: [(f"https://x/MapServer/{i}", f"L{i}", "Feature Layer") for i in range(8)]


def feats(u, *a):
    asked.append(int(u.rsplit("/", 1)[1]))
    if asked[-1] in bad:
        raise netfetch.FetchError("no usable answer")
    return [{"type": "Feature", "id": 1, "properties": {}, "geometry": shapely.geometry.mapping(PTS[0])}]


def no_answer(url, **kw):
    raise requests.ConnectionError("reset")


netfetch.get = no_answer            # (nor does the service, asked after each whether it is there at all)
stored.features, bad = feats, {0, 1, 3, 4, 5}
g, why = stored.read(row, (0, 0, 1, 1))
assert asked == [0, 1, 2, 3, 4, 5] and len(g) == 1 and "the other 2 not asked" in why and why.count("layer L") == 5, (asked, why)


def refused(method, url, **kw):
    raise netfetch.Refused("no")


netfetch.fetch = refused
try:
    stored.features_near("https://x/MapServer/0", "1=1", "*", shapes, "t")
    raise SystemExit("a refusing host was asked again")
except netfetch.Refused:
    pass
print("test_stored_near OK")
