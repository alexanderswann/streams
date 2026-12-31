"""audit/scripts/flow_models.py: what it makes of each model's table, and which NHDPlus line a place is on; made-up tables."""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(here, "..", "audit", "scripts"), os.path.join(here, "..", "scripts")]
os.environ.setdefault("AREA", "ne_ct")
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, Point
import flow_models as M

# the National Water Model: each year's least month, the middle year
d = pd.DataFrame(dict(comid=[1, 1, 1, 2], year=[2011, 2012, 2013, 2011], jul_cfs=[9, 9, 9, 5.0], aug_cfs=[3, 1, 8, 5.0], sep_cfs=[4, 4, 4, 6.0], oct_cfs=[9, 9, 2, 7.0]))
assert M.nwm_low(d).to_dict() == {1: 2.0, 2: 5.0}
assert M.vic_low(pd.DataFrame(dict(comid=[7], mjul_hist=[3.0], maug_hist=[2.0], msep_hist=[2.5], moct_hist=[4.0]))).to_dict() == {7: 2.0}
# the regional equations: the best known statistic first, brought to a usual low; zeros and other statistics are none
S = {"M7D2Y": 0.5, "M7D10Y": 1.0}
n = pd.DataFrame(dict(comid=[1, 1, 2, 3, 3], stat=["M7D10Y", "M7D2Y", "M7D10Y", "PK2AEP", "M7D2Y"], value=[1.0, 2.0, 4.0, 900.0, 0.0]))
r = M.nss_low(n, S)
assert set(r.index) == {1, 2} and abs(r[1] - 2 * np.exp(0.5)) < 1e-9 and abs(r[2] - 4 * np.exp(1.0)) < 1e-9
# a place is on the nearest line of like drainage, else on none
v = gpd.GeoDataFrame(dict(ln_ka=np.log([10.0, 100.0])), geometry=[LineString([(0, 0), (1000, 0)]), LineString([(0, 40), (1000, 40)])], crs=26918)
P = [Point(500, 10)] * 3 + [Point(500, 500)]
assert M.on_lines(P, np.log([11.0, 95.0, 1000.0, 10.0]), v).tolist() == [0, 1, -1, -1]
# a field site stands on the reach of its own drainage; a class left open, or no such reach, is none
s = gpd.GeoDataFrame(dict(area_full_km2=[10.0, 0.5], flow=["perennial", "seasonal"], name=["Lewis Creek", None], low_cfs=[1.0, 0.02]),
                     geometry=[LineString([(0, 0), (1000, 0)]), LineString([(0, 40), (1000, 40)])], crs=26918)
at = gpd.GeoSeries([Point(500, 10), Point(500, 12), Point(500, 10)], crs=26918).to_crs(4326)
x = pd.DataFrame(dict(src_id=["a", "b", "c"], raw_Determination_final=["P", "I", "U"], raw_DRNAREA_mi2=[10 / 2.59, 0.5 / 2.59, 10 / 2.59], lon=at.x, lat=at.y))
w = M.duration(x, s, 26918)
assert w[["site", "found", "flow"]].to_numpy().tolist() == [["a", "year-round", "perennial"], ["b", "seasonal", "seasonal"]]
print("test_flow_models: ok")
