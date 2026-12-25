"""lidar_currency.py reads 05e's survey columns whatever type pandas keeps their text in (2026-12-25: kenai_test's check
stopped at numpy's text functions; no map before it had an sv_read column)."""
import os, sys, tempfile
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audit", "scripts"))
from common import surveys  # noqa: E402

rows = dict(sv=["A_2019", "PC:B@2022", "C_2023", None, "D_2020"], sv_read=[None, "PC:B", "A_2019", None, "D_2020"])
want = ["A_2019", "PC:B@2022", "A_2019", "", "D_2020"]
g = gpd.GeoDataFrame(rows, geometry=[LineString([(0, i), (1, i)]) for i in range(5)], crs=32605)
with tempfile.TemporaryDirectory() as d:
    g.to_file(f"{d}/t.gpkg", driver="GPKG")
    back = gpd.read_file(f"{d}/t.gpkg")                       # as the check reads it
    none = g.assign(sv_read=None)
    none.to_file(f"{d}/n.gpkg", driver="GPKG")                # a map where no reach has a read survey
    for t, w in ((g, want), (back, want), (gpd.read_file(f"{d}/n.gpkg"), ["A_2019", "PC:B@2022", "C_2023", "", "D_2020"]),
                 (back.drop(columns="sv_read"), ["A_2019", "PC:B@2022", "C_2023", "", "D_2020"])):
        sv, rd = surveys(t)
        assert type(sv) is type(rd) is np.ndarray and rd.tolist() == w, (rd.tolist(), w)
        assert sv.tolist() == ["A_2019", "PC:B@2022", "C_2023", "", "D_2020"]
        assert ((rd != sv) & (sv != "")).dtype == bool
print("test_lidar_currency: ok")
