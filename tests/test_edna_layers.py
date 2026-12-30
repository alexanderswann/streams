"""The eDNAtlas's samples: every location layer of a species is read (its NHDPlusV2 layer beside its NHDPlusHR one,
2026-12-29: only the second had been), each sample once, and a "not found" speaks for its one species: never a trout
record, never a survey that found no trout (troutdata._edna, edna_layers, dna_none)."""
import os, sys
os.environ.setdefault("AREA", "lexington_va")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
from shapely.geometry import Point
import troutdata as T, troutspecies


def L(i, name, parent=-1, group=False):
    return dict(id=i, name=name, parentLayerId=parent, type="Group Layer" if group else "Feature Layer")


EAST = [L(0, "Atlantic Salmon (ASAL) NHDPlusV2 streamlines"), L(5, "Brook Trout (BRKT)", group=True),
        L(6, "(BRKT) NHDPlusV2 streamlines", 5), L(7, "(BRKT) NHDPlusHR locations [includes AK]", 5),
        L(15, "Chum Salmon(CHUM) NHDPlusV2 streamlines"), L(27, "Salmonidae Marker (SLMD)", group=True),
        L(28, "(SLMD) NHDPlusV2 streamlines", 27), L(31, "sampling sites spaced at 1-km intervals")]
WEST = [L(20, "Rainbow Trout/Steelhead (RNBT)", group=True), L(21, "(RNBT) NHDPlusV2 streamlines", 20),
        L(35, "Yellowstone Cutthroat Trout (YSCT)", group=True), L(36, " (YSCT) NHDPlusHR locations", 35),
        L(19, "Brook Trout (BRKT)", group=True), L(22, "(BRKT) NHDPlusV2 streamlines", 19),
        L(104, "Olympic Mudminnow (OMMW)", group=True), L(106, "(BULL) NHDPlusHR locations", 104)]
got = {(c, w, i): n for c, n, w, i in T.edna_layers(EAST)}
assert got == {("ASAL", "v2", 0): "Atlantic salmon", ("BRKT", "v2", 6): "brook trout", ("BRKT", "hr", 7): "brook trout",
               ("CHUM", "v2", 15): "chum salmon"}, got
got = {(c, w, i): n for c, n, w, i in T.edna_layers(WEST)}
assert got == {("RNBT", "v2", 21): "rainbow trout", ("YSCT", "hr", 36): "Yellowstone cutthroat trout",
               ("BRKT", "v2", 22): "brook trout"}, got          # the mudminnow's mislabelled layer is no bull trout

x0, y0 = [(a + b) / 2 for a, b in zip(T._area_u.bounds[:2], T._area_u.bounds[2:])]
D20, D21 = 1594339200000, 1625875200000         # 2020-07-10, 2021-07-10
def pts(code, rows, **cols):
    return gpd.GeoDataFrame([{code: r[0], "ID_Tag": r[1], "Date_Collected": r[2], "GNIS_NAME": r[3], "Agency": "Trout Unlimited",
                              "FEAT_TYPE": r[4] if len(r) > 4 else "Stream", **cols} for r in rows],
                            geometry=[Point(x0 + 100 * int(r[1][-1]), y0) for r in rows], crs=T.CRS)
LAYERS = {("East", 6): pts("BRKT", [(3, "A1", D20, "Trout Run"), (2, "A2", D20, "Trout Run"), (4, "A3", D20, "Trout Run"),
                                    (2, "A5", D21, "Long Pond", "Waterbody")]),
          ("East", 7): pts("BRKT", [(3, "A4", D21, " ")], FEAT_NAME="Little Run tributary", GNIS_NME_H=" "),
          ("East", 0): pts("ASAL", [(3, "A6", D20, "Big River"), (2, "A7", D20, "Big River")]), ("East", 15): T._EMPTY,
          # the national service holds the eastern samples too: the same ID tags
          ("s_01", 22): pts("BRKT", [(3, "A1", D20, "Trout Run"), (2, "A2", D20, "Trout Run")]),
          ("s_01", 21): pts("RNBT", [(2, "A1", D20, "Trout Run")]), ("s_01", 36): T._EMPTY}
def last_good(name, fn, what):
    return EAST if name.endswith("East") else WEST
asked = []
def try_(key, url, where="1=1", fields="*", whole=False):
    svc, i = url.split("/MapServer/")
    asked.append(key)
    return LAYERS[(svc[-4:], int(i))]
T.netfetch.last_good, T._try = last_good, try_
T._sal_ev.clear()
T._dna.clear()
ev, wa = T._edna()
assert len(set(asked)) == len(asked) == 7, asked           # a cache of its own for every layer
e = pd.concat(ev)
assert e.trout.all() and wa == []
assert sorted(e.label) == ["DNA test for brook trout: found, 2020 (USFS eDNAtlas; Trout Unlimited)",
                           "DNA test for brook trout: found, 2021 (USFS eDNAtlas; Trout Unlimited)"], sorted(e.label)
assert set(e.water) == {"Trout Run", "Little Run tributary"} and T.waternames.side_stream("Little Run tributary") == "Little Run"     # (a tributary of Little Run is not Little Run)
assert set(e.kind) == {"USFS eDNAtlas"} and not e.kind.str.endswith("survey").any() and not e.wild_brook.any()
assert all(troutspecies.named(x) == {"brook"} for x in e.label)
s = pd.concat(T._sal_ev)
assert list(s.label) == ["DNA test for Atlantic salmon: found, 2020 (USFS eDNAtlas; Trout Unlimited)"]

# the tests that did not find the species: apart from every trout record, one row a sample, streams only
T._done = ([], [])
n = T.dna_none()
assert sorted(zip(n.species, n.year, n.water)) == [("Atlantic salmon", 2020, "Big River"), ("brook trout", 2020, "Trout Run"),
                                                   ("rainbow trout", 2020, "Trout Run")], n
assert not set(n.columns) & {"trout", "wild_brook"}         # nothing a trout record's reader could take for one

# on the card: the newest test of each species, in one line a year; none for a species found there that year or later
line = T.dna_words
assert line([("brook trout", 2020, "DNA test")], None) == "DNA test for brook trout: not found, 2020"
assert line([("brook trout", 2018, "DNA test"), ("brook trout", 2020, "DNA test"), ("bull trout", 2020, "DNA test"), ("rainbow trout", 2017, "DNA test")], "brown 2021") \
    == "DNA test for brook trout and bull trout: not found, 2020 · DNA test for rainbow trout: not found, 2017"
assert line([("brook trout", 2020, "DNA test")], "brook 2020, brown 2024") is None
assert line([("brook trout", 2020, "DNA test")], "brook 2015") == "DNA test for brook trout: not found, 2020"
assert line([("Yellowstone cutthroat trout", 2020, "DNA test")], "cutthroat 2022, ysc 2022") is None
assert line([("Yellowstone cutthroat trout", 2020, "DNA test"), ("brook trout", 2020, "DNA test")], "brook") \
    == "DNA test for Yellowstone cutthroat trout: not found, 2020"          # found, no year said
assert line([("brook trout", 2019, "survey"), ("bull trout", 2019, "DNA test")], None) \
    == "DNA test for bull trout: not found, 2019 · Survey for brook trout: not found, 2019"
assert line([], None) is None

# on the reaches (11_context.py): a test's words, by name within 1.5 km, whatever the map; no trout column reads one
import ast, difflib, finds, functools, re
import numpy as np
from shapely.geometry import LineString
src = ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "11_context.py")).read())
want = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "STOCKED_KIND", "trout_attrs", "dna_attrs", "whole_area", "GENERIC", "SEEN", "DOC_NONE", "DNA_NONE", "NOT_EXACT"}
body = [n for n in src.body if getattr(n, "name", None) in want
        or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in want]
s = gpd.GeoDataFrame(dict(sid=["a", "b", "c", "d"], name=["Trout Run", "Trout Run", "Mill Run", None], area_km2=9), crs=T.CRS, geometry=[
    LineString([(x0, y0), (x0 + 900, y0)]), LineString([(x0 + 2000, y0), (x0 + 2900, y0)]),
    LineString([(x0, y0 + 250), (x0 + 900, y0 + 250)]), LineString([(x0 + 9000, y0), (x0 + 9900, y0)])])
for CA in (False, True):
    ns = dict(gpd=gpd, stocked=__import__("stocked"), same_water=T.waternames.same_water, CRS=T.CRS, pd=pd, np=np, re=re, os=os, MAP_OUT="/nowhere", difflib=difflib, functools=functools, troutdata=T, troutspecies=troutspecies, finds=finds, statestreams=__import__("statestreams"), side_stream=T.waternames.side_stream, long_name=T.waternames.long_name, short_name=T.waternames.short_name, kept_finds=lambda s: (), state_of=lambda s: {}, CA=CA)
    exec(compile(ast.Module(body, []), "11_context", "exec"), ns)
    ns["trout_ev"] = pd.concat([e, T._ev(pts("x", [(1, "A1", D20, "Trout Run")]), "VT survey", "Mill Run", 2019, True, "VT survey 2019: brown trout")])
    ns["dna_ev"] = n.assign(kind=ns["DNA_NONE"], trout=False, lake=False, label=list(zip(n.species, n.how)), wild_brook=False)
    t = ns["trout_attrs"](s).set_index("sid")
    # (the 2021 find was in a tributary of Little Run that no map draws: no word on Trout Run, the nearest reach)
    assert t.trout_found["a"] == 2020 and t.trout_found["b"] == 2020 and t.trout_found["c"] == 2019 and t.trout_absent.isna().all(), t
    assert "not found" not in " ".join(t.trout_ev.dropna())
    d = ns["dna_attrs"](s, t.spp_found.reindex(s.sid))
    # (brook trout were found there that year; the Atlantic salmon test was the Big River's, which is not drawn: the
    # nearest reach and its creek within 1.5 km)
    assert d["a"] == "DNA test for Atlantic salmon and rainbow trout: not found, 2020", d
    assert d["b"] == "DNA test for Atlantic salmon: not found, 2020" and not isinstance(d["c"], str) and not isinstance(d["d"], str), d
print("test_edna_layers: ok")
