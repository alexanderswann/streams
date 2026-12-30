"""The brook trout patches (brookpatches.py): an area where brook trout are expected is no fish record of a creek. The cards say so in the
2024 edition's words with the age of its data; the score reads the edition scoring.BROOK_PATCHES names: 2024's, the user's choice of 2026-12-30."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd, requests
from shapely.geometry import Point
import brookpatches as B, netfetch, scoring, troutdata as T, troutspecies

# ---- the age of a patch's data: the catchments marked P, in the layer's own spellings ----
for comp, want in (("1.1 = 22", 0), ("1.1P = 1", 1), ("1.2 = 10; 1.2P = 3; 1.1P = 1; 1.1 = 1", 4 / 15), ("1.1P = 6; 1.1 = 6", .5), ("", None), (None, None)):
    got = B.old_share(comp)
    assert np.isnan(got) if want is None else abs(got - want) < 1e-9, (comp, got)
assert B.says("1.1", "1.1 = 22") == "brook trout only"
assert B.says("1.2", "1.2P = 1; 1.2 = 3") == "with brown trout; partly on surveys from before 2014"
assert B.says("1.4", "1.4P = 3; 1.4 = 3") == "with brown and rainbow trout; mostly on surveys from before 2014"
assert B.says("1.3", "1.3P = 2") == "with rainbow trout; on surveys from before 2014"
assert troutspecies.named(B.EXPECTED) == {"brook"}               # the species filter reads the designation
assert B.is_patch(f"{B.BEFORE}: brook trout only") and B.is_patch(f"{B.EXPECTED}: with brown trout") and not B.is_patch("Class A wild trout stream (brook trout) (PFBC)") and not B.is_patch(None)

# ---- both editions read, each told apart; the 2024 one's patches with wild brook trout alone ----
at = T._area_u.representative_point()
def layer(**rows):
    n = len(next(iter(rows.values())))
    return gpd.GeoDataFrame(rows, geometry=[at.buffer(1000)] * n, crs=T.CRS)
old = layer(Trout_community=["Allopatric EBT", "Brown trout only", "No trout documented"], Portfolio_category=[""] * 3)
new = layer(EBTJV_Code=["1.1", "1.2", "0.2"], Patch_Comp=["1.1P = 2", "1.2 = 3", "0.2 = 1"])
real = T.fetch
def read(second):
    def fetch(key, url, **kw):
        if key == "tu_brook":
            return old
        if isinstance(second, Exception):
            raise second
        return second
    T.fetch = fetch
    try:
        return pd.concat(T._tu()[1], ignore_index=True)
    finally:
        T.fetch = real
w = read(new)
assert w.edition.tolist() == ["before", "before", "2024", "2024"] and w.wild_brook.tolist() == [True, False, True, True] and w.broad.all()
assert w.Designation[2] == B.EXPECTED and w.Name.tolist()[2:] == ["brook trout only; on surveys from before 2014", "with brown trout"]
assert read(new[:0]).edition.tolist() == ["before", "before"]                                       # read, and no patch here: none
assert read(RuntimeError("no answer")).edition.tolist() == ["", ""]                                  # never read: the older ones stand for both
keep, T._done = T._done, ([], [w, T._waters(new[:1], "Mill Brook", "Wild trout stream (PFBC)")])
try:
    assert T.waters().Designation.tolist() == [*w.Designation[:2], "Wild trout stream (PFBC)"] and "edition" not in T.waters()     # as before both were read
    assert T.waters(editions=True).edition.tolist() == ["before", "before", "2024", "2024", ""]
finally:
    T._done = keep

# ---- a reach reads its waters once an edition; the other edition's patches never ----
t = pd.DataFrame(dict(sid=["a", "a", "b", "c", "d"], edition=["before", "2024", "before", "2024", ""], label=["A1", "A2", "B1", "C2", "D"]))
assert {e: x.label.tolist() for e, x in B.editions(t)} == {"": ["A1", "B1", "D"], "_2024": ["A2", "C2", "D"]}

# ---- the cards' words ----
was, now, state = f"{B.BEFORE}: brook trout only", f"{B.EXPECTED}: with brown trout", "Wild trout stream, class II (brook trout) (VA DWR)"
s = pd.DataFrame([  # sid, trout_water, brook_water, their 2024 ones, the state's list, records
    ("no record", was, was, now, now, None, None, None), ("found", was, was, now, now, None, "brook, brown", 2015.0), ("dropped", was, was, None, None, None, None, None),
    ("state's list", state, was, state, now, state, None, None), ("2024 only", None, None, now, now, None, "brown", None), ("none", None, None, None, None, None, None, None)],
    columns=["sid", "trout_water", "brook_water", "trout_water_2024", "brook_water_2024", "brook_list", "spp_found", "brook_found"]).set_index("sid", drop=False)
tw, bw = B.words(s)
assert tw["no record"] == bw["no record"] == f"{now}; no brook trout record from this creek"
assert tw["found"] == now and tw["2024 only"] == f"{now}; no brook trout record from this creek" and tw["none"] is None or pd.isna(tw["none"])
assert tw["dropped"] == "Brook trout expected in this area by an older assessment (EBTJV / Trout Unlimited), not by the 2024 one; no brook trout record from this creek"
assert tw["state's list"] == state and bw["state's list"] == now                                    # a state's own list is a record: no such words
assert not any("Wild brook trout patch" in str(x) for x in [*tw, *bw])                              # never the name of a designation
assert B.words(s, records=False)[0]["no record"] == now                                              # a drop's table holds no records: it says nothing of them
before = s.drop(columns=[c for c in s if c.endswith("_2024")])
assert B.words(before)[0]["dropped"] == was                                                          # a table of an earlier step keeps its words
in_place = B.words(s.assign(trout_water_2024=was, brook_water_2024=was))[0]["no record"]             # the 2024 edition could not be read
assert in_place.startswith("Brook trout expected in this area (EBTJV / Trout Unlimited, an assessment before 2024): brook trout only")

# ---- the score: the edition the switch names ----
assert scoring.BROOK_PATCHES == "2024"                                                             # (the user, 2026-12-30: "Use the 2024 map")
s = s.assign(area_km2=5.0, trout_water_own=[True, True, True, True, False, False], trout_water_own_2024=[True, True, False, True, True, False], trout_found=np.nan, trout_absent=np.nan)
assert B.for_score(s, "before 2024") is s and B.for_score(before, "2024") is before
x = B.for_score(s, "2024")
size, factor = pd.Series(np.asarray(scoring.brook_water(x), bool), index=x.index), pd.Series(scoring.trout_factor(x), index=x.index)
assert size.to_dict() == {"no record": True, "found": True, "dropped": False, "state's list": True, "2024 only": True, "none": False}
assert factor["dropped"] == factor["none"] == 1 and not x.trout_water_own["dropped"]                 # it lifts nothing, and is no worse than a creek nobody looked at
assert factor["2024 only"] == factor["found"] == 1.2
y = B.for_score(s.assign(trout_found=2009.0), "2024")                                                # trout found there, none searched for in vain since: the bonus stays
assert scoring.trout_factor(y)[2] == 1.2 and y.trout_water_own["dropped"] and pd.isna(y.brook_water["dropped"])
z = B.for_score(s.assign(trout_found=2009.0, trout_absent=2020.0), "2024")
assert scoring.trout_factor(z)[2] == 1
b = B.for_score(s.assign(brook_found=2009.0), "2024")
assert np.asarray(scoring.brook_water(b), bool)[2]                                                   # brook trout found: sized for them whatever a patch says

# ---- Vermont's catchments: the year of a sample of its own, or carried over from downstream ----
assert T._vt_sampled(2013, 1) == "Vermont Fish & Wildlife, sampled 2013"
assert T._vt_sampled(1993, 3) == "Vermont Fish & Wildlife, carried over from a catchment downstream, sampled 1993"
assert T._vt_sampled(1900, 1) == T._vt_sampled(0, 1) == T._vt_sampled(None, None) == "Vermont Fish & Wildlife"
assert T._vt_sampled(1900, 2) == "Vermont Fish & Wildlife, carried over from a catchment downstream"
print("test_brook_patches: ok")
