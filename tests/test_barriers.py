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


def eleven(*names, **ns):
    """Functions and settings of 11g_barriers.py (a step, not a module), run on their own."""
    import ast, re, shapely, areaclip
    ns = dict(dict(re=re, np=np, pd=pd, shapely=shapely, B=B, areaclip=areaclip, MI=1609.344), **ns)
    want = {"GENERIC", "ABBR", "SNAP_M", "WIDE_M", "FIT", "CULVERT_MAX_SQMI", "WHAT", "NO", "NONE", "STATUS", "KINDS", "core", "same", *names}
    for x in ast.parse(open(f"{ROOT}/scripts/11g_barriers.py").read()).body:
        t = getattr(x, "targets", [None])[0]
        n = getattr(x, "name", None) or getattr(t, "id", None) or (t.elts[0].id if isinstance(t, ast.Tuple) and isinstance(t.elts[0], ast.Name) else None)
        if n in want:
            exec(compile(ast.Module([x], []), "11g", "exec"), ns)
    return ns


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
                   ref=str(i), estimated=False, water=None, da_km2=None, nid=None), **r) for i, r in enumerate(rows)]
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


def test_registers():
    """A state register's dam and the inventories' are one dam: by the national number, the name, or the nearest; the state's
    "breached" and "no dam" stand; two ponds of one name keep apart; an estimated dam the state knows is no guess."""
    s, d = st(sarp_bar=[dict(D, SARPID="n", Name="Big Lake Dam", NIDID="VA00001", Height=48), dict(D, SARPID="e", Name="Estimated Dam", Estimated="yes", _at=5000),
                        dict(D, SARPID="u", Name="Smith Upper Dam", _at=9000), dict(D, SARPID="l", Name="Smith Lower Dam", _at=9200), dict(D, SARPID="b", Name="Mill Dam", _at=20000)],
              reg_nc=[dict(STATE_ID="1", NID_ID="VA00001", Dam_Name="OTHER NAME DAM", DAM_STATUS="IMPOUNDING", _at=900), dict(STATE_ID="3", Dam_Name="Smith Lower Dam", DAM_STATUS="IMPOUNDING", STRUCTURAL_HEIGHT=12, _at=9090),
                      dict(STATE_ID="4", Dam_Name="New Dam 7", DAM_STATUS="IMPOUNDING", _at=15000), dict(STATE_ID="5", Dam_Name="Never Dam", DAM_STATUS="PROPOSED", _at=16000)],
              reg_ct=[dict(DAM_NO="2", DAM_NAME="HACKETT DAM", DAM_STATUS="Active In Use", _at=5060), dict(DAM_NO="6", DAM_NAME="MILL DAM", DAM_STATUS="Breached", _at=20200)],
              states={"NC", "CT"})
    g = B.merge(d, 32610).set_index("ref")
    assert len(g) == 6 and "Never Dam" not in set(g["name"]), g
    assert g.src["sarp/n"] == "SARP · NC DEQ" and g["name"]["sarp/n"] == "Big Lake Dam" and g.height_ft["sarp/n"] == 48
    assert g["name"]["sarp/e"] == "Hackett Dam" and not g.estimated["sarp/e"] and B.GUESS not in g.note["sarp/e"]
    assert g.height_ft["sarp/l"] == 12 and g.src["sarp/u"] == "SARP"
    m = g[g["name"] == "Mill Dam"].iloc[0]                                    # breached by the register, where the inventory has it
    x = gpd.GeoSeries([Point(P)], crs=4326).to_crs(32610).iloc[0].x
    assert m.status == "breached" and abs(m.geometry.x - x - 20000) < 1
    s, d = st(sarp_bar=[dict(D, SARPID="p", Name="Frog Dam")], reg_ct=[dict(DAM_NO="1", DAM_NAME="FROG DAM", DAM_STATUS="No Dam - Dug or Natural Pond", _at=20)], states={"CT"})
    assert not len(B.merge(d, 32610))
    # Vermont's two layers: a dam that stands, one breached, one half breached, one taken out; the one taken out never speaks for its neighbour that stands
    s, d = st(sarp_bar=[dict(D, SARPID="a", Name="Mill Pond Lower Dam", Passability="Complete barrier"), dict(D, SARPID="b", Name="Kingsbury", Passability="Complete barrier", _at=5000)],
              reg_vt=[dict(StateID="1.01", DamName="Mill Pond Lower", DamStatus="In Service", _at=10), dict(StateID="1.02", DamName="Kingsbury", DamStatus="Breached", _at=5030),
                      dict(StateID="1.03", DamName="Half Dam", DamStatus="Breached (Partial)", _at=8000)],
              reg_vt_gone=[dict(StateID="1.04", DamName="Mill Pond Upper", DamStatus="Removed", _at=120), dict(StateID="1.05", DamName="Gone Dam", DamStatus="Removed", _at=12000)], states={"VT"})
    g = B.merge(d, 32610).set_index("name")
    assert g.status.to_dict() == {"Mill Pond Lower Dam": "complete", "Kingsbury": "breached", "Half Dam": "unknown", "Mill Pond Upper": "removed", "Gone Dam": "removed"}, g.status
    assert g.note["Half Dam"].endswith("breached (partial)") and "in service" not in g.note["Mill Pond Lower Dam"].lower()
    # a dam taken out since: the list speaks before the inventory that still has it, at its own state only, and adds one no inventory has
    was, B.REMOVED = B.REMOVED, None
    with tempfile.TemporaryDirectory() as dd:
        B.REMOVED = f"{dd}/x.csv"
        dx = lambda m: P[0] + m / 111320 / np.cos(np.radians(P[1]))
        pd.DataFrame([dict(state=st_, dam=nm, stream="Dog River", town="N", lat=P[1], lon=dx(m), height_ft=22, year=2026, source="Task Force", url="https://x/" + nm, read="2026-12-30")
                      for st_, nm, m in (("VT", "Cross Bros.", 15), ("VT", "Morses Mill", 9000), ("NH", "Other Dam", 20000))]).to_csv(B.REMOVED, index=False)
        s, d = st(sarp_bar=[dict(D, SARPID="c", Name="Cross Brothers Dam", Passability="Complete barrier")], states={"VT"})
        g = B.merge(d, 32610)
        assert sorted(zip(g.status, g.year)) == [("removed", 2026), ("removed", 2026)] and set(g["name"]) == {"Cross Bros.", "Morses Mill"}, g
    B.REMOVED = was
    r = pd.read_csv(was)
    assert r.dam.notna().all() and r.year.between(2020, 2030).all() and r.url.str.startswith("https://").all() and not [c for c in r if "owner" in c.lower()]
    own = {f for r in B.REGISTER.values() for f in r[3].values() if "owner" in f.lower()}
    assert not own, own                                                       # (no owners' names are asked for)
    assert {r[0] for r in B.REGISTER.values()} <= set(B.LABEL)


def test_names():
    for n in ("culvert", "Unnamed dam", "14N28 Road Crossing", "AOP_PAD_736823", "Lake Dam", "Falls"):
        assert B.KIND_WORDS.match(n), n
    for n in ("Holliday Lake Dam", "Rockdale", "Middlesex No. 2", "Twin Falls"):
        assert not B.KIND_WORDS.match(n), n


def test_place():
    """The drainage beside the name (Wild Branch, Sand Spring Run, French River, the outside check of 2026-12-29)."""
    from shapely.geometry import LineString
    ln = lambda y: LineString([(0, y), (1000, y)])
    s = gpd.GeoDataFrame(dict(name=["Wild Branch", None, "Sand Spring Run", "French River"], area_km2=[22.0, .36, 1.45, 25.4], area_full_km2=[46.0, .36, 1.45, 254.0]),
                         geometry=[ln(0), ln(60), ln(1000), ln(2000)], crs=32610)
    place = eleven("place")["place"]

    def at(y, stream=None, water=None, da=None, kind="culvert"):
        return place(gpd.GeoDataFrame(dict(stream=[stream], water=[water or stream], da_km2=[da], kind=[kind]), geometry=[Point(500, y)], crs=32610), s)[0]
    assert at(15, None, "Unnamed Tributary To", .43) == 1                    # on its own side creek, not on the river nearer by
    assert at(15, "Wild Branch", None, .43) == 1 and at(-30, "Wild Branch", None, .02) == -4      # the river's name, a side creek's drainage
    assert at(15, "Wild Branch", None, 45) == 0 and at(15, "Wild Branch") == 0
    assert at(-30, None, "Unnamed tributary to Wild Branch") == -2 and at(-30, None, "Unnamed tributary to") == -2 and at(15, None, "Unnamed tributary to") == 1     # never on the river
    assert at(-30, None, "unnamed", None, "fall") == 0                       # no name written down is no word on which creek (Mill Creek Falls)
    assert at(1010, "Salt Spring Run", None, 1.51) == 2 and at(1010, "Salt Spring Run", None, 4) == -2      # two names, one drainage
    assert at(1926, "French River", None, 257, "dam") == 3 and at(1926, "French River", None, None, "dam") == -1       # 74 m off, the same land
    assert at(1010, None, None, 90, "dam") == -4 and at(1010, None, None, None, "dam") == 2
    # a find of a fish has no drainage: placed as before
    f = gpd.GeoDataFrame(dict(stream=["Unnamed tributary to"], kind=["find"]), geometry=[Point(500, -30)], crs=32610)
    assert place(f, s, 300)[0] == 0


def test_line():
    """The popup's line: a dam by its kind and height also when nobody assessed it; what lies before it; none where our creeks end."""
    from shapely.geometry import LineString
    s = gpd.GeoDataFrame(dict(sid=list("abcde")), geometry=[LineString([(0, 0), (1000, 0)]), LineString([(1000, 0), (2000, 0)]), LineString([(500, 700), (500, 0)]),
                                                            LineString([(0, 9000), (800, 9000)]), LineString([(5000, 5000), (5000, 4000)])], crs=32610)
    s["area_km2"] = 1.0
    down, length, order = B.network(s)
    into, at = B.joins(s, down)
    assert list(down) == [1, -1, -1, -1, -1] and list(into) == [1, -1, 0, -1, -1] and abs(at[2] - .5) < .01      # c joins a on its side

    def lines(**k):
        n = len(k["kind"])
        b = pd.DataFrame(dict(dict(height_ft=[None] * n, name=[None] * n, estimated=[False] * n, status=["unknown"] * n, fam=["built"] * n), **k))
        ns = eleven("BLOCK", "block", "shown", "unk", "plus", "first_on", "First", "far", "label", "line", b=b, length=length, st=b.status.values, fam=b.fam.values, kind=b.kind.values,
                    on_reach={r: sorted((t, i) for i, (q, t) in enumerate(zip(b.reach, b.t)) if q == r) for r in set(b.reach)}, at_edge=np.array([1, 1, 1, 1, 0], bool))
        o2 = B.downstream_first(into)
        ns["FA"], ns["FD"] = (ns["First"](of, into, o2, at) for of in (ns["block"], ns["shown"]))
        return [ns["line"](i) for i in range(5)]
    v = lines(reach=[0, 1, 1], t=[.7, .2, .9], kind=["culvert", "dam", "dam"], height_ft=[None, 48, 12], name=[None, "Holliday Lake Dam", "Rockdale"], status=["unknown", "unknown", "complete"])
    assert v[0] == "Holliday Lake Dam (48 ft), passage not assessed, 0.4 mi down (past 1 crossing not assessed); complete barrier 0.9 mi down", v[0]
    assert v[1] == "12 ft dam (Rockdale), complete barrier, 0.2 mi down"
    assert v[2].startswith("Holliday Lake Dam (48 ft)") and "0.7 mi down (past 1 crossing" in v[2], v[2]
    assert v[3] == "none found before the edge of this map" and v[4] == "none found downstream on this map"
    v = lines(reach=[1, 1], t=[.6, .8], kind=["dam", "bridge"], estimated=[True, False])
    assert v[0] == "none found before the edge of this map (1 pond not assessed)", v[0]
    v = lines(reach=[1], t=[.6], kind=["dam"], height_ft=[35])
    assert v[0] == "35 ft dam, passage not assessed, 0.7 mi down", v[0]
    v = lines(reach=[1, 1], t=[.6, .7], kind=["dam", "natural barrier"], status=["breached", "barrier"], fam=["built", "natural"])
    assert v[0] == "Natural barrier, how bad is not known, 0.7 mi down", v[0]


def test_blocks_nothing():
    """A breached dam blocks nothing, a barrier of unknown severity does, and only "complete" natural ones are the score's."""
    src = open(f"{ROOT}/scripts/11g_barriers.py").read()
    assert 'BLOCK = {"complete", "partial", "barrier"}' in src and '(st == "complete") & (fam == "natural")' in src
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
