"""The second batch of waterfall readers (agencyfalls2.py, follow-up falls-barriers-2): names, heights, the World
Waterfall Database KMZ and the Georgia lists, with nothing fetched. Run:
    .venv/bin/python tests/test_agencyfalls2.py"""
import io, os, sys, zipfile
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
       "<Placemark><name>Ben &amp; Jerry Falls</name><styleUrl>#Cataloged</styleUrl><Point><coordinates>-72.5,44.1</coordinates></Point></Placemark>"
       "</Document></kml>")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("doc.kml", kml)

class R:
    content = buf.getvalue()
    def raise_for_status(self): pass

import netfetch
netfetch.get = lambda *a, **k: R()
netfetch.wait = lambda *a, **k: None
A2._MEMO.clear()
def cached(path, days, fetch, what, tag=None):
    return fetch()
kfn = lambda n, d: "waterfall"
rows, notes = A2.wwd_rows((-73.0, 44.0, -72.0, 45.0), {"VT"}, kfn, cached, "/nonexistent")
assert [r["name"] for r in rows] == ["Ainsworth Falls", "Ben & Jerry Falls"], rows
assert rows[0]["onstream"] is True and rows[1]["onstream"] is False and "Confirmed" in rows[0]["note"] and rows[0]["src"] == "WWD"
assert A2.wwd_rows((-73.0, 44.0, -72.0, 45.0), {"ZZ"}, kfn, cached, "/nonexistent")[0] == []     # a state it has no file for
print("test_agencyfalls2 ok")
