"""erddap.read(): the stations of an ERDDAP server inside the map's box and their monthly means, on a small made-up server
(AOOS's, for Kenai's road, railroad and avalanche stations, 2026-12-28)."""
import os, sys, tempfile
from urllib.parse import unquote

os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import config, netfetch, stored, erddap, pandas as pd

config.MAP_OUT, erddap.PAUSE_S = tempfile.mkdtemp(), 0
def kept(name, fetch, what, also=()):
    got = fetch()
    partial.append(isinstance(got, netfetch.Partial))
    return got.data if partial[-1] else got


partial, stored._kept = [], kept
asked, DOWN = [], set()
SETS = [["dot-1", "Seward Highway MP 45", "Alaska DOT", -149.5, -149.5, 60.6, 60.6, "2016-01-01T00:00:00Z", "2016-02-28T00:00:00Z"],
        ["rail-1", "Moose Pass", "Alaska Railroad", -149.4, -149.4, 60.5, 60.5, "2016-01-01T00:00:00Z", None],
        ["rail-2", "A train on the move", "Alaska Railroad", -149.9, -148.9, 60.1, 60.9, None, None],          # not one place
        ["buoy", "Tide gauge", "NOAA", -149.4, -149.4, 60.1, 60.1, None, None]]
VARS = {"dot-1": ["air_temperature", "wind_speed"], "rail-1": ["air_temperature", "surface_snow_thickness"], "buoy": ["water_level"]}


class Ans:
    ok, status_code = True, 200

    def __init__(self, js=None, text="", code=200):
        self.js, self.text, self.status_code, self.ok = js, text, code, code == 200

    def json(self):
        return self.js


def fetch(method, url, **kw):
    u = unquote(url)
    asked.append(u)
    if "allDatasets" in u:
        cols = "datasetID,title,institution,minLongitude,maxLongitude,minLatitude,maxLatitude,minTime,maxTime".split(",")
        return Ans(dict(table=dict(columnNames=cols, rows=SETS)))
    i = u.split("/info/")[1].split("/")[0] if "/info/" in u else u.split("/tabledap/")[1].split(".csv")[0]
    if i in DOWN:
        raise netfetch.FetchError(f"{i} didn't answer")
    if "/info/" in u:
        rows = [["variable", v, "", "double", ""] for v in ["time", "latitude", "z"] + VARS[i]] + [["variable", f"{VARS[i][0]}_qc_agg", "", "int", ""],
                ["variable", "station", "", "String", ""], ["attribute", VARS[i][0], "units", "String", "degree_Celsius"]]
        return Ans(dict(table=dict(columnNames=["Row Type", "Variable Name", "Attribute Name", "Data Type", "Value"], rows=rows)))
    if i == "buoy":
        return Ans(code=404)
    n = len(u.split("?")[1].split("&")[0].split(",")) - 1
    return Ans(text="time" + ",v" * n + "\nUTC" + ",x" * n + "\n2016-01-01T00:00:00Z" + ",-5.5" * n + "\n2016-02-01T00:00:00Z" + ",NaN" * n + "\n")


netfetch.fetch = fetch
BOX = (-152.0, 59.5, -148.5, 61.0)
row = lambda **kw: dict(dict(url="https://e.org/erddap/", where="", fields="", key="k"), **kw)
g, why = erddap.read(row(where="railroad|dot"), BOX)
assert list(g.id) == ["dot-1", "rail-1"] and why == "monthly means of 2 stations, 4 values", (g, why)
assert g.measures.tolist() == ["air_temperature, wind_speed", "air_temperature, surface_snow_thickness"], g.measures.tolist()
assert "minLongitude>=-152.0000" in asked[0] and any('orderByMean("time/1month")' in u for u in asked), asked
m = pd.read_csv(f"{config.MAP_OUT}/context/stored/k_months.csv.gz")
assert len(m) == 4 and set(m.month) == {"2016-01"} and set(m["mean"]) == {-5.5} and m.unit.iloc[0] == "degree_Celsius", m        # (no value: no row)
g, why = erddap.read(row(fields="snow"), BOX)                      # only what is wanted; stations without it are passed over
assert list(g.id) == ["rail-1"] and g.measures.tolist() == ["surface_snow_thickness"] and "2 stations measure none of it" in why, why
g, why = erddap.read(row(where="NOAA"), BOX)                       # a station with an empty record is a station all the same
assert g.months.tolist() == [0] and why == "monthly means of 1 stations, 0 values", (g.months, why)
DOWN.add("rail-1")
g, why = erddap.read(row(), BOX)
assert list(g.id) == ["buoy", "dot-1"] and why.startswith("1 stations not read (rail-1 FetchError)"), why
assert partial[-1] and not any(partial[:-1])                       # used, never kept as the last good copy
assert erddap.read(row(where="no such station"), BOX)[1] == "no feature inside the study area"
print("test_erddap: ok")
