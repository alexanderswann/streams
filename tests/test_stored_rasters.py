"""11g_stored.rasters: how a how=raster row stands in the reach table and the manifest. One grid: its value; several: their
mean, and each one in <key>_values.csv.gz; a row that came in part is used but not kept as the good copy; one that failed
is noted, no reach gets a 0 (2026-12-28)."""
import ast, datetime as dt, gzip, hashlib, os, sys, tempfile
os.environ.setdefault("AREA", "la")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
import numpy as np, pandas as pd, netfetch, stored, rasterfiles

src = ast.parse(open(f"{R}/11g_stored.py").read())
fns = [n for n in src.body if isinstance(n, ast.FunctionDef) and n.name in ("rasters", "_points_key", "put")]
assert len(fns) == 3
d, kept = tempfile.mkdtemp(), []
os.makedirs(f"{d}/context/stored")


def keep(name, fetch, what, also=()):
    got = fetch()
    kept.append((name, not isinstance(got, netfetch.Partial)))
    return got.data if isinstance(got, netfetch.Partial) else got


stored._kept = keep
old = {}
netfetch.fresh_copy = lambda name, days: old.get(name)
ns = dict(np=np, pd=pd, os=os, dt=dt, hashlib=hashlib, netfetch=netfetch, stored=stored, rasterfiles=rasterfiles, AREA="m", MAP_OUT=d,
          RASTER_DAYS=365, mid_ll=[(-150.0, 60.0), (-150.1, 60.0), (-150.2, 60.0)], table=pd.DataFrame(dict(sid=["a", "b", "c"])), W=-151, S=59, E=-149, N=61)
exec(compile(ast.Module(fns, []), "rasters", "exec"), ns)
row = dict(id="AK-1", key="k", url="https://x.gov/{1..2}.tif", layer="", where="", fields="")


def run(ans):
    def sample(r, pts, bbox, ua):
        if isinstance(ans, Exception):
            raise ans
        return ans
    rasterfiles.sample = sample
    return ns["rasters"](row)


cols, m, msg = run(dict(names=["one"], files=1, note="", values=[[0.0, 2.5, None]]))
assert cols["k_v"][:2].tolist() == [0.0, 2.5] and np.isnan(cols["k_v"][2]), cols
assert m["features"] == m["reaches_touched"] == 2 and m["note"] == "" and kept[-1][1] and not os.listdir(f"{d}/context/stored"), m
cols, m, msg = run(dict(names=["jan", "feb"], files=2, note="", values=[[1.0, 2.0, None], [3.0, None, None]]))
assert cols["k_v"][:2].tolist() == [2.0, 2.0] and np.isnan(cols["k_v"][2])
t = pd.read_csv(f"{d}/context/stored/k_values.csv.gz")
assert list(t) == ["sid", "jan", "feb"] and t.jan.tolist()[:2] == [1.0, 2.0] and t.feb.isna().tolist() == [False, True, True], t
cols, m, msg = run(dict(names=["ppt_01", "ppt_annual"], files=2, note="", values=[[1.0, 2.0, None], [30.0, None, None]], codes=[]))
assert cols["k_v"][0] == 30.0 and np.isnan(cols["k_v"][1]), cols                 # the year's own grid, not a mean with it
run(dict(names=["veg"], files=1, note="", values=[[3.0, 5.0, None]], codes=[dict(Value=3, Fine_LC="Sedge (Wet)")]))
assert pd.read_csv(f"{d}/context/stored/k_codes.csv").Fine_LC.tolist() == ["Sedge (Wet)"]
cols, m, msg = run(dict(names=["jan"], files=2, note="1 of 2 rasters not read (feb: OSError)", values=[[1.0, 1.0, 1.0]]))
assert not kept[-1][1] and m["note"].startswith("1 of 2 rasters not read") and m["features"] == 3, m
cols, m, msg = run(netfetch.FetchError("no usable answer"))
assert np.isnan(cols["k_v"]).all() and m["features"] == 0 and m["note"].startswith("not read (FetchError"), m
cols, m, msg = run(dict(names=["one"], files=1, note="", values=[[None, None, None]]))
assert np.isnan(cols["k_v"]).all() and m["note"] == "no value inside the study area", m
assert len({n for n, _w in kept}) == 1                    # the copy is of these points and this row
ns["mid_ll"][0] = (-150.3, 60.0)
run(dict(names=["one"], files=1, note="", values=[[1.0, 1.0, 1.0]]))
assert len({n for n, _w in kept}) == 2                    # other reaches: another copy
# what was read for these reaches within the year stands: nothing is asked
n = len(kept)
old[kept[-1][0]] = dict(names=["one"], files=1, note="", values=[[7.0, 7.5, 8.0]])
assert run(netfetch.FetchError("must not be asked"))[0]["k_v"].tolist() == [7.0, 7.5, 8.0] and len(kept) == n
print("test_stored_rasters: ok")
