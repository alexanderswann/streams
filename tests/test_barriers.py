"""The fish barriers' words, breached dams and doubles (barriers.py; the outside check of 2026-12-29).
    .venv/bin/python tests/test_barriers.py"""
import os, sys, tempfile, json, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "or_cascades")
import numpy as np, pandas as pd, geopandas as gpd
import barriers as B, agencyfalls, cardflow
from shapely.geometry import Point

# every word the layers used on the 14 maps on 2026-12-29, and what a visitor is told
WORDS = {
    "SARP": {"Complete barrier": "complete", "Complete": "complete", "Severe Barrier": "complete", "Significant Barrier": "partial", "Moderate barrier": "partial",
             "Minor barrier": "partial", "Partial": "partial", "Insignificant barrier": "passable", "No barrier": "passable", "Barrier - unknown severity": "barrier",
             "Indeterminate barrier": "barrier", "Likely barrier": "barrier", "No upstream habitat": "unknown", "Unknown": "unknown"},
    "SARP passability": {"Complete barrier": "complete", "Partial passability": "partial", "Partial passability - salmonid": "partial",
                         "Seasonably passable - non salmonid": "partial", "Seasonably passable - salmonid": "partial", "No barrier": "passable", "Unknown": "unknown"},
    "USFS": {"Inadequate": "barrier", "Adequate": "passable", "Indeterminate": "unknown", "Resembles natural": "passable"},
    "ODFW": {"Blocked": "complete", "Partial": "partial", "Passable": "passable", "Unknown": "unknown", "UnkAnad": "unknown"},
    "CDFW": {"Total": "complete", "Partial": "partial", "Temporal": "partial", "Temporal & Partial": "partial", "Temporal & Total": "partial",
             "Not a barrier": "passable", "Unassessed": "unknown", "Unknown": "unknown", "Unscreened": "unknown", "Screened": "unknown", "Unknown/Diversion": "unknown",
             "Remediated, fish response unconfirmed": "removed", "Offstream/Unrated": None, "Structure may not still be in existence": "unknown"},
    "MT FWP": {"Complete": "complete", "Partial": "partial", "Unknown": "unknown"},
    "MA DER": {"Moderate Barrier": "partial", "Significant Barrier": "partial"},
    "PA DEP": {"B": "breached", "BP": "breached", "BW": "breached", "NF": "breached", "NB": None, "RA": None, "WA": None, "AN": None, "PN": None,
               "WB": "unknown", "E": "unknown", "NJ": "unknown", "CL": "unknown"}}


def test_words():
    for src, t in WORDS.items():
        for w, want in t.items():
            assert B.said(src, w) == want, (src, w, B.said(src, w))
    assert not B._new, B._new
    # a new word is never a barrier, and is said in the log
    assert B.said("SARP", "Terrible barrier") == "unknown" and B._new == {("SARP", "terrible barrier"): 1}
    B._new.clear()
    assert B.said("SARP", None) == B.said("CDFW", "") == "unknown" and not B._new
    # "complete" only where the source says that nothing passes
    assert {w for t in B.SAID.values() for w, st in t.items() if st == "complete"} == {"complete barrier", "complete", "severe barrier", "blocked", "total"}


P = (-122.0, 45.8)


def layers(**rows):
    """read_all() on made layers: {key: [{field: value}, ...]}, a row's place _at (metres east)."""
    def layer(key, bbox, shared):
        r = rows.get(key, [])
        cols = B.L[key][1].split(",")
        pts = gpd.GeoSeries([Point(P)] * max(len(r), 1), crs=4326).to_crs(32610)
        geo = [Point(pts.iloc[0].x + x.get("_at", 0), pts.iloc[0].y) for x in r]
        return gpd.GeoDataFrame([{c: x.get(c) for c in cols} for x in r], columns=cols, geometry=gpd.GeoSeries(geo, crs=32610).to_crs(4326) if r else [], crs=4326)
    keep = B.layer, agencyfalls.getter
    try:
        B.layer, agencyfalls.getter = layer, lambda *a: lambda key: gpd.GeoDataFrame(dict(Source=[]), geometry=[], crs=4326)
        return B.read_all((-123, 45, -121, 46), rows.pop("states", {"OR", "WA", "CA", "PA", "MA", "NC", "MT", "MD"}), "")
    finally:
        B.layer, agencyfalls.getter = keep


X = dict(BarrierType="Surveyed road/stream crossing", CrossingType="Culvert", Removed="no", Condition="Unknown", Passability="Unknown")
D = dict(BarrierType="Dam", CrossingType="Not applicable (dam)", BarrierSeverity="Not applicable (dam)", Passability="Unknown", Removed="no", Condition="Unknown")


def st(**rows):
    d, n = layers(**rows)
    return dict(zip(d.ref, d.status)) if len(d) else {}, d


def test_sarp():
    s, d = st(sarp_bar=[dict(X, SARPID="a", BarrierSeverity="Barrier - unknown severity", Passability="Partial passability"),
                        dict(X, SARPID="b", BarrierSeverity="Likely barrier"), dict(X, SARPID="c", BarrierSeverity="No upstream habitat"),
                        dict(X, SARPID="d", BarrierSeverity="Complete barrier"), dict(X, SARPID="e", BarrierSeverity="Complete barrier"),
                        dict(X, SARPID="f", BarrierSeverity="Unknown"), dict(X, SARPID="g", BarrierSeverity="No barrier", CrossingType="No crossing"),
                        dict(D, SARPID="h", Condition="Dam breached", Passability="Partial passability"), dict(D, SARPID="i", Condition="Dam failed"),
                        dict(D, SARPID="j", Condition="Dam breached", Removed="yes"), dict(D, SARPID="k", Condition="Poor", Passability="Complete barrier"), dict(D, SARPID="l")],
              sarp_survey=[dict(SARPUniqueID="d", Potential_Project="Severe Barrier", SARP_Score=.05), dict(SARPUniqueID="e", Potential_Project="Significant Barrier", SARP_Score=.32),
                           dict(SARPUniqueID="f", Potential_Project="Completed Projct", SARP_Score=0)])
    assert s == {"sarp/a": "partial", "sarp/b": "barrier", "sarp/c": "unknown", "sarp/d": "complete", "sarp/e": "partial", "sarp/f": "removed",
                 "sarp/h": "breached", "sarp/i": "breached", "sarp/j": "removed", "sarp/k": "complete", "sarp/l": "unknown"}, s
    assert "surveyed: significant barrier, scored 0.32 of 1" in d.note[d.ref == "sarp/e"].iloc[0] and "scored" not in d.note[d.ref == "sarp/d"].iloc[0]


def test_washington():
    """WDFW's natural barriers: how far they stop fish isn't said, some are marked as no barrier, some nobody checked."""
    s, d = st(wdfw_5=[dict(SiteId=1, FeatureType="Natural Barrier", FishPassageBarrierStatusCode=10), dict(SiteId=2, FeatureType="Natural Barrier", FishPassageBarrierStatusCode=20)],
              wdfw_6=[dict(SiteId=3, FeatureType="Natural Barrier", FishPassageBarrierStatusCode=10)],
              wdfw_2=[dict(SiteId=4, FeatureType="Natural Barrier", PercentFishPassableCode=10, FishPassageBarrierStatusCode=10)],
              wdfw_3=[dict(SiteId=5, FeatureType="Culvert", PercentFishPassableCode=99, FishPassageBarrierStatusCode=10)],
              wdfw_4=[dict(SiteId=6, FeatureType="Diversion"), dict(SiteId=7, FeatureType="Diversion, Dam", PercentFishPassableCode=20)])
    assert s == {"wdfw/1": "barrier", "wdfw/2": "passable", "wdfw/3": "barrier", "wdfw/4": "complete", "wdfw/5": "barrier", "wdfw/6": "unknown", "wdfw/7": "partial"}, s
    d = d.set_index("ref")
    assert d.fam["wdfw/4"] == "natural" and d.estimated["wdfw/3"] and not d.estimated["wdfw/1"] and "not checked in the field" in d.note["wdfw/3"]


def merged(*rows):
    b = [dict(dict(src="SARP", fam="built", kind="dam", status="unknown", name=None, stream=None, height_ft=None, year=None, note=None, url=None, lon=P[0], lat=P[1],
                   ref=str(i), estimated=False), **r) for i, r in enumerate(rows)]
    g = B.merge(pd.DataFrame(b), 32610)
    assert len(g) == 1, g
    return g.iloc[0]


def test_merge():
    """How bad: the first layer that says it. Breached or gone beats an inventory's word for passing, not a survey's. A
    natural barrier nobody checked speaks last."""
    fall = dict(fam="natural", kind="fall")
    assert merged(dict(src="USFS", status="barrier"), dict(status="complete")).status == "complete"
    assert merged(dict(src="USFS", status="barrier"), dict(status="unknown")).status == "barrier"
    assert merged(dict(src="WDFW", status="barrier", **fall), dict(status="partial", **fall)).status == "partial"
    assert merged(dict(src="WDFW", status="barrier", estimated=True, **fall), dict(status="passable", **fall)).status == "passable"      # Shipherd Falls
    assert merged(dict(src="WDFW", status="barrier", **fall), dict(status="passable", **fall)).status == "barrier"
    assert merged(dict(status="partial"), dict(src="PA DEP", status="breached")).status == "breached"
    assert merged(dict(src="CDFW", status="complete"), dict(status="removed")).status == "complete"


def test_blocks_nothing():
    """A breached dam blocks nothing, a barrier of unknown severity does, and only "complete" natural ones are the score's."""
    src = open(f"{ROOT}/scripts/11g_barriers.py").read()
    assert 'BLOCK = {"complete", "partial", "barrier"}' in src and 'st[k] == "complete" and fam[k] == "natural"' in src
    pg = open(f"{ROOT}/scripts/06_map.py").read()
    line = lambda t: pg[pg.index(t):pg.index("}", pg.index(t))]
    assert all(f'"{k}"' in line("    BCOL = {") and f'"{k}"' in line("    BST = {") for k in ("complete", "partial", "barrier", "unknown", "passable", "removed", "breached", "planned"))
    b = gpd.GeoDataFrame(dict(kind=["dam", "dam", "dam"], status=["breached", "removed", "unknown"]), geometry=[Point(P)] * 3, crs=4326)
    assert len(cardflow.points(None, b, 32610)) == 1


def test_fields_asked_again():
    """A kept copy without a field that is asked for now (the dams' condition) is fetched anew; offline it still serves."""
    with tempfile.TemporaryDirectory() as t:
        p, box = f"{t}/x.json", (0, 0, 1, 1)
        new = {"features": [{"properties": {"a": 1, "b": 2}}]}
        json.dump({"bbox": [0, 0, 1, 1], "data": {"features": [{"properties": {"a": 1}}]}}, open(p, "w"))
        assert B.boxcache(p, 30, lambda: new, "x", box, ["a"])["features"][0]["properties"] == {"a": 1}

        def down():
            raise RuntimeError("down")
        assert B.boxcache(p, 30, down, "x", box, ["a", "b"])["features"][0]["properties"] == {"a": 1}
        assert B.boxcache(p, 30, lambda: new, "x", box, ["a", "b"]) == new and B.boxcache(p, 30, down, "x", box, ["a", "b"]) == new


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
