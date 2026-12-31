"""Creeks that came and went with a few metres of routing stay on the map (05_score.py's size floor, 2026-12-31). On
made-up lines, no downloads:
  1. a small creek NHD maps as year-round along half its length or more is kept wherever the vote's three vertices fall;
     not where the class covers less of it, where the line under it is a ditch or a river's centre line, where it runs
     along a big river, or beside a line already kept;
  2. a creek whose middle lies past the map's own outline is drawn as far as the outline, in its own direction; one with
     only a tip inside isn't, nor one the outline doesn't touch, and an area without an outline of its own is as it was.
Run:
    .venv/bin/python tests/test_floor_kept.py"""
import ast, os, sys
os.environ.setdefault("AREA", "la"); os.environ.setdefault("AREA_SETUP", "1")      # (no built map needed)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd, shapely
import areaclip, statehydro
from config import CRS

# 05_score.py's functions, read from the file (it is a script), with its own constants
src = open(os.path.join(HERE, "..", "scripts", "05_score.py"), encoding="utf-8").read()
want = {"vertices3", "vote", "nhd_says", "channel_word", "floor_lines", "along_river", "year_round", "beside", "name_by_share",
        "name_keeps", "pond_stretches", "creek_parts", "nhd_keeps"}
const = {"SIDE_RATIO", "NAME_SHARE", "BUILT_FTYPES", "CHANNEL_WORDS", "BUILT_FCODE"}
ns = dict(np=np, pd=pd, gpd=gpd, shapely=shapely, CRS=CRS, statehydro=statehydro, _STATE_PER=gpd.GeoDataFrame(),
          vert=lambda g, f: shapely.line_interpolate_point(g, f, normalized=True))
for n in ast.parse(src).body:
    names = {t.id for a in getattr(n, "targets", []) for t in ast.walk(a) if isinstance(t, ast.Name)}
    if (isinstance(n, ast.FunctionDef) and n.name in want) or names & const:
        exec(compile(ast.Module([n], []), "05_score", "exec"), ns)

line = lambda *xy: shapely.LineString(xy)
NONE = np.array([], dtype=object)


def nhd(*rows):
    """(ftype, fcode, class, geometry) of NHD lines, as the floor's vote reads them."""
    g = gpd.GeoDataFrame({"gnis_name": [None] * len(rows), "ftype": [r[0] for r in rows], "fcode": [r[1] for r in rows],
                          "flow": [r[2] for r in rows]}, geometry=[r[3] for r in rows], crs=CRS)
    return ns["floor_lines"](g, True)


def kept(lines, geom=line((0, 1000), (0, 0)), km2=0.6, big=NONE, big_km2=np.array([])):
    lakes = (NONE, np.array([], dtype=bool))
    return bool(ns["nhd_keeps"](np.array([geom], dtype=object), np.array([km2]), lines, big, big_km2, lakes)[0])


# 1. a creek 1,000 m long, 10 m beside NHD's line, which is year-round along `wet` (from, to) and intermittent elsewhere
def part(*wet, code=(460, 46006)):
    dry = zip([1000] + [b for _, b in wet], [a for a, _ in wet] + [0])
    return [(460, 46003, "intermittent", line((10, a), (10, b))) for a, b in dry if a > b] + \
        [code + ("perennial", line((10, a), (10, b))) for a, b in wet]


VOTED, MISSED = ((560, 0),), ((1000, 760), (490, 260))      # the vote reads it at 750, 500 and 250 m
assert kept(nhd(*part(*VOTED))), "two of the three vertices on the year-round line: the vote"
assert kept(nhd(*part(*MISSED))), "none of the three, and half of its length: the class along it"
assert not kept(nhd(*part(MISSED[0]))), "less than half of its length"
assert not kept(nhd(*part())), "no year-round line at all"
# a ditch lies nearer than the year-round line; a river's centre line has the river's class
assert not kept(nhd(*part(*MISSED), (336, 33600, None, line((2, 1000), (2, 0))))), "the line under it is a ditch"
assert not kept(nhd(*part(*MISSED, code=(558, 55800)))), "a river's centre line says nothing of a creek beside it"
# along a river of 100 km2, 100 m away; the same river across its end does no harm
river = lambda *xy: dict(big=np.array([line(*xy)], dtype=object), big_km2=np.array([100.0]))
assert not kept(nhd(*part(*MISSED)), **river((100, 1200), (100, -200))), "a river's side arm"
assert kept(nhd(*part(*MISSED)), **river((-500, -20), (500, -20))), "a creek running into the river"
assert not kept(nhd(*part(*MISSED)), big=np.array([line((20, 1000), (20, 0))], dtype=object), big_km2=np.array([2.0])), \
    "beside a line already kept"
# too short to say: under NAME_MIN_M without its last NAME_END_M
assert not ns["year_round"](np.array([line((0, 280), (0, 0))], dtype=object), nhd(*part((1000, 0))), nhd(*part()).iloc[:0])[0]

# 2. an outline: x under 1,000
box = shapely.box(-5000, -5000, 1000, 5000)
areaclip.outline = areaclip.own_outline = lambda crs=None: box
areaclip.river = lambda crs=None: None
out = line((200, 0), (900, 0), (3000, 0))                 # 800 m inside, its middle past the outline
back = line((3000, 100), (900, 100), (200, 100))          # the same one flowing in
tip = line((850, 200), (3000, 200))                       # 150 m inside
far = line((2000, 0), (3000, 0))
own = line((-2000, 300), (1500, 300))                     # its middle inside: as before, whole
twice = line((700, 400), (1200, 400), (1200, 500), (600, 500), (600, 600), (4000, 600))     # two stretches inside
got = areaclip.reaches_in([out, back, tip, far, own, twice], 200.0)
assert [g is not None for g in got] == [True, True, False, False, False, True], got
assert list(got[0].coords) == [(200, 0), (900, 0), (1000, 0)], got[0]
assert list(got[1].coords) == [(1000, 100), (900, 100), (200, 100)], "in its own direction"
assert got[5].length == 900 and got[5].coords[0] == (1000, 500), "its longest stretch"
assert areaclip.inside(got[[0, 1, 5]]).all(), "its middle now lies in the map, for the steps after this one"
areaclip.own_outline = lambda crs=None: None
assert all(g is None for g in areaclip.reaches_in([out, own], 200.0)), "a state line, or only boxes: as before"
print("test_floor_kept: ok")
