"""Below 10 to 30 days of storage a creek under 95 sq mi counts as below a dam only where more than half its drainage lies behind dams (todaylive.held_back; tools/today_test/gaps/t17r.py).
Run: python tests/test_small_dams.py"""
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, todaylive
from shapely.geometry import LineString, Point
d = tempfile.mkdtemp()
try:
    # each river: (its number, the line's drainage and flow with the dam, those of the line below it, the dam's storage). 100 cfs for 20 days are 3,967 acre-feet
    R = [(1, 100, 100, 110, 100, 4000),          # a creek of 39 sq mi, all of it behind the dam, 20 days: below a dam
         (2, 300, 100, 310, 100, 4000),          # a river of 116 sq mi: as good as an ordinary one
         (3, 30, 30, 100, 100, 4000),            # the dam on a side branch: the branch is below it (67 days), the creek under it isn't
         (4, 100, 100, 110, 100, 1500),          # 8 days
         (5, 60, 60, 100, 100, 4000),            # 60 of 100 km2 behind it
         (6, 100, 100, 110, 100, 9000)]          # 45 days: as before, whatever its size
    L = [dict(comid=10 * k + j, hydroseq=10 * k + 5 - j, dnhydroseq=10 * k + 4 if j == 0 else 0, totdasqkm=float(a if j == 0 else a2), qe_ma=float(q if j == 0 else q2),
              geometry=LineString([(k * 20000, 10000 - 5000 * j), (k * 20000, 5000 - 5000 * j)])) for k, a, q, a2, q2, _ in R for j in (0, 1)]
    gpd.GeoDataFrame(L, crs=5070).to_file(f"{d}/nhdplus_v2.gpkg")
    gpd.GeoDataFrame([dict(NAME=str(k), NID_HEIGHT=20, NORMAL_STORAGE=str(s), geometry=Point(k * 20000, 7500)) for k, *_, s in R], crs=5070).to_file(f"{d}/dams.gpkg")
    held, v = todaylive.held_back(d, f"{d}/dams.gpkg")
    assert sorted(held.comid) == [10, 11, 30, 50, 51, 60, 61], sorted(held.comid)
    s = v.set_index("comid").share.round(2).to_dict()
    assert s[31] == 0.3 and s[51] == 0.6 and s[11] == 0.91 and s[41] == 0.91, s
    assert not (held[held.comid.isin([10, 11])].said >= todaylive.DAM_DAYS).any()          # its gauge goes on speaking for the warnings of the creeks around it (2, not 1)
finally:
    shutil.rmtree(d)
print("small dams: ok")
