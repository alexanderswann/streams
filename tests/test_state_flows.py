"""The states' measured flows (tools/stateflows.py): units, days and places; and how a line of another agency's is matched to a reach of ours
(audit/scripts/wv_low_flow.py, drying_lines.py). No network."""
import gzip, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("AREA", "lexington_va")
sys.path[:0] = [f"{R}/audit/scripts", f"{R}/scripts", f"{R}/tools"]
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, Point
import stateflows as F

assert F.flow("2", "cfs") == 2 and abs(F.flow("1", "m3/sec") - 35.3147) < 1e-9 and abs(F.flow("28.3168", "l/sec") - 1) < 1e-4 and F.flow("1,200", "ft3/sec") == 1200
assert [F.flow(*x) for x in (("5", "None"), ("", "cfs"), ("dry", "cfs"), ("-3", "cfs"))] == [None] * 4
at = {"MonitoringLocationIdentifier": "A-1", "MonitoringLocationName": "MILL RUN", "LatitudeMeasure": "38.5", "LongitudeMeasure": "-79.5", "OrganizationFormalName": "A state",
      "DrainageAreaMeasure/MeasureValue": "10", "DrainageAreaMeasure/MeasureUnitCode": "sq km"}
res = lambda day, v, unit="cfs", base="", basis="", how="Actual", place="A-1": {
    "MonitoringLocationIdentifier": place, "ActivityStartDate": day, "ResultMeasureValue": v, "ResultMeasure/MeasureUnitCode": unit, "StatisticalBaseCode": base,
    "ResultTimeBasisText": basis, "ResultValueTypeName": how}
t = list(F.table([at], [res("2020-08-01", "3"), res("2020-08-01", "84.95", "l/sec"), res("2020-08-01", "5"), res("2020-08-02", "0"), res("2020-08-03", "9", base="Median"),
                        res("2020-08-04", "9", base="Mean", basis="PeriodOfRec"), res("2020-08-05", "7", base="Mean", basis="1 Day", how="Estimated"), res("2020-08-06", "1", place="B")], "m"))
assert [(x[0], x[5], x[6], x[7]) for x in t] == [("A-1", "2020-08-01", 3.0, "measured"), ("A-1", "2020-08-02", 0.0, "measured"), ("A-1", "2020-08-05", 7.0, "estimated")], t
assert t[0][9] == 3.861 and t[0][10] == ""
# Oregon's: a creek's measurements, good to where its point is; no canal's, none without a flow; one row a day
o = dict(source="BUTTE CR ", source_type=None, drain_area="3.0", discharge=1.5, qtr40="NE", qtr160="NW", measure_date_string="1999-08-02", x=-122.4, y=45.1)
rows = [o, dict(o, discharge=2.5), dict(o, discharge=2.0), dict(o, source_type="CANAL"), dict(o, discharge=None), dict(o, source=None), dict(o, measure_date_string="1999-08-03", drain_area=None, qtr40=None)]
import shapely
on = dict(first=shapely.box(-123, 45, -122, 46), second=shapely.box(-123, 44, -122, 46))
t = F.on_maps(F.owrd(rows), on)
assert [(x[1], x[5], x[6], x[9], x[10]) for x in t] == [("first", "1999-08-02", 2.0, 3.0, 285), ("first", "1999-08-03", 1.5, "", 570)] and {x[0] for x in t} == {"OWRD-BUTTE_CR_45.10000_122.40000"}, t
assert F.on_maps(F.owrd([dict(o, x=-100.0)]), on) == [] and len(t[0]) == len(F.COLS)
# BLM's
b = dict(SAMPLE_ID="084H5", SAMPLE_GRP="NATE CRK", SAMPLE_DT=1114473600000, DISCHARGE_CFS=0.11, DI_METH="Current Meter", x=-122.4, y=45.1)
assert [(x[0], x[5], x[6], x[7]) for x in F.on_maps(F.blm_or([b, dict(b, SAMPLE_DT=None), dict(b, SAMPLE_ID="9", DI_METH="Estimated")]), on)] == [("BLM_OR-084H5", "2005-04-26", .11, "measured"), ("BLM_OR-9", "2005-04-26", .11, "estimated")]
# California's: a visit measured cell by cell has no sum; a rejected one doesn't count; the crew's agency is the program
c = dict(Program="Ambient", StationName="Mill Creek", StationCode="M1", SampleDate="2015-08-03T00:00:00", Unit="cfs", Result="2.5", ResultQualCode="=", QACode="None", ComplianceCode="Com", SampleAgency="MPSL-DFW",
         Latitude="45.1", Longitude="-122.4", DataQuality="Passed")
t = list(F.ceden([c, dict(c, StationCode="M2"), dict(c, StationCode="M2", Result="1"), dict(c, StationCode="M3", DataQuality="Reject record"), dict(c, StationCode="M4", QACode="FDR,J"), dict(c, StationCode="M5", Latitude=None),
                  dict(c, StationCode="M6", Unit="ft/s")]))
assert [(x[0], x[5], x[6]) for x in t] == [("CEDEN_MPSL_DFW-M1", 2.5, "measured"), ("CEDEN_MPSL_DFW-M4", 2.5, "estimated")], t
assert [F.source_of(x) for x in ("OWRD-A", "BLM_OR-1", "CEDEN_X-1", "21PA_WQX-WQN1")] == ["owrd", "blm_or", "ceden", "portal"]

with gzip.open(F.OUT, "rt") as f:
    d = pd.read_csv(f)
assert list(d) == F.COLS and len(d) > 20000 and (d.cfs >= 0).all() and not d.duplicated(["map", "place", "date"]).any() and d["map"].nunique() >= 14

import drying_lines as D, wv_low_flow as W
lines = gpd.GeoDataFrame(dict(up_km=[1.0, 50.0, 3.0], ln_ka=np.log([1.0, 50.0, 3.0])), geometry=[LineString([(0, 5), (100, 5)]), LineString([(0, 15), (100, 15)]), LineString([(0, 900), (100, 900)])], crs=5070)
p = [Point(50, 0), Point(50, 890), Point(50, 5000)]
assert D.at(p, lines).tolist() == [1, 2, -1], "of two lines near, the one that drains more"
assert W.at(p, np.log([1.1, 9.0, 1.0]), lines).tolist() == [0, -1, -1], "the line of like drainage, nearest first"

# the card's figure at the states' places: as handflow.correct() has it, with the learned half only off the measured stretches of a map that takes it
import handflow as H, state_flows as S
w = pd.DataFrame(dict(ln_ka=np.log([26.0, 26.0, 1.0, 26.0]), ours=[0.0] * 4, learned=[1.0, 1.0, 1.0, np.nan], free=[True] * 4))
class Fake:
    def __getattr__(self, k):
        return {"predict": lambda m, w: np.full(len(w), 0.2), "measured": lambda u, w, c: (np.where(w.index == 1, 0.7, c), np.where(w.index == 1, 0, -1)),
                "measured_share": lambda u, w: np.where(w.index == 1, 0.8, 0.0)}.get(k) or getattr(H, k)
assert np.allclose(S.card(Fake(), dict(learned=False), True, [0], w), [0.2, 0.7, 0.2, 0.2])
assert np.allclose(S.card(Fake(), dict(learned=True), True, [0], w), [0.6, 0.7, 0.2, 0.2])
print("test_state_flows: ok")
