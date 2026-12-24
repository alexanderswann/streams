"""stored.sample_image() on a mosaic that answers error 400 to a batch with no point on any raster (the Forest Service's
burn severity services, 2026-12-24): such a batch is read and empty, not failed; a batch the server does not answer is
failed; a service without getSamples fails whole. And on a mosaic that opens at most 20 rasters a request and leaves out
the points on the others (Oregon's 2024 imagery, the same day): they are asked again until all are read."""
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
# batch 0 fails until a value is known, then is asked with that point in front; 1 and 3 are asked again for what was left out
assert calls == [B, B, B - 2, B, B + 1, B, B - 2, 50, 51, B, B + 1], calls

# batch 2 gets no answer: the only failure
dead = {2 * B + 5.0}
v, bad = run()
assert bad == 1 and np.isfinite(v).sum() == 3, bad

# no point has a value, or the service has no getSamples: every batch counts, once asked each
value, dead = {}, set()
v, bad = run()
assert bad == 5 and not np.isfinite(v).any() and len(calls) == 5, (bad, calls)

# at most 20 rasters a request: each raster holds 8 points in a row, every 10th point is NoData, batch 2 is on no raster
RASTERS = 20
real = fetch


def limited(method, url, **kw):
    P = json.loads(kw["data"]["geometry"])["points"]
    calls.append(len(P))
    opened, got = [], []
    for i, (x, _y) in enumerate(P):
        if x not in value:
            continue
        r = int(x) // 8
        if r not in opened and len(opened) < RASTERS:
            opened.append(r)
        if r in opened:
            got.append({"locationId": i, "value": value[x]})
    return R({"samples": got} if got else E400)


netfetch.fetch = limited
value = {float(i): "NoData" if i % 10 == 0 else str(i % 251) for i in range(len(pts)) if not 2 * B <= i < 3 * B}
v, bad = run()
want = np.array([np.nan if x not in value or value[x] == "NoData" else float(value[x]) for x, _y in pts])
assert bad == 0 and np.array_equal(v, want, equal_nan=True), (bad, np.isfinite(v).sum(), np.isfinite(want).sum())
assert len(calls) <= 3 * 3 + 2 + 1, calls          # 400 points on 50 rasters: three asks a batch
print("ok")
