"""Every fish sighting shows somewhere (kenai_test, 2026-12-25: two rainbow trout 6 and 8 m from a creek and 81 and 94 m
from a lake were in no popup, for 11_context.py leaves a sighting within 100 m of a lake to it and 05d_lakes.py takes
those within 50 m; a salmon good only to 875 m was skipped as "the salmon records have it").
maplakes.sightings: a sighting no lake's records have is the nearer water's, reported nearby where its lake isn't drawn;
maplakes.load shows the lakes' own; gbiffish: a point rounded or good to no better than 500 m is coarse; spread: coarse
is reported nearby, never on a reach."""
import json, os, sys, tempfile
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
from shapely.geometry import LineString, Point, box
import gbiffish, maplakes, netfetch, spread

CRS = 26910
X, Y = 500000, 5000000
with tempfile.TemporaryDirectory() as d:
    out, sh = f"{d}/out", f"{d}/shared"
    os.makedirs(f"{out}/b1"); os.makedirs(f"{out}/context"); os.makedirs(sh)
    rec = json.dumps([dict(species="Salmo trutta", year=2020, source="iNaturalist", gbif=1)])
    gpd.GeoDataFrame(dict(lid=[1], name=[None], gnis_name=[None], agency_name=[None], records=[rec]),
                     geometry=[box(X, Y, X + 400, Y + 400)], crs=CRS).to_file(f"{sh}/lakes.gpkg")
    # a creek 90 m east of the lake's shore, and the link through the lake, which is no creek
    gpd.GeoDataFrame(dict(sid=["c", "l"], name=[None, None], in_lake=[False, True]),
                     geometry=[LineString([(X + 490, Y - 500), (X + 490, Y + 900)]), LineString([(X, Y + 200), (X + 400, Y + 200)])],
                     crs=CRS).to_crs(4326).to_file(f"{out}/b1/streams_scored.gpkg")
    pts = [("iNaturalist 2023-07-24: rainbow trout", X + 482, Y + 100, True),   # 8 m from the creek, 82 from the lake
           ("iNaturalist 2022-07-24: rainbow trout", X + 430, Y + 100, True),   # 60 m from the creek, 30 from the lake
           ("iNaturalist 2021-07-24: brown trout", X + 482, Y + 200, True),     # the lake's records name brown trout
           ("iNaturalist 2020-07-24: rainbow trout", X + 5000, Y, True),        # its lake isn't drawn
           ("iNaturalist 2019-07-24: rainbow trout", X + 482, Y + 300, False),  # a creek's already
           ("iNaturalist 2018-07-24: trout", X + 482, Y + 300, True)]           # names no species
    gpd.GeoDataFrame(dict(kind="iNaturalist", water=None, year=[int(p[0].split()[1][:4]) for p in pts], trout=True,
                          lake=[p[3] for p in pts], label=[p[0] for p in pts], wild_brook=False),
                     geometry=[Point(p[1], p[2]) for p in pts], crs=CRS).to_crs(4326).to_file(f"{out}/context/trout_evidence.gpkg")
    ll = gpd.GeoSeries([Point(X + 450, Y + 100)], crs=CRS).to_crs(4326).iloc[0]
    gpd.GeoDataFrame(dict(kind=["GBIF record", "iNaturalist"], water="", year=[2005, 2024], trout=True, lake=True,
                          label=["MARIS 2005: mountain whitefish (prosopium williamsoni)",
                                 "iNaturalist 2024: sockeye salmon (oncorhynchus nerka)"]),
                     geometry=[Point(round(ll.x, 2), round(ll.y, 2)), ll], crs=4326).to_file(f"{out}/context/salmon_evidence.gpkg")
    maplakes.MAP_OUT, maplakes.SHARED_DERIVED = out, sh
    sg = maplakes.sightings(["b1"])
    got = {l: h for l, h in zip(sg.label, sg.home)}
    assert got == {pts[0][0]: "creek", pts[1][0]: "lake", pts[3][0]: "nearby",
                   "iNaturalist 2024: sockeye salmon (oncorhynchus nerka)": "creek"}, got
    lk = maplakes.load(["b1"])
    assert json.loads(lk.agency_recs.iat[0]) == [pts[1][0]] and lk.name.iat[0] is None, (lk.agency_recs.iat[0], lk.name.iat[0])
    os.remove(f"{sh}/lakes.gpkg")          # a map without lakes: nothing is lost there either
    assert set(maplakes.sightings(["b1"]).home) == {"nearby"}
    os.remove(f"{out}/context/trout_evidence.gpkg"); os.remove(f"{out}/context/salmon_evidence.gpkg")
    assert maplakes.sightings(["b1"]) is None

# what GBIF serves: rounded, or good to no better than 500 m, is coarse; a precise one at the same place stays precise
row = lambda sp, la, lo, u, yr=2026: dict(datasetKey="k", species=sp, year=yr, decimalLatitude=la, decimalLongitude=lo,
    coordinateUncertaintyInMeters=u, basisOfRecord="HUMAN_OBSERVATION", occurrenceStatus="PRESENT", locality=None,
    waterBody=None, informationWithheld=None)
import fishspecies, wqpfish
gbiffish.taxon_keys = lambda: {"Salmonidae": 1}
gbiffish.netfetch.fresh_copy = lambda *a: [row("A", 60.48188, -151.04005, 875), row("B", 60.48188, -151.04005, 20),
                                           row("C", 60.48, -151.04, None), row("D", 60.5, -151.1234, 500), row("E", 60.6, -151.1234, 1600)]
gbiffish._dataset_titles = lambda ks: {"k": "iNaturalist Research-grade Observations"}
wqpfish.common_name = lambda s: s
fishspecies.name = lambda s: s
g = gbiffish.records((-152, 60, -150, 61), box(-1e9, -1e9, 1e9, 1e9))
kinds = {s: k for s, k in zip(g.species, g.kind)}
assert kinds == {"A": "GBIF record (coarse)", "B": "iNaturalist (GBIF)", "C": "GBIF record (coarse)", "D": "iNaturalist (GBIF)"}, kinds

# a coarse sighting: nearby on the bigger stream, not "here" on the side creek it lies on
re_ = gpd.GeoDataFrame(dict(sid=["river", "side"], name=[None, None], area_full_km2=[4978.0, 1.1], water_aug=[12.0, 12.0],
                            in_lake=[False, False]),
                       geometry=[LineString([(0, 0), (1000, 0)]), LineString([(500, 90), (500, 400)])], crs=CRS)
e = gpd.GeoDataFrame(dict(kind=["GBIF record (coarse)"], water=[""], year=[2026], place=[None], spp=[{"pink"}], kinds=[set()],
                          label=["iNaturalist Research-grade Observations 2026: pink salmon"]), geometry=[Point(490, 100)], crs=CRS)
here, near, desc = spread.tiers(re_, e)
assert not here.get("side") and not here.get("river") and "river" in near and "side" not in near, (here, near)
assert desc == ["iNaturalist sighting 2026, within 0.75 mi"], desc
# ... and on the biggest one outside a lake: the link through a reservoir has no popup (n_georgia, 2026-12-25: the brown
# trout of Seed Lake's and Lake Burton's rounded points showed nowhere); where every stream near is a lake's, on that
for lake_, on in (([True, False], "side"), ([True, True], "river")):
    here, near, desc = spread.tiers(re_.assign(in_lake=lake_), e)
    assert list(near) == [on] and not here, (lake_, here, near)

# a rounded place served in single precision is still a rounded place; one good to five decimals is not
for la, lo, want in ((34.139999, -84.660004, True), (34.79999999999999, -83.54, True), (60.480000, -150.039993, True),
                     (43.63, -110.519997, True), (34.14, -84.6601, False), (34.1401, -84.66, False), (34.139, -84.66, False)):
    assert bool(gbiffish.rounded([la], [lo])[0]) is want, (la, lo)
    ll = gpd.GeoSeries([Point(round(lo, 5), round(la, 5))], crs=4326).to_crs(5070).to_crs(4326).iloc[0]    # (as the files keep it)
    assert bool(gbiffish.rounded([ll.y], [ll.x])[0]) is want, (la, lo, ll)
# a lake's record at a rounded point says so (05d_lakes.py's "near"), and hides no exact one of its species and source
r = pd.Series(dict(records=json.dumps([dict(species="Salmo trutta", year=2009, source="MARIS (state fish survey)", gbif=1, near=True),
                                       dict(species="Salmo trutta", year=2003, source="MARIS (state fish survey)", gbif=2),
                                       dict(species="Salmo trutta", year=2001, source="MARIS (state fish survey)", gbif=3, near=True)]),
                   agency_recs=None, game_fish=None, agency_trout=False))
got = maplakes._fish(r)[2]
assert len(got) == 2 and got[0].endswith("MARIS (state fish survey) 2009, within 0.75 mi") and got[1].endswith("survey) 2003"), got
print("test_sightings_shown: ok")
