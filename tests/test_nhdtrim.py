"""scripts/nhdtrim.py: the kept layers stay row for row, a listed layer the file doesn't hold is no fault (NHD_H_0413 and
0414 list a CLIPPOLY without a table: the trim stopped there and left 23 of 38 files whole, 2026-12-24), and one bad
file doesn't keep the others from their trim. Run: .venv/bin/python tests/test_nhdtrim.py"""
import contextlib, io, os, shutil, sqlite3, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, nhdtrim, numpy as np
from shapely.geometry import LineString

top = tempfile.mkdtemp(prefix="nhdtrim_")
A, B = (os.path.join(top, x) for x in "AB")
os.makedirs(A)
rng = np.random.default_rng(1)


def make(path, ghost):
    xy = rng.uniform(0, 1, (400, 2, 2))
    g = gpd.GeoDataFrame({"gnis_name": [f"c{i}" for i in range(400)], "v": rng.uniform(size=400)},
                         geometry=[LineString(p) for p in xy], crs=4326)
    for layer in ("NHDFlowline", "WBDHU4", "NHDStatus", "WBDHU12"):
        g.to_file(path, layer=layer)
    if ghost:
        c = sqlite3.connect(path)
        c.execute("insert into gpkg_contents (table_name, data_type, identifier, srs_id) values ('CLIPPOLY', 'features', 'CLIPPOLY', 4326)")
        c.execute("insert into gpkg_geometry_columns values ('CLIPPOLY', 'geom', 'MULTIPOLYGON', 4326, 0, 0)")
        c.commit(), c.close()


names = [f"NHD_H_{h}_HU4_GPKG.gpkg" for h in ("0108", "0413", "0430")]
for n in names:
    make(f"{A}/{n}", n == names[1])
shutil.copytree(A, B)


def run(*args):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        rc = nhdtrim.main(list(args))
    return rc, b.getvalue()


assert run("--same", A, B)[0] == 0
rc, t = run("--run", *(f"{B}/{n}" for n in names))
assert rc == 0 and t.count("dropped") == 3 and "FAILED" not in t, t
for n in names:
    assert nhdtrim.to_drop(f"{B}/{n}") == [] and nhdtrim.to_drop(f"{A}/{n}"), n
    assert sorted(l for l, _ in gpd.list_layers(f"{B}/{n}").values) == ["NHDFlowline", "WBDHU12"], n
    for layer in ("NHDFlowline", "WBDHU12"):
        a, b = (gpd.read_file(f"{d}/{n}", layer=layer, bbox=(0.2, 0.2, 0.5, 0.6)) for d in (A, B))
        assert len(a) and a.equals(b), (n, layer)                    # the same rows in the same order
rc, t = run("--same", A, B)
assert rc == 0 and "3 files compared, 0 not the same" in t, t
assert run("--run", *(f"{B}/{n}" for n in names))[0] == 0            # trimmed already: nothing to do
# one value changed, or one index page, is seen
for sql in ('update "NHDFlowline" set v = v + 1 where fid = 7', 'delete from "rtree_WBDHU12_geom" where id = 9'):
    shutil.copy(f"{A}/{names[0]}", f"{top}/x.gpkg")
    c = sqlite3.connect(f"{top}/x.gpkg")
    for (trig,) in c.execute("select name from sqlite_master where type = 'trigger'").fetchall():
        c.execute(f'drop trigger "{trig}"')
    assert not nhdtrim.differ(f"{A}/{names[0]}", f"{top}/x.gpkg")
    c.execute(sql), c.commit(), c.close()
    assert nhdtrim.differ(f"{A}/{names[0]}", f"{top}/x.gpkg"), sql
# a broken file is named and left alone, the one after it is trimmed, and the run says it failed
shutil.rmtree(B), shutil.copytree(A, B)
open(f"{B}/{names[1]}", "wb").write(b"not a database" * 99)
rc, t = run("--run", *(f"{B}/{n}" for n in names))
assert rc == 1 and f"FAILED: 1 of 3 files are not trimmed: {names[1]}" in t, t
assert nhdtrim.to_drop(f"{B}/{names[2]}") == [] and sorted(os.listdir(B)) == names, os.listdir(B)
shutil.rmtree(top)
print("test_nhdtrim: OK")
