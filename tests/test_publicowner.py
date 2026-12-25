"""publicowner.py: a parcel owned by a town, county, school district or other public body, told by its owner's name, is
marked public; a person, a firm or a club with such a word in its name is not. Every name below is made up.
    .venv/bin/python tests/test_publicowner.py
"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
import publicowner as po

PUBLIC = ["City of Fernvale", "Fernvale Town of", "Town of Fernvale & Town Clerk's Office", "FERNVALE BOROUGH", "Fernvale Boro",
          "Upper Fernvale Township", "Mossy County", "County of Mossy", "Mossy County, VA", "Mossy County Board of Education",
          "Commonwealth of PA", "State of North Carolina", "N C Dept of Transportation", "Vermont State of", "United States of America",
          "USA", "U.S.A.", "USA Forest Service", "Fernvale Area & School District", "Fernvale Water & Sewer Authority",
          "West Fernvale & Sewer Authority", "Redevelopment Auth of Fernvale", "Fernvale Mun Auth", "City Fernvale",
          "Mossy Co Schools", "Pa Turnpike Commission", "Fernvale Fire Protection District"]
PRIVATE = ["Town & Country LLC", "City Bank", "First City Bank & Trust", "County John A", "John County", "Town Mary & Town Peter",
           "Town Robert", "City Lights Theatre", "Auth Maria", "Maria L Auth", "County Line Baptist Church", "Mossy County Hunt Club",
           "Mossy County Volunteer Fire Dept", "State Farm Mutual", "State Street Apartments", "United States Gypsum",
           "Smith Mary & City of Fernvale", "Smith John Jr Last Known & State of West Virginia Trust", "Borough Ann", "Township Homes Inc",
           "Fernvale Conservation Easement Mossy County", "Commonwealth Edison Company", "Village at Fernvale", "", None]


def test_names():
    known = po.places(["City of Fernvale", "Town of Fernvale LLC"], ["Mossy County, VA"])
    assert known == {"FERNVALE", "MOSSY"}
    bad = [n for n in PUBLIC if not po.is_public(n, known)] + [n for n in PRIVATE if po.is_public(n, known)]
    assert not bad, bad


def test_place_words_need_the_map():
    """ "X County", "X Town" and "City X" count only where the map's counties or other parcels know X."""
    for n in ("Mossy County", "Fernvale Town", "City Fernvale"):
        assert not po.is_public(n)


def parcels():
    sq = [[[45, -72], [45, -71.99], [45.01, -71.99], [45.01, -72]]]
    enc = lambda r: "".join(_enc(r))
    ring = [enc(r) for r in sq]
    return {"s": ["Town of Fernvale", "Doe Jane", ""], "src": [["x"] * 6], "yn": {"Mossy County, VA": [2, 1]},
            "f": [[[ring], 4500500, -7199500, i, 0, 0] for i in (0, 1, 2)]}


def _enc(ring):
    la = lo = 0
    for y, x in ring:
        for v, was in ((round(y * 1e5), la), (round(x * 1e5), lo)):
            d = v - was
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 32:
                yield chr((32 | (d & 31)) + 63); d >>= 5
            yield chr(d + 63)
        la, lo = round(y * 1e5), round(x * 1e5)


def test_mark_and_tiles():
    """mark() puts a 1 on the public parcel alone, twice the same; the tiles carry it as pb, with a layer of its own."""
    import tiles, tilelib
    P = parcels()
    assert po.mark(P) == 1 and [f[6:] for f in P["f"]] == [[1], [], []]
    assert po.mark(P) == 1 and [len(f) for f in P["f"]] == [7, 6, 6]
    L = {"s": ["Mossy County, VA"], "o": [], "y": [["Mossy County, VA", "", "", ""]], "g": [], "src": "x",
         "f": [{"c": 3, "r": P["f"][0][0], "y": 0}]}
    with tempfile.TemporaryDirectory() as d:
        for f, v, x in (("land_data.js", "LAND", L), ("parcels_data.js", "PARCELS", P)):
            open(f"{d}/{f}", "w").write(f"window.{v}=" + json.dumps(x) + ";\n")
        n = tiles.land(d, d)
        assert os.path.getsize(f"{d}/land.pmtiles") > 0
        core = open(f"{d}/land_core.js").read()
    assert n["parcels"] >= 3 and 0 < n["parcels-pb"], n
    assert "Doe Jane" not in core


def test_page():
    """The page draws and words the marked parcels, and the popup never tells a visitor that they are open."""
    js = open(os.path.join(os.path.dirname(po.__file__), "map_land.js")).read()
    page = open(os.path.join(os.path.dirname(po.__file__), "map3d.html")).read()
    assert 'id: "parcels-pb"' in js and '"parcels-pb", "parcels-f"' in js and page.count('"parcels-pb"') == 3
    assert "Public access not recorded: check with the owner" in js


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
