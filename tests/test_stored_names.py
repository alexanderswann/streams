"""11g_stored --names: names taken again from the kept layer files, only where the file is the one the table came from; no
count changes, and nothing else of the table (2026-12-25)."""
import os, sys, ast, tempfile
os.environ.setdefault("AREA", "la")
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "scripts"))
import pandas as pd, geopandas as gpd
from shapely.geometry import LineString, box
import stored

src = open(os.path.join(here, "..", "scripts", "11g_stored.py")).read()
fns = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ("put", "old_table", "names_again")]
assert len(fns) == 3
with tempfile.TemporaryDirectory() as d:
    os.makedirs(f"{d}/context/stored")
    reaches = gpd.GeoDataFrame({"sid": ["a", "b"]}, crs=32611, geometry=[
        LineString([(100, 100), (200, 100)]), LineString([(9000, 9000), (9100, 9000)])])
    f = gpd.GeoDataFrame({"BASIN": ["Lake", None], "NAME": [None, "Otter Creek"], "_layer": ["x", "y"]}, crs=32611,
                         geometry=[box(0, 0, 900, 900), box(0, 0, 500, 500)]).to_crs(4326)
    for k in ("same", "other", "fewer"):
        f.to_file(f"{d}/context/stored/{k}.gpkg", driver="GPKG", layer=k)
    pd.DataFrame(dict(sid=["a", "b"], same_n=[2, 0], same_what=["", ""], other_n=[1, 0], other_what=["old", ""],
                      fewer_n=[2, 0], fewer_what=["old", ""], nofile_n=[3, 3], nofile_what=["n", "n"], img_v=[1.5, None])
                 ).to_csv(f"{d}/t.csv.gz", index=False)
    pd.DataFrame(dict(key=["same", "other", "fewer", "nofile", "img"], features=[2, 2, 5, 9, 1])).to_csv(f"{d}/m.csv", index=False)
    before = pd.read_csv(f"{d}/t.csv.gz")
    ns = dict(pd=pd, gpd=gpd, os=os, sys=sys, stored=stored, reaches=reaches, MAP_OUT=d, TABLE=f"{d}/t.csv.gz", AREA="t",
              MANIFEST=f"{d}/m.csv", rows=[{"key": k} for k in ("same", "other", "fewer", "nofile", "img")], _trim=lambda: None)
    exec(compile(ast.Module(fns, []), "names", "exec"), ns)
    ns["names_again"]()
    t = pd.read_csv(f"{d}/t.csv.gz")
    assert t.same_what.fillna("").tolist() == ["Otter Creek", ""], t.same_what.tolist()
    assert t.same_by.fillna("").tolist() == ["x 1; y 1", ""], t.same_by.tolist()          # ... and the counts by layer, beside them
    pd.testing.assert_frame_equal(t.drop(columns=["same_what", "same_by"]), before.drop(columns="same_what"))
    assert t.columns.drop("same_by").tolist() == before.columns.tolist()
    ns["names_again"]()
    pd.testing.assert_frame_equal(pd.read_csv(f"{d}/t.csv.gz"), t)                         # a second time: nothing new
    ns["reaches"] = reaches.iloc[::-1]
    try:
        ns["names_again"]()
        raise AssertionError("a table of other reaches must stop it")
    except SystemExit as e:
        assert "other reaches" in str(e)
print("test_stored_names OK")
