"""12_profiles with PROFILE_TERRAIN: a profile whose points are the same keeps the heights and drainage of the files it
is given, and nothing else; one with other points, or a new one, keeps its own (2026-12-25)."""
import copy, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import profilefiles as pf


def prof(i, name, z, km=(0.0, 0.04, 0.08), score=50):
    return dict(id=i, name=name, region="Range", rk="r1", label=name, area_km2=2.0, length_km=km[-1], top_m=round(z[0]),
                bottom_m=round(z[-1]), best_score=float(score), km=list(km), z=list(z), grad=[1.0] * len(km),
                area=[1.0, 1.5, 2.0], lat=[41.0, 41.0001, 41.0002], lon=[-77.0, -77.0001, -77.0002],
                score=[score] * len(km), burn=[-1] * len(km), burn_vals=[], habitat=[-1] * len(km), habitat_vals=[],
                trout=[0] * len(km), perennial=[1] * len(km), drops=[], falls=[], gauges=[])


live = [prof("r1:a:1_1", "A Run", [100.0, 90.0, 80.0]), prof("r1:b:2_2", "B Run", [50.0, 45.0, 40.0])]
with tempfile.TemporaryDirectory() as d:
    pf.write(copy.deepcopy(live), ["r1"], {"r1": "Range"}, d)
    a = prof("r1:a:1_1", "A Run", [101.0, 88.0, 71.0], score=80); a["area_km2"] = 9.9; a["area"] = [1.0, 1.5, 9.9]; a["trout"] = [1, 1, 1]
    b = prof("r1:b:2_2", "B Run", [51.0, 45.0, 39.0], km=(0.0, 0.04, 0.09))
    c = prof("r1:c:3_3", "C Run", [30.0, 20.0, 10.0])
    assert pf.keep_terrain([a, b, c], d) == (1, 2)
    assert a["z"] == [100.0, 90.0, 80.0] and a["area_km2"] == 2.0 and a["area"] == [1.0, 1.5, 2.0]      # the live terrain
    assert (a["top_m"], a["bottom_m"]) == (100, 80)
    assert a["score"] == [80] * 3 and a["trout"] == [1, 1, 1] and a["best_score"] == 80.0                 # the new map's values
    assert b["z"] == [51.0, 45.0, 39.0] and c["z"] == [30.0, 20.0, 10.0]                                  # other points, or new
print("profile terrain: ok")
