"""audit/scripts/state_flows.py on a finished map: the yearly mean is the one 06_map.py hands the cards' step (streamspecs.mean_flow()), not the
finished table's, which the cards' step has already set to the gauges' own where they run over it. With that one a creek fed by springs no
longer looks fed (handflow.on_reaches(): fed), and the tool judged other cards than the map's: on Jackson 3,167 of 6,421 mi (2026-12-31).
A small map of three stretches made up here; no network."""
import os, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("AREA", "lexington_va")
sys.path[:0] = [f"{R}/audit/scripts", f"{R}/scripts"]
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
import state_flows as S

d, crs = tempfile.mkdtemp(), "EPSG:32612"
made, flow = f"{d}/output/x", f"{d}/data/raw/x/_shared/flow"
os.makedirs(f"{made}/box")
os.makedirs(flow)
lines = [LineString([(500000 + 2000 * i, 4800000), (501500 + 2000 * i, 4800000)]) for i in range(3)]
sid = ["box:0", "box:1", "box:2"]
gpd.GeoDataFrame(dict(sid=sid), geometry=lines, crs=crs).to_file(f"{made}/streams_drawn.gpkg")
# the finished table: Fish Creek's yearly mean is the gauge's 155 cfs (its springs are in it), NHDPlus gives it 20
pd.DataFrame(dict(sid=sid, name=["Fish Creek", "Fish Creek", "Dry Fork"], area_km2=[180.0, 184.0, 10.0], area_full_km2=[180.0, 184.0, np.nan], dry_cfs=[9.0, 9.2, 0.5],
                  low_cfs=[137.0, 137.0, 0.5], q_ann_cfs=[155.0, 155.0, 4.0], flow_from=[None] * 3)).to_csv(f"{made}/stream_reaches_ranked.csv", index=False)
pd.DataFrame(dict(sid=sid, comid=[11.0, 11.0, np.nan], flow_src=["model"] * 3, water_class=["year-round"] * 3, below_dam=[None] * 3, below_div=[None] * 3)).to_csv(f"{made}/box/flow_streams.csv", index=False)
gpd.GeoDataFrame(dict(comid=[11, 12], qe_ma=[20.0, 7.0], totdasqkm=[184.0, 50.0]), geometry=lines[:2], crs=crs).to_file(f"{flow}/nhdplus_v2.gpkg")

s = S.reaches(d, "x", crs).set_index("sid")
assert np.allclose(s.q_ann_cfs[sid[:2]], [20 * 180 / 184, 20.0]), s.q_ann_cfs
assert np.isnan(s.q_ann_cfs[sid[2]]), "a stretch on no line of NHDPlus's has no yearly mean, as in 06_map.py"
assert s.low_cfs[sid[0]] == 137 and s.dry_cfs[sid[0]] == 9 and len(s) == 3, "nothing else of the table changes"
assert s.low_cfs[sid[1]] > s.q_ann_cfs[sid[1]], "Fish Creek carries more in late summer than its watershed yields over the year: fed"
print("test_state_flows_mean: ok")
