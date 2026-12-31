"""tools/streamtemps.py: the Corps' loggers, Vermont's stream project and GLOBE read into tempsites.py's table; made-up answers, no network."""
import datetime as dt, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(here, "..", "tools")]
import csv, gzip
import streamtemps as S

# a logger's months: a day with too few readings, a stuck day, a missing-value 0 and June are left out
t0 = dt.datetime(2020, 7, 1)
v = [(t0 + dt.timedelta(days=d, hours=h), 15.0 + d + h / 100) for d in range(3) for h in range(24)]
v += [(t0 + dt.timedelta(days=5, hours=h), 25.0) for h in range(24)] + [(t0 + dt.timedelta(days=6, hours=h), 30.0 + h) for h in range(5)]
v += [(t0 + dt.timedelta(days=8, hours=h), 0.0) for h in range(24)] + [(dt.datetime(2020, 6, 30, h), 5.0 + h) for h in range(24)] + [(dt.datetime(2020, 8, 2, h), 10.0 + h % 2) for h in range(24)]
m = S.months(v)
assert [x[:2] + x[3:] for x in m] == [(2020, 7, 3), (2020, 8, 1)] and abs(m[0][2] - (16.115 * 1.8 + 32)) < 0.01 and abs(m[1][2] - 50.9) < 0.01 and S.months([]) == []

# the Corps' names, series and quality marks
n = lambda long, public="P": S.cwms_name({"long-name": long, "public-name": public, "name": "X"})
assert n("USGS 02011800 JACKSON RIVER BL GATHRIGHT DAM NR HOT SPGS, VA") == "Jackson River below Gathright Dam near Hot Spgs, Va" and n("", "Falling Spring, VA") == "Falling Spring, Va"
assert S.STILL.search(n("USGS 02011798 GATHRIGHT DAM SEEPAGE NEAR HOT SPRINGS, VA")) and not S.STILL.search(n("USGS 1 POTASH BROOK AT A, VT"))
s = S.cwms_series(["A.Temp-Water.Inst.1Hour.0.Rev", "A.Temp-Water.Inst.15Minutes.0.GOES-RAW", "A.Temp-Water.Inst.15Minutes.0.Rev", "A.Temp-Water-5ft.Inst.1Hour.0.Rev", "A.Temp-Air.Inst.1Hour.0.Rev", "A.Temp-Water.Inst.1Day.0.FCST"])
assert s == ["A.Temp-Water.Inst.15Minutes.0.Rev", "A.Temp-Water.Inst.1Hour.0.Rev", "A.Temp-Water.Inst.15Minutes.0.GOES-RAW"]
ms = 1593633600000                                                                              # 2020-07-01 20:00 UTC
r = S.cwms_values(dict(values=[[ms, 14.0, 3], [ms, None, 5], [ms, 99.0, 32777], [ms, 15.0, 0], [ms, 1.0, -2147480957]]), -5)
assert [x[1] for x in r] == [14.0, 15.0, 1.0]                                                    # (the last: screened, okay, revised by hand)
assert r[0][0] == dt.datetime(2020, 7, 1, 15)

# single readings: July and August only; an hour out of the day is left empty, never the reading
k = dict(by="b", show="yes", source="s")
a = S.reading("p", 44.0, -73.0, 20.0, "2010-07-15 10:20:00", **k)
assert (a["mean_f"], a["hour"], a["date"], a["kind"], a["month"]) == (68.0, 10, "2010-07-15", "reading", 7)
assert S.reading("p", 44, -73, 20.0, "2010-07-15 03:30:00", **k)["hour"] == "" and S.reading("p", 44, -73, 20.0, "2010-06-15 10:20:00", **k) is None
assert S.reading("p", 44, -73, 0.0, "2010-07-15 10:20:00", **k) is None and S.reading("p", 44, -73, 20.0, "", **k) is None
assert S.cells("<table><tr><th>A<th>B<tr><td>1 <td>&nbsp;2</table>") == [["A", "B"], ["1", "2"]]

# the table in the repo
with gzip.open(S.OUT, "rt", newline="") as f:
    t = list(csv.DictReader(f))
assert t and list(t[0]) == S.COLS and all(S.whose(r) in S.SOURCES and r["month"] in ("7", "8") and 33 < float(r["mean_f"]) < 95 for r in t)
g = [r for r in t if "Gathright DS" in r["place"]]
assert len({r["year"] for r in g}) >= 15 and all(55 < float(r["mean_f"]) < 64 and r["dam"] == "yes" for r in g)
print("test_stream_temps: ok")
