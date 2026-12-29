"""Caltrans' long closures its lane closure feed drops while the road stays shut (scripts/caltransheld.py; 2026-12-28).
Run: .venv/bin/python tests/test_caltrans_held.py  (no network)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import caltransheld as h


def rec(road, a, b, i="C2AA", log="1", kind="Full", forever="true"):
    return dict(location=dict(begin=dict(beginRoute=road, beginLocationName=a), end=dict(endLocationName=b)),
                closure=dict(closureID=i, logNumber=log, typeOfClosure=kind, closureTimestamp=dict(isClosureEndIndefinite=forever)))


page = lambda body: ("<html><head><style>body {x: 1}</style></head><body>This highway information is the latest reported as of "
                     f"Monday, December 28th, 2026 at 05:25 PM.<h3>SR 2</h3><p>[IN THE SOUTHERN CALIFORNIA AREA]<br>{body}</body></html>")
two = page("""Is closed from 3.3 mi east of Newcomb's Ranch to Islip Saddle <br>(Los Angeles Co) - Due to emergency repairs -
 Motorists are advised to use<br> an alternate route<p>Is closed from Islip Saddle to 5.4 mi west of Big Pines /at Vincent Gulch/
 (Los Angeles Co) - Due to emergency repairs<p>Westbound traffic is reduced to 2 lanes from the Jct of I 405 to Bundy Dr""")
west = rec("SR-2", "3.3 miles East of Newcomb's Ranch", "Islip Saddle, Route 39", "A")
east = rec("SR-2", "Islip Saddle/JCT SR 39", "Vincent Gulch Rd", "B")
up39 = rec("SR-39", "1.8 miles North of Crystal Lake Rd", "Angeles Crest Highway, Route 2", "C")

segs = h.segments(two)
assert len(segs) == 2, segs
assert h.still(west, segs) and h.still(east, segs)
assert h.still(west, segs[:1]) and not h.still(east, segs[:1]), "each stretch by its own two ends"
assert not h.still(west, segs[1:]), "Islip Saddle alone is the neighbour's end"
assert not h.still(rec("SR-2", "Bundy Dr", "San Diego Freeway, Route 405"), segs), "lanes reduced close nothing"
s39 = h.segments(page("Is closed from 2 mi north of Crystal Lake Rd to the Jct of SR 2 (Los Angeles Co) 24 hours a day - Due to construction"))
assert h.still(up39, s39), "another distance and the route's number for its name"
assert h.still(rec("SR-39", "Angeles Crest Highway, Route 2", "Crystal Lake Rd"), s39), "either direction"
snow = h.segments(page("Route is closed from Emerald Bay to Bliss Park (El Dorado Co) - Due to snow"))
assert h.still(rec("SR-89", "Emerald Bay", None), snow) and not h.still(rec("SR-89", None, None), snow)

# a page that reports nothing is a reopening; an error page is no news
assert h.segments(page("No traffic restrictions are reported for this area.")) == []
assert h.segments("<html>Just a moment...</html>") is None and h.segments("") is None and h.segments(None) is None

# what is held: full closures without an end; what is gone: not the ones the feed lists again under another number
feed = lambda *r: [dict(lcs=x) for x in r]
was = h.held([feed(west, east), feed(up39, rec("SR-2", "x", "y", "D", kind="Lane"), rec("SR-2", "x", "y", "E", forever="false")), None])
assert set(was) == {"A/1", "B/1", "C/1"}
again = rec("SR-2", "Islip Saddle/JCT SR 39", "Vincent Gulch Rd", "Z", "9")
assert set(h.gone(was, [up39, again])) == {"A/1"}
assert h.number("SR-2") == "2" and h.number("US-395") == "395" and h.number(None) is None
print("test_caltrans_held: OK")
