"""The soil under a reach (soils.py): its bedrock, bare rock and K factor (2026-12-29), and the files of before that. No network."""
import os, sys, tempfile
os.environ.setdefault("AREA", "lexington_va")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, numpy as np, pandas as pd
import soils

unit = dict(drain="Well drained", texture="Silt loam", comp="Berks", wt_cm=np.nan, rock_cm=46.0, outcrop=15)
assert soils.text(unit) == "Well drained silt loam (Berks) · bedrock from 1.5 ft · 15 % bare rock", soils.text(unit)
assert soils.text(dict(unit, rock_cm=np.nan, outcrop=0)) == "Well drained silt loam (Berks)" == soils.text(dict(unit, rock_cm=250, outcrop=np.nan))
# the units' table: a row read before the rock was is asked again, and kept where that fails
asked = []


def query(sql):
    asked.append(sql)
    if "muaggatt" in sql:
        return pd.DataFrame(dict(mukey=["1", "2"], muname=["a", "b"], drclassdcd=["Well drained"] * 2, hydgrpdcd=["B"] * 2, wtdepannmin=[None, "30"], brockdepmin=["46", None]))
    if "outcrop" in sql:
        return pd.DataFrame(dict(mukey=["1"], pct=["15"]))
    return pd.DataFrame(dict(mukey=["1"] * 2, cokey=["9"] * 2, compname=["Berks"] * 2, comppct_r=["70"] * 2, hzdept_r=["0", "20"], ksat_r=["9", "4"], kwfact=[".24", ".28"], texdesc=["Silt loam"] * 2))


soils._query = query
soils.DIR = tempfile.mkdtemp()
today = pd.Timestamp.now().date().isoformat()
pd.DataFrame(dict(mukey=["1", "2"], muname=["a", "b"], drain=["Well drained"] * 2, fetched=[today] * 2)).to_csv(f"{soils.DIR}/mukeys.csv", index=False)
a = soils.attributes(["1", "2"]).set_index("mukey")
assert a.rock_cm["1"] == 46 and a.outcrop.tolist() == [15, 0] and a.kf["1"] == .24 and a.ksat["1"] == 4 and np.isnan(a.rock_cm["2"]), a
from shapely.geometry import LineString, box
r = soils.per_reach(gpd.GeoDataFrame(dict(sid=["r:s0", "r:s1", "r:s2"]), geometry=[LineString([(0, 1), (10, 1)]), LineString([(8, 1), (14, 1)]), LineString([(90, 1), (99, 1)])], crs=5070),
                    gpd.GeoDataFrame(dict(mukey=["1", "2"]), geometry=[box(0, 0, 10, 5), box(10, 0, 20, 5)], crs=5070), a.reset_index())
assert r.soil_rock_cm.tolist()[0] == 46 and r.soil_outcrop.tolist()[:2] == [15, 0] and r.soil_kf[0] == .24 and r.soil_mukey.tolist()[:2] == ["1", "2"] and r.iloc[2, 1:].isna().all()
assert r.soil_text[0].endswith("bedrock from 1.5 ft · 15 % bare rock") and list(r) == ["sid", *soils.COLS]
n = len(asked)
soils.attributes(["1", "2"])
assert len(asked) == n, "asked again for what it has"
soils._query = lambda sql: 1 / 0
pd.DataFrame(dict(mukey=["1"], muname=["a"], drain=["Well drained"], fetched=[today])).to_csv(f"{soils.DIR}/mukeys.csv", index=False)
assert soils.attributes(["1"]).drain.tolist() == ["Well drained"]
# a map's file of before
d = tempfile.mkdtemp() + "/r"
os.makedirs(d)
pd.DataFrame(dict(sid=["r:s0"], soil_mukey=["1"], soil_drain=["Well drained"], soil_hsg=["B"], soil_ksat=[4], soil_wt_cm=[30], soil_text=["x"])).to_csv(f"{d}/{soils.FILE}", index=False)
s = soils.attach(pd.DataFrame(dict(sid=["r:s0"])), [d])
assert s.soil_text[0] == "x" and s.soil_wt_cm[0] == 30 and s.soil_rock_cm.isna().all()
print("test_soils_rock: ok")
