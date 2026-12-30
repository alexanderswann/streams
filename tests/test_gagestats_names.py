"""USGS's published flow statistics keep their names (flowstats.py; until 2026-12-29 every one of 92,232 kept had none, so
nobody could tell a 7Q10 from a mean). GageStats' answer gives a statistic's name, unit and source by numbers only, and its
own lists say what they are; here the answer and the lists as the service sent them, cut short. A statistic without a
name, a unit or a value is a fault, and an answer whose lists know none of its numbers is not written."""
import contextlib, io, os, sys, tempfile
import pandas as pd, shapely

os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../scripts")
import flowstats, netfetch

LISTS = {"regressiontypes": [dict(id=107, name="75 Percent Duration", code="D75", description="Streamflow exceeded 75 percent of the time",
                                  englishUnitTypeID=44), dict(id=29, name="7 Day 10 Year Low Flow", code="M7D10Y", description="7Q10")],
         "units": [dict(id=44, name="cubic feet per second", abbreviation="ft^3/s", unitSystemTypeID=2)],
         "citations": [dict(id=86, title="2011, Selected streamflow statistics", author="x", citationURL="https://doi.org/10.3133/x")]}
stat = lambda k, v: dict(id=1, statisticGroupTypeID=5, regressionTypeID=k, stationID=263, value=v, unitTypeID=44, comments="",
                         isPreferred=True, citationID=86, statisticGroupType=dict(id=5, name="Flow-Duration Statistics", code="FDS"))
STATIONS = [dict(id=263, code="01548500", agencyID=1, name="PINE CREEK AT CEDAR RUN, PA", isRegulated=False, regionID=42,
                 location=dict(type="Point", coordinates=[-77.45, 41.52]), stationType=dict(code="GS"),
                 characteristics=[dict(variableTypeID=1, unitTypeID=35, value=604.0, variableType=dict(code="DRNAREA"))],
                 statistics=[stat(107, 25.85), stat(29, 15.0)])]


def read(stations, lists):
    """gagestats_sites and gagestats_stats as read_gagestats() writes them, the service answering with these."""
    asked = []

    def answer(url, **k):
        asked.append(url)
        return stations if url.endswith("stations/Bounds") else lists[url.rsplit("/", 1)[1]]
    flowstats._json, flowstats.time.sleep = answer, lambda s: None
    netfetch.last_good, netfetch.fresh_copy = (lambda name, fetch, what: fetch()), (lambda name, days: None)
    box, d = (-78, 41, -77, 42), tempfile.mkdtemp()
    with contextlib.redirect_stdout(io.StringIO()):
        line = flowstats.read_gagestats({}, dict(bbox=box, outline=shapely.box(*box), v2=None, gauge_sites={"01548500"}, out=d))
    return [pd.read_csv(f"{d}/gagestats_{n}.csv.gz", dtype={"code": str}) for n in ("sites", "stats")] + [line, asked]


sites, stats, line, asked = read(STATIONS, LISTS)
assert len(stats) == 2
for c in ("stat", "stat_name", "stat_desc", "unit", "value", "group_name", "citation", "stat_id"):
    assert stats[c].notna().all() and stats[c].astype(str).str.strip().ne("").all(), f"empty {c}:\n{stats}"
assert dict(zip(stats.stat, stats.value)) == {"D75": 25.85, "M7D10Y": 15.0} and set(stats.unit) == {"ft^3/s"}, stats
assert sites.drainage_sqmi.tolist() == [604.0] and "without a name" not in line["note"]
assert len(asked) == 4, asked
print("GageStats' statistics carry their names, units and sources: OK")

# ---- one number the lists don't know, of many: kept by its number, and counted
many = [{**STATIONS[0], "statistics": [stat(107, v) for v in range(30)] + [stat(1624, 1.0)]}]
_, stats, line, _ = read(many, LISTS)
assert stats.stat_id.tolist().count(1624) == 1 and stats.stat.isna().sum() == 1 and "(1 without a name)" in line["note"], line
# ---- lists that know none of them: a failed read, and nothing written over
try:
    read(STATIONS, {**LISTS, "regressiontypes": [dict(id=1, code="X", name="x", description="x")]})
except ValueError as e:
    assert "have no name" in str(e), e
else:
    raise AssertionError("statistics without a name were written")
print("a number the lists don't know is counted, and nameless tables are not written: OK")
