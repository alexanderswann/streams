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
    assert "no day of the record given</" not in cards[2] and "as of 2016-03" in cards[2] and "no day of the record given, read Dec 18, 2026" in cards[1] and "no day of the record given" in cards[0]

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
