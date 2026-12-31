"""The states' lists of impaired waters on the cards (waterlists.py, chemistry.py): their own words read, a group of creeks
told by the state's number, EPA's copy where a state's server is down; never part of the score.

    .venv/bin/python tests/test_listings.py
"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, MultiLineString
import chemistry, netfetch, waterlists
from config import CRS

LISTED = ["temp", "do", "high", "acid,metals", "do,temp"]
Y = [0, 1000, 2000, 3000, 4000]
line = lambda x0, x1, y: LineString([(x0, y), (x1, y)])


def units(codes, geometry, group=False, state="PA"):
    return gpd.GeoDataFrame(dict(state=state, unit=[f"u{i}" for i in range(len(codes))], name="", codes=codes, group=group),
                            geometry=geometry, crs=CRS)


def assessed():
    return units(LISTED, [line(0, 500, y) for y in Y])


def reaches():
    g = [line(0, 400, y + 10) for y in Y] + [line(0, 400, 200), line(400, 1000, 0)]     # one far off, one mostly past the end
    return gpd.GeoDataFrame({"sid": [f"r:{i}" for i in range(len(g))], "comid": np.arange(len(g)) + 1.0}, geometry=g, crs=CRS)


WANT = ["temp", "do", "high", "acid,metals", "do,temp", "", ""]


def test_codes():
    r = reaches()
    assert list(chemistry.listings(r.geometry.values, assessed())) == WANT
    assert list(chemistry.listings(r.geometry.values, None)) == [""] * len(r)
    # a unit in short pieces is one (Pennsylvania's), and a strip along the river is as good as a line (Washington's)
    bits = units(["silt"] * 3 + ["temp"], [line(0, 130, 0), line(130, 260, 0), line(260, 400, 0), line(0, 400, 1000).buffer(50)])
    assert list(chemistry.listings([line(0, 400, 5), line(0, 400, 1040)], bits)) == ["silt", "temp"]


def test_group():
    """A unit of several creeks is one by the state's own number or name for it, never by the shape of its lines; a creek
    listed by itself too keeps its own."""
    g = waterlists.is_group
    assert g("OR", "OR_WS_170900040104_02_104303", "HUC12 Name: Pothole Creek") and not g("OR", "OR_SR_1708000105_11_103609", "Little Sandy River")
    assert not g("VA", "VAV-B35R_ONE02A10", "Onemile Run") and g("ID", "ID17040104SK017_02") and not g("ID", "ID17040104SK017_03")
    assert g("CA", "CAR1055000119990528113804", "Klamath River HU, Shasta River HA") and not g("CA", "CAR4034", "Santa Clara River Reach 11")
    assert g("TN", "TN06010108001_0999", "Misc Tribs to French Broad River") and not g("TN", "TN06010106004_0500", "Rock Creek")
    comb = MultiLineString([line(0, 500, y) for y in (0, 100, 200)])
    au = units(["ph,temp", "copper,temp", "metals"], [comb, line(0, 500, 200), line(0, 500, 200)], group=[True, False, True])
    got = list(chemistry.listings([line(0, 400, 5), line(0, 400, 205)], au))
    assert got == ["ph*,temp*", "copper,ph*,temp"], got


def test_words():
    """Short, and what the state says: a pH that is too high is never called acid, nor is one of no stated direction."""
    w = chemistry.words
    assert w("") == "" and w(np.nan) == ""
    assert w("do,temp") == "State's impaired list: too warm, low oxygen"
    assert w("high") == "State's impaired list: pH too high" and "acid" not in w("high") + w("ph") + w("ph*")
    assert w("copper") == "State's impaired list: copper" and w("copper,iron,lead,zinc") == "State's impaired list: metals"
    assert w("copper,temp*") == "State's impaired list: copper · small creeks here as one group: too warm"
    assert w("life") == "State's impaired list: poor stream life" and w("life,silt") == "State's impaired list: silt, poor stream life"
    assert w("temp*") == "State's impaired list (small creeks here as one group): too warm"


def test_state_words():
    """The states' own words for a cause, as their services wrote them on 2026-12-29."""
    c = waterlists.codes
    assert c("PH, HIGH", "AGRICULTURE") == {"high"} and c("PH, LOW") == {"acid"} == c("PH", "ACID MINE DRAINAGE") and c("PH", "URBAN RUNOFF/STORM SEWERS") == {"ph"}
    assert c("pH (6 su, AL, FW)") == {"acid"} == c("pH (4.3 su, AL, Sw)") and c("pH (9.0, AL, FW)") == {"high"} and c("pH") == {"ph"}
    assert c("Water Temperature (20ºC, AL, Tr)") == {"temp"} == c("Temperature, water") == c("THERMAL MODIFICATIONS")
    assert c("Organic Enrichment/Low Dissolved Oxygen") == {"do"} == c("Oxygen, Dissolved") and c("Total Dissolved gas") == set()
    assert c("Copper Dissolved Chronic (Calcuated, AL, FW)") == {"copper"} and c("Iron (total)") == {"iron"} and c("METALS") == {"metals"}
    assert c("Sediment Bioassay") == set() == c("Sediment Toxicity") and c("NUTRIENTS, SEDIMENTATION/SILTATION") == {"silt"} == c("Fine Sediment")
    assert c("CAUSE UNKNOWN - IMPAIRED BIOTA") == {"life"} == c("Benthos (Nar, AL, FW)") == c("Fish Community (Nar, AL, FW)") == c("BENTHIC MACROINVERTEBRATES BIOASSESSMENTS")
    for x in ("Bis(2ethylhexyl)phthalate (DEHP)", "PHOSPHORUS", "Pheophytin", "MERCURY IN FISH TISSUE", "Methylmercury", "PHYSICAL SUBSTRATE HABITAT ALTERATIONS"):
        assert c(x) == set(), x
    ca = waterlists.STATES["CA"][0]
    p = dict(pastcyclelistings="Chloride (136933), Temperature, water (136966), pH (111826), Copper (1)", newpollutantslisted="Sedimentation/Siltation (7)",
             newpollutantsdelisted="Copper (1)")
    assert waterlists._causes(p, ca) == {"temp", "ph", "silt"}
    assert waterlists.tidy({"ph", "high", "metals", "zinc"}) == {"high", "zinc"} and waterlists.tidy({"ph", "metals"}) == {"ph", "metals"}


def test_lists():
    """The state's own list, else EPA's copy of it with a NOTE; EPA's for a state with none; Tennessee's word on a pH."""
    said, asked = [], []
    geo = lambda y: dict(type="LineString", coordinates=[[-83.5, y], [-83.4, y]])

    def fetch(url, where, fields, bounds=None, geometry=True, order="", size=0):
        if url == waterlists.EPA:
            if "LIKE 'CAR%'" in where:
                return [dict(properties=dict(assessmentunitidentifier="CAR4"), geometry=geo(34.2))]
            asked.append(where)
            rows = [("OR", "OR_WS_1", "Watershed", "temperature"), ("NC", "NC-1", "A Creek", "ph_acidity_caustic_conditions"),
                    ("TN", "TN1_0100", "B Creek", "ph_acidity_caustic_conditions"), ("GA", "GAR1", "C Creek", "metals_other_than_mercury")]
            return [dict(properties=dict({c: "Cause" if c == k else "Meeting Criteria" for c in waterlists.EPA_CAUSES}, state=st, assessmentunitidentifier=u,
                                         assessmentunitname=n), geometry=geo(35 + i / 10)) for i, (st, u, n, k) in enumerate(rows) if f"'{st}'" not in where]
        if url == waterlists.WAY["TN"]["url"]:
            return [dict(properties=dict(ASSESSMENT_UNIT_ID="TN1_0100", SOURCE_TYPE_NAME="PH, LOW"), geometry=None)]
        if down:
            raise RuntimeError("down")
        if url == waterlists.STATES["CA"][0]["url"]:
            return [dict(properties=dict(wbid="CAR4", wbname="A River", pastcyclelistings="Temperature, water (1), Alkalinity as CaCO3 (2)"), geometry=geo(34.1))]
        return [dict(properties=dict(AU_Number="1", AU_Name="A Creek", PARAMETER="pH (6 su, AL, FW)"), geometry=geo(35.1)),
                dict(properties=dict(AU_Number="1", AU_Name="A Creek", PARAMETER="Copper (7 µg/l, AL, FW)"), geometry=geo(35.1))]
    keep = waterlists._page, waterlists._read, netfetch.note
    try:
        waterlists._page, waterlists._read, netfetch.note = fetch, lambda name, f, what, also=(): f(), said.append
        down = False
        g = waterlists.lines((-84, 34, -83, 36), ("NC", "TN", "GA")).set_index("state")
        assert g.codes.to_dict() == {"NC": "acid,copper", "TN": "acid", "GA": "metals", "OR": "temp"} and g.group.to_dict()["OR"] and not said
        assert "NOT IN ('NC')" in asked[-1]
        # California's unit in the state's line and in EPA's second channel, with the state's own causes; "Alkalinity", which
        # EPA files under pH, is no pH
        g = waterlists.lines((-120, 34, -119, 35), ("CA",)); g = g[g.state.eq("CA")]
        assert len(g) == 2 and set(g.codes) == {"temp"} and set(g.unit) == {"CAR4"}, g
        down = True
        g = waterlists.lines((-84, 34, -83, 36), ("NC", "TN", "GA")).set_index("state")
        assert g.codes["NC"] == "ph" and len(said) == 1 and "EPA's copy of it stands" in said[0] and "NOT IN" not in asked[-1]
    finally:
        waterlists._page, waterlists._read, netfetch.note = keep


def test_table():
    """An older table gets the listings and keeps its measured marks; unread listings are left out, to be read next time."""
    r = reaches()
    with tempfile.TemporaryDirectory() as tmp:
        d = f"{tmp}/r"
        os.makedirs(d)
        pd.DataFrame({"sid": r.sid, "acid_ph": [np.nan, 4.1] + [np.nan] * 5, "acid_site": ["", "A Creek"] + [""] * 5,
                      "acid_by": ["", "probe"] + [""] * 5, "acid_km2": [np.nan, 5.0] + [np.nan] * 5,
                      **{c: [np.nan] * 7 for c in chemistry.READING}}).to_csv(f"{d}/{chemistry.FILE}", index=False)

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
            # a table of before the readings were kept (or that doesn't say who read the pH): read anew, listings too
            old = pd.read_csv(f"{d}/{chemistry.FILE}")
            old.drop(columns="ph_n").to_csv(f"{d}/{chemistry.FILE}", index=False)
            s = chemistry.attach(r, [d])               # (unread: its last marks stay, and the table waits for the next build)
            assert s.acid_ph[1] == 4.1 and s.ph_med.isna().all() and "ph_n" not in pd.read_csv(f"{d}/{chemistry.FILE}")
            old.drop(columns=["ph_n", "acid_by"]).to_csv(f"{d}/{chemistry.FILE}", index=False)
            s = chemistry.attach(r, [d])               # (unread, and no word on who read the pH: nothing marked)
            assert s.acid_ph.isna().all() and "acid_by" not in pd.read_csv(f"{d}/{chemistry.FILE}")
            chemistry.listing_lines = assessed
            chemistry.stations, was, chemistry.acid_comids = (lambda: None), (chemistry.acid_comids, chemistry._shown), lambda st, listed: {}
            chemistry._shown = lambda: ({3: dict(ph_med=6.8, ph_lo=np.nan, ph_hi=np.nan, ph_n=14, ph_y0=2012, ph_y1=2024, ph_kit=0, km2=5.0)}, None, None)
            try:
                s = chemistry.attach(r.assign(area_full_km2=5.0), [d])
            finally:
                chemistry.acid_comids, chemistry._shown = was
            assert s.acid_ph.isna().all() and list(s.listings) == WANT and list(s.ph_med.dropna()) == [6.8] and s.ph_med[2] == 6.8
            assert {"acid_by", "ph_n", "acid_km2"} <= set(pd.read_csv(f"{d}/{chemistry.FILE}"))
        finally:
            chemistry._acid = None
            chemistry.stations, chemistry.listing_lines = keep


def test_no_score():
    """The score reads no listing."""
    import inspect, scoring
    code = "\n".join(l.split("#")[0] for l in inspect.getsource(scoring.acid_factor).splitlines())
    assert "listings" not in code and "listed" not in code
    assert '"listings"' not in inspect.getsource(scoring.score) and "ph_med" not in inspect.getsource(scoring)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
