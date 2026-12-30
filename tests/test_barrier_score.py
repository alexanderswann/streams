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
                nat_c=[0] * n, nat_found=[0] * n, n_norec=[0] * n)
    return pd.DataFrame({**base, **k})


def test_native():
    """Raised: trout native here, found above a natural barrier. Not raised: other trout, no barrier, a find below the fall or a stocking
    list alone (nat_found 0), or a later survey that found none."""
    s = rows(spp_found=["brook 2020", "brown 2020", "brook 2020", None, "rainbow 2019", "brook 2020", "brook 2012"], brook_found=[N, N, N, 2012, N, N, N],
             nat_c=[1, 1, 0, 1, 1, 1, 1], nat_found=[1, 1, 0, 1, 1, 0, 1], trout_found=[2020, 2020, 2020, 2012, 2019, N, 2012], trout_absent=[N, N, N, N, N, N, 2020])
    assert list(scoring.barrier_factor(s, ("VA",))) == [1.2, 1, 1, 1.2, 1, 1, 1]
    assert list(scoring.barrier_factor(s, ("CA",))) == [1, 1, 1, 1, 1.2, 1, 1]
    # on a stocked creek a sighting may be a hatchery fish: a survey's find alone counts
    f = rows(spp_found=["rainbow 2024"] * 4, nat_c=[1] * 4, nat_found=[1] * 4, trout_found=[2024] * 4)
    f["trout_stocked"], f["stock_prog"], f["trout_survey"] = [N, 2026, N, 2026], [None, None, "CA:plan", None], [N, N, N, 2023]
    assert list(scoring.barrier_factor(f, ("CA",))) == [1.2, 1, 1, 1.2]
    r = rows(spp_found=["rainbow 2019", "rainbow 2019, rbd"], nat_c=[1, 1], nat_found=[1, 1], trout_found=[2019, 2019])
    assert list(scoring.barrier_factor(r, ("ID",))) == [1, 1.2]           # Idaho's rainbows: the redband alone


def test_empty_is_off():
    """Above a waterfall with no trout on record: nothing, until the user decides; with the switch on x0.5, never where the reach has
    trout of its own, and never for a dam (no column of dams is read)."""
    s = rows(nat_c=[1, 1, 1], n_norec=[1, 0, 1], trout_found=[N, N, Y - 1])
    assert scoring.BARRIER_EMPTY_ON is False and list(scoring.barrier_factor(s, ("VA",))) == [1, 1, 1]
    try:
        scoring.BARRIER_EMPTY_ON = True
        assert list(scoring.barrier_factor(s, ("VA",))) == [.5, 1, 1]
        s["trout_water"] = "Wild trout stream"
        assert list(scoring.barrier_factor(s, ("VA",))) == [1, 1, 1]
    finally:
        scoring.BARRIER_EMPTY_ON = False
    assert not any("c_norec" in c for c in scoring.BARRIER_COLS)


def test_one_lowering():
    """A survey with none and a waterfall below never both mark a reach down: the lower of the two counts. A raise stands beside neither."""
    n, b = scoring.one_lowering(np.array([.7, .7, 1, 1, .7]), np.array([.5, 1, .5, 1.2, .8]))
    assert list(n) == [1, .7, 1, 1, .7] and list(b) == [.5, 1, .5, 1.2, 1]


def test_attach_stops():
    """A map without the barriers' tables, or with an older step's, stops; with them each reach gets its own row, one time."""
    with tempfile.TemporaryDirectory() as t:
        s = pd.DataFrame({"sid": ["a:s1", "a:s2"]})
        t2 = pd.DataFrame({"sid": ["a:s2", "a:s2"], "bd": "x", "nat_c": 1, "c_norec": 0, "n_norec": 0})
        for old in (None, t2):
            if old is not None:
                old.to_csv(f"{t}/{scoring.BARRIERS}", index=False)
            try:
                scoring.attach_barriers(s, [t])
                raise AssertionError("went on without the tables")
            except SystemExit as e:
                assert "11g_barriers" in str(e)
        t2.assign(nat_found=1).to_csv(f"{t}/{scoring.BARRIERS}", index=False)
        o = scoring.attach_barriers(s, [t])
        assert list(o.sid) == ["a:s1", "a:s2"] and o.nat_c.isna()[0] and o.nat_c[1] == 1 and o.nat_found[1] == 1


def test_place_of_finds():
    """11g_barriers.py: a native find counts for the barriers below its own place, not for one above it."""
    import ast
    src = ast.parse(open(f"{ROOT}/scripts/11g_barriers.py").read()).body
    fn = [x for x in src if getattr(x, "name", None) == "native_above"]
    b = pd.DataFrame(dict(reach=[1, 1, 0], t=[.3, .8, .5]))        # reach 0 flows into 1; two falls on 1, one on 0
    for at, up, want in (([N, .5], [False, False], [False, True, False]), ([.7, N], [False, True], [True, True, False]), ([.2, N], [False, True], [True, True, True])):
        ns = dict(b=b, nat_at=np.array(at), nat_in=np.array(up))
        exec(compile(ast.Module(fn, []), "11g", "exec"), ns)
        assert [ns["native_above"](k) for k in range(3)] == want, (at, want)


def test_acid():
    """Under 4.5 the measurement outranks the state's list; a trout record always stands."""
    s = rows(trout_water=["Class A", "Class A", None, "Class A", None], trout_found=[N, N, N, Y - 2, N])
    s["acid_ph"] = [4.4, 4.7, 4.7, 4.1, N]
    s["acid_by"] = "probe"
    assert list(scoring.acid_factor(s)) == [.2, 1, .2, 1, 1] and chemistry.PH_SURE == 4.5


def test_popup():
    """map_score.js reads the flags 06_map.py writes, and says why."""
    js, mp = open(f"{ROOT}/scripts/map_score.js").read(), open(f"{ROOT}/scripts/06_map.py").read()
    assert '("f", BA[i] == 1.2), ("e", BA[i] == 0.5)' in mp and "* r.No * r.Ba" in js
    assert "Native trout live above a waterfall here" in js and "barrier" not in re.search(r"if \(r\.Ba > 1\).*?\n.*?\n", js).group(0).lower()
    if not os.path.exists(JSC):
        return
    body = re.search(r"  function fsParts\(p\) \{.*?\n  \}\n", js, re.S).group(0)
    src = ("const num = v => v === '-' || v == null ? null : Number(v), clip = v => Math.min(Math.max(v, 0), 1), rint = Math.round;\n"
           + body + "print(['', ' f', ' e', ' a', ' n2012', ' N4', ' n2012 f'].map(f => fsParts({fx: '1 .8 18 80 20 5 30 0' + f, gr: 3}).x.toFixed(6)).join(' '));")
    with tempfile.NamedTemporaryFile("w", suffix=".js") as f:
        f.write(src); f.flush()
        a, n, e, ac, no, nn, both = map(float, subprocess.run([JSC, f.name], capture_output=True, text=True).stdout.split())
    assert abs(n - min(100, 1.2 * a)) < 1e-4 and abs(e - .5 * a) < 1e-4 and abs(ac - .2 * a) < 1e-4, (a, n, e, ac)
    assert abs(no - .7 * a) < 1e-4 and abs(nn - a) < 3 and abs(both - .84 * a) < 1e-4, (a, no, nn, both)       # (n and a year is the survey's flag, N the northness)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
