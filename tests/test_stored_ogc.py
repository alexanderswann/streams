"""stored.read_ogc(): a collection of an OGC API inside the map's box, page by page to the last (USGS's field measurements
at Kenai's ungauged sites, 2026-12-28), on a small made-up server."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch, stored

stored._kept = lambda name, fetch, what, also=(): fetch()
asked, N, PLACE, BAD = [], 7, True, False


class Ans:
    ok = True

    def __init__(self, js):
        self.js = js

    def json(self):
        return self.js


def fetch(method, url, headers=None, params=None, ok=None, **kw):
    asked.append((url, params, headers))
    if BAD:
        raise netfetch.FetchError("no usable answer")
    if "/sites/items" in url:                      # 90 sites in the box, on one page
        return Ans(dict(features=[dict(id=f"S-{i}", properties={}, geometry=dict(type="Point", coordinates=[-150, 60])) for i in range(90)]))
    if params and "site_id" in params:             # two measurements a site, without a place of their own
        ids = params["site_id"].split(",")
        return Ans(dict(features=[dict(type="Feature", id=f"{s}/{k}", properties=dict(site_id=s, value=k), geometry=None) for s in ids for k in (1, 2)]))
    at = int(url.split("offset=")[1]) if "offset=" in url else 0
    fe = [dict(type="Feature", id=f"m{i}", properties=dict(value=str(i), extra=dict(a=1)),
               geometry=dict(type="Point", coordinates=[-150.0, 60.0]) if PLACE or i else None) for i in range(at, min(at + 3, N))]
    return Ans(dict(type="FeatureCollection", features=fe, links=[dict(rel="self", href="x"), dict(rel="next", href=f"https://o.org/c/items?offset={at + 3}")]))


netfetch.fetch, netfetch.usgs_key = fetch, lambda u: {}
BOX = (-151.0, 59.0, -149.0, 61.0)
row = dict(url="https://o.org/collections/field-measurements", layer="", where="parameter_code=00060&reading=a b", fields="value;id", key="k")
g, why = stored.read_ogc(row, BOX)
assert len(g) == 7 and not why and g.id_.tolist() == [f"m{i}" for i in range(7)] and "extra" not in g and set(g["_layer"]) == {"field-measurements"}, (g, why)
u, q, _h = asked[0]
assert u.endswith("/field-measurements/items") and q["bbox"] == "-151.0000,59.0000,-149.0000,61.0000" and q["parameter_code"] == "00060" \
    and q["reading"] == "a b" and q["properties"] == "value,id", q
assert [a[1] for a in asked[1:]] == [None] * (len(asked) - 1) and len(asked) == 4            # (three pages and the empty one named after them)
# the ids of another collection's items in the box, 40 at a time; a measurement stands where its site does
asked.clear()
g, why = stored.read_ogc(dict(row, layer="sites?type=ST>site_id", fields=""), BOX)
assert len(g) == 180 and not why and g.site_id.nunique() == 90 and g.geometry.notna().all(), (len(g), why)
assert len(asked) == 4 and asked[0][0].endswith("/collections/sites/items") and asked[0][1]["type"] == "ST" and "bbox" not in asked[1][1], asked[:2]
assert [len(a[1]["site_id"].split(",")) for a in asked[1:]] == [40, 40, 10] and asked[1][1]["parameter_code"] == "00060"
PLACE = False
g, why = stored.read_ogc(row, BOX)
assert len(g) == 6 and why == "1 records without a place left out; ", why
PLACE, stored.MAX_FEATURES = True, 5
g, why = stored.read_ogc(row, BOX)
assert len(g) == 6 and why.startswith("kept to its first 6 records"), (len(g), why)
N, stored.MAX_FEATURES = 0, 400_000
assert stored.read_ogc(row, BOX)[1] == "no feature inside the study area"
BAD = True
g, why = stored.read_ogc(row, BOX)
assert g is None and why.startswith("not read (FetchError"), why
print("test_stored_ogc: ok")
