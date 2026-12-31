"""What the sources say of a fall besides its rules (fallnotes.py): heights and what is none, a survey's lengths, codes and remarks for names,
places only roughly known, falls that are gone; and what the card, the search and the barriers make of it.
Run: .venv/bin/python tests/test_fall_notes.py"""
import json, os, subprocess, sys, tempfile
import geopandas as gpd, numpy as np
from shapely.geometry import LineString, Point
os.environ.setdefault("AREA", "w_nc")
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import agencyfalls as A, fallnotes as N, mapsearch, placerules as R, tiles

page = lambda f: open(os.path.join(SCRIPTS, f), encoding="utf-8").read()
feet = lambda t: (lambda h: h and round(h * N.FT_PER_M))(N.listed_height(t))

# ---- heights, and distances that are none ----
for t, want in (("40-ft fall on Rock Creek", 40), ("60 ft high, (gawaterfalls.com; on Jacks River)", 60), ("waterfall drops about 90 ft into a pool", 90), ("5 meters high", 16), ("Approximately 12' tall waterfall with sheeting", 12), ("8 ft and 13 ft high, impassable", 13),
                ("a 6-ft plunge 0.1 mi upstream", 6), ("lower falls 9 ft, upper falls 6 ft", 9)):
    assert feet(t) == want, (t, feet(t))
for t in ("our nearest drawn creek (South Fork Darby Creek) is 125 ft away; nearest terrain drop 420 ft.", "Terrain: a drawn creek 20 ft away, a drop 90 ft away.", "so it joins OSM's and GNIS's Flat Creek Falls 260 ft away.",
          "(National Aquatic Barrier Inventory, from OpenStreetMap)", None, "a pool 12 ft deep"):
    assert feet(t) is None, (t, feet(t))

# ---- a survey that wrote lengths ----
H = "(National Aquatic Barrier Inventory, from USFS Helene Recovery August 2025; on Upper Creek; barrier to fish: complete)"
note, ft = N.own_words(f"1640 ft high, {H}")
assert note == f"A stretch of cascades about 1,640 ft long {H}" and ft == 1640 and feet(note) is None and feet(f"1640 ft high, {H}") is None
assert N.own_words(note) == (note, 1640.0)                       # (02f writes these words itself since: nothing changes twice)
note, ft = N.own_words(f"7 ft high, {H}")
assert "7 ft, may be the drop or the length" in note and ft is None and feet(note) is None
both = f"80 ft high, (gawaterfalls.com (Mark Ozboyd); on Panther Creek) 213 ft high, {H}"
assert feet(both) == 80 and N.own_words(both)[1] == 213          # another source's height stands
other = "30 ft high, (National Aquatic Barrier Inventory, from 2018 NCWRC field observations)"
assert N.own_words(other) == (other, None) and feet(other) == 30 and N.own_words(None) == (None, None)


class Row:
    def __init__(s, **k): s.__dict__.update(k)


def sarp(**k):
    f = dict(SARPUniqueId=1, name=None, stream_nam="Upper Creek", gnis_name_=None, fall_type="Cascade", max_drop=1640, total_drop=1640, Source="USFS Helene Recovery August 2025", BarrierSeverity="Complete", Link=None, surveyed=None)
    g = gpd.GeoDataFrame([{**f, **k}], geometry=[Point(-81.8, 35.9)], crs=4326)
    return A.sarp(lambda key: g, lambda n, d: d, ())[0][0]["note"]


assert sarp().startswith("A stretch of cascades about 1,640 ft long (National") and "ft high" not in sarp()
assert sarp(max_drop=12, Source="2018 NCWRC field observations").startswith("12 ft high, (National")
assert "agencyfalls.LENGTHS.search(_s(r.Source))" in page("barriers.py")          # the fish barriers' heights too

# ---- OpenStreetMap's height tag ----
assert N._tag_m("12") == (12.0, False) and N._tag_m("12.5 m") == (12.5, True) and N._tag_m("twelve") == (None, False)
assert round(N._tag_m("40 ft")[0], 1) == 12.2 and round(N._tag_m("40'")[0], 1) == 12.2
with tempfile.TemporaryDirectory() as d:
    json.dump({"data": [{"type": "node", "id": 1, "lat": 35.0, "lon": -83.0, "tags": {"waterway": "waterfall", "height": "30"}}, {"type": "node", "id": 2, "lat": 35.0, "lon": -83.1, "tags": {"waterway": "dam", "height": "30"}},
                        {"type": "way", "id": 3, "bounds": {}, "tags": {"waterway": "waterfall", "height": "9"}}]}, open(f"{d}/osm_falls.json", "w"))
    assert N.osm_heights(d) == [(-83.0, 35.0, 30.0, False)] and N.osm_heights(d + "/none") == []
    json.dump({"data": {"features": [{"properties": {"accuracy": a}, "geometry": {"coordinates": [-83 - i, 35]}} for i, a in enumerate(("EX", "AP", "GN", None))]}}, open(f"{d}/agency_swimholes.json", "w"))
    r = N.swimholes_rough(d)
    assert [x[0] for x in r] == [-84, -85] and "only roughly" in r[0][2] and "general area" in r[1][2]
assert N.osm_height(45.0, False, 10.3) is None                   # 45 as metres is four times lidar's drop, as feet it fits: the unit isn't clear
assert N.osm_height(45.0, True, 10.3) == 45 and N.osm_height(30.0, False, 13.0) == 30 and N.osm_height(125.0, False, None) == 125 and N.osm_height(670.0, False, 57.8) == 670

# ---- names, codes and remarks ----
CD, SA, OS = "CDFW barrier survey", "National Aquatic Barrier Inventory (SARP/USFWS)", "OpenStreetMap"
for n, s in (("Instream Barrier - LC6.9a, Long Canyon Creek", CD), ("Brush Creek Dam Reach RM 1.24", CD), ("Ice House Dam Reach RM 3.76, South Fork Silver Creek", CD), ("Pilot Creek - R5.2", CD), ("Five Lakes Creek - 5L0.2", CD),
             ("Barrier #544, bedrock chute, Matilija Creek", CD), ("Plunge pool above Ralston Afterbay - MF26.4, Middle Fork American River", CD), ("Wolf 1, Wolf Creek", CD), ("East Fork 2, East Fork Creek", CD), ("Bear Creek-01", SA),
             ("Excessive Gradient, Echo Falls Creek", CD), ("Excessive Gradient", CD), ("steep gradient /2 North Casitas Creek", CD), ("Natural waterfall, Encinal Canyon", CD), ("Falls 8-10 ft high, Middle Fork Yuba River", CD), ("Waterfall", CD),
             ("30' vertical falls, Mud Creek", CD), ("historical upstream limit at Mumford Bar, North Fork American River", CD), ("Critical Riffle OC-3, Old Cow Creek", CD), ("Boulder cascade, North Fork Battle Creek", CD),
             ("Natural waterfall, Zuma Canyon Creek", f"{OS} · {CD}")):
    assert N.name_of(n, s) == (None, n), (n, N.name_of(n, s))
for n in ("Unnamed", "Unnamed Waterfall", "unnamed cascades", "Unknown", "", None):
    assert N.name_of(n, SA) == (None, None), n
for n, s in (("High Falls", OS), ("High Falls", SA), ("Chute Falls", SA), ("Three Pools", "Google Maps"), ("THE FALLS", OS), ("The Cascades", SA), ("Falls, The", "USGS waterfalls and rapids V2.0"), ("33 Falls", OS), ("20-20 Falls", "gawaterfalls.com (Mark Ozboyd)"),
             ("KNAPP CREEK #1", "swimmingholes.org listings"), ("WHITE RIVER 1", "swimmingholes.org listings"), ("Berry Creek Falls 2", CD), ("Whiteoak Canyon Falls 5", SA), ("Highway 35 Falls", SA), ("Lower Falls, Coon Creek", CD),
             ("Curtain Falls, Middle Fork Feather River", CD), ("Bear Hole natural barrier, Big Chico Creek", CD), ("First Falls, North Fork Big Pine Creek", f"{OS} · {CD}"), ("Unknown Helton Falls", "gawaterfalls.com (Mark Ozboyd)"), ("Milepost 26", "a list")):
    assert N.name_of(n, s) == (n, None), (n, N.name_of(n, s))
assert N.name_of("Jacks River Falls 80", OS) == ("Jacks River Falls", None) and N.name_of("High Cascades on Crenshaw 100+", OS)[0] == "High Cascades on Crenshaw"
assert N.name_of("Emery Creek Upper Falls (3,4,5) 15, 40, 15", OS)[0] == "Emery Creek Upper Falls (3,4,5)" and N.name_of("Mill Creek Falls (2) 50", OS)[0] == "Mill Creek Falls (2)"
assert N.name_of("Cow Creek Upper Falls (Waterfall OC-11), Old Cow Creek", CD) == ("Cow Creek Upper Falls, Old Cow Creek", "Waterfall OC-11")
assert N.name_of("Angel Falls [Upstream Limit to Anadromy], South Fork Battle Creek", CD) == ("Angel Falls, South Fork Battle Creek", "Upstream Limit to Anadromy")
assert N.unnamed("waterfall", "Instream Barrier - LC6.9a") == N.unnamed("waterfall", "Boulder Falls, Bear Creek") == "Falls, unnamed" and N.unnamed("cascade", "Boulder cascade, Battle Creek") == "Cascade, unnamed"
assert {N.unnamed("waterfall", w) for w in ("Critical Riffle OC-3, Old Cow Creek", "Excessive Gradient, Tule Creek", "Boulders, Bear Creek", "historical upstream limit, San Joaquin River")} == {N.NO_FALL}
assert '"barrier to fish" if n_ == fallnotes.NO_FALL else k_' in page("06_map.py")          # its card's line under the name, and no pool guessed at it
assert N.no_swim_name("Non Swimmer Area") and N.no_swim_name("no-swim zone") and not N.no_swim_name("Sandy Beach Swimming Area") and not N.no_swim_name(None) and not N.no_swim_name("Swimmers Hole")
one = lambda **p: {"falls": {"features": [{"properties": p, "geometry": {"coordinates": [-83, 35]}}]}}
assert mapsearch.falls(one(name="Falls, unnamed", kind="waterfall")) == [] and len(mapsearch.falls(one(name="Drift Falls", kind="waterfall"))) == 1          # nobody looks for "unnamed"

assert 'fallnotes.name_of(n_, s_)[0]' in page("12_profiles.py")          # the creek profiles too

# ---- places and falls that are gone ----
assert N.rough_note("Point: Google Maps listing ((10); the water is very cold), looked up by hand 2026-11-30; approximate. Nearest NHD stream line") and N.rough_note("Point: VRC site map (approximate).") and not N.rough_note("combined drop of approximately 100 ft") and not N.rough_note(None)
assert "under water" in N.gone("(World Waterfall Database, Inundated)", "Bull Falls")[0] and "historical" in N.gone(None, "Cascades (historical)")[0] and N.gone("(World Waterfall Database, Confirmed)", "Bull Falls") is None
line = lambda y, x0, x1: LineString([(x0, y), (x1, y)])
L = np.array([line(0, 0, 700), line(0, 700, 1400), line(200, 0, 900), line(5000, 0, 1400)], dtype=object)
flat = lambda p, top, low, km2: bool(N.flat([Point(*p)], L, np.array(top, float), np.array(low, float), np.array([700, 700, 900, 1400.]), np.array(km2, float))[0])
assert flat((650, 10), [5, 5, 90, 9], [5, 5, 60, 2], [4000, 4000, 3, 900])                # (the side creek's drop is its own)
assert not flat((650, 10), [6, 5, 90, 9], [5, 5, 60, 2], [4000, 4000, 3, 900])            # a metre of drop
assert not flat((650, 10), [5, 5, 90, 9], [5, 5, 60, 2], [40, 40, 3, 900])                # a small creek's reaches are too coarse for it
assert not flat((650, 10), [5, np.nan, 90, 9], [5, 5, 60, 2], [4000, 4000, 3, 900]) and not flat((650, 400), [5, 5, 90, 9], [5, 5, 60, 2], [4000, 4000, 3, 900])
assert N.falls_name("Falls of Schuylkill") and N.falls_name(None) and N.falls_name("Falls, unnamed") and not N.falls_name("Tallulah Gorge")
assert R.stricter(None, None) is None and R.stricter(R.row("care", "a", "x"), R.row("gone", *N.FLAT))["k"] == "gone" and R.stricter(R.row("in", "a", "x"), R.row("gone", *N.FLAT))["k"] == "in" and "gone" in R.NO_SWIM and "gone" not in R.NO_WAY

# ---- the warnings and the skill of the Oregon list ----
rows = [r for r in R.table() if r["file"] == "falls_rules_psu.csv"]
assert len(rows) == 96 and sum(r["kind"] == "care" for r in rows) == 39 and all(r["also"].startswith("Swimming skill needed: ") for r in rows if r["also"])
pt = gpd.GeoSeries([Point(-122.4, 44.8), Point(-122.41, 44.8)], crs=4326).to_crs(26910).values
row = lambda **k: {**dict(name="Milepost 26", lat=44.8, lon=-122.4, kind="care", words="Poison oak grows here.", source="A list", url="", read="2026-12-30", also="Swimming skill needed: moderate."), **k}
assert R.also(["Milepost 26", "x"], pt, 26910, [row()]) == ["Swimming skill needed: moderate. (A list)", None]
assert [r and r["t"] for r in R.for_falls(["Milepost 26", "x"], [None, None], ["A", "A"], [None, None], pt, 26910, [row()])] == ["Poison oak grows here.", None]
assert R.for_falls(["Milepost 26"], [None], ["A"], [None], pt[:1], 26910, [row(kind="", words="")]) == [None]        # a skill alone is no rule

# ---- the audit: a list whose heights are lengths shows against lidar ----
sys.path.insert(0, os.path.join(HERE, "..", "audit", "scripts"))
import falls_rules as F
with tempfile.TemporaryDirectory() as d:
    open(f"{d}/falls_known_lidar.csv", "w").write("name,src,h_m,vert_m,htot_m,len_m,lon,lat\n" + "".join(f"x,y,5.0,1.0,6.0,9.0,{-83 - i / 100},35.0\n" for i in range(24)))
    fall = lambda i, t: {"properties": {"note": t}, "geometry": {"coordinates": [-83 - i / 100, 35.0001]}}
    lay = {"falls": {"features": [fall(i, f"{200 if i % 2 else 22} ft high, (Survey A; on X) 25 ft high, (National Aquatic Barrier Inventory, from Survey B)") for i in range(24)] + [fall(500, "90 ft high, (Survey A)"), fall(1, None)]}}
    got = F.against_lidar(lay, d)
    assert len(got) == 48 and [(s, n, round(p, 2), x) for s, n, p, x in F.lengths(got)] == [("Survey A", 24, 0.5, True), ("Survey B", 24, 0.0, False)] and F.lengths(got[:10]) == [] and F.against_lidar(lay, d + "/none") == []

# ---- the pages ----
S, M = page("map_shell.js"), page("06_map.py")
assert "steepest step only (lidar), the whole fall may be higher" in S and "drop measured on lidar, not on the ground" not in S
assert 'p.nb ? `<div class="sh-now fall-nb">${esc(p.nb)}</div>`' in S and "nb" in tiles.TILED["falls"][3]
assert M.index("import fallnotes") < M.index("import placerules\n") and "def listed_height" not in M
print("ok: heights and distances, a survey's lengths, OpenStreetMap's tag, codes and remarks for names, rough places, falls that are gone, the Oregon list, the card")

# ---- one place twice, because a guide knows it only roughly (02f) ----
M = 1609.344
P = [("THREE POOLS", "swimholes", True, 0), ("Three Pools", "Google Maps", False, 2 * M), ("Three Pools", "OSM", False, 2.01 * M),       # one place, 2 miles off
     ("THE GORGE", "swimholes", True, 100 * M), ("Gorge", "OSM", False, 104 * M),                                                         # one word is no name
     ("HIGH FALLS", "swimholes", True, 200 * M), ("High Falls", "OSM", False, 203 * M), ("High Falls", "GNIS", False, 209 * M),            # two High Falls: which of them?
     ("Punch Bowl Falls", "or_swim", True, 300 * M), ("Punchbowl Falls", "OSM", False, 304.4 * M),
     ("SLIDING ROCK", "swimholes", True, 400 * M), ("Sliding Rock", "OSM", False, 406 * M),                                                # over 5 miles
     ("Twin Falls", "OSM", False, 500 * M), ("Twin Falls", "GNIS", False, 502 * M)]                                                       # neither is rough
got = N.rough_pairs([p[0] for p in P], [p[1] for p in P], [p[2] for p in P], np.array([(p[3], 0.0) for p in P]))
assert [(i, j) for _, i, j in got] == [(0, 1), (8, 9)] and N.written("Punch Bowl Falls") == N.written("PUNCHBOWL FALLS") != N.written("Punch Bowl")
F2 = page("02f_known_falls.py")
assert F2.index("fallnotes.rough_pairs(") < F2.index("for pri, _, i, j in sorted(pairs):")
print("ok: one place, twice on the map, joined")
