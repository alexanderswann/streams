"""Closures told in agencies' own words (closuresources.py; 2026-12-30): each source's rule and its opposite, on snippets
written here. Run: NET_FAIL=1 .venv/bin/python tests/test_closure_sources.py  (no network)."""
import datetime as dt, io, os, sys, contextlib
os.environ["NET_FAIL"] = "1"
os.environ.setdefault("AREA", "s_sierra")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.chdir(sys.path[0])
import geopandas as gpd, shapely
from shapely.geometry import LineString, Point, Polygon, box
import netfetch, closuresources as c

NOW = dt.datetime(2026, 12, 30, 9, 0)
D = lambda *a: dt.datetime(*a)
HOME = box(-119.5, 36.0, -118.0, 37.0)
n_ok = 0


def ok(cond, what):
    global n_ok
    assert cond, what
    n_ok += 1


def changed(fn, what):
    try:
        fn()
    except c.Changed:
        ok(True, what)
        return
    raise AssertionError(f"no Changed: {what}")


html = lambda body: f"<!DOCTYPE html><html><body>{body}</body></html>"
by = lambda rs: {r["name"]: r for r in rs}

# ---------------------------------------------------------------- what a sentence closes
S = lambda t, now=NOW: [k["name"] for k, _ in c.closures_in(t, now)]
ok(S("Warner Valley, Juniper Lake, and Butte Lake Roads are closed at the park boundaries for the snow season.") == ["Warner Valley Road", "Juniper Lake Road", "Butte Lake Road"], "three roads of one list")
ok(S("Hickory Mountain Rd. and Thompson South Rd. are currently closed to vehicle traffic for ongoing roadwork.") == ["Hickory Mountain Rd", "Thompson South Rd"], "two roads, abbreviated")
ok(S("Roads 995E and 955B are temporarily closed.") == ["Road 995E", "Road 955B"], "forest roads by number")
for t in ("Mill Road is open.", "Mill Road may be closed after a storm.", "Mill Road is subject to closure.", "Mill Road is typically closed in January.",
          "Mill Road was closed to firewood cutting from May 14 through August 31.", "Mill Road is closed to ATVs.", "Mill Road will be closed to snowmobiles.",
          "A section of the Martin Road Pipeline Trail is closed indefinitely to snowmobile travel.", "When Mill Road is closed, park at the gate.",
          "Mill Road will reopen on Thursday, July 31, 2025.", "All trails intersecting with Culm Bank Road also will be closed.", "The campground on Mill Road is closed.",
          "The visitor center is closed."):
    ok(S(t) == [], f"closes no road: {t}")
ok(S("Beginning Dec. 21, 2026, Reactor Road (main gate - beyond the Horse Camp) will be closed so that repair work can be done.") == ["Reactor Road"], "'can be done' is no 'can be closed'")
k = c.closures_in("The 1.2-mile Dividing Line Trail, located north of Lucullus and east of the Coudersport Pike Trail, is closed indefinitely.", NOW)
ok([x["name"] for x, _ in k] == ["Dividing Line Trail"] and not k[0][0].get("side"), "where a trail lies isn't which part is closed")
k = c.closures_in("A portion of Generals Highway between Giant Forest in Sequoia National Park and Highway 180 near Grant Grove is closed.", NOW)[0][0]
ok((k["name"], k["frm"], k["to"]) == ("Generals Highway", "Giant Forest", "Highway 180"), "from and to, each with its surroundings")
ok(c.closures_in("A portion of Mill Road is closed.", NOW)[0][0].get("part") is True, "a portion that isn't told")
ok(not c.closures_in("The portion of Mineral King Road inside Sequoia National Park is closed for the winter season.", NOW)[0][0].get("part"), "the portion inside the park is told")
ok(c.closures_in("Highway 180 is closed east of Hume Lake Road for the winter season.", NOW)[0][0]["side"] == "east", "a side")
ok(c.closures_in("County Line Road is closed during the week, from Monday through Friday.", NOW)[0][0].get("frm") is None, "days aren't places")

# ---------------------------------------------------------------- dates
ok(c.said_dates("Landrus Road will be closed through Saturday, November 14, 2026, for bridge replacement", NOW) == (None, D(2026, 11, 14, 23, 59)), "through a day")
ok(c.said_dates("closed effective Friday, April 10, 2026, due to a slide", NOW)[0] == D(2026, 4, 10), "effective a day")
ok(c.said_dates("will be closed to through traffic beginning September 8.", D(2026, 7, 22)) == (D(2026, 9, 8), None), "the year of the notice")
ok(c.said_dates("They usually reopen in late May or June, depending on conditions.", NOW)[1] == D(2027, 6, 30, 23, 59), "late May or June: the later")
ok(c.said_dates("on weekdays between 8 a.m. and 5 p.m. through January 2027.", NOW)[1] == D(2027, 1, 31, 23, 59), "a month's last day")
ok(c.said_dates("The estimated completion date is November of 2029.", NOW)[1] == D(2029, 11, 30, 23, 59), "a completion")
ok(c.seasonal_end("closed for the season. They usually reopen in late May or June", D(2027, 12, 31), NOW) == D(2027, 6, 30, 23, 59), "a stand-in end gives way to the month the words name")
ok(c.seasonal_end("closed for repairs of the bridge", D(2027, 12, 31), NOW) == D(2027, 12, 31), "an end of works stays")
ok(c.row("x", "u", NOW, "Mill Road", "Mill Road is closed", end=D(2026, 12, 29)) is None, "a closure past its end")
ok(c.row("x", "u", NOW, "Mill Road", "Mill Road is closed", start=D(2027, 2, 1)) is None, "one a month off")
ok(c.row("x", "u", NOW, "Mill Road", "Mill Road is closed", start=D(2026, 12, 30), end=D(2026, 12, 31)) is None, "a night's work")
ok(len(c.row("x", "u", NOW, "Mill Road", "w " * 400)["reason"]) <= 300, "300 characters")

ok(c.row("x", "u", NOW, "County Line Road", "County Line Road is closed during the week, from Monday through Friday.")["days"] == "weekdays" and c.row("x", "u", NOW, "Mill Road", "Mill Road is closed for the season")["days"] is None, "closed on weekdays only")

# ---------------------------------------------------------------- the parks' alerts
A = lambda title, text, **k: dict(dict(is_active="1", title=title, description=text, category="Park Closure", road_closure_event_type="no", road_closure_vehicle_impact="0",
                                       start_date="", end_date="", road_closure_road_names=""), **k)
lavo = [A("Lassen National Park Highway Closed to Vehicle Traffic", "The park road (Hwy 89), is closed to through travel for the snow season. Warner Valley, Juniper Lake, and Butte Lake Roads are closed at the park boundaries for the snow season. "
          "The roads leading to the boundaries are not winter maintained.", road_closure_event_type="incident", road_closure_road_names="Lassen National Park Highway ", start_date="October, 30 2026 00:00:00",
          end_date="June, 25 2027 23:59:00", road_closure_start_date="October, 30 2026 00:00:00", road_closure_end_date="June, 25 2027 23:59:00"),
        A("Manzanita Lake Road is open", "Manzanita Lake Road is open to the campground."), A("Visitor Center Closed", "The visitor center will be closed December 25."),
        A("Old notice", "Summit Road is closed.", end_date="November, 01 2026 00:00:00"), A("Off", "Ridge Road is closed.", is_active="0")]
r = by(c.nps_alerts(lavo, "LAVO", NOW, HOME))
ok(set(r) == {"Lassen National Park Highway", "Warner Valley Road", "Juniper Lake Road", "Butte Lake Road"}, f"Lassen's closed roads and no other: {set(r)}")
ok(r["Butte Lake Road"]["start"] == D(2026, 10, 30) and r["Butte Lake Road"]["end"] == D(2027, 6, 25, 23, 59) and "snow season" in r["Butte Lake Road"]["reason"], "with the alert's days and words")
ok(all(x["within"] is HOME for x in r.values()), "looked for in the park")
yose = [A("Tioga and Glacier Point Roads are closed due to snow", "Tioga Road (continuation of Highway 120 through the park) and Glacier Point Road beyond Badger Pass are closed for the season. They usually reopen in late May or June, depending on conditions.",
          road_closure_event_type="incident", road_closure_road_names="Tioga Road, Glacier Point Road", road_closure_start_date="November, 12 2026 17:00:00", road_closure_end_date="December, 31 2027 23:59:00")]
r = by(c.nps_alerts(yose, "YOSE", NOW, HOME))
ok(set(r) == {"Tioga Road", "Glacier Point Road"} and r["Tioga Road"]["end"] == D(2027, 6, 30, 23, 59), "a season's stand-in end; Highway 120 outside the park isn't closed")
ok(r["Glacier Point Road"]["beyond"] and r["Glacier Point Road"]["frm"] == "Badger Pass" and not r["Tioga Road"]["frm"], "beyond Badger Pass is of the second road")
r = c.nps_alerts([A("Skyline Drive Status", "All of Skyline Drive is open.", end_date="April, 03 2027 23:59:00")], "SHEN", NOW, HOME)
ok(r == [], "Skyline Drive open")
r = c.nps_alerts([A("Skyline Drive Status", "All of Skyline Drive is closed due to hazardous weather conditions.", start_date="December, 23 2026 00:00:00", end_date="January, 07 2027 23:59:00")], "SHEN", NOW, HOME)
ok([x["name"] for x in r] == ["Skyline Drive"] and r[0]["end"] is None, "closed for weather: the notice's days aren't the road's")
r = c.nps_alerts([A("Tire Chain Restrictions in Effect", "Chain restrictions are in effect on some park roads.", road_closure_event_type="incident", road_closure_vehicle_impact="11", road_closure_road_names="Generals Highway")], "SEKI", NOW, HOME)
ok(r == [], "chains required closes nothing")
r = by(c.nps_alerts([A("Multiple Trail Closures", "The following trail closures are in effect: Happy Hollow Loop is closed. Portions of the Backbone Trail (BBT) between Yerba Buena Road and Mishe Mokwa Trailhead are closed.")], "SAMO", NOW, HOME))
ok(set(r) == {"Happy Hollow Loop", "Backbone Trail"} and all(x["severity"] == "trail closure" for x in r.values()) and r["Backbone Trail"]["to"] == "Mishe Mokwa Trailhead", "trails, by the words round them")
changed(lambda: c.nps_alerts([{"headline": "x"}], "LAVO", NOW, HOME), "alerts with other fields")

# ---------------------------------------------------------------- Sequoia's road table
def seki(*rows_, head=("Road", "Status")):
    pad = "".join(f"<tr><td><p><strong>Side {x} Road</strong></p></td><td>OPEN</td></tr>" for x in "ABCDEFGH")
    return html("<h2>Generals Highway</h2><p>x</p><table><tr><td>Road Segment</td><td>Status</td></tr><tr><td><strong>Hospital Rock to Wolverton Road</strong></td><td>OPEN—ACTIVE ALERT</td></tr>"
                "<tr><td><strong>Wuksachi Lodge to Montecito Sequoia Lodge</strong><p>The highway can temporarily close.</p></td><td>OPEN UNTIL 2PM ON 12/29<br>CLOSED AFTER 2PM ON DECEMBER 29<p>This section of the highway is closed due to impacts from winter storms.</p></td></tr></table>"
                f"<table><tr><td>{head[0]}</td><td>{head[1]}</td></tr>{pad}" + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows_) + "</table>")


page = seki(("<p><strong>Mineral King Road</strong></p><p>This road closes at the park boundary.</p>", "<b>CLOSED FOR THE SEASON</b><p>The road is expected to reopen in 2027.</p>"),
            ("<p><strong>North Fork Road</strong></p>", "<b>OPEN—ACTIVE ALERT</b><p>South Fork Campground is closed.</p>"),
            ("<p><strong>Crescent Meadow Road and Moro Rock Loop</strong></p>", "CLOSED FOR VEHICLES<br>OPEN TO PEDESTRIAN TRAFFIC"),
            ("<p><strong>Sherman Tree Main Trail and Parking Area</strong></p>", "CLOSED DUE TO SNOW ACCUMULATION"))
rs, opened = c.seki_roads(page, NOW, HOME)
r = by(rs)
ok(set(r) == {"Generals Highway", "Mineral King Road", "Crescent Meadow Road", "Moro Rock Loop"}, f"the closed ones only: {set(r)}")
ok((r["Generals Highway"]["frm"], r["Generals Highway"]["to"], r["Generals Highway"]["start"]) == ("Wuksachi Lodge", "Montecito Sequoia Lodge", D(2026, 12, 29, 14, 0)), f"one stretch, from its hour on: {r['Generals Highway']}"[:900])
ok(c.seki_roads(page, D(2026, 12, 29, 9, 0), HOME)[0][0]["name"] != "Generals Highway", "open until 2 PM: not closed that morning")
ok("North Fork Road" in opened and "Mineral King Road" not in opened, "the open ones")
changed(lambda: c.seki_roads(seki(head=("Route", "Condition")).replace("Road Segment", "Part"), NOW, HOME), "tables under other headings")
a = [c.row("s", "u", NOW, "Highway 180", "closed", start=D(2026, 11, 13), end=D(2027, 4, 16), frm="Hume Lake Road", side="east"), c.row("s", "u", NOW, "Mineral King Rd", "closed for the season", end=D(2027, 5, 26))]
t = [c.row("s", "u", NOW, "Highway 180", "Hume Lake Road to Roads End: CLOSED", frm="Hume Lake Road", to="Roads End"), c.row("s", "u", NOW, "Mineral King Road", "CLOSED FOR THE SEASON")]
j = c._joined(a, t)
ok(len(j) == 2 and j[0]["side"] == "east" and j[0]["end"] == D(2027, 4, 16) and j[1]["end"] == D(2027, 5, 26), "one row a road: the table's words, the alert's days")

# ---------------------------------------------------------------- Reds Meadow Road
depo = lambda *y: html("<table><tr><th>Year</th><th>Open</th><th>Close</th></tr>" + "".join(f"<tr><td>{a}</td><td>{b}</td><td>{d}</td></tr>" for a, b, d in y) + "</table>")
r = c.depo(depo(("2026", "June 13", "October 30"), ("2025", "July 3", "October 1")), [A("x", "Reds Meadow Road, which provides access to the monument, is closed for the season.")], NOW, HOME)
ok(len(r) == 1 and r[0]["start"] == D(2026, 10, 30) and "closed for the season" in r[0]["reason"] and "June 13" in r[0]["reason"], "closed since October 30, by the park's own list")
ok(c.depo(depo(("2027", "June 20", ""), ("2026", "June 13", "October 30")), [], D(2027, 7, 1), HOME) == [], "opened again: nothing")
ok(c.depo(depo(("2026", "June 13", "October 30")), [], D(2026, 9, 1), HOME) == [], "before its closing day: nothing")
changed(lambda: c.depo(html("<table><tr><td>Season</td><td>From</td><td>To</td></tr></table>"), [], NOW, HOME), "no list of days")

# ---------------------------------------------------------------- Plumas County
def plumas(day="Friday November 20, 2026", rows_=None):
    rows_ = rows_ or [("Gold Lake Road", "(CR519)", "CLOSED", ""), ("Mt Hough Road", "(CR403)", "Open", "Snow Not Removed"), ("Bucks Lake Road (Meadow Valley to Haskins T)", "(CR414)", "CLOSED", "")] + [(f"Side {x} Road", f"(CR{i}00)", "Open", "") for i, x in enumerate("ABCDEFGH", 1)]
    return html("<table>" + "".join(f"<tr><td><strong>{a}</strong></td><td>{b}</td><td><span>{d}</span><br></td><td>{e}<br></td></tr>" for a, b, d, e in rows_) + f"</table><p>UPDATED: {day}, @ 8:15 am.</p>")


r = by(c.plumas(plumas(), NOW, HOME))
ok(set(r) == {"Gold Lake Road", "Bucks Lake Road"}, f"closed roads only: {set(r)}")
ok("Winter" in r["Gold Lake Road"]["reason"] and "November 20, 2026" in r["Gold Lake Road"]["reason"] and c.SEASON.search(r["Gold Lake Road"]["reason"]), "a winter closure by its words, with the list's day")
ok((r["Bucks Lake Road"]["frm"], r["Bucks Lake Road"]["to"]) == ("Meadow Valley", "Haskins T"), "the stretch the county names")
with contextlib.redirect_stdout(io.StringIO()) as say:
    ok(c.plumas(plumas("Friday April 3, 2026"), NOW, HOME) == [], "last winter's list")
ok("not this winter's" in say.getvalue(), "... is said")
changed(lambda: c.plumas(plumas(rows_=[("Gold Lake Road", "CR 519", "x", "")]), NOW, HOME), "a table with other cells")
changed(lambda: c.plumas(html("<table></table>"), NOW, HOME), "no day")

# ---------------------------------------------------------------- TripCheck
ev = lambda i, sev, text, start="2026-11-05T06:14:15.203-08:00", **k: dict(attributes=dict(dict(incidentId=i, route="OR-242", locationName="MCKENZIE", odotSeverityDescript=sev, comments=text, startTime=start, eventSubTypeName="Winter",
                                                                      beginMarker="a", endMarker="b", startLongitude=-121.96464, startLatitude=44.16797, endLongitude=-121.68497, endLatitude=44.30757, lanesAffected=["(Westbound) Median, All Lanes, Shoulder"]), **k))
BOX = (-122.76, 43.99, -121.35, 45.89)
r = c.tripcheck(dict(features=[ev(1, "Seasonal Closure", "The highway is closed for the season."), ev(1, "Seasonal Closure", "The highway is closed for the season."),
                               ev(2, "Estimated delay of 20 minutes - 2 hours", "Chains required."), ev(3, "Informational only", "Rest area closed for the season."),
                               ev(4, "Closure", "Winter conditions have closed the road.", "2026-12-29T16:04:47.433-08:00"), ev(5, "Closure", "A landslide has occurred.", "2025-12-12T02:22:17.5-08:00", route="OR-229", locationName="SILETZ"),
                               ev(6, "Closure", "Elsewhere.", startLongitude=-118.0, endLongitude=-118.1)]), NOW, BOX)
ok([x["road"] for x in r] == ["OR 242", "OR 229"], "the seasonal closure once and the year-old slide; no chains, rest area, day-old weather, or road off the map")
ok(r[0]["start"] == D(2026, 11, 5, 6, 14, 15) and r[0]["also"] == ["Mckenzie Highway"] and r[0]["ends"] and c.SEASON.search(r[0]["reason"]), "since November 5, for the season")
changed(lambda: c.tripcheck({"features": [{"attributes": {"severity": 4}}]}, NOW), "events with other fields")

# ---------------------------------------------------------------- Clackamas County
clack = lambda *e: html("<h2>Road and lane closures near you</h2><ul>" + "".join(f"<li><strong>{a}</strong><ul>" + "".join(f"<li>{x}</li>" for x in b) + "</ul></li>" for a, b in e) + "</ul>")
r = c.clackamas(clack(("SE Mildred St (between SE McLoughlin Blvd and Glen Echo Ave)", ["Duration: 12/28/26 – 1/30/27", "Traffic impacts: Daytime", "Reason: Water main"]),
                      ("SE Bull Run Road (between SE Ten Eyck Road and SE Waterworks Road)", ["Duration: 12/1/26 – 3/30/27", "Traffic impacts: Full closure", "Reason: Bridge replacement", "Contacts: Pat Example, 555-0100"]),
                      ("SW Old Road", ["Duration: 10/1/26 – 10/9/26", "Traffic impacts: Full closure"])), NOW, HOME)
ok([x["name"] for x in r] == ["SE Bull Run Road"], f"no daytime work, none past its end: {[x['name'] for x in r]}")
ok(r[0]["end"] == D(2027, 3, 30, 23, 59) and r[0]["frm"] == "SE Ten Eyck Road" and "Pat" not in r[0]["reason"], "its days and cross roads, without the contact's name")
changed(lambda: c.clackamas(html("<h2>News</h2>"), NOW, HOME), "another page")

# ---------------------------------------------------------------- Georgia DNR
WMAS = {"PAULDING FOREST WMA": ("Paulding Forest Wma", HOME), "COHUTTA WMA": ("Cohutta Wma", HOME), "JOHNS MOUNTAIN WMA": ("Johns Mountain Wma", HOME)}
ga = lambda extra="": html("<h2>WMA, PFA, &amp; Hatchery Closures</h2><h3>Region 1</h3><p>For alerts please visit the forest's page.</p><h4>Cohutta WMA</h4><p><em>Updated 12/1/26</em><br>Roads are subject to closure based on weather conditions. Additionally, Muskrat Creek (FSR 18) is closed past the Windy Gap Trailhead due to a roadslide.</p>"
     "<p><em>Updated 7/22/26</em><br>Road paving crews will be working through November to pave the road.</p><p>The first unpaved half-mile of Old CCC Camp Road/Forest Service Road 18—from the Dill Creek Bridge to the Holly Creek Bridge—will be closed to through traffic beginning September 8.</p>"
     "<h4>John's Mountain WMA</h4><p><em>Updated 4/10/26</em><br>Roads 995E and 955B are temporarily closed.</p><h4>Paulding Forest WMA</h4><p><em>Updated 12/1/26</em><br>Trout Stocking Road is closed to vehicle traffic for a timber harvest operation.</p>" + extra +
     "<h2>Boat Ramps</h2><h4>Some WMA</h4><p>Updated 1/1/26 Ramp Road is closed.</p>")
rs = c.georgia(ga(), NOW, WMAS)
r = by(rs)
ok(set(r) == {"Muskrat Creek", "Road 995E", "Road 955B", "Trout Stocking Road"}, f"what the areas' notices close now: {set(r)}")
ok(r["Muskrat Creek"]["also"] == ["FSR 18"] and r["Muskrat Creek"]["beyond"] and r["Trout Stocking Road"]["reason"].startswith("Paulding Forest WMA, Updated 12/1/26"), "the number, the place, the notice's day")
ok("Old CCC Camp Road" in by(c.georgia(ga(), D(2026, 10, 1), WMAS)), "the paving's closure, while the crews work (through November)")
changed(lambda: c.georgia(html("<h2>Alerts</h2><p>All is well.</p>"), NOW, WMAS), "no areas")

# ---------------------------------------------------------------- Pennsylvania's state forests
pa = lambda *n: html("<h1>Sproul State Forest</h1><h2>Advisories</h2><div data-x='&lt;h1>Hidden Road Closure&lt;/h1>'>" + "".join(n) + "</div><p>Return to top</p>")
text = pa("<h1>Landrus Road Closure Extended</h1><p>Landrus Road, from Old Landrus Road to the turn-around five miles from Morris, will be closed through Saturday, November 14, 2026, for bridge replacement.</p>",
          "<h1>Cedar Mountain Road Closure</h1><p>Cedar Mountain Road from the intersection of Leetonia Road (Township 801) to the Half Mile Trail trailhead, is closed effective Friday, April 10, 2026, due to a slide.</p>",
          "<p><b>Old Pike Road Closure</b></p><p><b>April 23, 2026</b>: Old Pike Road, which accesses Rothrock State Forest, will be closed indefinitely.</p>",
          "<p><b>Rock Run Road Bridge Closure</b></p><p>On August 31, 2026, an inspection was conducted of the bridge on Rock Run Road.</p><p>The bridge will be closed to vehicular traffic on Monday, September 14, 2026.</p><p>The estimated completion date is November of 2029.</p>",
          "<h1>Rausch Road to Re-open</h1><p>Rausch Road will reopen on Thursday, July 31, 2025.</p><p>The detour routes for the Rausch Road closure will return to being closed to ATVs.</p>",
          "<h1>General Road Closures</h1><p>Unplanned road closures can occur throughout the year.</p>")
r = by(c.dcnr(text, "Sproul", NOW, HOME))
ok(set(r) == {"Cedar Mountain Road", "Old Pike Road", "Rock Run Road"}, f"closed now: {set(r)}")
ok((r["Cedar Mountain Road"]["frm"], r["Cedar Mountain Road"]["to"], r["Cedar Mountain Road"]["start"]) == ("Leetonia Road", "Half Mile Trail trailhead", D(2026, 4, 10)), "its stretch and day")
ok(r["Old Pike Road"]["start"] == D(2026, 4, 23), "the notice's own day")
ok(r["Rock Run Road"]["spot"] == "bridge" and r["Rock Run Road"]["start"] == D(2026, 9, 14) and r["Rock Run Road"]["end"] == D(2029, 11, 30, 23, 59), "a bridge of the road, till its new one")
ok("Landrus Road" in by(c.dcnr(text, "Sproul", D(2026, 11, 1), HOME)), "Landrus Road, while it was closed")
changed(lambda: c.dcnr(html("<h1>News</h1><p>x</p>"), "Sproul", NOW, HOME), "no advisories heading")

# ---------------------------------------------------------------- the Air Line Trail
url = "https://ctparks.com/parks/air-line-state-park-trail"
ct = lambda alert: html(f"<h1>Air Line State Park Trail</h1><div>Alert</div><p>{alert}</p><p>Leonard Bridge Road, 0.35 miles north of the intersection</p>")
text = "Sections of the Air Line State Park Trail will be closed for routine maintenance on weekdays between 8 a.m. and 5 p.m. through January 2027. Trail users are asked to avoid work zones."
r = c.ct_park(ct(text), "Air Line State Park Trail", url, NOW)
ok(len(r) == 1 and r[0]["severity"] == "trail closure" and r[0]["end"] == D(2027, 1, 31, 23, 59) and r[0]["days"] == "weekdays" and r[0]["part"], "sections of it, on weekdays, to the end of January")
ok(c.ct_park(ct(text), "Air Line State Park Trail", url, D(2027, 2, 2)) == [], "over in February")
ok(c.ct_park(ct("The trail is open. Bring water."), "Air Line State Park Trail", url, NOW) == [], "an alert that closes nothing")
changed(lambda: c.ct_park(html("<h1>Not found</h1>"), "Air Line State Park Trail", url, NOW), "another page")

# ---------------------------------------------------------------- West Virginia's report (a PDF's text, its columns centred under their headings)
WV = """                                                       Closures By County
Category             Local Name                  Route               Status      Closed Date          Event         Open Date             Comments             MP        E-MP
                                                                                 Pocahontas
Road and          Country Girl Road           CO 0019 / 33           Active        2/7/2020      Slip/Rock Fall
 Bridge        from WV-112 to US-                                                 1:30:00 PM
 Closure               460
 Report
                      Beech Rd                CO 0020 / 00           Active       12/11/2026      Tree Canopy      1/18/2027      Emergency vehicles
                                                                                  7:30:00 AM        Cutting        4:00:00 PM        accommodated.
                    Dallas Pike               CO 0041 / 00           Active       12/8/2026        Road Slip       1/15/2027                             2.7300     2.7500
                    Mill Bridge               WV 0002 / 00           Active       12/22/2023     Bridge Closed                     Detour: US 22
                      Elk Rd                  CO 0008 / 01           Active       11/30/2026      Slip Repair      12/18/2026
                      Oak Rd                  CO 0009 / 00           Active       12/10/2026     Construction      1/20/2027      Night closures, 8 pm
                                                                                                                                        to 6 am
                                                                                  Wood
Road and               17th St                CO 0084 / 00           Active       8/10/2026         Bridge         3/31/2027
"""
CS = {"Pocahontas": ("Pocahontas County, WV", HOME)}
r = by(c.wv511(WV, NOW, CS))
ok(set(r) == {"Country Girl Road", "Dallas Pike", "Mill Bridge"}, f"no tree cutting, night work, ended repair or other county: {set(r)}")
ok((r["Country Girl Road"]["frm"], r["Country Girl Road"]["to"], r["Country Girl Road"]["also"]) == ("WV-112", "US-460", ["CR 19/33"]) and r["Country Girl Road"]["start"] == D(2020, 2, 7), "a name over three lines, its county route")
ok(r["Dallas Pike"]["part"] and r["Mill Bridge"]["spot"] == "bridge", "a milepost: somewhere on the road; a bridge")
changed(lambda: c.wv511("Road  County  Reason\nMill Road  Wood  slip", NOW, CS), "a report with other columns")
changed(lambda: c.wv_links(html("<p>no reports today</p>")), "a page without the report")
ok(c.wv_links('<a id="h" title="Road and Bridge Closure Report" href="/wsvc/dfile/FID/9/1/Road%20and%20Bridge.pdf" target="_blank">x</a>')[0][1].startswith("https://wv511.org/wsvc/"), "the report's address, from the page")

# ---------------------------------------------------------------- WYDOT
wy = lambda *r, head=("Route", "Nearest Town", "Location", "Closure Reason", "Advisories"): html("<table>" + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in y) + "</tr>" for y in (head, *r)) + "</table>")
flagg = ("Between Flagg Ranch and the S Boundary of Yellowstone Nat'l Park", "Road Closed Due To Seasonal Closure", "")
r = c.wydot(wy(("US 14", "Cody NWS Forecast", "Between the E Gate and Pahaska", "Road Closed Due To Seasonal Closure"), ("US 89", "Jackson NWS Forecast", "Between Hoback Jct and Jackson", "Road Open"), flagg,
               ("US 191", "Jackson NWS Forecast", *flagg), ("WY 22", "Jackson NWS Forecast", "Between Wilson and the Idaho State Line", "Road Closed Due To Winter Conditions")), NOW)
ok([(x["name"], x["also"], x["frm"]) for x in r] == [("US 89", ["US 191"], "Flagg Ranch")] and c.SEASON.search(r[0]["reason"]), "once for its two numbers; no open road, no day's weather, no other town's")
changed(lambda: c.wydot(wy(head=("Road", "Town", "Where", "Why")), NOW), "a table with other headings")

# ---------------------------------------------------------------- DelDOT
ms = lambda *a: str(int(D(*a).timestamp() * 1000))
adv = lambda t, impact="", when=(2026, 12, 1): dict(where=dict(location=t, lon=-75.6, lat=39.7), impact=impact, timestampMS=ms(*when))
r = by(c.deldot(dict(advisories=[adv("DE-9 (TAYLORS BRIDGE RD) IS CLOSED FOR ROAD WORK BETWEEN UNION CHURCH RD AND CEDAR SWAMP RD UNTIL JULY 3, 2028."), adv("POWELL FARM RD CLOSED BETWEEN BURBAGE RD AND DAISY RD DUE TO ROAD WORK", "UNTIL FRI, JAN 8, 2027."),
        adv("N DUPONT RD CLOSED BETWEEN BRANDON LN AND KENNETT PIKE DUE TO DOWNED TREE", "UNTIL FURTHER NOTICE."), adv("US-13 SOUTHBOUND RIGHT LANE CLOSED BETWEEN GORDY RD AND SALT BARN RD DUE TO ROAD WORK"),
        adv("STOCKLEY RD CLOSED BETWEEN BUNTING RD AND GROVE RD DUE TO ROAD WORK", "UNTIL FURTHER NOTICE.", (2026, 12, 29, 12)), adv("OLD MILL RD CLOSED BETWEEN A ST AND B ST DUE TO ROAD WORK", "UNTIL DECEMBER 15, 2026.")]), NOW))
ok(set(r) == {"DE-9", "Powell Farm Rd"}, f"road work of days, not a tree, a lane, yesterday's or one that is over: {set(r)}")
ok(r["DE-9"]["end"] == D(2028, 7, 3, 23, 59) and r["DE-9"]["also"] == ["Taylors Bridge Rd"] and (r["Powell Farm Rd"]["frm"], r["Powell Farm Rd"]["to"]) == ("Burbage Rd", "Daisy Rd") and r["Powell Farm Rd"]["end"] == D(2027, 1, 8, 23, 59), "days and cross roads")
changed(lambda: c.deldot(dict(advisories=[dict(text="x")]), NOW), "advisories with other fields")

# ---------------------------------------------------------------- Maryland, Tennessee, South Carolina
md = lambda n, a, b, **k: dict(attributes=dict(dict(RoadName=n, ClosureTyp="Closed", Comments="Bridge replacement", ClosureSta=int(ms(*a)), ClosureEnd=int(ms(*b)), Pub=1, TestRec=0, CrossSt1="Barnett Dr, Elkton", CrossSt2="Russell Rd, Elkton", Lat=39.7, Long=-75.8), **k))
r = by(c.maryland(dict(features=[md("  LITTLE EGYPT RD ", (2026, 11, 1), (2027, 3, 1)), md("BOOTH RD", (2018, 9, 13), (2068, 9, 20)), md("HILL RD", (2026, 12, 28), (2027, 1, 5), Snow=1), md("TEST RD", (2026, 11, 1), (2027, 3, 1), TestRec=1), md("SIDE RD", (2026, 11, 1), (2027, 3, 1), ClosureTyp="Limited Public Access")]), NOW))
ok(set(r) == {"Little Egypt Rd"} and r["Little Egypt Rd"]["to"] == "Russell Rd", "a dated closure; none with an end fifty years off, for snow, a test or limited access")
changed(lambda: c.maryland(dict(features=[dict(attributes=dict(NAME="x"))]), NOW), "entries with other fields")
tn = lambda n, st: dict(geometry=dict(type="LineString", coordinates=[[-82.1, 36.16], [-82.1, 36.17]]), properties=dict(TR_NAME=n, SEGMNT_NAM=None, TRSTAT=st, EditDate=int(ms(2026, 5, 26))))
r = c.tdec(dict(features=[tn("Bearwallow Trail", "Temporarily Closed"), tn("Lake Trail", "Open"), tn("Hill Trail", "Not Closed")]), NOW)
ok([x["name"] for x in r] == ["Bearwallow Trail"] and "May 26, 2026" in r[0]["reason"] and r[0]["line"] is not None and r[0]["start"] is None, "closed trails, with the entry's day in words and not as the closure's")
card = lambda t, access="default": dict(visibility=dict(access=access), rows=[dict(cards=[dict(component=dict(settings=dict(markdown=t)))])])
sc = lambda *cs: dict(values=dict(layout=dict(sections=[card("<h1>Jocassee Gorges</h1>"), *cs])))
warn = "<b>__ ALERTS IN EFFECT __</b> <p>Effective immediately, the S.C. Department of Natural Resources has closed the Beech Bottom Falls and Twin Falls hiking trails in the Natural Area. The trails are closed due to severe damage.</p>"
r = c.jocassee(sc(card("CLOSED Until Further Notice", "group"), card(warn)), NOW, HOME)
ok([x["name"] for x in r] == ["Beech Bottom Falls Trail", "Twin Falls Trail"] and all(x["severity"] == "trail closure" and "severe damage" in x["reason"] for x in r), f"two trails: {[x['name'] for x in r]}")
ok(c.jocassee(sc(card(warn, "group")), NOW, HOME) == [], "a card the public isn't shown")
changed(lambda: c.jocassee(dict(values=dict(layout={})), NOW, HOME), "an empty page")

nc = lambda *t: html("<div>Skip to main content</div>" + "".join(f"<div>{h}</div><p>{b}</p>" for h, b in t) + "<div>Previous Pause Play Next</div><p>Old Mill Trail is closed.</p>")
r = by(c.nc_park(nc(("Some facilities at South Mountains State Park are closed.", "The entirety of High Shoals Falls Trail is closed. Waterfall viewing areas remain closed."), ("Be advised", "The section of Upper Falls Trail between Raven Rock Trail and Headquarters Trail is closed."),
        ("All state parks will be closed on Christmas Day.", "Ridge Trail is open."), ("Park Closed", "Summit Road is closed due to incoming severe weather conditions.")), "south-mountains", NOW))
ok(set(r) == {"High Shoals Falls Trail", "Upper Falls Trail"} and r["Upper Falls Trail"]["frm"] == "Raven Rock Trail" and r["High Shoals Falls Trail"]["near"][0] == -81.6, f"the trails its notices close, not the rest of the page or the day's weather: {set(r)}")
changed(lambda: c.nc_park(html("<h1>South Mountains</h1>"), "south-mountains", NOW), "a page without the notices")

# ---------------------------------------------------------------- areas
g = dict(type="Polygon", coordinates=[[[-110.7, 43.7], [-110.6, 43.7], [-110.6, 43.8], [-110.7, 43.7]]])
w = lambda name, days, **k: dict(geometry=g, properties=dict(dict(NAME=name, CLOSURE_DATE=days, STATUS="Closed", ACTIVITY="Active", SPECIES="Ungulates"), **k))
with contextlib.redirect_stdout(io.StringIO()) as say:
    r = c.grte_areas(dict(features=[w("Snake River", "December 15 - March 31"), w("Willow Flats", "May 15 - July 15"), w("Off", "December 1 - April 30", ACTIVITY="Inactive"), w("Nest", "until the young fly")]), NOW)
ok([a["name"] for a in r] == ["Snake River"] and (r[0]["start"], r[0]["end"]) == (D(2026, 12, 15), D(2027, 3, 31, 23, 59)), "the winter closure now in force, not May's")
ok("its days not read" in say.getvalue(), "days that can't be read are said")
z = lambda n, st, days, adm="Bridger-Teton NF (Jackson RD)": dict(geometry=g, properties=dict(NAME=n, TravelStat=st, DATES=days, Admin=adm, NonMotor="Prohibited", WhyBecuz="Deer+Elk"))
r = c.travel_zones(dict(features=[z("Pritchard Creek", "Closed", "December 1 - May 1 (6:00 AM)"), z("Heart Six", "Open", "December 1 - May 1 (6:00 AM)"), z("Teton Park", "Closed", "December 15 - April 30", "Grand Teton NP")]), NOW)
ok([a["name"] for a in r] == ["Pritchard Creek"] and r[0]["end"] == D(2027, 5, 1, 23, 59) and "unofficial" in r[0]["reason"] and "on foot: prohibited" in r[0]["reason"], "the closed zones, called unofficial")
ok(c.travel_zones(dict(features=[z("Pritchard Creek", "Closed", "December 1 - May 1 (6:00 AM)")]), D(2026, 7, 15)) == [], "not in July")
line = dict(type="LineString", coordinates=[[-118.9, 36.7], [-118.8, 36.7]])
s = lambda **k: dict(geometry=line, properties=dict(dict(MapLabel="North Boundary Trail, Closed Beginning Oct 17", Notes="Burn Unit 1", IsVisible="Yes", IsPublic="Yes", GDB_To_Date=None), **k))
r = c._seki(dict(features=[s(), s(), s(MapLabel="Congress Trail", IsVisible="No"), s(MapLabel="Old Trail", GDB_To_Date=1.6e12)]), NOW)
ok([x[0] for x in r] == ["North Boundary Trail"] and r[0][2] == D(2026, 10, 17), "the lines the park shows, once each")

# ---------------------------------------------------------------- place(): on its road, on its land, between its ends
CRS = 26911
F = gpd.GeoSeries([Point(-118.75, 36.5)], crs=4326).to_crs(CRS).iloc[0]
X, Y = F.x, F.y
L = lambda *p: LineString([(X + a, Y + b) for a, b in p])
geo = lambda x: gpd.GeoSeries([x], crs=CRS).to_crs(4326).iloc[0]
land = geo(box(X - 5000, Y - 5000, X + 5000, Y + 5000))
roads = gpd.GeoDataFrame([
    ("Mill Road", "unclassified", "", L((-8000, 0), (-4000, 0))), ("Mill Road", "unclassified", "", L((-4000, 0), (0, 0))), ("Mill Road", "unclassified", "", L((0, 0), (4000, 0))),
    ("Mill Road", "residential", "", L((90000, 0), (91000, 0))),                                              # another Mill Road, 56 miles off
    ("West Cross Road", "tertiary", "", L((-2000, -2000), (-2000, 2000))), ("East Cross Road", "tertiary", "", L((3000, -2000), (3000, 2000))),
    ("Chester-Dune Valley Road", "tertiary", "", L((0, 3000), (2000, 3000))), ("Old Dune Creek Road", "tertiary", "", L((0, 4000), (2000, 4000))),
    ("Canyon Byway", "primary", "CA 180", L((-9000, 1500), (-2000, 1500))), ("Canyon Byway", "secondary", None, L((-2000, 1500), (4500, 1500))), ("Mill Road", "path", "", L((0, -500), (900, -500)))],
    columns=["name", "highway", "ref", "geometry"], crs=CRS)
P = lambda name, **k: c.place(c.row("s", "u", NOW, name, "closed", **dict(dict(within=land), **k)), roads)
near = lambda a, b, tol=30: abs(a - b) < tol
g = P("Mill Rd")
ok(near(g.length, 9150) and g.bounds[2] < X + 5000, "all of it on the agency's land, none of the road of that name elsewhere, no path")
ok(near(P("Mill Road", frm="West Cross Road", to="East Cross Road").length, 5000), "between its cross roads")
ok(P("Mill Road", frm="West Cross Road", to="Somewhere Else") is None and P("Mill Road", frm="Nowhere") is None, "an end that can't be found: not drawn along the whole road")
ok(P("Mill Road", part=True) is None, "a portion nobody told")
ok(near(P("Mill Road", frm="West Cross Road", side="west").length, 3150, 60), "west of the cross road")
ok(P("Mill Road", frm="West Cross Road", at=True).distance(Point(X - 2000, Y)) < 5, "closed at a junction: a point")
ok(P("Mill Road", spot="bridge") is None, "a bridge nobody placed")
ok(P("Quarry Road") is None and P("Dune Creek Road") is None, "no road of that name; Old Dune Creek Road is another road")
ok(near(P("Dune Valley Road").length, 2000), "Chester-Dune Valley Road is the only Dune Valley Road there")
ok(near(P("Highway 180", frm="West Cross Road", side="east").length, 6500), "by its number, and on under the same name")
ok(near(c.place(c.row("s", "u", NOW, "CA 180", "closed", ends=tuple(geo(Point(X + a, Y + 1500)).coords[0] for a in (-3000, 3000)), near=(-118.75, 36.52, 8.0)), roads).length, 6000), "between the source's own two points")
ok(c.place(c.row("s", "u", NOW, "Mill Road", "closed", near=(-118.2, 36.5, 5.0)), roads) is None, "near another place")
ok(near(P("Unknown Name Road", path=geo(L((0, -3000), (1000, -3000)))).length, 1000), "the line of the agency that keeps the road")
nums = gpd.GeoDataFrame([("Canyon Byway", "primary", "CR 7/2", L((-9000, 1500), (-2000, 1500))), ("Dell Trail", "path", "", L((1000, 20), (1000, 900))), ("Quarry Road", "track", "", L((0, 2500), (1500, 2500)))], columns=["name", "highway", "ref", "geometry"], crs=CRS)
Q = lambda name, **k: c.place(c.row("s", "u", NOW, name, "closed", **dict(dict(within=land), **k)), roads.drop(columns="ref"), more=nums)
ok(near(Q("CR 7/2").length, 3150) and near(Q("Quarry Road").length, 1500), "a number and a road only the second set has")
ok(near(Q("Mill Road", frm="West Cross Road", to="Dell Trail trailhead").length, 3000), "to where a trail leaves the road")
ok(Q("CR 7") is None and P("US 180", frm="West Cross Road", side="east") is None, "CR 7/2 isn't CR 7, CA 180 not US 180")
ok(Q("East Cross Road", frm="Mill Road") is None, "from a junction half way along: which half isn't told")
places = gpd.GeoDataFrame({"name": ["Dry Flat"]}, geometry=[Point(X + 1000, Y + 300)], crs=CRS)
ok(near(c.place(c.row("s", "u", NOW, "Mill Road", "closed", within=land, frm="West Cross Road", to="Dry Flat"), roads, places).length, 3000), "to a named place beside the road")

# ---------------------------------------------------------------- the network: a source that can't be read or has changed is a NOTE
real_page, real_data, real_ct = c.page, c.data, c._ct_line
netfetch._dir = lambda: os.path.join(os.path.dirname(os.path.abspath(__file__)), "nowhere-to-be-found")
with contextlib.redirect_stdout(io.StringIO()) as say:
    ok(c.rows({"CA"}, (-121.8, 38.7, -120.2, 40.0), NOW) == [], "no network and no copy: no rows")
ok("NOTE" in say.getvalue() and "Plumas County" in say.getvalue(), "... and a NOTE")
c.page = lambda url, what: html("<p>We have moved</p>")
with contextlib.redirect_stdout(io.StringIO()) as say:
    ok(c.rows({"CA"}, (-121.8, 38.7, -120.2, 40.0), NOW) == [], "a page laid out anew: no rows")
ok("the page has changed" in say.getvalue() and "doesn't say its roads are open" in say.getvalue(), "... and a NOTE, never 'nothing closed'")
c.page = lambda url, what: plumas()
c.forest_paths = lambda out, bbox: None
ok(len(c.rows({"CA"}, (-121.8, 38.7, -120.2, 40.0), NOW)) == 2, "the others go on")
ok(c.rows({"CA"}, (-119.4, 33.5, -118.9, 34.0), NOW) == [] and c.rows({"VT"}, (-73.4, 43.7, -72.4, 44.7), NOW) == [], "a county, a park and a state are asked only for a map that reaches them")
print(f"test_closure_sources: {n_ok} checks OK")
