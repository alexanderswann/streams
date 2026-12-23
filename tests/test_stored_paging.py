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
    ids = [int(x) for x in d["objectIds"].split(",")]
    calls.append(len(ids))
    if set(ids) & whole_only_fails and "maxAllowableOffset" in d:
        assert len(ids) == 1
    elif set(ids) & whole_only_fails:
        return R({"error": {"code": 500, "message": "Error performing query operation"}})
    if set(ids) & always or len(ids) > 1 and set(ids) & bad_ids:
        return R({"error": {"code": 500, "message": "Error performing query operation"}})
    return R({"type": "FeatureCollection", "features": [feat(i) for i in ids]})


netfetch.get, netfetch.post, netfetch.wait = get, post, lambda *a, **k: None
netfetch.note = lambda m: None
netfetch.fetch = lambda m, u, **kw: post(u, **kw)
stored._kept = lambda name, fetch, what: fetch()


def run():
    calls.clear()
    return [f["id"] for f in stored.features("https://x/MapServer/0", "1=1", "*", (0, 0, 1, 1), "t")]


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
N = 0
assert run() == []
N, always = 620, {300}                              # one that never answers: no part of the layer is kept
try:
    run()
    raise SystemExit("a layer with a missing feature was returned")
except netfetch.FetchError as e:
    assert "of 620" in str(e), e
print("test_stored_paging OK")
