"""Wild brook trout found (wild_brook: what scoring.py sizes a creek for brook trout by) asks for a creek of brook trout: where the fish
are counted, half of the wild trout or more (troutdata.BROOK_SHARE, brook_share); where they are not, brook trout among them."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import Point
import troutdata as T

for line, want in (("PFBC electrofishing 2015: brown trout (282 a mile), brook trout (35 a mile); one pass; August 10; 1,970 ft", 35 / 317),
                   ("CT DEEP sample 2025: wild brook trout (7), stocked brown trout (22), wild brown trout (3)", .7),
                   ("CT DEEP sample 2014: wild brook trout (56)", 1), ("TWRA electrofishing sample 2016: rainbow trout (52)", 0),
                   ("CDFW electrofishing 2008: rainbow trout (9), brook trout (2)", 2 / 11),
                   ("Great Smoky Mountains National Park electrofishing 1996: brook trout (1,031), brook trout x brown trout (1); 30 young of the year", 1031 / 1032),
                   # too few for an estimate beside an estimate: the estimated trout are the most of them
                   ("Portland General Electric snorkel estimate 2000: cutthroat trout (3,190 a mile), brook trout (5); all ages", 0),
                   ("PFBC electrofishing 2009: brook trout (2,044 a mile), brown trout (1); two passes", 1),
                   ("USGS electrofishing 2010: rainbow trout (587 a mile); also caught while electrofishing in 2009 (brook trout)", 0),
                   # not counted, or not all of them: no share
                   ("Shenandoah NP fish sample 2016: brook trout, brown trout", None), ("USFWS survey 2012: cutthroat trout, brook trout (1)", None),
                   ("ODFW fish count 1997: brook trout (1 fish) (StreamNet)", None), ("PFBC electrofishing 1999: blacknose dace (12)", None), (None, None)):
    got = T.brook_share(line)
    assert got is want is None or got is not None and want is not None and abs(got - want) < 1e-6, (line, got, want)

x0, y0 = T._area_u.representative_point().coords[0]
def ev(*rows, kind="PFBC survey"):
    g = gpd.GeoDataFrame(dict(water="Trout Run"), index=range(len(rows)), geometry=[Point(x0 + r[0], y0) for r in rows], crs=T.CRS)
    return T._ev(g, kind, g.water, [r[1] for r in rows], True, [r[2] for r in rows], brook=[r[3] if len(r) > 3 else True for r in rows])
few, most = "x 2015: brown trout (30), brook trout (3)", "x 2015: brown trout (3), brook trout (30)"
assert ev((0, 2015, few), (0, 2015, most), (0, 2015, most, False), (0, 2015, "x 2015: brook trout, brown trout")).wild_brook.tolist() == [False, True, False, True]
assert T.brook_share("x 2015: brown trout (5), brook trout (5)") == T.BROOK_SHARE and ev((0, 2015, "x 2015: brown trout (5), brook trout (5)")).wild_brook.all()

# one survey told twice, once by its brook trout alone (USGS's compilation of brook trout counts) or with no numbers: the whole count speaks for
# both; another year's or another place's count says nothing of it
usgs = ("USGS", "Great Smoky Mountain Nat'l Park brook trout sample 2015: brook trout (3)")
def told(at, year, whole=few, label=usgs[1]):
    e = pd.concat([ev((0, 2015, label), kind="USGS brook trout survey"), ev((at, year, whole))], ignore_index=True)
    return T.same_survey_brook(gpd.GeoDataFrame(e, crs=T.CRS)).wild_brook.tolist()
assert told(50, 2015) == [False, False] and told(50, 2015, label="NPS fish sample 2015: brook trout, rainbow trout") == [False, False]
assert told(50, 2014) == told(200, 2015) == [True, False] and told(50, 2015, most) == [True, True]
assert len(T.same_survey_brook(ev())) == 0

# a site's older survey of a brook trout creek still counts where its newest found few (each is kept: _documents, _ct_samples, TWRA's)
ct = gpd.GeoDataFrame([dict(Station_ID=1, Sample_Year=y, Fish_Species=sp, Quantity=n, Sample_Type="Electrofishing", Waterbody_Name="Trout Brook")
                       for y, sp, n in ((2009, "Brook Trout, Wild", 20), (2009, "Brown Trout, Wild", 2), (2019, "Brook Trout, Wild", 1), (2019, "Brown Trout, Wild", 30))],
                      geometry=[Point(x0, y0)] * 4, crs=T.CRS)
got = pd.concat(T._ct_samples(ct))
assert sorted(zip(got.year, got.wild_brook)) == [(2009, True), (2019, False)], got[["year", "label", "wild_brook"]]
print("test_brook_share: ok")
