"""AKTEMP's loggers (tempsites.aktemp): only for a map in Alaska, only streams with a July or August, partial days left
out, two records of a day averaged, kept under the last reading's date, and a refusal ends the asking. No network; writes
only to a temporary folder. Run: .venv/bin/python tests/test_aktemp.py"""
import contextlib, io, os, sys, tempfile, types
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ["AREA"] = "la"
os.environ.pop("NET_FAIL", None)
sys.path.insert(0, os.path.join(R, "scripts"))
import netfetch, tempsites as T

tmp = tempfile.mkdtemp(prefix="aktemp_")
netfetch._dir = lambda: tmp
T.AKTEMP_PACE_S = 0
KENAI, LA = (-152.0, 59.6, -148.7, 60.9), (-119.0, 33.6, -117.0, 34.9)
asked = []


def st(i, lat=60.5, lon=-151.0, t0="2019-06-05T08:00:00.000Z", t1="2021-09-10T00:00:00.000Z", kind="STREAM", private=False, name="A Creek"):
    return dict(id=i, code=f"s{i}", latitude=lat, longitude=lon, waterbody_name=name, waterbody_type=kind, private=private,
                provider_code="KWF", series_start_datetime=t0, series_end_datetime=t1)


def day(d, mean, n=48):
    return dict(date=d, n_values=n, mean_temp_c=mean)


STATIONS = [st(1), st(2, lat=64.7), st(3, kind="LAKE"), st(4, private=True), st(5, t0="2020-10-01T00:00:00Z", t1="2021-05-30T00:00:00Z"),
            st(6, name=None), st(7)]
SERIES = {1: [dict(id=11, start_datetime="2019-06-05T08:00:00Z", end_datetime="2019-09-10T00:00:00Z"),
              dict(id=12, start_datetime="2019-07-01T08:00:00Z", end_datetime="2019-07-20T00:00:00Z"),
              dict(id=13, start_datetime="2019-10-01T08:00:00Z", end_datetime="2020-05-20T00:00:00Z")],      # a winter: not asked for
          6: [dict(id=61, start_datetime="2021-07-01T08:00:00Z", end_datetime="2021-07-04T00:00:00Z")], 7: []}
DAILY = {11: [day("2019-06-30", 30.0)] + [day(f"2019-07-{d:02d}", 10.0) for d in range(1, 21)] + [day("2019-07-21", 25.0, 10)]
             + [day("2019-07-22", None)],
         12: [day(f"2019-07-{d:02d}", 12.0) for d in range(1, 21)], 61: [day(f"2021-07-{d:02d}", 9.0) for d in range(1, 5)]}


def server(refuse=()):
    def request(method, url, **kw):
        p = url[len(T.AKTEMP):]
        asked.append(p)
        if p in refuse:
            return types.SimpleNamespace(status_code=403, ok=False)
        _, kind, *rest = p.split("/")
        js = STATIONS if not rest else SERIES[int(rest[0])] if kind == "stations" else DAILY[int(rest[0])]
        return types.SimpleNamespace(status_code=200, ok=True, json=lambda: js)
    return request


def run(bounds):
    asked.clear()
    b = io.StringIO()
    with contextlib.redirect_stdout(b), contextlib.redirect_stderr(b):
        return T.aktemp(bounds), b.getvalue()


netfetch.request = server()
got, _ = run(LA)
assert not len(got) and not asked, asked                                       # the lower 48: no request at all
got, log = run(KENAI)
assert list(got.id) == ["AKTEMP-1"], (got, log)                                 # 6 has 4 days, 7 no record
r = got.iloc[0]
assert r.w == 11.0 and r.n == 20 and (r.y0, r.y1) == (2019, 2019) and r["name"] == "A Creek logger (KWF)", dict(r)
assert asked == ["/stations", "/stations/1/series", "/series/11/daily", "/series/12/daily", "/stations/6/series",
                 "/series/61/daily", "/stations/7/series"], asked
got, _ = run(KENAI)
assert len(got) == 1 and not asked, asked                                      # everything kept
STATIONS[0] = st(1, t1="2022-08-10T00:00:00.000Z")                              # newer readings: that station again, alone
os.remove(next(os.path.join(tmp, f) for f in os.listdir(tmp) if f.startswith("aktemp-stations")))
got, _ = run(KENAI)
assert asked[:2] == ["/stations", "/stations/1/series"] and not any("/6/" in a or "/7/" in a for a in asked), asked

for f in os.listdir(tmp):
    os.remove(os.path.join(tmp, f))
netfetch.request = server(refuse=("/stations/6/series",))
got, log = run(KENAI)
assert list(got.id) == ["AKTEMP-1"] and "refused" in log and asked[-1] == "/stations/6/series", (asked, log)
assert "aktemp" in T.SOURCES
print("aktemp: ok")
