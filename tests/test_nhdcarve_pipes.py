"""A creek through a pipe (scripts/nhdcarve.py, through_pipes): the pipe is the creek's way where the same creek goes in and comes
out of it, and only there. On made-up ground, no downloads:
  1. which pipes count: the same name on both sides, or no names and one line in and one out with no more water; not a longer one, not
     one with another creek's name in it, not an aqueduct's, not one that a second line joins or leaves by;
  2. a creek under a railway bank that stands across it: with the pipe the water goes on in the creek's own bed, without it along
     the bank and off; the ground beside the creek stays as it is.
Run:
    .venv/bin/python tests/test_nhdcarve_pipes.py"""
import os, sys
os.environ.setdefault("AREA", "la"); os.environ.setdefault("AREA_SETUP", "1")      # (no built map needed)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, geopandas as gpd, rasterio, shapely
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder
import nhdcarve as nc
from config import CRS, REGIONS


def pipes(lines):
    """lines: {id: (ftype, name, length m, HR km2, the next lines)} -> the ids that count"""
    ids = list(lines); at = {q: i for i, q in enumerate(ids)}
    succ = [[at[n] for n in lines[q][4]] for q in ids]
    pred = [[i for i, s in enumerate(succ) if j in s] for j in range(len(ids))]
    col = lambda k: [lines[q][k] for q in ids]
    return {ids[i] for i in nc.through_pipes(col(0), col(1), succ, pred, [m / 1000 for m in col(2)], np.array(col(3), float))}


nan = float("nan")
homer = {"a": (460, "Homer Gap Run", 900, 14, ["p"]), "p": (428, None, 239, 14, ["b"]), "b": (460, "Homer Gap Run", 110, 14.2, [])}
assert pipes(homer) == {"p"}
assert pipes({**homer, "p": (428, None, 600, 14, ["b"])}) == set(), "a long pipe leads a creek away"
assert pipes({**homer, "p": (428, None, 239, 14, ["q"]), "q": (420, None, 200, 14, ["b"])}) == {"p", "q"}, "two pieces of one pipe"
assert pipes({**homer, "p": (428, None, 239, 14, ["q"]), "q": (420, None, 300, 14, ["b"])}) == set(), "... too long together"
assert pipes({**homer, "p": (428, "Mill Race", 239, 14, ["b"])}) == set(), "another water's pipe"
assert pipes({**homer, "b": (460, "Little Juniata River", 110, 80, [])}) == set(), "the pipe is the creek's mouth, not a crossing"
assert pipes({k: (v[0], "West Branch Aqueduct", *v[2:]) for k, v in homer.items()}) == set(), "an aqueduct is no creek"
brook = {"a": (460, None, 900, 1.0, ["p"]), "p": (420, None, 40, 1.0, ["b"]), "b": (460, None, 300, 1.2, [])}
assert pipes(brook) == {"p"} and pipes({**brook, "b": (460, None, 300, nan, [])}) == {"p"}
assert pipes({**brook, "b": (460, None, 300, 2.0, [])}) == set(), "twice the water below: another creek"
assert pipes({**brook, "c": (460, None, 300, 1.0, ["b"])}) == set(), "a second line joins at its lower end"
assert pipes({**brook, "a": (460, None, 900, 1.0, ["p", "c"]), "c": (460, None, 90, 1.0, [])}) == {"p"}
assert pipes({**brook, "p": (420, None, 40, 1.0, ["b", "c"]), "c": (460, None, 90, 1.0, [])}) == set(), "the pipe parts"
assert pipes({"p": (420, None, 40, 1.0, ["b"]), "b": (460, None, 300, 1.2, [])}) == set(), "nothing goes in"

# 2. a valley falling south at 1 %, a bed 1.5 m deep down the middle, and a bank 6 m high across it at rows 80-84 that falls to the west
N, MID = 160, 80
bx = next(iter(REGIONS.values()))["bbox"]
T = rasterio.Affine(10.0, 0, round((bx[0] + bx[2]) / 2, -1), 0, -10.0, round((bx[1] + bx[3]) / 2, -1))
rr, cc = np.mgrid[0:N, 0:N].astype(float)
line = lambda *rc: shapely.LineString([T * (c + 0.5, r + 0.5) for r, c in rc])
ground = 100 - 0.1 * rr + 0.03 * np.abs(cc - MID)
ground[cc == MID] -= 1.5
bank = (rr >= 80) & (rr <= 84) & (cc > 20)
ground[bank] = np.maximum(ground[bank], 98.0)


def condition(z):
    vf = ViewFinder(affine=T, shape=z.shape, crs=CRS, nodata=np.float32(-99999.0))
    g = Grid(viewfinder=vf)
    return np.asarray(g.resolve_flats(g.fill_depressions(g.fill_pits(Raster(z.astype(np.float32), viewfinder=vf))), eps=1e-5, max_iter=5000)).astype(np.float64)


def run(under):
    """the share of the creek below the bank that carries its water, and the ground cut; under: the pipe's ftype"""
    rows = [("a", 460, line((1, MID), (78, MID)), 1.0), ("p", under, line((78, MID), (86, MID)), 1.0), ("b", 460, line((86, MID), (N - 2, MID)), 1.2)]
    hr = gpd.GeoDataFrame({"permanent_identifier": [q[0] for q in rows], "gnis_name": "Test Creek", "ftype": [q[1] for q in rows], "fcode": 46006},
                          geometry=[q[2] for q in rows], crs=CRS)
    wp = gpd.GeoDataFrame({"permanent_identifier": [], "ftype": [], "body": []}, geometry=[], crs=CRS)
    km = hr.length.values / 1000
    nc.network = lambda bounds: (hr, [[1], [2], []], [[], [0], [1]], km, np.cumsum(km), wp, [[], [], []])
    nc.hr_table = lambda: {q[0]: (q[3], 0) for q in rows}
    ch = nc.Channels((N, N), T)
    z = ground.astype(np.float64)
    zc, res, _ = ch.run(z, lambda q: (condition(z if q is None else q),), log=lambda m: None)
    _, acc = nc.route(res[0])
    low = np.max([acc[95:N - 3, MID + d] for d in (-1, 0, 1)], axis=0) * 1e-4
    return ch, float((low >= 0.5).mean()), z - zc


ch, on, cut = run(428)
assert [int(i) for i in ch.pipes] == [1] and on > 0.95, f"the creek goes on in its own bed below the bank: {on:.2f} of it does"
assert cut.max() > 3 and np.all(np.abs(np.nonzero(cut > 1e-6)[1] - MID) <= 1), "cut on the creek's line only"
real, nc.through_pipes = nc.through_pipes, lambda *a: []
_, off, cut0 = run(428)
nc.through_pipes = real
assert off < 0.1 and cut0.max() < 1e-6, f"without the rule the water goes off along the bank ({off:.2f} of the bed carries it)"
print("nhdcarve pipes: ok")
