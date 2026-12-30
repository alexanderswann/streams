"""Where the public can fish (11h_public.py): the banks (publicbanks.py), what Virginia DWR says of a line
(publicwaters.py), the points' own-name rule (pulloffs.py), and the page (map_public.js in the pages only of a map the step
has run for). Every name and place below but the state's page wording is made up.
    .venv/bin/python tests/test_public_access.py
"""
import json, os, sys, tempfile
import numpy as np, shapely
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import publicbanks as pb, publicwaters as pw, pulloffs


def banks(land, value, private=(), water=()):
    """a creek flowing east along y = 0 for 1 km: (left, right) settled states along it (left is north)"""
    ln = np.array([shapely.LineString([(0, 0), (1000, 0)])], dtype=object)
    own, at, xy, nrm = pb.sample(ln)
    e = pb.edges(xy, nrm, np.array(water, dtype=object))
    (l, _, _), (r, _, _) = pb.sides(xy, nrm, e, np.array(land, dtype=object), np.array(value), np.array(private, dtype=object))
    step = np.full(len(own), 1000 / (len(own) - 1))
    return at, pb.settle(l, own, step), pb.settle(r, own, step)


def test_left_is_left_facing_downstream():
    at, l, r = banks([shapely.box(-50, 0, 1050, 200)], [pb.PUBLIC])        # open land to the north
    assert (l == pb.PUBLIC).all() and (r == pb.NONE).all()


def test_a_strip_or_a_private_parcel_is_not_public():
    _, l, _ = banks([shapely.box(-50, 0, 1050, 25)], [pb.PUBLIC])          # 25 m wide: not at every depth
    assert (l == pb.UNSURE).all()
    at, l, _ = banks([shapely.box(-50, 0, 1050, 200)], [pb.PUBLIC], private=[shapely.box(400, 5, 700, 60)])
    assert (l[(at > 420) & (at < 680)] == pb.UNSURE).all() and (l[at < 380] == pb.PUBLIC).all()
    _, l, _ = banks([shapely.box(-50, 0, 1050, 200)], [pb.UNSURE])         # access limited or not recorded
    assert (l == pb.UNSURE).all()


def test_short_public_piece_is_unsure():
    at, l, _ = banks([shapely.box(505, 0, 545, 200)], [pb.PUBLIC])
    assert (l != pb.PUBLIC).all() and (l == pb.UNSURE).any()


def test_banks_of_a_wide_river_are_read_from_its_edge():
    land = [shapely.box(-50, 60, 1050, 300)]                                # begins at the water's edge, 60 m from the line
    _, l, _ = banks(land, [pb.PUBLIC], water=[shapely.box(-50, -60, 1050, 60)])
    assert (l == pb.PUBLIC).all()
    _, l, _ = banks(land, [pb.PUBLIC])
    assert (l == pb.NONE).all()


def test_the_banks_lines_go_by_the_filters_with_their_creek():
    """2026-12-30: "up to 20 min" hid the creeks and left their green lines, "limestone" hid the lines and left the creek: they lacked the values"""
    import re, tiles
    page, step = (open(os.path.join(SCRIPTS, f)).read() for f in ("map_filter.js", "11h_public.py"))
    read = set(re.findall(r'\["get", "([a-z]+)"\]', page)) | set(tiles.SCORES)       # (the scores of one kind: map_kinds.js builds their names)
    assert read >= {"dm", "ld", "a", "q", "sp"} and read <= set(tiles.ALONG), read - set(tiles.ALONG)
    p = {"n": "Moss Run", "fs": 0, "kn": 12, "dm": 21, "la": "h:0.4", "ss": None, "sp": "", "tk": "x"}
    assert tiles.along(p) == {"n": "Moss Run", "fs": 0, "kn": 12, "dm": 21, "ld": "h"} and tiles.along({**p, "shut": 1})["ld"] == "c"
    lines = re.findall(r'ts\.add_layer\("(pb|p1|ps)",.*?\n(?=\S)', step, re.S)
    assert lines == ["pb", "p1", "ps"] and step.count("ids=NO(") == 3 and "dict(W(" in step
    assert '["has", "dm"]' in page                                             # no drive time known: not "within 20 minutes"


def test_same_water():
    assert pw.same_water("Moss River", "Moss River (Town Park)") and pw.same_water("South Fork Moss River", "Moss River (South Fork)")
    assert pw.same_water("Moss River, NF", "North Fork Moss River") and pw.same_water("St. Ann's Creek", "Anns Creek")
    assert not pw.same_water("North Moss River", "South Moss River") and not pw.same_water("Moss River", "South Fork Moss River")
    assert not pw.same_water("Moss River", "Fern Creek") and not pw.same_water(None, "Fern Creek")
    assert not pw.same_water("Little Moss Creek", "Moss Creek")
    assert pw.like_water("Hollyday Creek", "Holyday Creek") and not pw.same_water("Hollyday Creek", "Holyday Creek")
    assert pw.like_water("Moss Lick Run", "Moss Lick Branch", kind=True) and not pw.like_water("Moss Lick Run", "Moss Lick Branch")
    assert not pw.like_water("Moss River", "Moss Run", kind=True)
    assert not pw.like_water("Moss Creek", "Fern Creek", kind=True) and not pw.like_water("Little Moss Creek", "Moss Creek", kind=True)
    assert not pw.like_water("Moss River", "South Fork Moss River", kind=True) and not pw.like_water(None, "Moss Creek", kind=True)


def test_what_dwr_says():
    rec = lambda **k: dict(dict(Waterbody="Moss Creek", County="Fern", StockSched="A", Designation="PNT", Notes=" "), **k)
    say = lambda r, permits=(), notices=(): pw.va(r, set(permits), list(notices))
    assert say(rec())["kind"] == "stocked" and say(rec())["season"]
    dh = say(rec(Designation="DH"))
    assert dh["kind"] == "stocked" and "delayed harvest" in dh["rules"]
    sr = say(rec(Designation="SR", Notes='16" Minimum. 2 trout limit'))
    assert sr["kind"] == "rules" and sr["rules"].startswith('16"')                   # rules are not access
    need = say(rec(Designation="SR", Notes="Fly fishing only. Requires written landowner permit."))
    assert need["kind"] == "permit" and "permit" not in (need["rules"] or "").lower()
    page = {("Moss Creek", "Fern")}
    assert say(rec(Designation="SR"), page)["kind"] == "permit" and say(rec(), page)["kind"] == "stocked"
    assert say(rec(Designation="YTH"))["kind"] == say(rec(Designation="FF"))["kind"] == "permit"
    n = [("Moss Creek in Fern County has been permanently removed from the program due to posting.", True)]
    assert say(rec(), (), n)["removed"] and not say(rec(County="Dell"), (), n)["removed"]


def test_page_reading():
    html = ("<main><h2>Important Notices</h2><p>Moss Creek (Fern County): the parking lot by the lower bridge is closed until "
            "further notice.</p><p>Virginia contains over many miles.</p><p>* Moss Creek (Fern, Dell Counties)</p></main>")
    assert pw.va_page_permits(html) == {("Moss Creek", "Fern"), ("Moss Creek", "Dell")}
    assert len(pw.va_page_notices(html)) == 1 and not pw.va_page_notices(html)[0][1]


def test_own_words():
    assert pulloffs.words("Fernvale Boating Access", "Moss River") & pulloffs.words("Fernvale Landing", "Moss River")
    assert not pulloffs.words("Moss River Parking", "Moss River")           # the river's name and plain words only
    # a place of the map without a name has no "n" on its card (Lexington, 2026-12-30: the step stopped there, and the map had no layer)
    site = dict(name="Fernvale Boating Access", water="Moss River")
    assert not pulloffs.on_map(site, dict(k="access"), 600, "agency map") and pulloffs.on_map(site, dict(k="access"), 200, "agency map")
    assert pulloffs.on_map(site, dict(k="access", n="Fernvale Landing"), 600, "agency map") and not pulloffs.on_map(site, dict(k="parking", n="Fernvale Lot"), 200, "agency map")
    assert pulloffs.on_map(site, dict(k="parking"), 100, "OpenStreetMap") and not pulloffs.on_map(site, dict(k="access", n="Fernvale Landing"), 200, "OpenStreetMap")


def test_files():
    for f in json.load(open(f"{SCRIPTS}/access_maps.geojson"))["features"]:
        p = f["properties"]
        assert p["kind"] in ("open", "closed", "right", "left", "claimed", "parking") and p["url"].startswith("https://") and p["date"]
    n = pulloffs.agency_pages(f"{SCRIPTS}/access_points_read.csv", ["VA"])
    assert len(n) > 50 and all(36 < r[-1] < 40 and -84 < r[-2] < -75 for r in n)


def test_pages():
    """map_public.js goes into the pages only where the step's files are, once, and its hooks are in the page code"""
    os.environ.setdefault("AREA", "la")
    try:
        import pages
    except (SystemExit, FileNotFoundError, OSError, AssertionError) as e:     # a checkout with no worked-out settings
        print("   (pages not built here:", str(e)[:80] + ")")
        return
    with tempfile.TemporaryDirectory() as d:
        pages.write(d, "Test streams")
        assert "window.publicMaplibre = function" not in open(f"{d}/stream_map.html").read()
        for f in ("public.pmtiles", "public_core.js"):
            open(f"{d}/{f}", "w").close()
        for p in pages.write(d, "Test streams"):
            h = open(p).read()
            assert h.count("window.publicMaplibre = function") == 1 and "pub.paint(" in h and "pub.points()" in h and "pubRow(fid)" in h
    js = open(f"{SCRIPTS}/map_public.js").read()
    order = open(f"{SCRIPTS}/layer_order.js").read()
    assert all(f'"{k}"' in order and f'["{k}"' in js for k in ("pub-ps", "pub-pb", "pub-pp")) and js.count(", false") >= 3
    assert "Posted signs win" in js


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
