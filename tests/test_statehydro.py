"""States' stream maps raise a reach's flow class, never lower it, and say a drier class or a fish flag in the popup
(statehydro.py, 2026-12-10). Run:
    AREA=central_vt .venv/bin/python tests/test_statehydro.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, shapely
import statehydro as sh

reach = shapely.LineString([(0, 0), (1000, 0)])
short = shapely.LineString([(0, 0), (250, 0)])
g = gpd.GeoDataFrame({"src": ["va_dcr", "vt_vhd", "or_odf"], "cls": ["perennial", "intermittent", None],
                      "fish": [None, None, "fish-bearing (survey verified)"]},
                     geometry=[shapely.LineString([(0, 10), (500, 10)]),       # half of the reach: over a third
                               shapely.LineString([(0, -20), (1000, -20)]),    # all of it
                               shapely.LineString([(0, 5), (1000, 5)])], crs=26918)
read, long_ = sh.along([reach, short, None], g, 60.0, 100.0, 200.0)
assert list(long_) == [True, False, False], long_
assert read[2] == {}, read[2]

# perennial along a third or more raises an intermittent reach; nothing raises a perennial one
assert sh.raised(read[0], "intermittent", 1 / 3) == ("perennial", "va_dcr"), sh.raised(read[0], "intermittent", 1 / 3)
assert sh.raised(read[0], "perennial", 1 / 3) == (None, "")
# a state's intermittent on most of a reach NHD leaves unmapped raises it; never one NHD maps intermittent or wetter
only_vt = {k: v for k, v in read[0].items() if k == "vt_vhd"}
assert sh.raised(only_vt, "unmapped", 1 / 3) == ("intermittent", "vt_vhd")
assert sh.raised(only_vt, "intermittent", 1 / 3) == (None, "")
assert sh.raised(only_vt, "perennial", 1 / 3) == (None, "")

# the drier class and the fish flag are words only
w = sh.words(read[0], "perennial")
assert "Vermont's stream map (VHD) has it intermittent" in w and "fish-bearing (survey verified)" in w, w
assert "has it" not in sh.words(read[0], "intermittent"), sh.words(read[0], "intermittent")
# a short reach is read for words, not raised (05_score.py raises only where along() says long enough)
assert read[1] and not long_[1]

# no state lines: nothing read, nothing raised
r0, l0 = sh.along([reach], g.iloc[:0], 60.0, 100.0, 200.0)
assert r0 == [{}] and sh.raised(r0[0], "unmapped", 1 / 3) == (None, "") and sh.words(r0[0], "unmapped") == ""
print("statehydro ok")

# an ephemeral line never "raises" a reach: the map values an unmapped reach above an ephemeral one
eph = {"or_blm": (0.0, "ephemeral", None)}
assert sh.raised(eph, "unmapped", 1 / 3) == (None, ""), sh.raised(eph, "unmapped", 1 / 3)
print("statehydro ephemeral ok")
