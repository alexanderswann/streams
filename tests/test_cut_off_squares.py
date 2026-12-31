"""GBIF records whose coordinates are cut off at 0.01 degree (MARIS's and USGS NAS's: gbiffish.CUT_OFF): the square they stand
for, the creek a square belongs to, and what the maps say of it (spread.tiers): on the one creek, near several, a lake's."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd, shapely
from shapely.geometry import LineString, Point, box
import gbiffish, spread
from config import CRS

MARIS, NAS = "Multistate Aquatic Resources Information System - MARIS - Fish", "USGS Nonindigenous Aquatic Species database"
# which way a dataset's grid points read: cut off (towards zero: the square north-west of the point), rounded, exact
la, lo, how = gbiffish.placed([34.14, 34.139999, 34.14, 34.14123, 34.14], [-84.66, -84.660004, -84.66, -84.66, -84.66],
                              [MARIS, NAS, "INSDC Sequences", MARIS, "Fishes of Vermont"])
assert list(how) == ["square", "square", "coarse", "", "coarse"]
assert np.allclose(la[:2], 34.145) and np.allclose(lo[:2], -84.665) and np.allclose([la[2], lo[2]], [34.14, -84.66]) and la[3] == 34.14123

at = gpd.GeoSeries([Point(-118.305, 34.305)], crs=4326).to_crs(CRS).iloc[0]          # a square's centre
sq = spread.squares(gpd.GeoSeries([at], crs=CRS))[0]
w, s, e, n = sq.bounds
assert 900 < e - w < 960 and 1090 < n - s < 1130 and sq.contains(at)
def reaches(*rows):
    """(sid, name, sq km, x0, y0, x1, y1, in a lake): lines in metres from the square's centre, running downstream."""
    return gpd.GeoDataFrame(dict(sid=[r[0] for r in rows], name=[r[1] for r in rows], area_full_km2=[float(r[2]) for r in rows], water_aug=15.0,
                                 in_lake=[bool(r[7:] and r[7]) for r in rows], length=1000.0),
                            geometry=[LineString([(at.x + r[3], at.y + r[4]), (at.x + r[5], at.y + r[6])]) for r in rows], crs=CRS)
def record(kind=spread.SQUARE, water="", sp="brook", year=2004):
    return gpd.GeoDataFrame([dict(kind=kind, water=water, year=year, place=None, label=f"MARIS (state agency surveys) {year}: {sp} trout", spp={sp}, kinds=set(),
                                  geometry=at)], crs=CRS)
code = {"brook": "K", "brown": "N"}
import troutspecies
BK = troutspecies.CODE["brook"]

# a survey that names its creek and no place, put on that creek's own line (finds.somewhere): a nameless reach on the line is the creek, one 660 ft
# beside it is not; a site there may be 1,000 ft out
for off, some, on in ((200, True, False), (200, False, True), (60, True, True)):
    here, near, _ = spread.tiers(reaches(("t", None, 0.6, -400, off, 0, off)), record("IDFG survey", "South Fork Horseshoe Creek").assign(somewhere=some))
    assert bool(here) == on and not near, (off, some, here, near)

# one named creek (two pieces in the square, one past it) and a nameless trickle: on the creek, on its pieces in the square
one = reaches(("a", "Dead Run", 9, -300, 400, 0, 0), ("b", "Dead Run", 9.5, 0, 0, 300, -600), ("c", "Dead Run", 10, 300, -600, 900, -3000),
              ("t", None, 0.6, -400, -100, 0, 0))
here, near, desc = spread.tiers(one, record())
assert here == {"a": "brook 2004", "b": "brook 2004"}, here
assert near["a"] == near["b"] == f"{BK}:0:o1" and near["c"].startswith(f"{BK}:0:d") and near["t"].startswith(f"{BK}:0:u"), near
assert desc == ["MARIS (state agency surveys) 2004, Dead Run, within about half a mile"], desc
# ... beside an exact record of the creek: the exact one's year, and no words about the square
rec = pd.concat([record(), record("CT DEEP survey", "Dead Run", year=1998).set_geometry([Point(at.x + 1, at.y)], crs=CRS)], ignore_index=True)
here, near, desc = spread.tiers(one, rec)
assert here == {"a": "brook 2004", "b": "brook 1998"} and "b" not in near and near["a"] == f"{BK}:0:o1", (here, near)

# a nameless line over 0.8 sq mi beside it, or a second name: near, as before, on the biggest stream, naming them
two = pd.concat([one, reaches(("u", None, 3, -400, -300, -200, -100))], ignore_index=True)
here, near, desc = spread.tiers(two, record())
assert not here and near["b"] == f"{BK}:0:n1" and desc == ["MARIS (state agency surveys) 2004, on Dead Run or an unnamed creek, within about half a mile"], (here, near, desc)
three = pd.concat([one, reaches(("o", "Ott Fork", 1, -400, -300, -200, -100))], ignore_index=True)
here, near, desc = spread.tiers(three, record())
assert not here and desc == ["MARIS (state agency surveys) 2004, on Dead Run or Ott Fork, within about half a mile"], (here, desc)
# ... unless the record names its water
here, near, desc = spread.tiers(three, record(water="Ott Fork"))
assert here == {"o": "brook 2004"} and "Ott Fork, within" in desc[0], (here, desc)
# no name in the square: one line over 0.8 sq mi (two pieces, one after the other) is the creek; two branches are not
line = reaches(("x", None, 4, -300, 400, 0, 0), ("y", None, 4.5, 0, 0, 300, -600), ("t", None, 0.6, -400, -100, 0, 0))
here, near, desc = spread.tiers(line, record())
assert set(here) == {"x", "y"} and desc == ["MARIS (state agency surveys) 2004, within about half a mile"], (here, desc)
fork = reaches(("x", None, 4, -300, 400, 0, 0), ("z", None, 4, -400, -100, 0, 0), ("y", None, 9, 0, 0, 300, -600))
here, near, desc = spread.tiers(fork, record())
assert not here and near["y"] == f"{BK}:0:n1", (here, near)
# only trickles: near; only a lake's reach, or nothing: no creek's
assert not spread.tiers(reaches(("t", None, 0.6, -400, -100, 0, 0)), record())[0]
lake = reaches(("l", "Mill Pond", 9, -300, 400, 0, 0, True), ("m", "Mill Creek", 9, 3000, 0, 4000, 0))
here, near, desc = spread.tiers(lake, record())
assert not here and not near, (here, near)

# whose the square is: a lake's where no creek runs through it outside the lake
pond = box(at.x - 200, at.y - 200, at.x + 100, at.y + 100)
g = gpd.GeoSeries([at], crs=CRS)
assert list(spread.lake_alone(g, lake[lake.sid.eq("m")], [pond])) == [0] and list(spread.lake_alone(g, one, [pond])) == [None]
assert list(spread.lake_alone(g, lake, [pond])) == [0] and list(spread.lake_alone(g, one.iloc[:0], [pond, pond.buffer(50)])) == [None]      # (two lakes: neither)

# the reader: the square's middle, its dataset's short name
import fishspecies, netfetch, wqpfish
rec = lambda ds, la, lo: dict.fromkeys(gbiffish.FIELDS) | dict(datasetKey=ds, species="Salvelinus fontinalis", year=2004, decimalLatitude=la, decimalLongitude=lo)
gbiffish.taxon_keys, gbiffish._dataset_titles = lambda: {"Salmonidae": 1}, lambda k: {"m": MARIS, "n": NAS, "v": "Fishes of Vermont"}
netfetch.fresh_copy, wqpfish.common_name = lambda *a: [rec("m", 34.299999, -118.300004), rec("n", 34.3, -118.3), rec("v", 34.3, -118.3), rec("v", 34.30123, -118.3)], lambda s: "brook trout"
g = gbiffish.records((-119, 34, -118, 35), box(-1e9, -1e9, 1e9, 1e9))
assert sorted(zip(g.kind, g.label)) == [("GBIF record", "Fishes of Vermont 2004"), ("GBIF record (coarse)", "Fishes of Vermont 2004"),
    (spread.SQUARE, "MARIS (state agency surveys) 2004"), (spread.SQUARE, "USGS nonindigenous species list 2004")], g
assert (g[g.kind.eq(spread.SQUARE)].distance(at) < 1).all()

# the measure behind CUT_OFF: points cut off at 0.01 degree along a creek read north-west, rounded ones centred
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import gbif_cutoff
rng = np.random.default_rng(1)
y = rng.uniform(34, 36, 400)
x = -84 + 0.3 * np.sin(y * 9)
creek = [LineString([(-84 + 0.3 * np.sin(v * 9), v) for v in np.linspace(33.9, 36.1, 3000)])]
cut = pd.DataFrame(dict(dataset="cut", lat=np.floor(y * 100) / 100, lon=np.ceil(x * 100) / 100))
rnd = pd.DataFrame(dict(dataset="rounded", lat=y.round(2), lon=x.round(2)))
r = gbif_cutoff.shares(pd.concat([cut, rnd]), creek).groupby("dataset")[list(gbif_cutoff.SQUARES)].mean()
assert r.loc["cut", "NW"] == 1 and r.loc["cut"].drop("NW").max() < 0.95 and r.loc["rounded"].idxmax() == "centred" and r.loc["rounded", "centred"] == 1, r
print("test_cut_off_squares: ok")
