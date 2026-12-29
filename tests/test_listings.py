"""chemistry.py's labels from the states' listings (EPA ATTAINS): too warm, low oxygen, acid; never part of the score.

    .venv/bin/python tests/test_listings.py
"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, MultiLineString
import chemistry, netfetch
from config import CRS

LINES = [("temperature",), ("oxygen_depletion",), ("ph_acidity_caustic_conditions",),
         ("ph_acidity_caustic_conditions", chemistry.METALS), ("temperature", "oxygen_depletion")]
Y = [0, 1000, 2000, 3000, 4000]
line = lambda x0, x1, y: LineString([(x0, y), (x1, y)])


def assessed():
    cols = [*chemistry.CAUSES, chemistry.METALS]
    return gpd.GeoDataFrame([{**{c: ("Cause" if c in cs else "Meeting Criteria" if i % 2 else None) for c in cols}}
                             for i, cs in enumerate(LINES)], geometry=[line(0, 500, y) for y in Y], crs=CRS)


def reaches():
    g = [line(0, 400, y + 10) for y in Y] + [line(0, 400, 200), line(400, 1000, 0)]     # one far off, one mostly past the end
    return gpd.GeoDataFrame({"sid": [f"r:{i}" for i in range(len(g))], "comid": np.arange(len(g)) + 1.0}, geometry=g, crs=CRS)


WANT = ["temp", "do", "ph", "ph+metals", "do,temp", "", ""]


def test_codes():
    r = reaches()
    assert list(chemistry.listings(r.geometry.values, assessed())) == WANT
    assert list(chemistry.listings(r.geometry.values, None)) == [""] * len(r)


def test_group():
    """A unit of several creeks (Oregon's drainages) is said to be one; a creek listed by itself too keeps its own."""
    comb = MultiLineString([line(0, 500, y) for y in (0, 100, 200)])                   # three creeks: 6 free ends
    fork = MultiLineString([line(0, 500, 1000), line(500, 900, 1000), LineString([(500, 1000), (800, 1300)])])    # 3
    braid = MultiLineString([line(0, 500, 2000), LineString([(100, 2000), (200, 2030), (300, 2000)])])
    assert [chemistry._free_ends(g) for g in (comb, fork)] == [6, 3] and chemistry._free_ends(braid) <= 4
    cols = [*chemistry.CAUSES, chemistry.METALS]
    unit = lambda *cs: {c: "Cause" if c in cs else None for c in cols}
    au = gpd.GeoDataFrame([unit("temperature", "ph_acidity_caustic_conditions"), unit("temperature"), unit("temperature"),
                           unit("ph_acidity_caustic_conditions", chemistry.METALS)],
                          geometry=[comb, fork, line(0, 500, 200), line(0, 500, 200)], crs=CRS)
    got = list(chemistry.listings([line(0, 400, 5), line(0, 400, 205), line(0, 400, 1005)], au))
    assert got == ["ph*,temp*", "ph+metals,temp", "temp"], got
    w = chemistry.words(got[0])
    assert "one group" in w and "warmer than its standard, acid water (low pH)" in w and "these waters" not in w
    assert "group" not in chemistry.words(got[1]) and chemistry.words("do*,temp").count("the state lists") == 2


def test_words():
    assert chemistry.words("") == "" and chemistry.words(np.nan) == ""
    assert chemistry.words("do,temp") == "the state lists these waters as impaired: warmer than its standard, low oxygen"
    assert "metals" in chemistry.words("ph+metals") and "metals" not in chemistry.words("ph")


def test_table():
    """An older table gets the listings and keeps its measured marks; unread listings are left out, to be read next time."""
    r = reaches()
    with tempfile.TemporaryDirectory() as tmp:
        d = f"{tmp}/r"
        os.makedirs(d)
        pd.DataFrame({"sid": r.sid, "acid_ph": [np.nan, 4.1] + [np.nan] * 5, "acid_site": ["", "A Creek"] + [""] * 5,
                      "acid_by": ["", "probe"] + [""] * 5, "listed": ["ph"] + [""] * 6}).to_csv(f"{d}/{chemistry.FILE}", index=False)

        def no(*a, **k):
            raise RuntimeError("down")
        keep = chemistry.stations, chemistry.listing_lines
        try:
            chemistry.stations = no                    # the measured marks are never read again for the listings' sake
            chemistry.listing_lines = no
            s = chemistry.attach(r, [d])
            assert list(s.listings) == [""] * 7 and s.acid_ph[1] == 4.1
            assert "listings" not in pd.read_csv(f"{d}/{chemistry.FILE}")
            chemistry.listing_lines = assessed
            s = chemistry.attach(r, [d])
            assert list(s.listings) == WANT and s.acid_ph.notna().sum() == 1 and s.acid_site[1] == "A Creek"
            chemistry.listing_lines = no               # ... and the table made is read as it is
            s = chemistry.attach(r, [d])
            assert list(s.listings) == WANT and s.acid_ph[1] == 4.1
            # a table that doesn't say who read the pH: the marks are read again, the listings stay
            old = pd.read_csv(f"{d}/{chemistry.FILE}").drop(columns="acid_by")
            old.to_csv(f"{d}/{chemistry.FILE}", index=False)
            s = chemistry.attach(r, [d])               # (unread: nothing marked, and the table waits for the next build)
            assert s.acid_ph.isna().all() and "acid_by" not in pd.read_csv(f"{d}/{chemistry.FILE}")
            chemistry.stations, was, chemistry.acid_comids = (lambda: None), chemistry.acid_comids, lambda st, listed: {}
            try:
                s = chemistry.attach(r, [d])
            finally:
                chemistry.acid_comids = was
            assert s.acid_ph.isna().all() and list(s.listings) == WANT and "acid_by" in pd.read_csv(f"{d}/{chemistry.FILE}")
        finally:
            chemistry._acid = None
            chemistry.stations, chemistry.listing_lines = keep


def test_no_score():
    """The score reads no listing."""
    import inspect, scoring
    code = "\n".join(l.split("#")[0] for l in inspect.getsource(scoring.acid_factor).splitlines())
    assert "listings" not in code and "listed" not in code
    assert '"listings"' not in inspect.getsource(scoring.score)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
