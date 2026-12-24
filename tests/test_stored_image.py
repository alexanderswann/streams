"""stored.sample_image() on a mosaic that answers error 400 to a batch with no point on any raster (the Forest Service's
burn severity services, 2026-12-24): such a batch is read and empty, not failed; a batch the server does not answer is
failed; a service without getSamples fails whole."""
import os, sys, json
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np
import stored, netfetch


class R:
    ok, status_code = True, 200

    def __init__(self, js):
        self.js, self.text = js, json.dumps(js)

    def json(self):
        return self.js


E400 = {"error": {"code": 400, "message": "Invalid or missing input parameters.", "details": []}}
value, dead, calls = {}, set(), []      # x -> value; x whose batches get no answer; points per request


def fetch(method, url, **kw):
    P = json.loads(kw["data"]["geometry"])["points"]
    assert len(P) <= stored.SAMPLE_BATCH + 1
    calls.append(len(P))
    if any(x in dead for x, _y in P):
        raise netfetch.FetchError("no usable answer")
    got = [{"locationId": i, "value": value[x]} for i, (x, _y) in enumerate(P) if x in value]
    return R({"samples": got} if got else E400)


netfetch.fetch, netfetch.wait = fetch, lambda *a, **k: None
B = stored.SAMPLE_BATCH
pts = [(float(i), 40.0) for i in range(4 * B + 50)]


def run():
    calls.clear()
    return stored.sample_image("https://x/ImageServer", pts, "t")


# values in batches 1 and 3 only; the first batch is empty, and so are 2 and the short last one
value = {B + 7.0: "3", B + 9.0: "NoData", 3 * B + 0.0: "2 5", 3 * B + 399.0: "4"}
v, bad = run()
assert bad == 0, bad
assert {i: x for i, x in enumerate(v) if np.isfinite(x)} == {B + 7: 3.0, 3 * B: 2.0, 3 * B + 399: 4.0}
assert len(calls) == 6 and calls[0] == B and calls[-1] == B + 1, calls      # batch 0 once more, with the known point

# batch 2 gets no answer: the only failure
dead = {2 * B + 5.0}
v, bad = run()
assert bad == 1 and np.isfinite(v).sum() == 3, bad

# no point has a value, or the service has no getSamples: every batch counts, once asked each
value, dead = {}, set()
v, bad = run()
assert bad == 5 and not np.isfinite(v).any() and len(calls) == 5, (bad, calls)
print("ok")
