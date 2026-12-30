"""The walk in to public water (creekfacts.py walks(), "wi"): the feet of a route, off trails and roads, over land not on record as open; and the
words the card and the list make of it.
    .venv/bin/python tests/test_walk_in.py
"""
import json, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "lexington_va")
import numpy as np, shapely
from pyproj import Transformer
import approach_routes as A, creekfacts as C

tr = Transformer.from_crs(4326, "+proj=laea +lat_0=44 +lon_0=-110 +units=m", always_xy=True)
FT = 3.28084


def land(**k):
    """A Land of plain boxes in metres: open, private, limited, lake, parcel."""
    L = C.Land.__new__(C.Land)
    g = [(shapely.box(*b), v, name == "lake") for name, v in (("open", 3), ("private", 2), ("limited", 1), ("lake", 0)) for b in k.get(name, [])]
    L.pc, L.k, L.lake = np.array([a for a, _, _ in g], object), np.array([b for _, b, _ in g]), np.array([c for _, _, c in g], bool)
    L.parcels = np.array([shapely.box(*b) for b in k.get("parcel", [])], object)
    return L


def routes(segs, ends):
    """approach_routes.pack's dict from (kind, parent or -1, points in metres) and each route's last segment."""
    ll = lambda p: np.round(np.column_stack(tr.transform(*np.array(p, float).T, direction="INVERSE"))[:, ::-1] * 1e5).astype(np.int64)
    G = [ll(p) for _, _, p in segs]
    g = []
    for i, (_, par, _) in enumerate(segs):
        if par >= 0:
            assert (G[i][0] == G[par][-1]).all()
        g.append(A.encode(np.diff(G[i] if par >= 0 else np.vstack([[0, 0], G[i]]), axis=0)))
    return {"k": "".join(str(k) for k, _, _ in segs), "p": [i - p if p >= 0 else 0 for i, (_, p, _) in enumerate(segs)], "g": g, "r": [[s, 0] for s in ends]}


# ---- encode and back ----
rng = np.random.default_rng(4)
want = [rng.integers(-4_500_000, 4_500_000, (n, 2)) for n in (1, 3, 2, 40)]
d, n = C._decode([A.encode(w) for w in want])
assert n.tolist() == [1, 3, 2, 40] and (d == np.vstack(want)).all()

# ---- a road over private land, then off trail: 600 m of private land, 400 m of open land, the creek; a side way on open land only ----
R = routes([(1, -1, [(-900, 0), (0, 0)]), (2, 0, [(0, 0), (600, 0), (1000, 0)]), (3, 1, [(1000, 0), (1200, 0)]), (2, 0, [(0, 0), (0, 500)]), (2, 0, [(0, 0), (0, 20)])],
           [2, 1, 3, 0, -1, 4])
L = land(open=[(600, -500, 3000, 500), (-60, 30, 60, 900)], private=[(-2000, -500, 600, 30)])
w = C.walks(R, L, tr)
# (the last 40 m before the open land are within the outlines' error; the first metres by the open side way's too)
assert abs(w[0] - 545 * FT) < 90 and w[0] % 50 == 0 and w[1] == w[0], w
assert w[2] is None and w[3] is None and w[4] is None and w[5] is None, w                  # open land; the road is never judged; no route; 20 m

# ---- no record at all counts as not open, limited land too; a lake and a strip between two outlines don't ----
one = lambda **k: C.walks(routes([(2, -1, [(0, 0), (1000, 0)])], [0]), land(**k), tr)[0]
far = (-3000, -3000, -2900, -2900)                                                             # (some land, far away)
assert abs(one(open=[far]) - 1000 * FT) < 60 and abs(one(open=[far], limited=[(-100, -100, 1100, 100)]) - 1000 * FT) < 60
assert one(open=[(-100, -100, 500, 100), (530, -100, 1100, 100)]) is None, "a 100 ft strip is the outlines' own error"
assert one(open=[(-100, -100, 500, 100)], lake=[(500, -100, 1100, 100)]) is None, "a walk over a lake's outline is a walk on its shore"
assert abs(one(open=[(-100, -100, 1100, 100)], parcel=[(300, -100, 700, 100)]) - 320 * FT) < 90, "a county's private parcel wins over the outline of public land"

# ---- only on public water: add() leaves it out on a private creek, and on a map without routes ----
src = open(f"{ROOT}/scripts/creekfacts.py").read()
assert 'in ("o", "h") else None' in src
assert re.search(r"creekfacts\.add\(X3D, MAP_OUT, _routes\)", open(f"{ROOT}/scripts/06_map.py").read())

# ---- the words ----
if not shutil.which("osascript"):
    print("   skipped the page's words (no JavaScript here)")
else:
    sh = open(f"{ROOT}/scripts/map_shell.js").read()
    fn = re.search(r"  function walkWords\(p\) \{.*?\n  \}\n", sh, re.S).group(0)
    js = fn + "JSON.stringify([{}, {wi: 100}, {wi: 950}, {wi: 8550}].map(walkWords))"
    a = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert a[0] == "" and "about 100 ft of it" in a[1] and "about 950 ft of it" in a[2] and "about 1.6 mi of it" in a[3], a
    assert all("not recorded as open to the public" in x and "private" not in x for x in a[1:]), "no record isn't the same as private"
    li = open(f"{ROOT}/scripts/map_list.js").read()
    assert ", check the walk in" in li and 'LAND[(x.r.la || "")[0]]' in li
print("test_walk_in: ok")
