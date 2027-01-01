"""A stream the state lists as warm water, with no trout on record: half the fish score, once (the user, 2026-12-31: "Halve it").
Any record of trout, of any year or kind, keeps the score as it is; another state's creek of the same name is not meant.
.venv/bin/python tests/test_statewarm.py"""
import ast, json, os, re, subprocess, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ.setdefault("AREA", "central_vt")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
import statewarm as W

line = lambda x, y: LineString([(x, y), (x + .001, y + .001)])
rows = [("Lemon Fair River", -73.24, 43.95), ("Otter Creek", -73.05, 43.60), ("Otter Creek", -73.17, 43.90), ("Otter Creek", -76.60, 39.95), ("Mad River", -72.80, 44.20)]
s = gpd.GeoDataFrame(dict(name=[r[0] for r in rows]), geometry=[line(x, y) for _, x, y in rows], crs=4326, index=[7, 3, 9, 1, 5])
# (the states by hand: no outlines are read here)
where = lambda p: np.where(p.to_crs(4326).x < -75, "PA", "VT")
got = W.mark(s, where)
assert list(got.index) == list(s.index) and got.tolist() == ["Vermont", None, "Vermont", None, None], got.tolist()       # above Proctor: cold; Pennsylvania's: not meant

s = pd.concat([s.iloc[[0]]] * 8, ignore_index=True).assign(warm_list="Vermont")
for i, c in enumerate(W.RECORDS):
    s[c] = pd.Series([None] * 8, dtype=object)
    s.loc[i, c] = "x"
assert W.lowers(s).tolist() == [False] * 7 + [True]                                          # each kind of record alone spares it
# a find the card tells without its place on the creek spares it too; surveys that found none don't
CATCH = "Brown trout caught 2024 (22.5 in), somewhere on this water in Vergennes; 2 such catches since 2012 (Vermont's Master Angler program)"
NONE = "VT Fish & Wildlife fish sample 1993: no trout (6 other species)"
said = pd.concat([s.iloc[[7]]] * 6, ignore_index=True).assign(trout_ev=[CATCH, NONE, f"{NONE} · {CATCH}", f"{NONE} · {NONE}", None, ""])
assert W.lowers(said).tolist() == [False, True, False, True, True, True]
assert not W.lowers(s.drop(columns="warm_list")).any() and not W.lowers(s.assign(warm_list=None)).any()       # no list: nothing changes

# in the score: once, never twice, and not on a tailwater (the lines of scoring.score themselves)
src = open(f"{R}/scoring.py").read()
i = src.index("    by_list = statewarm.lowers(s)")
part = src[i:src.index("\n", src.index("warm_f = np.where(by_list"))]
import textwrap
q = s.iloc[[7, 7, 7, 0]].reset_index(drop=True)
ns = dict(statewarm=W, np=np, s=q, WARM_FACTOR=.5, warm_f=np.array([1, .5, 1, 1.0]), tw=pd.Series(["", "", "Big Lake", ""]))
exec(textwrap.dedent(part), ns)
assert ns["warm_f"].tolist() == [.5, .5, 1, 1] and ns["by_list"].tolist() == [True, False, False, False]

# the card's words, and the breakdown adds up to the same factor
m = open(f"{R}/06_map.py").read()
fn = next(n for n in ast.parse(m).body if getattr(n, "name", "") == "warm_line")
ns = dict(pd=pd, degf=lambda c: "72 °F", WT_HOW="estimated")
exec(compile(ast.Module([fn], []), "06_map", "exec"), ns)
say = ns["warm_line"](22.2, .5, "estimated", "Vermont")
assert say == "warm water: Vermont lists this stretch as warm-water habitat, and we have no record of trout here · fish score × 0.5"
assert re.search(r"warm water:[^·]*· fish score × ([\d.]+)", say)[1] == "0.5" and ns["warm_line"](22.2, 1, None, None) == "" and "summer water about" in ns["warm_line"](24, .5)
js = open(f"{R}/map_score.js").read()
assert 'k === "v"' in js and "the state lists it as warm water, and we have no record of trout here" in js and '("v", K[i] == 0.5 and KL[i])' in m and '("x", K[i] == 0.5 and not KL[i])' in m
assert re.search(r'"warm_factor", \*\[c_ for c_ in \("warm_by"', m)          # (the cards' table takes the reason along, not the factor alone)
print("test_statewarm: ok")
