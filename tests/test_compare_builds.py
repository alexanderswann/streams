"""tools/worker/compare_builds.py tells a built file from a copy (2026-12-24: two proof builds of central_vt started from
copies of the finished map and stopped before 06_map; the report said "0.000 mi" and "fish score moves 0", having
compared the copies with each other). Run: .venv/bin/python tests/test_compare_builds.py"""
import contextlib, gzip, io, json, os, shutil, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "worker"))
import compare_builds as c, geopandas as gpd, pandas as pd
from shapely.geometry import LineString

top = tempfile.mkdtemp(prefix="compare_builds_")
A, B = (os.path.join(top, x) for x in "AB")


def put(root, when, score=50.0, y=44.0):
    o, d = f"{root}/output/m", f"{root}/data/derived/m/_shared"
    os.makedirs(o, exist_ok=True), os.makedirs(d, exist_ok=True)
    gpd.GeoDataFrame({"sid": [1]}, geometry=[LineString([(-72.9, y), (-72.8, y)])], crs=4326).to_file(f"{o}/streams_drawn.gpkg")
    pd.DataFrame({"sid": [1], "fish_score": [score], "len_m": [8000.0], "water_class": ["x"]}).to_csv(
        f"{o}/stream_reaches_ranked.csv", index=False)
    json.dump({"key": {"version": 25, f"{root}/a.tif": [when, 10]}, "edge": {"r": [[1, 2, 3.0]]}}, open(f"{d}/inflows.json", "w"))
    for dp, _, fs in os.walk(root):
        for i, f in enumerate(fs):
            os.utime(f"{dp}/{f}", (when + i, when + i))


def run():
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        rc = c.compare(A, B, "m")
    return rc, b.getvalue()


put(A, 1.7e9), put(B, 1.7e9 + 100)
rc, t = run()
assert rc == 0 and "NOT BUILT" not in t and "0.000 mi" in t and "3 different" not in t, t     # inflows.json: only its key differs
json.dump({"key": {f"{B}/a.tif": [1, 1]}, "edge": {"r": [[1, 2, 4.0]]}}, open(f"{B}/data/derived/m/_shared/inflows.json", "w"))
rc, t = run()
assert rc == 1 and "inflows.json (values differ)" in t, t
put(B, 1.7e9 + 100, score=40.0)
rc, t = run()
assert rc == 1 and "10+ 1" in t, t                       # a real difference is still found
put(B, 1.7e9 + 100)                                      # one table packed twice: other bytes (gzip keeps the time)
g = [f"{r}/data/derived/m/_shared/bed_steps.csv.gz" for r in (A, B)]


def pack(path, text, when):
    with open(path, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=when) as z:
        z.write(text.encode())


pack(g[0], "a,b\n1,2\n", 1), pack(g[1], "a,b\n1,2\n", 2)
assert open(g[0], "rb").read() != open(g[1], "rb").read()
rc, t = run()
assert rc == 0 and " 0 different" in t, t
pack(g[1], "a,b\n1,3\n", 2)
rc, t = run()
assert rc == 1 and "bed_steps.csv.gz (rows differ)" in t, t
for p in g:
    os.remove(p)
# two real builds that wrote their files in the same step of the clock: built, though the stamps are equal
now = time.time()
put(A, now), put(B, now)
rc, t = run()
assert rc == 0 and "NOT BUILT" not in t and "0.000 mi" in t, t
# stored_manifest.csv: a down server's words name the moment it was asked, and the day of the read is a day
m = [f"{r}/output/m/stored_manifest.csv" for r in (A, B)]
net = "the network didn't answer %d requests in a row; a.gov not tried again before %s)"
rows = lambda n, at, day, one="NetworkDown", two="NetworkDown", feats=7, err="KeyError": pd.DataFrame({
    "key": ["k1", "k2", "k3", "k4"], "features": [feats, 0, 3, 0], "read": [day] * 4,
    "note": ["", f"not read ({one}: " + net % (n, at), f"layer X: {two}; layer Y: {err}; ", f"not read ({err}: x)"]})
rows(5, "20:09:36", "2026-12-24").to_csv(m[0], index=False)
rows(8, "20:18:47", "2026-12-25", two="HostDown").to_csv(m[1], index=False)
rc, t = run()
assert rc == 0 and "stored layers: A 4, B 4; not read, or not all of it: 3 on both sides" in t, t
for kw in (dict(feats=8), dict(err="ValueError")):       # a count, or another kind of fault, is still a difference
    rows(5, "20:09:36", "2026-12-24", **kw).to_csv(m[1], index=False)
    rc, t = run()
    assert rc == 1 and "stored_manifest.csv (rows differ)" in t, t
x = rows(5, "20:09:36", "2026-12-24")
x.loc[1, "note"] = ""                                    # a layer read on one side only
x.to_csv(m[1], index=False)
rc, t = run()
assert rc == 1 and "stored_manifest.csv (rows differ)" in t and "2 on both sides (they prove nothing), 1 only in A" in t, t
# with the network off a server can also be named by the switch itself; a real fault of the same server is a difference
say = lambda s: pd.DataFrame({"key": ["k1"], "features": [0], "read": ["d"], "note": [f"service not listed ({s})"]})
say("NetworkDown: " + (net % (5, "00:44:21"))[:-1]).to_csv(m[0], index=False)
for s, want in (("FetchError: no usable answer from a.gov after 3 tries (ConnectionError: NET_FAIL: a.gov not tried)", 0),
                ("FetchError: no usable answer from a.gov after 3 tries (HTTPError: 500)", 1)):
    say(s).to_csv(m[1], index=False)
    rc, t = run()
    assert rc == want, (s, t)
for p in m:
    os.remove(p)
# the time a file says it was made is left out, in the two files that say one; anything else in them counts
ls, pi = ([f"{r}/output/m/{f}" for r in (A, B)] for f in ("lidar_share.json", "profiles_index.js"))
share = lambda at, v: json.dumps({"05e_trace_lines": {"at": at, "share": v}, "05f_falls": {"at": at, "share": 1.0}})
index = lambda at, L: 'window.PROFILE_INDEX = ' + json.dumps({"generated": at, "good": 55, "profiles": [{"id": "a:b", "L": L}]}) + ";\n"
for (p, f), old_, new_, want in (((ls, share), ("2026-12-24 23:27", 1.0), ("2026-12-25 00:21", 1.0), 0),
                                 ((ls, share), ("2026-12-24 23:27", 1.0), ("2026-12-25 00:21", 0.9), 1),
                                 ((ls, share), ("2026-12-24 23:27", 1.0), ("some other word", 1.0), 1),
                                 ((pi, index), ("2026-12-25 00:42", 6.86), ("2026-12-25 00:55", 6.86), 0),
                                 ((pi, index), ("2026-12-25 00:42", 6.86), ("2026-12-25 00:55", 6.87), 1)):
    for q, v in zip(p, (old_, new_)):
        open(q, "w").write(f(*v))
    rc, t = run()
    assert rc == want and ("(values differ)" in t) == bool(want), (old_, new_, t)
    for q in p:
        os.remove(q)
# the wait-list only an online build writes: the same copy on both sides is named, not counted as a file nobody built;
# another one is a difference
w = [f"{r}/data/derived/m/_shared/pc_pending.json" for r in (A, B)]
open(w[0], "w").write('["a:1"]')
os.utime(w[0], (1.7e9, 1.7e9))
shutil.copy2(w[0], w[1])
rc, t = run()
assert rc == 0 and "NOT BUILT" not in t and "written only with the network, and the same copy on both sides: data/derived/m/_shared/pc_pending.json" in t, t
open(w[1], "w").write('["a:1", "a:2"]')
rc, t = run()
assert rc == 1 and "pc_pending.json (values differ)" in t, t
for p in w:
    os.remove(p)
put(A, 1.7e9)
shutil.rmtree(B)
shutil.copytree(A, B)                                    # copies, time stamps kept: nothing was built
rc, t = run()
assert rc == 1 and "NOT BUILT: 3 more files" in t and "lines: NOT COMPARED" in t and "reaches: NOT COMPARED" in t, t
assert "0.000 mi" not in t and "fish score moves" not in t, t
shutil.rmtree(top)
print("test_compare_builds: OK")
