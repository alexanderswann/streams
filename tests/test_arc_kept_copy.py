"""troutdata._arc_all and _gen_layers keep the last whole read of a statewide ArcGIS layer and use it when the server is
out of reach (2026-12-24: with anrmaps.vermont.gov out, 11_context stopped central_vt's offline builds: these layers
kept no copy). Run: ../.venv/bin/python tests/test_arc_kept_copy.py  (no network; a scratch cache folder)."""
import json, os, sys, tempfile
os.environ.setdefault("AREA", "central_vt")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.chdir(sys.path[0])
import netfetch, troutdata as t

tmp = tempfile.mkdtemp(prefix="arc_kept_")
netfetch._dir = lambda: tmp
netfetch.wait = lambda *a, **k: None
U = "https://example.test/arcgis/rest/services/Fish/Stocked/MapServer"
mode, asked = {"m": "up"}, []


class R:
    ok, status_code, headers, text = True, 200, {}, ""
    def __init__(self, js, url=U): self.js, self.url, self.content = js, url, json.dumps(js).encode()
    def json(self): return self.js


def request(method, url, params=None, **k):
    asked.append((url, (params or {}).get("resultOffset")))
    if mode["m"] == "down":
        raise netfetch.NetworkDown("the network didn't answer 5 requests in a row")
    if mode["m"] == "error":
        return R({"error": {"code": 400, "message": "Invalid or missing input parameters."}})
    if not url.endswith("/query"):
        return R({"layers": [{"id": 0}, {"id": 3}], "tables": [{"id": 7}]})
    off = params["resultOffset"]
    if mode["m"] == "error on page 2" and off:
        return R({"error": {"code": 500}})
    return R({"features": [{"attributes": {"NAME": f"Brook {off + i}"}} for i in range(2)], "exceededTransferLimit": off == 0})


netfetch.request = request
whole = [{"NAME": f"Brook {i}"} for i in (0, 1, 2, 3)]


def raises(fn, kind):
    try:
        fn()
    except kind:
        return True
    return False


mode["m"] = "down"
assert raises(lambda: t._arc_all(f"{U}/0"), netfetch.NetworkDown), "no copy and no network: the step still stops"
assert raises(lambda: t._gen_layers(U), netfetch.NetworkDown)
mode["m"] = "error"
assert t._arc_all(f"{U}/0") == [], "a layer that can't be queried, never read: no rows, as before"
mode["m"] = "error on page 2"
assert t._arc_all(f"{U}/0") == whole[:2], "an error on a later page with no copy: the pages read, as before"
mode["m"] = "down"
assert raises(lambda: t._arc_all(f"{U}/0"), netfetch.NetworkDown), "the short read was not kept as a whole one"
mode["m"] = "up"
assert t._arc_all(f"{U}/0") == whole and t._gen_layers(U) == [f"{U}/{i}" for i in (0, 3, 7)]
n = len(asked)
assert t._arc_all(f"{U}/0") == whole and len(asked) == n + 2, "with the server up every build reads it anew"
for m in ("down", "error", "error on page 2"):
    mode["m"] = m
    assert t._arc_all(f"{U}/0") == whole, f"{m}: the kept copy"
    assert t._gen_layers(U) == [f"{U}/{i}" for i in (0, 3, 7)], f"{m}: the kept layer list"
mode["m"] = "down"
assert raises(lambda: t._arc_all(f"{U}/0", fields="NAME"), netfetch.NetworkDown), "another question has its own copy"
assert any("Stocked/MapServer/0" in w for w in netfetch.stale_names()), "the labels say the copy's date"
print("test_arc_kept_copy: OK")
