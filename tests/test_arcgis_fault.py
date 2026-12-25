"""netfetch.fetch asks an ArcGIS server again when it says under an HTTP success that it failed itself. No network."""
import json
import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch  # noqa: E402

U = "https://example.com/arcgis/rest/services/x/MapServer/0/query"


def ans(js, code=200, url=U):
    r = requests.Response()
    r.status_code, r._content, r.url = code, js if isinstance(js, bytes) else json.dumps(js).encode(), url
    return r


FAIL, BAD, GOOD = ({"error": {"code": 500, "message": "Error performing query operation", "details": []}},
                   {"error": {"code": 400, "message": "Unable to complete operation."}}, {"features": [1]})
netfetch.wait = lambda *a, **k: None


def run(*answers, **kw):
    left, n = list(answers), [0]

    def request(method, url, **k):
        n[0] += 1
        return left.pop(0)
    netfetch.request = request
    return netfetch.fetch("GET", U, **kw).json(), n[0]


assert run(ans(GOOD)) == (GOOD, 1)
assert run(ans(FAIL), ans(GOOD)) == (GOOD, 2)                     # the Forest Service's catalog on 2026-12-25
assert run(ans(FAIL), ans(FAIL), ans(FAIL)) == (FAIL, 3)          # it stays: the answer goes to the caller, as before
assert run(ans(FAIL), tries=1) == (FAIL, 1)
assert run(ans(BAD)) == (BAD, 1)                                  # a wrong question isn't asked again
assert run(ans(FAIL), ok=lambda r: r.ok) == (FAIL, 1)             # a caller's own test decides
assert run(ans(FAIL, url="https://example.com/api")) == (FAIL, 1)  # not an ArcGIS server
assert not netfetch.arcgis_fault(ans(b"\x89PNG")) and not netfetch.arcgis_fault(ans([1])) and not netfetch.arcgis_fault(ans(b"{oops"))
print("ok: test_arcgis_fault")
