"""tools/worker/compare_builds.py tells a built file from a copy (2026-12-24: two proof builds of central_vt started from
copies of the finished map and stopped before 06_map; the report said "0.000 mi" and "fish score moves 0", having
compared the copies with each other). Run: .venv/bin/python tests/test_compare_builds.py"""
import contextlib, gzip, io, json, os, shutil, sys, tempfile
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
shutil.rmtree(B)
shutil.copytree(A, B)                                    # copies, time stamps kept: nothing was built
rc, t = run()
assert rc == 1 and "NOT BUILT: 3 more files" in t and "lines: NOT COMPARED" in t and "reaches: NOT COMPARED" in t, t
assert "0.000 mi" not in t and "fish score moves" not in t, t
shutil.rmtree(top)
print("test_compare_builds: OK")
