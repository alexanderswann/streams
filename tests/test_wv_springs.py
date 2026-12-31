"""West Virginia's measured springs (tools/wvsprings.py, springs.wv_survey()) and its table: made-up pages, no network."""
import gzip, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(here, "..", "tools"), os.path.join(here, "..", "scripts")]
os.environ["NET_FAIL"] = "1"
import pandas as pd
import springs, wvsprings as W

row = lambda *c: '<tr class="odd">' + "".join(f"<td>{x}</td>" for x in c) + "</tr>"
page = ('<h1>WV Spring Details</h1><tr class="odd"><td>a report</td><td>A Spring</td><td>LAT-LONG</td></tr>'
        'Physical and/or Chemical Analysis Info: <span>7 record(s) found.</span>'
        + row("Erskine, 1948", "7/19/1945", "", "Discharge (gpm)", "", "448.831", "gpm") + row("USGS", "7/19/1945", "$", "Discharge (cfs)", "", "1.2", "cfs")
        + row("Erskine, 1948", "4/9/1946", "*", "Discharge (gpm)", "", "8,976.62", "gpm") + row("USGS", "10/1/1946", "", "Discharge (cfs)", "&gt;", "99", "cfs")
        + row("Erskine, 1948", "7/19/1945", "", "Temperature (degrees F)", "", "53", "Degrees F") + row("USGS", "4/9/1946", "", "Temperature (degrees C)", "", "11", "Degrees C")
        + row("USGS", "4/9/1946", "", "pH (units)", "", "7.1", "units"))
a = W.analyses(page)
assert len(a) == 7 and a[0] == ("7/19/1945", "Discharge (gpm)", 448.831, "")                     # the references' table is none of it
s = W.summary(a)
# the same day in two units is one day (1.1 cfs); "more than 99" is no measurement; late summer: July's alone
assert (s["n"], s["lo"], s["hi"], s["late"]) == (2, 1.1, 20.0, 1.1) and abs(s["q"] - 10.55) < 0.01 and s["nt"] == 2 and abs(s["temp_f"] - 52.4) < 0.01 and (s["first"], s["last"]) == (1945, 1946)
assert W.summary([])["n"] == 0 and W.summary([])["q"] == ""
listed = [{"Spring ID": "1", "Latitude(NAD83)": "38.1", "Longitude(NAD83)": "-80.2", "County": "Pocahontas", "Rocktype(s)": "limestone", "Spring Name": "J. Doe Spring"},
          {"Spring ID": "2", "Latitude(NAD83)": "38.2", "Longitude(NAD83)": "-80.2", "County": "Pocahontas", "Rocktype(s)": "shale", "Spring Name": "B"}]
t = list(W.table(listed, {"1": page}.get))
assert len(t) == 1 and "Doe" not in str(t) and t[0]["id"] == "1" and set(t[0]) == set(W.COLS)     # a spring not read is no row; nobody's name

# the repo's table and the reader: late summer first, DEP's list only where the survey has no spring near
d = pd.read_csv(springs.WV_SURVEY)
assert list(d.columns) == W.COLS and not d.id.duplicated().any() and d.lat.between(37, 41).all() and d.lon.between(-83, -77.5).all()
assert (d.q.notna() == (d.n > 0)).all() and (d.lo.fillna(0) <= d.hi.fillna(0)).all() and d.temp_f.dropna().between(33, 130).all()
v = springs.wv_survey()
davis = v[(v.lat - 37.75707).abs().lt(1e-3) & (v.lon + 80.54563).abs().lt(1e-3)].iloc[0]
assert abs(davis.q - 14.52) < 0.1 and davis.hi == 438 and davis.n == 15                          # (Davis Spring: 15 cfs in late summer, not DEP's 320)
springs._rows = lambda *a, **k: pd.DataFrame(dict(Spring=["Davis", "Lone"], ft3_sec=[320, 2.0], lon=[-80.5457, -78.0], lat=[37.7571, 39.5]))
w = springs.wv()
assert len(w) == len(v) + 1 and w.iloc[-1].listed == 2.0 and pd.isna(w.iloc[-1].q)
print("test_wv_springs: ok")
