"""A survey that caught only stocked trout (troutdata._catch, _community, _ct; the documents table's: test_fish_documents.py):
a stocking record on the card, never wild evidence: 11_context.py's trout_found, trout_survey and brook_found leave a "stocking"
kind out, so no score reads it. A sample with a wild trout, or a trout of unsaid origin, is a trout record as before."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
import troutdata as T, troutspecies

for v, want in (("Brown Trout, Stocked", (True, True, False)), ("Brown Trout, Stocked, White Sucker", (True, True, False)),
                ("Brook Trout, Wild, Brown Trout, Stocked", (True, False, True)), ("brown trout, rainbow trout (hatchery)", (True, False, False)),
                ("hatchery rainbow trout", (True, True, False)), ("brook trout", (True, False, True)), ("Brook Trout, Stocked, Brown Trout, Wild", (True, False, False)),
                ("fallfish, white sucker", (False, False, False)), ("", (False, False, False)), ("brook trout x brown trout", (True, False, False))):
    assert T._catch(v) == want, (v, T._catch(v))

import fishspecies, surveyfiles
assert [fishspecies.with_origin(x) for x in ("Brown Trout, Stocked", "brown trout - hatchery", "Hatchery Rainbow Trout", "Brook Trout, Wild", "White Sucker")] == [
    "stocked brown trout", "hatchery brown trout", "hatchery rainbow trout", "brook trout", "white sucker"]
assert surveyfiles._species_of(dict(f="Brown Trout, Stocked; White Sucker"), dict(species_field="f")) == ["stocked brown trout", "white sucker"]
assert troutspecies.named("stocked brown trout") == {"brown"} and fishspecies.shown("stocked brown trout")

p = T._area_u.representative_point()
at = lambda k: gpd.points_from_xy([p.x + 100 * k], [p.y])[0]
s = gpd.GeoDataFrame([dict(water="Tenmile River", year=y, species=v, geometry=at(k)) for k, y, v in (
    (0, 2008, "brown trout, white sucker"), (0, 2014, "brown trout, stocked, white sucker"),          # wild (or unsaid) once, stocked since
    (1, 2015, "brook trout, stocked, fallfish"), (1, 2015, "rainbow trout, stocked"),
    (2, 2016, "brook trout, stocked"), (2, 2016, "brook trout, wild"), (3, 2017, "fallfish, white sucker"))], crs=T.CRS)
T._fish.clear()
e = T._community(s, ["CT DEEP"] * len(s))
got = {(k, y, tr, b, l_) for k, y, tr, b, l_ in zip(e.kind, e.year, e.trout, e.wild_brook, e.label)}
only = "stocking (fish in a CT DEEP survey)"
want = {("CT DEEP survey", 2008, True, False, "CT DEEP fish sample 2008: brown trout"),
        (only, 2014, True, False, "stocked trout caught in 2014: brown trout (CT DEEP sample)"),
        (only, 2015, True, False, "stocked trout caught in 2015: brook trout, rainbow trout (CT DEEP sample)"),
        ("CT DEEP survey", 2016, True, True, "CT DEEP fish sample 2016: stocked brook trout, wild brook trout"),
        ("CT DEEP survey", 2017, False, False, "CT DEEP fish sample 2017: no trout (2 other species)")}
assert got == want, sorted(got ^ want, key=str)
f = pd.concat(T._fish)
assert f.full.all() and f.kind.eq("CT DEEP survey").all() and len(f) == len(s)        # (every species stored, whatever its origin)

# Connecticut's own reader
rows = [("s1", 1998, "Brown Trout, Stocked", 4), ("s1", 1998, "White Sucker", 9), ("s1", 1996, "Brook Trout, Wild", 2), ("s2", 2014, "Rainbow Trout, Stocked", 3),
        ("s2", 2014, "Brown Trout, Wild", 1), ("s3", 2010, "Fallfish", 9), ("s3", 2010, "White Sucker", 9), ("s4", 2019, "Tiger Trout, Stocked", 1)]
t = gpd.GeoDataFrame(dict(Station_ID=[r[0] for r in rows], Sample_Year=[r[1] for r in rows], Sample_Type="Electrofishing", Sample_ID=range(len(rows)),
                          Fish_Species=[r[2] for r in rows], Waterbody_Name="French River", Quantity=[r[3] for r in rows]), geometry=[at(int(r[0][1])) for r in rows], crs=T.CRS)
T._ct_more, T._ct_dated = lambda: None, lambda: []
T.fetch = lambda key, *a, **k: t if key == "ct_fish_since" else t[:0]
T._try = lambda *a, **k: t[:0]
try:
    T._ct()
except Exception:            # (its stocking layers are empty here; the samples come first)
    pass
got = {(r.kind, r.year, r.trout, r.wild_brook, r.label) for r in T._ct_samples(t)[0].itertuples()}
want = {(only, 1998, True, False, "stocked trout caught in 1998: brown trout (4) (CT DEEP sample)"), ("CT DEEP survey", 1996, True, True, "CT DEEP sample 1996: wild brook trout (2)"),
        ("CT DEEP survey", 2014, True, False, "CT DEEP sample 2014: wild brown trout (1), stocked rainbow trout (3)"),
        ("CT DEEP survey", 2010, False, False, "CT DEEP electrofishing sample 2010: no trout (2 other species)"),
        (only, 2019, True, False, "stocked trout caught in 2019: tiger trout (1) (CT DEEP sample)")}
assert got == want, sorted(got ^ want, key=str)
print("test_stocked_only: ok")
