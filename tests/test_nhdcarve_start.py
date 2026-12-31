"""NHD's channel cut into the terrain (scripts/nhdcarve.py): the cut has to start in the water, not beside it, and
belong to the creek whose water it is. On made-up ground, no downloads:
  1. a creek whose bed the DEM loses on a sloping floodplain: the water drifts off NHD's line, and is only called gone
     once it is 200 ft away. The cut started there, beside the water, and never held it;
  2. a small creek joining just above: the river's departure was put on the small creek's line, refused because HR
     gives that line little water, and the river's own line was never asked;
  3. a bump across a river inside the river's own mapped water: it is cut; in a lake's water nothing is;
  4. a creek across a slope of 4 % that falls to the side as well: too steep for the trench, and a cut that is only
     non-ascending lowers nothing there, so the water took the steeper way beside the line at once;
  5. a creek that turns off NHD's line in a bed of its own while NHD's line runs on over even ground: NHD's line is the
     one that is off, and nothing is cut. It is cut where the water's bed is lost along half of its way, where most
     of its way lies in a bed but half of NHD's stretch does too, and where the water ran on beside the line, in no
     bed, before it left in one (its way counts from the line's bed, not from where it is 200 ft off);
  6. a creek that leaves its line, comes back and leaves it again within 1,000 ft: the first cut brings the water on
     to the second place, and stays there for the next;
  7. a line that lost its water: the cut that turned the water is undone, not one that lies nearer or beside it (the
     Meadow River, West Virginia); it goes back in where that didn't bring the water back; every cut that is dropped
     leaves an event.
Run:
    .venv/bin/python tests/test_nhdcarve_start.py"""
import os, sys
os.environ.setdefault("AREA", "la"); os.environ.setdefault("AREA_SETUP", "1")      # (no built map needed)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder
import nhdcarve as nc
from config import CRS, REGIONS

N = 160                                                              # cells a side (10 m)
bx = next(iter(REGIONS.values()))["bbox"]                            # the middle of a real box: far from its edges
X0, Y1 = round((bx[0] + bx[2]) / 2, -1), round((bx[1] + bx[3]) / 2, -1)
T = rasterio.Affine(10.0, 0, X0, 0, -10.0, Y1)
rr, cc = np.mgrid[0:N, 0:N].astype(float)
line = lambda *rc: shapely.LineString([T * (c + 0.5, r + 0.5) for r, c in rc])
MID = 80


def condition(z):
    vf = ViewFinder(affine=T, shape=z.shape, crs=CRS, nodata=np.float32(-99999.0))
    g = Grid(viewfinder=vf)
    f = g.fill_depressions(g.fill_pits(Raster(z.astype(np.float32), viewfinder=vf)))
    return np.asarray(g.resolve_flats(f, eps=1e-5, max_iter=5000)).astype(np.float64)


def channels(lines, polys=()):
    """lines: (id, name, geometry, HR km2, successors); polys: (geometry, ftype, is a lake)"""
    hr = gpd.GeoDataFrame({"permanent_identifier": [q[0] for q in lines], "gnis_name": [q[1] for q in lines],
                           "ftype": 460, "fcode": 46006}, geometry=[q[2] for q in lines], crs=CRS)
    idx = {q[0]: i for i, q in enumerate(lines)}
    succ = [[idx[s] for s in q[4]] for q in lines]
    pred = [[i for i, s in enumerate(succ) if j in s] for j in range(len(lines))]
    wp = gpd.GeoDataFrame({"permanent_identifier": [str(i) for i in range(len(polys))], "ftype": [p[1] for p in polys],
                           "body": [p[2] for p in polys]}, geometry=[p[0] for p in polys], crs=CRS)
    lp = [[k for k, p in enumerate(polys) if p[0].intersects(q[2])] for q in lines]
    length = hr.length.values / 1000
    nc.network = lambda bounds: (hr, succ, pred, length, length.copy(), wp, lp)
    nc.hr_table = lambda: {q[0]: (q[3], 0) for q in lines}
    return nc.Channels((N, N), T)


def carried(ch, z, geom, km2):
    """share of a line's length with at least km2 of drainage within a cell of it, after the cuts"""
    zc, res, n = ch.run(z.astype(np.float64), lambda q: (condition(z if q is None else q),), log=lambda m: None)
    _, acc = nc.route(res[0])
    p = shapely.line_interpolate_point(geom, np.arange(100.0, geom.length - 100, 10.0))
    c, r = ~T * (shapely.get_x(p), shapely.get_y(p)); r, c = r.astype(int), c.astype(int)
    m = np.max([acc[r + a, c + b] for a in (-1, 0, 1) for b in (-1, 0, 1)], axis=0) * 1e-4
    return float((m >= km2).mean()), zc


# 1. a floodplain falling south, 0.3 %, and 0.2 % west; the DEM keeps the creek's bed down to row 60 only
valley = 100 - 0.03 * rr + 0.02 * (cc - MID) * (rr > 60) + 0.05 * np.abs(cc - MID) * (rr <= 60)
valley[(cc == MID) & (rr <= 60)] -= 1.5
creek = line((1, MID), (N - 2, MID))
ch = channels([("creek", "Test Creek", creek, 1.0, [])])
_, a0 = nc.route(condition(valley))
low = line((75, MID), (N - 2, MID))
on, zc = carried(ch, valley, low, 0.3)
assert on > 0.95, f"the creek must run on its own line to the end: {on:.2f} of it does"
d = valley - zc
assert d.max() < nc.TRENCH_MAX + 0.01 and np.all(np.abs(np.nonzero(d > 1e-6)[1] - MID) <= 2), "a shallow cut on the line only"

# 2. a small creek comes in at row 55, first in the list
west = line((50, 60), (55, MID))
ch = channels([("small", None, west, 0.05, ["river"]), ("river", "Test Creek", creek, 1.0, [])])
z2 = valley - 0.8 * ((np.abs(rr - 50 - (cc - 60) / 4) < 1) & (cc >= 60) & (cc < MID))
fd, acc = nc.route(condition(z2))
dep = ch.departures(fd, acc)
assert [ch.hr.permanent_identifier.iat[q[0]] for q in dep] == ["river"], dep
br, bc = dep[0][9:11]
assert abs(bc - MID) <= 1 and br < dep[0][1], "the bed cell lies on the creek, above the departure"
on, _ = carried(ch, z2, low, 0.3)
assert on > 0.95, on

# 3. the bed runs on, but 1.5 ft of bank lies across it, and the ground beside it is lower
z3 = 100 - 0.03 * rr + 0.02 * (cc - MID)
z3[cc == MID] -= 1.5
z3[(np.abs(rr - 80) <= 1) & (cc >= MID - 1)] = z3[80, MID] + 1.5 + 0.5
river = line((1, MID), (N - 2, MID)).buffer(12)
for lake, want in ((False, True), (True, False)):
    ch = channels([("river", "Test River", creek, 1.0, [])], [(river, 436 if lake else 460, lake)])
    on, zc = carried(ch, z3, line((90, MID), (N - 2, MID)), 0.3)
    cut = z3 - zc > 1e-6
    if want:
        assert cut.any() and on > 0.95, f"a bump in the river's own water is cut: {on:.2f}"
        assert cut[:78].sum() == 0 or (z3 - zc)[:78].max() < 0.2, "and the river's bed is not trenched"
    else:
        assert not cut.any(), "a lake's water is never cut"

# 4. 4 % south and 3 % west below row 60; the way to the southwest is steeper than the line's
z4 = 100 - 0.4 * rr + 0.3 * (cc - MID) * (rr > 60) + 0.5 * np.abs(cc - MID) * (rr <= 60)
z4[(cc == MID) & (rr <= 60)] -= 1.5
ch = channels([("creek", "Test Creek", creek, 1.0, [])])
on, zc = carried(ch, z4, low, 0.3)
assert on > 0.95, f"the creek must hold its line across the slope: {on:.2f} of it does"
assert 0 < (z4 - zc).max() < 1.0, "with a cut no deeper than the side slope asks for"

# 5. the bed turns southwest at row 60 and runs on beside NHD's line, 250 m west of it, 2 ft deep
way = np.where(rr <= 60, MID, np.maximum(MID - (rr - 60), MID - 25))
z5 = 100 - 0.05 * rr + 0.05 * np.abs(cc - way)
bed = 0.6 * (np.abs(cc - way) < 1)
nhds = 0.8 * ((np.abs(cc - MID) < 1) & (rr >= 100) & (rr <= 145))
by = np.where(rr <= 60, MID, np.where(rr <= 110, np.maximum(MID - (rr - 60), MID - 4),
                                      np.maximum(MID - 4 - (rr - 110), MID - 25)))      # 130 ft beside the line first
off = 100 - 0.05 * rr + 0.05 * np.abs(cc - by) - 0.6 * ((np.abs(cc - by) < 1) & ((rr <= 60) | (rr > 110)))
for why, ground, cut in (("a bed all the way", z5 - bed, False),
                         ("a bed on half of the way", z5 - bed * ((rr < 85) | (rr > 135)), True),
                         ("most of the way in a bed, and half of NHD's", z5 - bed * ((rr < 100) | (rr > 120)) - nhds, True),
                         ("beside the line in no bed, then off in one", off, True)):
    ch = channels([("creek", "Test Creek", creek, 1.0, [])])
    on, zc = carried(ch, ground, low, 0.3)
    kinds = [e["kind"] for e in ch.events]
    if cut:
        assert (ground - zc > 1e-6).any() and "in a bed already" not in kinds, (why, on, kinds)
    else:
        assert "in a bed already" in kinds and not (ground - zc > 1e-6).any(), (why, on, kinds)

# 6. below row 60 the valley winds west, back to the line at row 86 and west again within 300 m
bend = MID - np.interp(rr, [60, 74, 78, 89, 114, N], [0, 14, 14, 0, 25, 25])
z6 = 100 - 0.04 * rr + 0.05 * np.abs(cc - bend)
z6[(cc == MID) & (rr <= 60)] -= 1.5
ch = channels([("creek", "Test Creek", creek, 1.0, [])])
fd, acc = nc.route(condition(z6))
dep = ch.departures(fd, acc)
assert len(dep) == 1 and dep[0][4], "the water comes back to the line once"
on, _ = carried(ch, z6, low, 0.3)
assert on > 0.95, f"the second departure is cut as well: {on:.2f} of the line has the water"

# 7. a river down column 40 is turned east along row 60 by a cut there (1), and on south down column 80, over another
#    cut (2) that lies nearer to the river's dry bed: it is the first one's doing, as is the water column 80 gained
river, dry = line((1, 40), (N - 2, 40)), line((61, MID), (N - 2, MID))
ch = channels([("river", "Test River", river, 1.0, []), ("creek", "Test Creek", dry, 1.0, [])])
south = np.full((N, N), 4, np.uint8)
south[:60, :40], south[:60, 41:] = 1, 16                             # (the ground above row 60 drains to the river)
turned = south.copy(); turned[60, 40:MID] = 1
a0, a1 = nc._accumulate(south, nc.DR, nc.DC), nc._accumulate(turned, nc.DR, nc.DC)
R, ids = ch._line_samples()[1], ch._line_samples()[3]
row = np.array([R[ch._line_samples()[0] == p].min() for p in range(len(ids))])
lay = {(60, c): {1: 90.0} for c in range(45, 60)} | {(r, c): {2: 80.0} for r in range(90, 100) for c in (50, MID)}
harmed, helped = (ids == 0) & (row > 60), ids == 1
assert harmed.any() and helped.any()
assert ch.whose(harmed, south, a0, a1, turned, lay) == {1: np.flatnonzero(harmed).tolist()}
assert ch.whose(helped, turned, a1, a0, turned, lay) == {1: np.flatnonzero(helped).tolist()}
assert set(ch.whose(harmed, south, a0, a1, turned, {(150, 5): {2: 80.0}})) == {None}, "no cut on the water's way"

#    the whole run: a cut that took a line's water is undone, a neighbour that took none stays; it goes back in where
#    the water stays away without it
other = line((1, 30), (N - 2, 30))
for why, beside, back in (("the water stays away without the cut", (1.0, 0.0, 0.0), True),
                          ("the water comes back without the cut", (1.0, 0.0, 1.0), False)):
    ch = channels([("creek", "Test Creek", creek, 1.0, []), ("other", "Other Creek", other, 5.0, [])])
    ids, seen, cut_ids = ch._line_samples()[3], [], set()

    def carry(acc, real=ch.carry):
        v = real(acc)
        v[ids == 1] = 5.0 * beside[min(len(seen), 2)]
        seen.append(v)
        return v

    def whose(sel, fd, acc, other_, now, owner):
        cut_ids.update(k for o in owner.values() for k in o)
        return {min(cut_ids): np.flatnonzero(sel & (ids == (1 if fd is not now else 0))).tolist()}
    ch.carry, ch.whose = carry, whose
    on, zc = carried(ch, valley, low, 0.3)
    kinds = [e["kind"] for e in ch.events]
    assert len(cut_ids) > 1 and kinds.count("no harm") == 1 and kinds.count("put back") == int(back), (why, kinds)
    assert (valley - zc > 1e-6).any(), (why, "the neighbour's cut stays")

# ... and one whose departure is still there after the round is undone, with the reason
ch = channels([("creek", "Test Creek", creek, 1.0, [])])
first = ch.departures(*nc.route(condition(valley)))
ch.departures = lambda fd, acc: first
on, zc = carried(ch, valley, low, 0.3)
assert [e["kind"] for e in ch.events] == ["still leaves"] and not (valley - zc > 1e-6).any(), ch.events
print("test_nhdcarve_start: ok")
