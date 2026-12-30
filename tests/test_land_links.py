"""The land cards' links and taps: every place of a county's link filled (some have two), a publisher named and not its account, a record without a
day saying so, a tap's own ground before its neighbour's, a licence on every parcel layer and no parcel in a file offered for download.
    .venv/bin/python tests/test_land_links.py
"""
import csv, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "smokies")
import parcelsrc, landsrc
rows = [r for r in csv.DictReader(l for l in open(f"{S}/county_viewers.csv", encoding="utf-8") if not l.startswith("#"))]

# ---- a publisher is a county, a state or an agency: no user's or account's name ----
ACCOUNT = re.compile(r"(?i)\baccount\b|arcgis online|@|\b\w*_\w+\b|\b[a-z]+\d+[a-z]*\b")
for r in parcelsrc.sources() + landsrc.sources():
    assert r["publisher"] and not ACCOUNT.search(r["publisher"]), (r["key"], r["publisher"])
    assert not re.search(r"\b[0-9a-f]{32}\b", r["name"]), (r["key"], r["name"])          # an item's number tells a visitor nothing
assert ACCOUNT.search("Fern County, PA (ArcGIS Online account jdoe2_ferncounty)") and ACCOUNT.search("jdoe2") and not ACCOUNT.search("City of Fernvale GIS (data from Fern County)")

# ---- every parcel layer has its licence, on its card and on the credits page; the export holds no parcel ----
assert all(r["licence"] for r in parcelsrc.sources())
import credits
plain = lambda t: re.sub(r'[\\"]', "", t).lower()
for r in parcelsrc.sources():
    c = next(s for s in credits.SOURCES if s["key"] == "parcels_" + r["key"])
    assert plain(r["licence"].split("[DATE]")[0]) in plain(json.dumps(c, ensure_ascii=False, default=str)), r["key"]
import exportdata
assert not {"land_data.js", "parcels_data.js", "land.pmtiles", "land_core.js"} & set(exportdata.SOURCES)

# ---- a layer the user has yet to choose is off: a commented row, whole, whose counties still have their reason ----
off = list(csv.DictReader([next(l for l in open(f"{S}/parcel_sources.csv", encoding="utf-8") if l.startswith("key,"))] +
                          [l[1:] for l in open(f"{S}/parcel_sources.csv", encoding="utf-8") if re.match(r"#[a-z]\w+,", l)]))
assert {r["key"] for r in off} == {"va_dwr_parcels", "sc_oconee"} and not {r["key"] for r in off} & {r["key"] for r in parcelsrc.sources()}
for r in off:
    assert r["counties"] and r["licence"] == "no reuse terms stated" and None not in r and all(parcelsrc.norm(c) in parcelsrc.gaps() for c in parcelsrc.tokens(r)), r["key"]

# ---- the day of a record: its data's, never a setting's or a day that can't be ----
import datetime as dt
ms = lambda *d: (dt.date(*d) - dt.date(1970, 1, 1)).days * 86400000
now, read = dt.date(2026, 12, 30), dt.date(2026, 12, 2)
assert parcelsrc.day_says(ms(2026, 4, 13), read, now) == "2026-04-13"
assert parcelsrc.day_says(ms(2026, 12, 15), read, now) == "copy 2026-12-02"         # passed on since our copy was read
assert [parcelsrc.day_says(x, read, now) for x in (None, 0, ms(1900, 1, 1), ms(5004, 5, 19), float("nan"))] == [""] * 5
assert parcelsrc.years_say([{"y": 2018, "g": 2025}, {"y": 2026, "g": None}, {"y": 0, "g": 2025}], "y", "g", 2026) == "outlines of 2018 to 2026, owners of the 2025 list"
assert parcelsrc.years_say([{"y": 0, "g": None}], "y", "g", 2026) == ""
assert parcelsrc.short("Swain County, NC") == "Swain" and parcelsrc.short("Covington city, VA") == "Covington"
for r in parcelsrc.sources():
    parcelsrc.day_ask(r)            # every row's "day" can be read
    assert not (r["as_of"] and r["day"]), r["key"]
src11d = open(f"{S}/11d_parcels.py", encoding="utf-8").read()
assert re.search(r'e\.get\("dataLastEditDate"\) or e\.get\("lastEditDate"\)', src11d)

# ---- whose ground a parcel is: its middle on private land; in a pond or on an open easement by area ----
import numpy as np, shapely
sq = lambda x0, y0, x1, y1: shapely.box(x0, y0, x1, y1)
ns = {"np": np, "shapely": shapely, "NEAR_M": 2000, "priv_y": np.array([4, 7]), "opened": np.array([sq(300, 0, 400, 100)], dtype=object),
      "others": np.array([sq(0, 200, 400, 300)], dtype=object)}


class Values(list):
    values = np.array([sq(0, 0, 100, 100), sq(200, 0, 300, 100)], dtype=object)          # (a pond between them: no piece)


ns["priv"] = Values(); ns["ptree"] = shapely.STRtree(Values.values)
for f in ("areal", "share", "on_private"):
    exec(re.search(rf"^def {f}\(.*?(?=^\S)", src11d, re.S | re.M)[0], ns)
mixed = shapely.GeometryCollection([sq(0, 0, 10, 10), shapely.LineString([(20, 0), (30, 0)]), shapely.MultiPolygon([sq(40, 0, 50, 10)])])
assert ns["share"](np.array([sq(0, 0, 45, 10), mixed], dtype=object), np.array([mixed, shapely.LineString([(0, 0), (9, 9)])], dtype=object)).round(3).tolist() == [150, 200]
got = ns["on_private"](np.array([sq(10, 10, 60, 60), sq(80, 10, 220, 60), sq(110, 10, 180, 60), sq(310, 10, 390, 90), sq(0, 210, 90, 290), sq(0, 90, 90, 290), sq(9000, 0, 9100, 100)], dtype=object))
assert got[[0, 3, 4, 5, 6]].tolist() == [4, 7, -1, -1, -1] and got[1] in (4, 7) and got[2] in (4, 7), got


# ---- an easement whose outline crosses itself is made whole before it is laid on a parcel: a third of the parcel, by its holder ----
bow = shapely.Polygon([(0, 0), (100, 100), (100, 0), (0, 100)])
ns.update(ease=ns["areal"]([bow]), ease_h=[(3, None)])
ns["etree"] = shapely.STRtree(ns["ease"])
exec(re.search(r"^def easements\(.*?(?=^\S)", src11d, re.S | re.M)[0], ns)
held = ns["easements"](np.array([sq(0, 0, 100, 150), sq(500, 0, 600, 100)], dtype=object))
assert held == [(3, True, None), None], held
assert "ease = flat(ease)" in src11d

if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    run = lambda code: subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60)
    js = open(f"{S}/map_land.js", encoding="utf-8").read()
    y = [["Fern County, VA", r["name"], r["url"], r["at_point"]] for r in rows]
    r = run("var window = {LAND: %s, PARCELS: %s}, document = {};\n%s\n" % (
        json.dumps({"built": "2026-12-30", "src": "", "s": [], "t": [], "o": [], "y": y, "g": [], "f": []}),
        json.dumps({"s": ["Doe Jane"], "f": [], "src": [["Parcels", "Fern County", "public", "", "", "a"], ["Parcels", "Fern County", "public", "read Dec 18, 2026", "", "b"], ["Parcels", "Fern County", "public", "2016-03", "", "c"]]}), js) + """
    window.landLoad();
    JSON.stringify([%s.map((_, i) => window.landParcelPopup({n: 0, src: i %% 3, y: i}, 38.5, -79.25)), window.landPopup({c: 3, y: 0}, 38.5, -79.25)])""" % json.dumps(y))
    assert r.returncode == 0, r.stderr[-500:]
    cards, _ = json.loads(r.stdout)
    two = 0
    for v, c in zip(rows, cards):
        href = re.search(r'href="([^"]*)"[^>]*>[^<]* ↗</a><div class="dm">The official', c)[1]
        assert not re.search(r"\{l(?:at|on)|%7Bl(?:at|on)", href), (v["geoid"], href)
        n = v["at_point"].count("{lat}")
        two += n > 1
        assert not v["at_point"] or href.count("38.500000") == n and href.count("-79.250000") == v["at_point"].count("{lon}"), (v["geoid"], href)
    gc = next((c for v, c in zip(rows, cards) if "{lon-0.004}" in v["at_point"]), "-79.254000")                  # a frame around the spot
    assert "-79.254000" in gc
    assert two > 20                 # (Vermont's and Massachusetts's viewers take the map's centre and a mark)
    assert "no day of the record given</" not in cards[2] and "as of Mar 2016" in cards[2] and "no day of the record given, read Dec 18, 2026" in cards[1] and "no day of the record given" in cards[0]

    # ---- a record's day in words ----
    r = run("var window = {LAND: null, PARCELS: null}, document = {};\n" + js.replace("  window.landPopup = popup;", "  window.landPopup = popup; window.recordDay = recordDay;") +
            '\nJSON.stringify(["2026-04-13", "2025-12", "2025", "copy 2026-12-02", "outlines of 2018 to 2026, owners of the 2025 list", "read Dec 2, 2026", ""].map(window.recordDay))')
    assert r.returncode == 0, r.stderr[-500:]
    assert json.loads(r.stdout) == [", as of Apr 13, 2026", ", as of Dec 2025", ", as of 2025", ", in a copy read Dec 2, 2026", ", outlines of 2018 to 2026, owners of the 2025 list",
                                    "; no day of the record given, read Dec 2, 2026", "; no day of the record given"], r.stdout

    # ---- a tap: the ground under the finger, a line within reach before it, a neighbour only where there is nothing under it ----
    page = open(f"{S}/map3d.html", encoding="utf-8").read()
    pick = re.search(r"const pick = pt => \{.*?\n    \};", page, re.S)[0]
    r = run("""
    const poly = (id, x0, x1) => ({id, layer: {type: "fill"}, x0, x1}), creek = {id: "creek", layer: {type: "line"}, x0: 112, x1: 112};
    let all = [], hoverIds = [];
    const map = {queryRenderedFeatures: b => { const [a, c] = Array.isArray(b) ? [b[0][0], b[1][0]] : [b.x, b.x]; return all.filter(f => f.x1 >= a && f.x0 <= c); }};
    const out = [];
    for (const coarse of [true, false]) {
      %s
      const at = x => (pick({x, y: 0}) || {}).id || null;
      all = [poly("neighbour", 100, 200), poly("mine", 0, 99.9)];             // the neighbour is drawn on top
      out.push([at(97), at(103), at(210), at(214)]);
      all = [creek, ...all];
      out.push([at(107), at(60)]);
    }
    JSON.stringify(out)""" % pick)
    assert r.returncode == 0, r.stderr[-500:]
    assert json.loads(r.stdout) == [["mine", "neighbour", "neighbour", "neighbour"], ["creek", "mine"], ["mine", "neighbour", None, None], ["neighbour", "mine"]], r.stdout
print("ok")
