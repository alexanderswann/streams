"""audit/scripts/temp_places.py: the words, and which of a rival's catchments a place lies in; made-up catchments."""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(here, "..", "audit", "scripts"), os.path.join(here, "..", "scripts")]
os.environ.setdefault("AREA", "ne_ct")
import tempfile
import geopandas as gpd, pandas as pd
from shapely.geometry import box
import temp_places as P

assert P.said([2.0, 2.0, -1.0]) == "typical miss 2.0 F, rms 1.73, estimated 1.0 F too cool on average"
assert P.said([-3.0, -3.0]).endswith("estimated 3.0 F too warm on average")
d = tempfile.mkdtemp()
gpd.GeoDataFrame(dict(FEATUREID=[1, 2, 3]), geometry=[box(-72.2, 44.0, -72.1, 44.1), box(-72.1, 44.0, -72.0, 44.1), box(-60, 44, -59, 45)], crs=4326).to_file(f"{d}/c.shp")
pd.DataFrame(dict(featureid=[1, 2, 3], mean_jul_temp=[18.0, 20.0, 9.0], mean_aug_temp=[16.0, 22.0, 9.0], other=0)).to_csv(f"{d}/m.csv", index=False)
c = P.catchments(f"{d}/m.csv", [f"{d}/c.shp"], (-73, 43, -71, 45))
assert sorted(c.rival) == [17.0, 21.0]
# in a catchment, and no bigger than the rival covers
j = P.beside(pd.DataFrame(dict(lon=[-72.15, -72.05, -72.05, -70.0], lat=44.05, da_km2=[10.0, 10.0, 900.0, 10.0], w=15.0, ours=16.0), index=list("abcd")), c)
assert j.rival.to_dict() == {"a": 17.0, "b": 21.0}
print("test_temp_places: ok")
