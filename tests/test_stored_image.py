"""stored.sample_image() on a mosaic that answers error 400 to a batch with no point on any raster (the Forest Service's
burn severity services, 2026-12-24): such a batch is read and empty, not failed; a batch the server does not answer is
failed; a service without getSamples fails whole. And on a mosaic that opens at most 20 rasters a request and leaves out
the points on the others (Oregon's 2024 imagery, the same day): they are asked again until all are read. And where more
rasters than that lie over the same ground (41 yearly burn maps), the points without a value are asked of all of them."""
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
    if method == "GET":
        return R({"capabilities": "Image,Metadata"})          # a single raster: no catalogue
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
    if method == "GET":
        return R({"capabilities": "Image,Metadata"})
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

# 41 yearly rasters over all the points, 20 opened a request (the lowest ids); raster y burned the points where i % 97 == y
YEARS, asked = list(range(1, 42)), []
locks, down = True, []          # does it take a raster list; questions it doesn't answer this time


def yearly(method, url, **kw):
    q = "about" if method == "GET" else url.rsplit("/", 1)[-1]
    if q in down:
        down.remove(q)
        raise netfetch.FetchError("no usable answer")
    if method == "GET":
        return R({"maxMosaicImageCount": 20, "capabilities": "Image,Metadata,Catalog", "fields": [{"name": "Category"}]})
    d = kw["data"]
    if url.endswith("/query"):
        assert d["where"] == "Category = 1" and d["returnIdsOnly"] == "true"
        return R({"objectIds": YEARS[::-1]})
    ids = json.loads(d["mosaicRule"])["lockRasterIds"] if "mosaicRule" in d else YEARS
    if "mosaicRule" in d and not locks:
        return R({"samples": []})
    asked.append(len(ids))
    P = json.loads(d["geometry"])["points"]
    return R({"samples": [{"locationId": i, "value": str(int(x) % 97), "rasterId": int(x) % 97} for i, (x, _y) in enumerate(P)
                          if int(x) % 97 in ids[:20]]})


netfetch.fetch = yearly
v, bad = run()
want = np.array([x % 97 if 1 <= x % 97 <= 41 else np.nan for x, _y in pts])
assert bad == 0 and np.array_equal(v, want, equal_nan=True), (bad, np.isfinite(v).sum(), np.isfinite(want).sum())
assert max(n for n in asked if n < 41) == 20, asked

# a question not answered at once is asked again; what the service is, or its rasters, never told: not whole
for down, n in ((["about", "query", "query"], 0), (["about"] * 3, 1), (["query"] * 3, 1)):
    v, bad = run()
    assert bad == n and not down, (bad, n, down)

# a catalogue that answers no query: identify says how many rasters lie over the points without a value. Few (or none, off
# the image): the batches are read; as many as the service opens, or not told: they aren't known to be whole
real_yearly, over = yearly, [3]


def no_catalogue(method, url, **kw):
    if url.endswith("/query"):
        return R({"error": {"code": 400, "message": "Failed to execute query.", "details": []}})
    if url.endswith("/identify"):
        asks.append(json.loads(kw["params"]["geometry"])["x"])
        return R({"value": "NoData", **({} if over[0] is None else {"catalogItems": {"features": [{}] * over[0]}})})
    return real_yearly(method, url, **kw)


netfetch.fetch = no_catalogue
for over[0], n in ((0, 0), (12, 0), (19, 0), (20, 5), (None, 5)):
    asks = []
    v, bad = run()
    assert bad == n and np.isfinite(v).sum() == sum(1 <= x % 97 <= 20 for x, _y in pts), (over, bad)
    assert all(not 1 <= x % 97 <= 20 for x in asks) and len(asks) <= 3 * 5, asks          # asked of points without a value
netfetch.fetch = yearly

# the same service, but one that takes no raster list: the values of the first 20 years stay, and every batch says it isn't whole
locks = False
v, bad = run()
assert bad == 5 and np.isfinite(v).sum() == sum(1 <= x % 97 <= 20 for x, _y in pts), (bad, np.isfinite(v).sum())
print("ok")
