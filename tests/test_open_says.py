"""No "open" without a source (audit/scripts/open_says.py): each kind finds a card whose word rests on nothing and leaves alone one that has a record; land,
access and water fail, trails and roads only with their switch. No network, and no name of a holding in what it prints."""
import contextlib, io, json, os, sys, tempfile, types
TMP = tempfile.TemporaryDirectory()
D = TMP.name
os.environ.update(SITE_DIR=D, AUDIT_TABLES=D, TABLES_DIR=D, SITE_NAME="test", AUDIT_BUILD_ROOT=D)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import open_says as O

LINE, PT = {"type": "LineString", "coordinates": [[-75, 40], [-75, 40.001], [-75, 40.002]]}, {"type": "Point", "coordinates": [-75, 40]}
M = lambda **k: types.SimpleNamespace(layer=lambda key: k.get(key, []))
RING = "_c`|F~heiM_ibE??_ibE~hbE?"                       # a square degree-tenth, encoded
piece = lambda **k: {"a": "OA", "c": 0, "r": [[RING]], "n": 0, **k}
OLD = {0: "open to everyone (rules apply)", 1: "open to the public; check its rules"}
NEW = {0: "mostly open; tap it for its rules", 1: "often open; tap it for its rules"}
L = lambda *f, **k: {"f": list(f), "s": ["DOE, JANE Q."], "g": [["Restricted Access", 0, 0]], **k}

# the key's words, read from the page itself
assert O.key_words('{c: "x", t: "Public land", w: "open to everyone (rules apply)", lc: 1}, {t: "Conservation land", w: "often open; tap it for its rules"}') == {0: OLD[0], 1: NEW[1]}
# land: the key says open and the piece's record doesn't; a hedged key, an open record, the military, a lake's own card say nothing wrong
assert O.land(L(piece()), OLD) == [] and O.land(L(piece(a="UK"), piece(a="XA", c=1), piece(g=[0])), NEW) == []
got = O.land(L(piece(a="UK"), piece(a="RA", c=1), piece(g=[0]), piece(a="RA"), piece(x=1, c=3), piece(a="L"), piece(c=3, a=None)), OLD)
assert [w.split("record: ")[1] for w, _ in got] == ["public access not recorded", "restricted", "flagged: Restricted Access"], got
assert not any("DOE" in x for w in got for x in w)
# ... and once the layer names its sources, an open card without one
assert O.land(L(piece(s=0), t=[["PAD-US", "2026-01-01"]]), NEW) == [] and len(O.land(L(piece(), t=[["PAD-US", "2026-01-01"]]), NEW)) == 1
# access: open by a mapper's or a mere list's word; an agency's own word is a record; "no closure" never is
site = lambda src, **k: ({"n": "Ramp", "src": src, **k}, PT)
bad = lambda *s: [w for w, _ in O.access(M(parking=s))]
assert bad(site("NCWRC", ow="Public access listed by the NC Wildlife Resources Commission: open to the public at the site."), site("USFS", se="Open May - October"), site("OSM", ow="A lot"), site("OSM, USFS", hr="open 24 hours")) == []
listed = next(iter(O.S.LIST))
assert len(bad(site("OSM", ow="Open to the public"), site(listed, ow="open to the public"), site("", hr="Open all year"))) == 3 and len(bad(site("WDFW", no="No closures reported"))) == 1
# ... so a lot known from a list alone says nothing of its season, though 02e gave it a neighbour's word: the word comes with whose it is
assert not any(O.S._status(w, s, "parking") for w in ("seasonal", "winter") for s in (*O.S.LIST, "OSM", "OSM, FLTFI (FHWA)"))
assert O.S._status("seasonal", "FLTFI (FHWA), NPS", "parking") == {"season": "Open part of the year only"} and O.S._status("closed", "FLTFI (FHWA)", "parking")["k"] == "in"
import accesspoints
lot = dict(source="FLTFI (FHWA)", status=None)
accesspoints.take_status(lot, float("nan"), "OSM"); assert lot == dict(source="FLTFI (FHWA)", status=None)
accesspoints.take_status(lot, "seasonal", "NPS"); accesspoints.take_status(lot, "closed", "USFS"); assert lot == dict(source="FLTFI (FHWA), NPS", status="seasonal")
assert bad(site(lot["source"], ow=O.S.LIST["FLTFI (FHWA)"], se="Open part of the year only")) == [] and len(bad(site("FLTFI (FHWA)", se="Open part of the year only"))) == 1
# water
lake = lambda html: [({"html": html, "tip": "Pond"}, PT)]
W = "<td>Land</td><td>the lake isn't listed as public land, but it has official public access (On site)</td>"
assert len(O.water(M(lakes=lake(W)))) == 1 and O.water(M(lakes=lake(W + "<tr><td>On site</td><td>Boat launch</td></tr>"))) == []
# trails, and the forest's gated roads among them
T = lambda **p: ({"n": "T", **p}, LINE)
b, g = O.trails(M(trails=[T(b="yes", bw="fire road outside wilderness"), T(b="yes", bw="open to bikes"), T(b="yes", bw="bike path"), T(b="yes", bw="", br=0), T(b="yes", bw=""), T(b="likely", bw="forest trail, no bike restriction on record"),
                          T(us="hikers, bikes"), T(us="hikers", of="U.S. Forest Service"), T(g="101"), T(g="102", us="hikers", of="USFS"), T(g="103", cl=True)]))
assert len(b) == 3 and len(g) == 1 and b[0][1] == "T at 40.00100, -75.00000", (b, g)
# roads: what a car gets up is not who may drive there; bikes need a word of their own
R = lambda **p: ({"n": "R", **p}, LINE)
r = [w for w, _ in O.roads(M(roads=[R(c="graded", mv="Roads open to highway legal vehicles only"), R(c="graded"), R(c="graded", lv="2"), R(c="graded", lv="3"), R(c="graded", sf="gravel"), R(c="graded", tt="grade2"),
                                     R(c="bike"), R(c="bike", cw="closed to cars; bikes welcome"), R(c="paved"), R(c="closed"), R(c="bike", n="Rail Path")]), {"Rail Path"})]
assert r == ["car OK when dry, only that cars may use it", "car OK when dry, nothing on record", "car OK when dry, nothing on record", "Closed to cars, open to bikes"], r


# a whole map: land fails it, a road only with its switch
def built(land, road):
    os.makedirs(f"{D}/se_pa", exist_ok=True)
    lay = lambda *f: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": p, "geometry": x} for p, x in f]}
    for n, x in (("map3d_data", dict(streams=lay(), roads=lay(road), trails=lay(), parking=lay(), lbl={})), ("map3d_layers", dict(lakes=lay()))):
        open(f"{D}/se_pa/{n}.js", "w").write("window.X=" + json.dumps(x) + ";")
    open(f"{D}/se_pa/land_data.js", "w").write("window.LAND=" + json.dumps(L(land)) + ";")
    open(f"{D}/se_pa/stream_map.html", "w").write(f'{{t: "Public land", w: "{OLD[0]}"}}')
    open(f"{D}/se_pa/stream_reaches_ranked.csv", "w").write("x\n")
    with contextlib.redirect_stdout(io.StringIO()) as out:
        return O.main(["se_pa"]), out.getvalue()


assert built(piece(a="UK"), R(c="paved"))[0] == 1 and built(piece(), R(c="bike"))[0] == 0
O.FAILS["road"] = True
rc, said = built(piece(), R(c="bike"))
assert rc == 1 and "BROKEN road: 1 say Closed to cars, open to bikes" in said and "road" in said.split("FAILED")[-1], said
assert built(piece(), R(c="paved"))[0] == 0
print("ok")
