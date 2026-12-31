"""The second batch of waterfall readers (agencyfalls2.py, follow-up falls-barriers-2): names, heights, the World
Waterfall Database KMZ and the Georgia lists, from saved files only. Run:
    .venv/bin/python tests/test_agencyfalls2.py"""
import io, os, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import agencyfalls2 as A2

# a name that is no name
rows = [dict(name=n) for n in ("Unnamed Waterfall", "unnamed", "Unnamed Falls", "No name", "Unnamed Creek Falls", "High Falls")]
A2._unnamed(rows)
assert [r["name"] for r in rows] == [None, None, None, None, "Unnamed Creek Falls", "High Falls"], rows

# THRIVE's height is the number that ends the name, within a falls' range
assert A2._trail_num("Holly Creek Falls 15") == 15.0
assert A2._trail_num("Route 400") is None and A2._trail_num("Twin Falls") is None
assert A2._name_wo_num("Holly Creek Falls 15") == "Holly Creek Falls"

# the WWD reader: only points in the box, names with &amp; undone, unnamed ones dropped, status in the note
kml = ("<kml><Document>"
       "<Placemark><name>Ainsworth Falls</name><styleUrl>#Confirmed</styleUrl><description><a href=\"https://www.worldwaterfalldatabase.com/waterfall/Ainsworth-Falls-38768\">x</a></description>"
       "<Point><coordinates>-72.57,44.08,0</coordinates></Point></Placemark>"
       "<Placemark><name>Far Falls</name><Point><coordinates>-100.0,30.0,0</coordinates></Point></Placemark>"
       "<Placemark><name>Ben &amp; Jerry&#039;s Falls</name><styleUrl>#Cataloged</styleUrl><Point><coordinates>-72.5,44.1</coordinates></Point></Placemark>"
       "</Document></kml>")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("doc.kml", kml)

kfn = lambda n, d: "waterfall"
with tempfile.TemporaryDirectory() as d:
    A2.USER_FETCHED = d
    box = (-73.0, 44.0, -72.0, 45.0)
    rows, notes = A2.wwd_rows(box, {"VT"}, kfn)                       # nothing saved: nothing read, nothing fetched
    assert rows == [] and "no saved file for VT" in notes[0]
    assert A2.usgs_rows(box, kfn)[0] == []
    os.makedirs(f"{d}/vt/wwd")
    open(f"{d}/vt/wwd/Vermont.kmz", "wb").write(buf.getvalue())
    rows, notes = A2.wwd_rows(box, {"VT"}, kfn)
    assert [r["name"] for r in rows] == ["Ainsworth Falls", "Ben & Jerry's Falls"], rows
    assert rows[0]["onstream"] is True and rows[1]["onstream"] is False and "Confirmed" in rows[0]["note"] and rows[0]["src"] == "WWD"
    assert A2.wwd_rows(box, {"ZZ"}, kfn)[0] == []                     # a state it has no file name for

# swimmingholes.org's list, kept whole in one file no build writes: its swimming holes in the box, the service not asked; without the file, asked as before
import json
import agencyfalls as A
with tempfile.TemporaryDirectory() as d:
    asked = []
    A2.A.on = lambda key, states: key == "swimholes"
    cached = lambda path, days, fetch, what, tag=None: asked.append(what) or {"features": []}
    A2.SWIM_ALL = f"{d}/swimming_holes.json"
    rows, counts, notes = A2.more_rows((-73, 44, -72, 45), {"VT"}, kfn, cached, d)
    assert rows == [] and len(asked) == 1 and "no kept copy" in notes[0]
    f = lambda i, n, x, t="SH", acc="EX": dict(type="Feature", properties=dict(F__OBJECTID=i, holename=n, areaname="MAD RIVER AREA", state="VT", type=t, accuracy=acc), geometry=x and dict(type="Point", coordinates=x))
    json.dump({"data": {"type": "FeatureCollection", "features": [f(1, "BOBBIN MILL", [-72.8, 44.1]), f(2, "FAR", [-100, 30]), f(3, "HOT", [-72.8, 44.1], "HS"), f(4, "NOWHERE", None), f(5, "AP", [-72.5, 44.5], acc="AP")]}}, open(A2.SWIM_ALL, "w"))
    before = open(A2.SWIM_ALL).read()
    rows, counts, notes = A2.more_rows((-73, 44, -72, 45), {"VT"}, kfn, cached, d)
    assert [(r["name"], r["kind"], r["precise"], r["ref"], r["url"]) for r in rows] == [("BOBBIN MILL", "swimming hole", True, "swimholes/1", None), ("AP", "swimming hole", False, "swimholes/5", None)], rows
    assert rows[0]["note"] == "(swimmingholes.org listings; MAD RIVER AREA)" and len(asked) == 1 and notes == [] and open(A2.SWIM_ALL).read() == before
    assert A2.more_rows((-10, 0, -9, 1), {"VT"}, kfn, cached, d)[0] == [] and len(asked) == 1

# land a guide lists as private says so in the note (placerules.py reads it, and says it first on the card)
import geopandas as gpd, placerules
from shapely.geometry import Point
row = lambda acc: dict(id="X1", name="Cave Creek Falls", alt_name=None, type="Waterfall", height=25, visible="Public", access=acc)
g = gpd.GeoDataFrame([row("Private"), row("Cherokee National Forest"), row(None)], geometry=[Point(-84, 35)] * 3, crs=4326)
notes = [r["note"] for r in A.tnl(lambda key: g, kfn)]
assert notes[0].startswith("Private land. ") and [bool(placerules.from_note(n)) for n in notes] == [True, False, False], notes
pts = [["Open Falls", "A Creek", "B", "20", "https://ga/o", -84.0, 34.5, A2.GA_ITEMS[0][:6]], ["Shut Falls", "A Creek", "B", "20", "https://ga/s", -84.0, 34.6, A2.GA_PRIVATE]]
notes = [r["note"] for r in A2.ga_rows((-85, 34, -83, 35), {"GA"}, kfn, lambda *a: pts, "")[0]]
assert [bool(placerules.from_note(n)) for n in notes] == [False, True] and placerules.GA_PRIVATE == A2.GA_PRIVATE, notes
# ---- the West Virginia guidebook's falls and RiverBrain's rapids (2026-12-30) ----
import re
assert A2.book_name("Mill Branch") == ("Mill Branch Falls", "") and A2.book_name("Madam Creek Falls") == ("Madam Creek Falls", "") and A2.book_name("Bluestone State Park") == (None, "in Bluestone State Park")
near = [dict(name="Upper Falls of Seneca Creek", lon=-79.55, lat=38.77), dict(name="HIGH FALLS", lon=-79.77, lat=38.77)]
assert A2.elsewhere("Seneca Falls", -79.5499, 38.71166, near) and A2.elsewhere("High Falls", -79.75344, 38.74931, near) and not A2.elsewhere("Kates Branch Falls", -80.9, 37.7, near)
assert not A2.elsewhere("Seneca Falls", -80.5, 38.7, near)                              # another county's
keep = lambda path, days, fetch, what: [["Mill Branch", -80.9, 37.7], ["Seneca Falls", -79.5499, 38.71], ["Bluestone State Park", -80.91, 37.61]] if "West" in what else \
    [[6, "Snaggletooth", "Class III+ to V-", "Greys River", -110.96, 43.14], [7, "Hoback Surf Wave", "Class III", "Hoback River", -110.7, 43.3], [1311, "Narrows", "Class IV", "Chattooga River", -83.2, 34.8]]
rows, notes = A2.wv_rows((-81, 36, -77, 39), {"WV", "VA"}, lambda n, d: d, keep, "x", others=near)
assert [(r["name"], r["src"]) for r in rows] == [("Mill Branch Falls", "WV waterfalls book"), (None, "WV waterfalls book")] and "1 left" in notes[0] and "in Bluestone State Park" in rows[1]["note"], rows
assert A2.wv_rows((-81, 36, -77, 39), {"VA"}, lambda n, d: d, keep, "x")[0] == []          # (West Virginia's maps only)
rows, _ = A2.rapids_rows((-111, 43, -110, 44), keep, "x")
assert [(r["name"], r["kind"], r["url"]) for r in rows] == [("Snaggletooth", "rapids", "https://riverbrain.com/rapids/6")] and rows[0]["note"].endswith("Class III+ to V-; on Greys River)"), rows
assert all(r["src"] in A2.SRC_LABELS for r in rows)
print("test_agencyfalls2 ok")
