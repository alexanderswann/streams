"""geomatch.esri: one record its server can't write out costs that record, not the layer (2026-12-30: a road of 6 feet among 3,924 of
the Pennsylvania Game Commission's; every page with it in answered "Failed to execute query"). No network."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geomatch, netfetch

D = tempfile.mkdtemp()
said, asked, waits = [], [], []
netfetch._dir = lambda: D
netfetch.wait = lambda s, *a, **k: waits.append(s)
netfetch.note = said.append
BOX = (-78.9, 40.2, -76.2, 41.95)
layer = {}      # url: (how many records, which of them the server fails on, whether it says that there are more)


class R:
    def __init__(self, js): self.js = js
    def json(self): return self.js


def get(url, params=None, **k):
    n, bad, says = layer[url.removesuffix("/query")]
    if "returnCountOnly" in params:
        return R(dict(count=n))
    a, k = params["resultOffset"], min(params["resultRecordCount"], 1000)
    asked.append((a, k))
    if any(a <= b < a + k for b in bad):
        return R(dict(error=dict(code=400, message="Failed to execute query.", details=[])))
    js = dict(type="FeatureCollection", features=[dict(type="Feature", id=i, properties=dict(N=i), geometry=dict(
        type="Point", coordinates=[-77.0, 41.0])) for i in range(a, min(a + k, n))])
    if says and a + k < n:
        js["exceededTransferLimit"] = True
    return R(js)


netfetch.get = get


def read(name, n, bad, says=True):
    asked.clear(); said.clear()
    layer[name] = (n, set(bad), says)
    return sorted(geomatch.esri(name, BOX, "N").N) if n > len(bad) else geomatch.esri(name, BOX, "N")


for says in (True, False):
    for n, bad in ((3924, [791]), (3924, [0]), (3924, [3923]), (3924, [999, 1000]), (3924, [24, 25, 2600]), (40, [39]), (40, [0]), (1000, [999]), (1025, [1024])):
        got = read(f"u/{says}/{n}/{bad}", n, bad, says)
        assert got == [i for i in range(n) if i not in bad], (says, n, bad, len(got))
        assert len(asked) < 45 * len(bad) + 20, (n, bad, len(asked))
        assert sum(s.count(str(b + 1)) for s in said for b in bad) >= len(bad) and all("left out" in s for s in said), said
assert read("u/whole", 2300, []) == list(range(2300)) and asked == [(0, 1000), (1000, 1000), (2000, 1000)] and not said     # nothing else changes

for name, n, bad in (("u/down", 3000, range(3000)), ("u/many", 3000, range(500, 520))):       # down, or many such records: a failure
    try:
        read(name, n, bad)
    except netfetch.FetchError as e:
        assert "Failed to execute query" in str(e) and len(asked) < 60, (name, len(asked))
    else:
        raise AssertionError(name)
print("ok: one record a server can't write out is left out and said; the layer is read")
