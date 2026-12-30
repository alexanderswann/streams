"""geomatch.esri: a layer its agency has emptied (no feature anywhere) is no layer with nothing in the box (2026-12-29: the Park
Service's NPS_Public_POIs answered 0 places for the whole country, and 115 trailheads of the Smokies would have gone). No network."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geomatch, netfetch

D = tempfile.mkdtemp()
said, asked = [], []
netfetch._dir = lambda: D
netfetch.wait = lambda *a, **k: None
netfetch.note = said.append
BOX = (-84.0, 35.0, -83.0, 36.0)
POINT = dict(type="Feature", properties=dict(POINAME="Alum Cave Trailhead"), geometry=dict(type="Point", coordinates=[-83.45, 35.63]))
layer = {}      # url: (its features in the box, how many it has in all: None = the count is refused)


class R:
    def __init__(self, js): self.js = js
    def json(self): return self.js


def get(url, params=None, **k):
    here, total = layer[url.removesuffix("/query")]
    asked.append(params.get("returnCountOnly", "features"))
    if "returnCountOnly" in params:
        assert "geometry" not in params and params["where"] == "1=1"        # the whole layer, not the box
        if total is None:
            raise netfetch.FetchError("403")
        return R(dict(count=total))
    return R(dict(type="FeatureCollection", features=here))


netfetch.get = get
read = lambda url, **k: geomatch.esri(url, BOX, "POINAME", **k)

layer["u/pois/0"] = ([POINT], 9000)
assert len(read("u/pois/0")) == 1 and asked == ["features"]                 # an answer with places asks nothing more
layer["u/pois/0"] = ([], 0)                                                 # emptied: the last good copy, and it is said
assert len(read("u/pois/0")) == 1 and len(said) == 1 and "last good copy" in said[0] and "emptied" in said[0], said
geomatch._emptied.cache_clear(); layer["u/pois/0"] = ([], 8000)             # the places of this box are really gone
assert len(read("u/pois/0")) == 0
layer["u/other/0"] = ([], 5); n = len(asked)
assert len(read("u/other/0")) == 0 and len(read("u/other/0", where="A=1")) == 0
assert asked[n:].count("true") == 1                                         # the whole layer is counted once a run
layer["u/refuses/0"] = ([], None)
assert len(read("u/refuses/0")) == 0                                        # no count: the answer is taken, as before
layer["u/fire/0"] = ([], 0)
assert len(read("u/fire/0", may_empty=True)) == 0                           # a list of what is closed now may be empty
layer["u/new/0"] = ([], 0)                                                  # never read before: a failure, as a server that is down
try:
    read("u/new/0"); raise SystemExit("an emptied layer without a copy was taken for a layer with nothing here")
except netfetch.FetchError as e:
    assert "emptied" in str(e)
print("ok: test_emptied_layer")
