"""maplakes.load: a water body that carries a creek's name does not take the creek's records from up the valley
(or_cascades 2026-12-23: NHD's "Butte Creek", 0.2 acres, showed the creek's three ODFW surveys from 5,079 ft away).
A record on a drawn reach of that name, over 150 m from the water body and not a lake's own, is the stream's; one at the
water body stays, and so does a far record that names a real lake (Rollins Reservoir's report table)."""
import os, sys, json, tempfile
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd
from shapely.geometry import Point, LineString, box
import maplakes

CRS = 26910
with tempfile.TemporaryDirectory() as d:
    out, sh = f"{d}/out", f"{d}/shared"
    os.makedirs(f"{out}/b1"); os.makedirs(f"{out}/context"); os.makedirs(sh)
    lakes = gpd.GeoDataFrame(dict(lid=[1, 2], name=["Butte Creek", "Rollins Reservoir"], gnis_name=[None, None],
                                  agency_name=[None, None]),
                             geometry=[box(500000, 5000000, 500030, 5000030), box(510000, 5000000, 510400, 5000400)], crs=CRS)
    lakes.to_file(f"{sh}/lakes.gpkg")
    # the creek runs past the pond and 1,500 m up the valley; no reach is named after the reservoir
    gpd.GeoDataFrame(dict(sid=["r1"], name=["Butte Creek"]), geometry=[LineString([(500015, 5000015), (501500, 5000015)])],
                     crs=CRS).to_crs(4326).to_file(f"{out}/b1/streams_scored.gpkg")
    ev = gpd.GeoDataFrame(dict(kind=["ODFW survey record"] * 4, water=["Butte Creek", "Butte Creek", "Rollins Reservoir", "Butte Creek"],
                               year=[2017, 2021, 2015, 2019], trout=[True] * 4, lake=[False] * 4,
                               label=["ODFW survey record 2017: coastal cutthroat trout", "ODFW survey record 2021: brook trout",
                                      "Report table 2015: brown trout", "ODFW survey record 2019: rainbow trout"]),
                          geometry=[Point(501400, 5000015),    # on the creek, 1,370 m up: the stream's
                                    Point(500040, 5000015),    # on the creek at the pond: stays
                                    Point(511500, 5000200),    # 1,100 m from the reservoir it names, on no reach: stays
                                    Point(501400, 5000900)],   # names the pond, far, but on no reach of that name: stays
                          crs=CRS)
    ev.to_file(f"{out}/context/trout_evidence.gpkg")
    maplakes.MAP_OUT, maplakes.SHARED_DERIVED = out, sh
    lk = maplakes.load(["b1"])
    rec = {n: (json.loads(v) if isinstance(v, str) else []) for n, v in zip(lk.name, lk.agency_recs)}
    assert rec["Butte Creek"] == ["ODFW survey record 2021: brook trout", "ODFW survey record 2019: rainbow trout"], rec
    assert rec["Rollins Reservoir"] == ["Report table 2015: brown trout"], rec
    # without the reaches (a map with no streams_scored yet) the rule is silent and the old join stands
    lk = maplakes.load([])
    assert len(json.loads(lk.agency_recs[lk.name == "Butte Creek"].item())) == 3
# a fish sample's line names its own source and year (2026-12-25: 378 lakes of the 14 maps showed the right species under
# another record's agency and year, "NJDEP survey record 2022" on a Pennsylvania lake: the samples were cut to those with
# a shown species, their sources read from the uncut table)
with tempfile.TemporaryDirectory() as d:
    out, sh = f"{d}/out", f"{d}/shared"
    os.makedirs(f"{out}/context"); os.makedirs(sh)
    gpd.GeoDataFrame(dict(lid=[1, 2], name=["Chambers Lake", "Other Lake"], gnis_name=[None] * 2, agency_name=[None] * 2),
                     geometry=[box(500000, 5000000, 500400, 5000400), box(520000, 5000000, 520400, 5000400)],
                     crs=CRS).to_file(f"{sh}/lakes.gpkg")
    pts = [Point(500200, 5000200), Point(500210, 5000200), Point(520200, 5000200), Point(500220, 5000200)]
    gpd.GeoDataFrame(dict(kind=["NJDEP survey record", "PFBC survey record", "ODFW survey record", "PFBC survey record"],
                          water=["Chambers Lake", "Chambers Lake", "Other Lake", "Chambers Lake"],
                          year=[2022, 2002, 1999, float("nan")],
                          species=["bluegill", "bluegill, rainbow trout", "brook trout", "brown trout"]),
                     geometry=pts, crs=CRS).to_file(f"{out}/context/fish_evidence.gpkg")
    gpd.GeoDataFrame(dict(kind=["x"], water=["nowhere"], year=[2000], trout=[True], lake=[False], label=["x"]),
                     geometry=[Point(600000, 5100000)], crs=CRS).to_file(f"{out}/context/trout_evidence.gpkg")
    maplakes.MAP_OUT, maplakes.SHARED_DERIVED = out, sh
    lk = maplakes.load([])
    rec = {n: (json.loads(v) if isinstance(v, str) else []) for n, v in zip(lk.name, lk.agency_recs)}
    assert rec["Chambers Lake"] == ["PFBC survey record 2002: rainbow trout", "PFBC survey record: brown trout"], rec
    assert rec["Other Lake"] == ["ODFW survey record 1999: brook trout"], rec
print("ok")
