"""inventory_places.py: which maps hold something of a source, from what the readers kept: a feature counts where it lies on or
in the map's outline; one sent without its place counts for the box alone; a table's rows are on no map.
"""
import gzip, json, os, sqlite3, sys, tempfile, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audit", "scripts"))
import inventory_places as ip
from shapely.geometry import box

OUT = {"east": box(-80, 37, -78, 39), "west": box(-120, 37, -118, 39)}
S = "https://gis.example.gov/arcgis/rest/services"
ip.readers.DRIVE = "/nowhere"


def kept(*geoms):
    return gzip.compress(json.dumps(dict(type="FeatureCollection", features=[dict(type="Feature", geometry=g, properties={}) for g in geoms])).encode())


def test_places():
    pt = lambda x, y: dict(type="Point", coordinates=[x, y])
    ln = dict(type="LineString", coordinates=[[-81.0, 38.0], [-77.0, 38.0]])        # right across `east`, with no point in it
    with tempfile.TemporaryDirectory() as d:
        c = sqlite3.connect(f"{d}/s.sqlite")
        c.execute("create table item (url text, area text, fetched text, n integer, data blob, primary key (url, area))")
        for lid, area, n, data in ((0, "east", 2, kept(pt(-79, 38), pt(-85, 38))), (0, "west", 1, kept(pt(-117.9, 38))), (1, "east", 1, kept(ln)),
                                   (2, "east", 7, kept(None, None)), (3, "east", 9, kept(None)), (3, "west", 9, kept(None)), (4, "", 3, kept(None))):
            c.execute("insert into item values (?,?,?,?,?)", (f"{S}/X/FeatureServer/{lid}", area, "2026-12-25", n, data))
        c.commit()
        c.close()
        pl = ip.Places(types.SimpleNamespace(services={}, reg={}, man={}, root=d), OUT, f"{d}/s.sqlite")
        at = lambda i: pl.at.get((ip.norm(f"{S}/X/FeatureServer"), str(i)), {})
        assert at(0) == {"east": True, "west": False} and at(1) == {"east": True}
        assert at(2) == {}                                          # its features came without their places: the box is all that is known
        assert {u[1] for u in pl.tables} == {"3", "4"}               # the same number for every box, or kept whole without a place


def test_said():
    got = {"east": (1200, ""), "west": (3, "box"), "north": (0, None), "south": (0, "")}
    assert ip.say(got, ["east", "west", "north", "south", "other"]) == ("east 1,200; west 3 (box); south some", "north", "other")


if __name__ == "__main__":
    test_places()
    test_said()
    print("ok")
