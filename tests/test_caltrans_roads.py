"""The closures only Caltrans' road conditions say, and where their ends are (caltransroads.py)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "la")
import geopandas as gpd
from shapely.geometry import LineString, MultiLineString, Point, box
import caltransroads as C
page = lambda *p: "<html><p>This highway information is the latest reported as of Wednesday, December 30, 2026 at 01:43 AM.</p><h3>SR 23</h3><p>[IN THE SOUTHERN CALIFORNIA AREA]</p>" + "".join(f"<p>{x}</p>" for x in p) + "</html>"
got = C.closed(page("Is closed from 0.7 mi south of West Lake Village /at Mulholland Hwy/ (Los Angeles Co) to the Los Angeles/Ventura Co Line 24 hrs a day 7 days a week - Due to emergency repairs - Motorists are advised to use an alternate route",
                    "Traffic is reduced to 1 lane in each direction from Irvine Cove to State School Park /in Laguna Beach/ (Orange Co) - Due to emergency work",
                    "Is closed 4.4 mi north of the Los Angeles/Ventura Co line - Due to a landslide", "1-way controlled traffic at Cardinal Rd (San Bernardino Co) - Due to emergency work",
                    "The connector is closed from I 5 to the Jct of SR 2 (Los Angeles Co) - Due to construction"))
assert [(x["a"], x["b"], x["why"], x["counties"]) for x in got[:2]] == [("0.7 mi south of West Lake Village /at Mulholland Hwy/", "the Los Angeles/Ventura Co Line", "Due to emergency repairs", ["Los Angeles"]),
                                                                       ("4.4 mi north of the Los Angeles/Ventura Co line", None, "Due to a landslide", [])], got
assert not any("Irvine" in x["a"] or "Cardinal" in x["a"] for x in got)
assert C.closed(page("No traffic restrictions are reported for this area.")) == [] and C.closed("<html>Service unavailable</html>") is None
# a highway from the coast (y 0) north to the county line at y 20 km, met twice by one road and once by another
road = LineString([(0, 0), (0, 30000)])
lines = gpd.GeoDataFrame({"name": ["Mulholland Highway", "Mulholland Highway", "Potrero Road", None, "Far Road"], "ref": [None, None, None, "CA 2", None]},
                         geometry=[LineString([(-900, 5000), (0, 5000)]), LineString([(0, 15000), (900, 15000)]), LineString([(0, 25000), (900, 25000)]), LineString([(-50, 28000), (50, 28000)]), LineString([(5000, 0), (5000, 900)])], crs=26911)
counties = gpd.GeoDataFrame({"NAME": ["Los Angeles", "Ventura"]}, geometry=[box(-9000, 0, 9000, 20000), box(-9000, 20000, 9000, 40000)], crs=26911)
places = gpd.GeoDataFrame({"name": ["Westlake Village", "Islip Saddle", "Islip Saddle"]}, geometry=[Point(4000, 16500), Point(100, 9000), Point(80, 9100)], crs=26911)
at = lambda w: (lambda p: None if p is None else round(p.y, -2))(C.point(w, road, lines, counties, places))
assert at("0.7 mi south of West Lake Village /at Mulholland Hwy/") == 15000          # (the crossing by the named place, of the two)
assert at("Mulholland Hwy") is None and at("Far Road") is None and at("Nowhere Ranch") is None          # two crossings, none, no such place: not told
assert at("the Los Angeles/Ventura Co Line") == 20000 and at("the Jct of SR 2") == 28000 and at("Islip Saddle") == 9000
assert at("4.4 mi north of the Los Angeles/Ventura Co line") == round(20000 + 4.4 * 1609.344, -2) and at("2 mi south of Potrero Rd") == round(25000 - 2 * 1609.344, -2)
assert at("40 mi north of Potrero Rd") is None
g = C.stretch(got[0], road, lines, counties, places)
assert abs(g.length - 5000) < 50, g.length
assert C.stretch(dict(a="Nowhere Ranch", b="Islip Saddle"), road, lines, counties, places) is None          # an end not found: noted, never the whole road
print("test_caltrans_roads: ok")
