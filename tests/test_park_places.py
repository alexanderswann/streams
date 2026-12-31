"""What the parks' alerts close besides roads: trailheads, launches, lots (closuresources.nps_places(), read at every build), and the points they are
joined to (accesssites.join(): inside the park, whichever list has the point). And Vermont's classes of its state land roads (closuretable.GATES)."""
import datetime as dt, os, sys
import geopandas as gpd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import accesssites as S, closuresources as C, closuretable as T

NOW = dt.datetime(2026, 12, 30, 19)
A = lambda title, body, a="", b="", on="1": dict(title=title, description=body, is_active=on, start_date=a, end_date=b)
got = lambda *al, now=NOW: C.nps_places(list(al), "SHEN", now)
WEAKLEY = A("Access Points from Weakley Hollow Road Closed Until Further Notice", "Access points from Weakley Hollow Road (State Route 600) to Lower Whiteoak Canyon Trailhead and Berry Hollow Trail are closed until "
            "further notice.  Please do not advance past the \"Road Closed\" signs.", "December, 30 2026 00:00:00", "February, 28 2027 23:59:00")
g = got(WEAKLEY)
assert [x["name"] for x in g] == ["Lower Whiteoak Canyon Trailhead", "Berry Hollow Trailhead"] and g[0]["z"] == "2027-02-28" and g[0]["t"].endswith("until further notice."), g
death = A("Death Canyon Trailhead Construction Closure", "Death Canyon Road and Trailhead are closed to all use. Start hikes at alternative trailheads such as Granite Canyon.", "May, 01 2026 00:00:00", "November, 14 2026 23:59:00")
assert not got(death) and [x["name"] for x in got(death, now=dt.datetime(2026, 8, 1))] == ["Death Canyon Trailhead"]          # (over; in force)
assert [x["name"] for x in got(A("Construction in the South End of the Park", "Cottonwood Creek Picnic Area closed due to construction. Taggart Lake Trailhead parking lot is open."))] == ["Cottonwood Creek Picnic Area"]
assert [x["name"] for x in got(A("x", "Cunard Road/Launch/Restroom, Anglers Access Road/Trail and Brooklyn Campground/Launch will be closing on December 28."))] == ["Cunard Launch", "Anglers Access", "Brooklyn Campground"]
assert not got(A("x", "Brooklyn Campground will be closing on January 15.", "December, 20 2026 00:00:00"))          # not yet
assert [x["name"] for x in got(A("Gauley Tailwaters Campground Closure", "The area is being rebuilt."))] == ["Gauley Tailwaters Campground"]
assert not got(A("x", "Sand Overlook is closed.", on="0"))
for s in ("Portions of Lamar Valley between Tower Junction and Pebble Creek Campground are closed.", "All campgrounds except Colter Bay Campground are closed for the season.", "The restroom at Taggart Lake Trailhead is closed.",
          "The Rend Trail is closed for improvements at the Minden trailhead.", "The road from Laurel Creek Trailhead to Elkmont Campground is closed.", "Hawk Overlook may be closed.", "Skyline Drive is closed.", "Hawk Overlook was closed last week."):
    assert C.spots_in(s) == [], (s, C.spots_in(s))
assert C.spots_in("Mather and Jones Point Overlooks are closed until June.") == ["Mather Overlook", "Jones Point Overlook"]
try:
    C.nps_places([{"headline": "x"}], "SHEN", NOW)
    raise SystemExit("other fields must be an error")
except C.Changed:
    pass
assert set(C.PARKS) <= set(C.PLACES) <= set(C.homes("park"))          # (every park asked has its outline)

# ---- the points ----
same = S.same_spot
assert same("Lower Whiteoak Canyon Trailhead", "Whiteoak Canyon Boundary Parking") and not same("Lower Whiteoak Canyon Trailhead", "Whiteoak Canyon Parking") and not same("Lower Whiteoak Canyon Trailhead", "Upper Whiteoak Canyon")
assert same("Berry Hollow Trailhead", "Berry Hollow Boundary Parking") and not same("Berry Hollow Trailhead", "Weakley Hollow") and not same("Berry Hollow Trailhead", None) and same("Mather Overlook", "Mather Overlook Parking Area")
pk = gpd.GeoDataFrame(dict(name=["Whiteoak Canyon Boundary Parking", "Whiteoak Canyon Parking", "Berry Hollow Boundary Parking", "Berry Hollow", None], source=["Virginia DCR", "NPS", "Virginia DCR", "OSM", "OSM"], kind=["trailhead"] * 5, status=[None] * 5),
                      geometry=gpd.points_from_xy([-78.3482, -78.3828, -78.3391, -80.0, -78.34], [38.5392, 38.5858, 38.5484, 37.5, 38.54]), crs=4326).to_crs(32617)
said = lambda z: dict(read="2026-12-30", sites=[], closed=[dict(src="NPS", park="SHEN", name=x["name"], county=None, w=dict(k="in", t=x["t"], u=x["u"], d="2026-12-30", z=z)) for x in g])
w = S.join(pk, said("2027-02-28"), 32617)
assert [x.get("k") for x in w] == ["in", None, "in", None, None] and w[0]["z"] == "2027-02-28" and w[0]["s"] == "National Park Service, the park's alerts", w          # (not the lot at the top, not another county's)
# a closure over before mid-July keeps no summer's route from starting there, one past it does
assert S.closed(pk, said("2027-02-28"), 32617).tolist() == [False] * 5 or dt.date.today() > dt.date(2027, 2, 28)
assert S.closed(pk, said("2099-01-01"), 32617).tolist() == [True, False, True, False, False] == S.closed(pk, said(None), 32617).tolist()
d = dt.date(2026, 12, 30)
assert S.over_by_july("2027-02-28", d) and not S.over_by_july("2027-07-20", d) and not S.over_by_july(None, d) and S.over_by_july("2026-07-01", dt.date(2026, 5, 1))

# ---- Vermont's roads on state land ----
vt = next(e for e in T.GATES if e["key"] == "Vermont ANR roads")
f = lambda c, n=None: vt["fn"](dict(RoadClass=c, RoadName=n))
assert f("Class C", "Cotton Brook Road")[:2] == ("closed", "Cotton Brook Road") and f("Class B")[:2] == ("season", "State land road") and f("Class A") is None and f(None) is None
assert "Jurisdiction IN ('ANR','ANRshare')" in vt["where"] and "Notes" not in vt["fields"]
print("test_park_places: ok")
