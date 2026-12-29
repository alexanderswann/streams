"""The fish score's barrier term and very acid water (scoring.barrier_factor, acid_factor; the user, 2026-12-28), and that
the popup's breakdown (map_score.js) knows both terms.
    .venv/bin/python tests/test_barrier_score.py"""
import os, re, subprocess, sys, tempfile
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "la")
import types
if "config" not in sys.modules:         # the terms need no map's settings
    sys.modules["config"] = types.SimpleNamespace(has=lambda k: False, AREA_STATES=("VA",), REGIONS={}, CRS="EPSG:4326", SHARED="")
    sys.modules["watertemp"] = types.SimpleNamespace()
import chemistry, scoring
Y, N = scoring.THIS_YEAR, np.nan
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"


def rows(**k):
    n = max(len(v) for v in k.values())
    base = dict(spp_found=[None] * n, brook_found=[N] * n, trout_found=[N] * n, trout_absent=[N] * n, trout_water=[None] * n,
                nat_c=[0] * n, c_norec=[0] * n, n_norec=[0] * n)
    return pd.DataFrame({**base, **k})


def test_native():
    """Raised: trout native here, found, above a natural barrier. Not raised: other trout, or no barrier."""
    s = rows(spp_found=["brook 2020", "brown 2020", "brook 2020", None, "rainbow 2019"], brook_found=[N, N, N, 2012, N],
             nat_c=[1, 1, 0, 1, 1])
    assert list(scoring.barrier_factor(s, ("VA",))) == [1.2, 1, 1, 1.2, 1]
    assert list(scoring.barrier_factor(s, ("CA",))) == [1, 1, 1, 1, 1.2]


def test_empty():
    """Halved above a barrier with no record above it; never where the reach has trout of its own."""
    s = rows(c_norec=[1, 1, 1, 0], n_norec=[1, 0, 1, 0], trout_found=[N, N, Y - 1, N])
    keep = scoring.BARRIER_EMPTY_BY
    try:
        scoring.BARRIER_EMPTY_BY = "c_norec"
        assert list(scoring.barrier_factor(s, ("VA",))) == [.5, .5, 1, 1]
        scoring.BARRIER_EMPTY_BY = "n_norec"
        assert list(scoring.barrier_factor(s, ("VA",))) == [.5, 1, 1, 1]
        s["trout_water"] = "Wild trout stream"
        assert list(scoring.barrier_factor(s, ("VA",))) == [1, 1, 1, 1]
    finally:
        scoring.BARRIER_EMPTY_BY = keep


def test_attach_stops():
    """A map without the barriers' tables stops; with them each reach gets its own row, one time."""
    with tempfile.TemporaryDirectory() as t:
        s = pd.DataFrame({"sid": ["a:s1", "a:s2"]})
        try:
            scoring.attach_barriers(s, [t])
            raise AssertionError("went on without the tables")
        except SystemExit as e:
            assert "11g_barriers" in str(e)
        pd.DataFrame({"sid": ["a:s2", "a:s2"], "bd": "x", "nat_c": 1, "c_norec": 0, "n_norec": 0}).to_csv(f"{t}/{scoring.BARRIERS}", index=False)
        o = scoring.attach_barriers(s, [t])
        assert list(o.sid) == ["a:s1", "a:s2"] and o.nat_c.isna()[0] and o.nat_c[1] == 1


def test_acid():
    """Under 4.5 the measurement outranks the state's list; a trout record always stands."""
    s = rows(trout_water=["Class A", "Class A", None, "Class A", None], trout_found=[N, N, N, Y - 2, N])
    s["acid_ph"] = [4.4, 4.7, 4.7, 4.1, N]
    assert list(scoring.acid_factor(s)) == [.2, 1, .2, 1, 1] and chemistry.PH_SURE == 4.5


def test_popup():
    """map_score.js reads the flags 06_map.py writes, and says why."""
    js, mp = open(f"{ROOT}/scripts/map_score.js").read(), open(f"{ROOT}/scripts/06_map.py").read()
    assert '("n", BA[i] == 1.2), ("e", BA[i] == 0.5)' in mp and "* r.Ac * r.Ba" in js
    if not os.path.exists(JSC):
        return
    body = re.search(r"  function fsParts\(p\) \{.*?\n  \}\n", js, re.S).group(0)
    src = ("const num = v => v === '-' || v == null ? null : Number(v), clip = v => Math.min(Math.max(v, 0), 1), rint = Math.round;\n"
           + body + "print(['', ' n', ' e', ' a'].map(f => fsParts({fx: '1 .8 18 80 20 5 30 0' + f, gr: 3}).x.toFixed(6)).join(' '));")
    with tempfile.NamedTemporaryFile("w", suffix=".js") as f:
        f.write(src); f.flush()
        a, n, e, ac = map(float, subprocess.run([JSC, f.name], capture_output=True, text=True).stdout.split())
    assert abs(n - min(100, 1.2 * a)) < 1e-4 and abs(e - .5 * a) < 1e-4 and abs(ac - .2 * a) < 1e-4, (a, n, e, ac)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
