"""A survey's row without coordinates is not dropped where it says its place another way (surveyfiles.py, 2026-12-29): its
site's number in a second table (NRSA 2018-19 joined 8 of its 22,057 rows, by the wrong number), its stream's LLID, or its
water's name in a state it names; and a source whose rows have no place at all says so."""
import contextlib, io, os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pandas as pd
import surveyfiles as sf

assert sf._llid("1215291457743") == (45.7743, -121.5291) and sf._llid(1215291457743.0) == (45.7743, -121.5291)
assert all(pd.isna(x) for x in sf._llid(None) + sf._llid("12") + sf._llid(float("nan")))

B = (-125, 40, -115, 49)
base = dict(key="x", type="csv", file_url="f", species_field="sp", count_field="n", zero_means_absent=True, sample_fields=["visit"], year_field="y", water_field="w")
def run(spec, *tables):
    got = list(tables)
    sf._read_file = lambda s, sp, key: got[1] if key.endswith("_sites") else got[0]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        a, b = sf.samples(base | spec, B), sf.unplaced(base | spec, B)
    return a, b, out.getvalue()

fish = pd.DataFrame(dict(visit=[1, 1, 2, 3], site=["A", "A", "B", "Z"], sp=["Brook Trout", "Dace", "Brown Trout", "Brown Trout"], n=[2, 5, 1, 1], y=2018, w=""))
sites = pd.DataFrame(dict(site=["A", "B", "C"], la=[45.0, 46.0, 47.0], lo=[-120.0, -121.0, -122.0], name=["Alder Creek", "Bear Creek", "Cub Creek"]))
a, b, said = run(dict(join_field="site", site_table=dict(file_url="g", key="site", lat_field="la", lon_field="lo", water_field="name")), fish, sites)
assert [(r.water, r.species, r.lat) for r in a.itertuples()] == [("Alder Creek", "brook trout, dace", 45.0), ("Bear Creek", "brown trout", 46.0)], a
assert not len(b) and "25% of its 4 rows have no place" in said, said

t = pd.DataFrame(dict(visit=[1, 2, 3, 4], la=["45.5", None, None, None], lo=["-121.5", None, None, None], id=["1215291457743", "1215291457743", None, None],
                      sp=["Steelhead", "Coho Salmon", "Steelhead", "Steelhead"], n=[1, 3, 2, 0], y=[2015, 2016, 2017, 2018], w=["Wind R (29.1)", "Wind R (29.1)", "Rock Cr (29.2)", "Dry Cr"],
                      cty=["Skamania", "Skamania", "Skamania", None]))
spec = dict(lat_field="la", lon_field="lo", llid_field="id", water_drop=r"\s*\([\d.]+\)\s*$")
a, b, said = run(spec, t)
assert [(r.water, r.species, r.lat, r.lon) for r in a.itertuples()] == [("Wind R", "steelhead", 45.5, -121.5), ("Wind R", "coho salmon", 45.7743, -121.5291)], a
assert not len(b) and "no place" in said            # no state said: a name alone is not looked up
a, b, said = run(spec | dict(state="WA", county_field="cty"), t)
assert len(a) == 2 and not said and b.to_dict("records") == [dict(water="Rock Cr", state="WA", year=2017, species="steelhead", lake=0, county="Skamania")], b
# a table with no place columns at all
a, b, said = run(dict(state="WA", all_lake=True), t.drop(columns=["la", "lo", "id"]))
assert not len(a) and len(b) == 3 and set(b.lake) == {1} and "county" not in b
a, b, said = run({}, t.drop(columns=["la", "lo", "id"]))
assert not len(a) and not len(b) and "no place columns" in said

# a column a species, the places an ArcGIS layer's (the Narragansett Bay program's workbook)
wide = pd.DataFrame(dict(SiteID=["7", "8"], Year=[2005, 2006], Basin=["b", "b"], **{"Brook Trout": [3, None], "Fallfish": [None, None], "Total": [3, 0], "NBEPYear": [2017, 2017]}))
sf._arcgis = lambda s, bounds, url=None, also="": pd.DataFrame(dict(site_id=[7, 8, 9], _lon=[-120.0] * 3, _lat=[45.0] * 3))
spec = dict(species_field=None, species_columns_after="Basin", species_columns_before="Total", sample_fields=["SiteID", "Year"], year_field="Year", water_field=None, join_field="SiteID", site_layer=dict(url="u", key="site_id"))
a, b, said = run(spec, wide)
assert [(r.year, r.species, r.lat) for r in a.itertuples()] == [(2005, "brook trout", 45.0), (2006, "", 45.0)], a

# every source's own words for its places are there (its sites' key in both tables)
for s in sf.specs():
    st = s.get("site_table") or {}
    assert not st.get("lat_field") or st.get("key"), s["key"]
    assert not s.get("county_field") or s.get("state"), s["key"]
    assert not s.get("state") or len(s["state"]) == 2 and s.get("water_field"), s["key"]
print("test_survey_places: ok")
