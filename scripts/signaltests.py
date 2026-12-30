"""Real phone tests of the states, beside the carriers' own word (2026-12-30): the "Cell coverage" layer is what each carrier
tells the FCC, and nobody had held it against a phone. Two states sent phones out and publish every result:

  VT  the Department of Public Service's drive test: test calls on the roads, added up by hexagon (H3 resolution 8,
      about 0.6 mi across) and carrier. The newest round's "Voice Test Totals" on its ArcGIS folder.
  CA  the Public Utilities Commission's CalSPEED: a phone of each carrier at about 4,300 places, twice a year. The
      newest round's workbook on its page. Its tests send data and place no call (its own note), and the words say so.

  table(states)    the newest round of each source of these states: [Round], each with .points (lat, lon, carrier, ok, n)
  page(rounds, outline, names)     what coverage_data.js carries of them (map_coverage.js reads it)
  add(path, states, outline)       put them into a finished coverage_data.js, and hold the layer against them: how they came
                                   out inside and outside each carrier's claimed coverage (the log, and the map's key), with
                                   a WARNING where they worked no better inside it, or under half the time. The last thing
                                   11e_coverage.py does, so every edition of the FCC's data is checked once.
                                   AREA=<area> python signaltests.py does it alone, over the file as it is.

A round is asked for again after ASK_DAYS; what is kept is its table alone (data/raw/_national/signal_tests/<state>_<round>.csv.gz),
one copy for every map. A source that doesn't answer, or has changed its form, leaves the round held and says so."""
import glob, json, os, re, time
import numpy as np, pandas as pd, shapely
import netfetch
from config import NATIONAL

DIR = f"{NATIONAL}/signal_tests"
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
ASK_DAYS = 30
CARRIERS = {"att": "AT&T", "at&t": "AT&T", "tmobile": "T-Mobile", "t-mobile": "T-Mobile", "verizon": "Verizon"}
# (Vermont's "firstnet" is AT&T's network for first responders and its "combined" the sum of all; California's
# "T-Mobile LTE" is a second phone at the same places: none of them a carrier of its own)
MILE_M = 1609.344
VT = "https://services3.arcgis.com/5tLOjexclC0TuD0h/arcgis/rest/services"
CA = "https://www.cpuc.ca.gov"
CA_PAGE = f"{CA}/industries-and-topics/internet-and-phone/broadband-mapping-program/mobile-broadband-testing"
COLS = ["lat", "lon", "carrier", "ok", "n"]


class Round:
    """One round of one state's tests. what: "test calls" or "data tests"; when: its years or season."""
    def __init__(self, state, name, points):
        self.state, self.name, self.points = state, name, points
        self.who = {"VT": "Vermont", "CA": "California"}[state]
        self.what = {"VT": "test calls", "CA": "data tests"}[state]
        self.when = when(state, name)


def when(state, name):
    """A round's name as the maps say it: "202425" -> "2024–25", "winter-2026" -> "winter 2026"."""
    if state == "VT":
        return f"{name[:4]}–{name[4:]}" if len(name) == 6 else name
    return name.replace("-", " ")


def _json(url, what, **params):
    ok = lambda r: r.ok and "error" not in r.json()
    return netfetch.fetch("GET", url, params={"f": "json", **params}, headers=UA, timeout=60, ok=ok).json()


def vt_rounds():
    """The rounds the state serves as totals of test calls, oldest first."""
    names = [s["name"].split("/")[-1] for s in _json(VT, "Vermont's drive tests")["services"]]
    return sorted(m.group(1) for m in (re.fullmatch(r"VT_Data_(\d{6})_Drive_Test_Voice_Test_Totals", n) for n in names) if m)


def vt_read(name):
    url = f"{VT}/VT_Data_{name}_Drive_Test_Voice_Test_Totals/FeatureServer"
    layer = _json(url, "")["layers"][0]["id"]
    rows, at = [], 0
    while True:
        d = _json(f"{url}/{layer}/query", "", where="1=1", outFields="vendor,pass,total", returnGeometry="true", outSR="4326",
                  geometryPrecision="5", orderByFields="OBJECTID", resultOffset=at, resultRecordCount=2000)
        got = d.get("features", [])
        for f in got:
            a, c = f["attributes"], shapely.Polygon(f["geometry"]["rings"][0]).centroid
            rows.append((c.y, c.x, a["vendor"], a["pass"], a["total"]))
        at += len(got)
        if not got or not d.get("exceededTransferLimit"):
            return pd.DataFrame(rows, columns=COLS)


SEASON = {"winter": 0, "spring": 1, "summer": 2, "fall": 3}
_ca_links = {}


def ca_rounds():
    """The rounds on the commission's page, oldest first."""
    t = netfetch.fetch("GET", CA_PAGE, headers=UA, timeout=60, ok=lambda r: r.ok).text
    for m in re.finditer(r'href="([^"]+/calspeed-field-test-results-for-public-release-(\w+)-(\d{4})\.xlsx)', t):
        if m.group(2) in SEASON:
            _ca_links[f"{m.group(2)}-{m.group(3)}"] = CA + m.group(1)
    return sorted(_ca_links, key=lambda n: (int(n[-4:]), SEASON[n[:-5]]))


def ca_table(content):
    """The workbook's "Results by Site": one row a test, with its place and its outcome (Completed, Failed, No connection)."""
    import xlsxtable
    t = xlsxtable.table(content, sheet="Results by Site", text=True)
    t = t[t.Outcome.isin(["Completed", "Failed", "No connection"])]
    return pd.DataFrame({"lat": pd.to_numeric(t.Latitude), "lon": pd.to_numeric(t.Longitude), "carrier": t.Provider,
                         "ok": t.Outcome.eq("Completed").astype(int), "n": 1})


def ca_read(name):
    return ca_table(netfetch.fetch("GET", _ca_links[name], headers=UA, timeout=300, ok=lambda r: r.content[:2] == b"PK").content)


SOURCES = {"VT": (vt_rounds, vt_read), "CA": (ca_rounds, ca_read)}


def tidy(t):
    """The carriers a phone can have, by the names the FCC's data gives them; no row without a place or a test."""
    t = t.assign(carrier=t.carrier.astype(str).str.lower().map(CARRIERS))
    t = t[t.carrier.notna() & t.lat.notna() & t.lon.notna() & (t.n > 0)]
    return t[COLS].astype({"ok": int, "n": int}).reset_index(drop=True)


def _key(state):
    return lambda n: (int(n[-4:]), SEASON.get(n[:-5], 0)) if state == "CA" else n


def held(state):
    """The newest round kept: (its name, its file), or (None, None)."""
    f = {os.path.basename(p)[len(state) + 1:-7]: p for p in glob.glob(f"{DIR}/{state.lower()}_*.csv.gz")}
    n = max(f, key=_key(state)) if f else None
    return n, f.get(n)


def newest(state):
    """The newest round of a state's tests, read when the copy held is older than ASK_DAYS, else that copy."""
    rounds, read = SOURCES[state]
    name, path = held(state)
    asked = f"{DIR}/{state.lower()}.asked"
    if name and os.path.exists(asked) and time.time() - os.path.getmtime(asked) < ASK_DAYS * 86400:
        return Round(state, name, pd.read_csv(path))
    try:
        there = rounds()
        if not there:
            raise ValueError("no round found at its address")
        if there[-1] != name:
            t = tidy(read(there[-1]))
            if len(t) < 1000:
                raise ValueError(f"only {len(t)} tests in the round {there[-1]}")
            os.makedirs(DIR, exist_ok=True)
            name, path = there[-1], f"{DIR}/{state.lower()}_{there[-1]}.csv.gz"
            t.round({"lat": 5, "lon": 5}).to_csv(path + ".tmp", index=False, compression="gzip")
            os.replace(path + ".tmp", path)
        open(asked, "w").close()
    except Exception as e:                       # (any fault of a source must cost no more than its own line on the cards)
        print(f"NOTE: {state}'s phone tests not read ({type(e).__name__}: {str(e)[:160]}); " +
              (f"the round held, {when(state, name)}, is used" if name else "the map goes without them"), flush=True)
    return Round(state, name, pd.read_csv(path)) if name else None


def table(states):
    return [r for r in (newest(s) for s in SOURCES if s in states) if r is not None and len(r.points)]


def page(rounds, outline_ll, names, margin_deg=0.03):
    """The tests on and beside the map, as the page adds them up around a tapped spot: per round its words, its carriers (of
    names, the layer's own) and p: [lat, lon in 1e-4 degrees, then tests that worked and tests made, carrier by carrier]."""
    out, near = [], outline_ll.buffer(margin_deg)
    for r in rounds:
        t = r.points[r.points.carrier.isin(names)]
        t = t[shapely.contains_xy(near, t.lon.to_numpy(float), t.lat.to_numpy(float))]
        if not len(t):
            continue
        cs = [n for n in names if (t.carrier == n).any()]
        t = t.assign(y=(t.lat * 1e4).round().astype(int), x=(t.lon * 1e4).round().astype(int))
        g = t.groupby(["y", "x", "carrier"])[["ok", "n"]].sum().unstack("carrier", fill_value=0)
        rows = np.column_stack([np.array(g.index.tolist())] + [g[(k, c)].to_numpy() for c in cs for k in ("ok", "n")])
        out.append(dict(who=r.who, what=r.what, when=r.when, c=cs, p=rows.astype(int).tolist()))
    return out


def against(points, shape_ll):
    """[worked, made] inside a carrier's coverage and outside it, of its own tests."""
    inside = shapely.contains_xy(shape_ll, points.lon.to_numpy(float), points.lat.to_numpy(float))
    return [[int(points.ok[m].sum()), int(points.n[m].sum())] for m in (inside, ~inside)]


def _ring(s):
    """A ring of coverage_data.js (Google's encoded polyline, 1e-4 degrees) as [(lon, lat), ...]."""
    out, i, at = [], 0, [0, 0]
    while i < len(s):
        for k in (0, 1):
            r = sh = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                r |= (b & 31) << sh
                sh += 5
                if b < 32:
                    break
            at[k] += ~(r >> 1) if r & 1 else r >> 1
        out.append((at[1] / 1e4, at[0] / 1e4))
    return out


def shape(rings):
    """A carrier's coverage as the page draws it (its rings in coverage_data.js), in lon/lat."""
    ps = [shapely.Polygon(_ring(r[0]), [_ring(h) for h in r[1:]]) for r in rings if len(_ring(r[0])) > 2]
    return shapely.union_all([shapely.make_valid(p) for p in ps])


def add(path, states, outline_ll):
    with open(path) as f:
        js = f.read()
    C = json.loads(js[js.index("{"):js.rindex("}") + 1])
    rounds, names = table(states), [c["n"] for c in C["c"]]
    if not rounds and not C.get("tests"):
        return                                   # (a state with no tests: the file stays as it is)
    of = {c["n"]: shape(c["r"]) for c in C["c"]}
    C["tests"] = page(rounds, outline_ll, names) or None
    pct = lambda s: f"{100 * s[0] / s[1]:.0f} % of {s[1]:,}" if s[1] else "none made"
    for t in C["tests"] or []:
        r = next(r for r in rounds if r.who == t["who"])
        on = r.points[shapely.contains_xy(outline_ll, r.points.lon.to_numpy(float), r.points.lat.to_numpy(float))]
        t["chk"] = [against(on[on.carrier == n], of[n]) for n in t["c"]]
        print(f"{t['who']}'s {t['what']}, {t['when']}, against the coverage as of {C['asof']}:", flush=True)
        for n, (i, o) in zip(t["c"], t["chk"]):
            bad = i[1] >= 50 and (i[0] / i[1] < 0.5 or (o[1] >= 50 and i[0] / i[1] <= o[0] / o[1]))
            print(f"  {'WARNING: ' if bad else ''}{n}: worked inside its claimed coverage {pct(i)}, outside it {pct(o)}", flush=True)
    if rounds and not C["tests"]:
        print(f"phone tests: none on this map ({', '.join(r.who for r in rounds)})", flush=True)
    with open(path + ".tmp", "w") as f:
        f.write("window.CELL=" + json.dumps(C, separators=(",", ":"), ensure_ascii=False) + ";\n")
    os.replace(path + ".tmp", path)


if __name__ == "__main__":
    import geopandas as gpd, areaclip
    from shapely.geometry import box
    from config import AREA, AREA_STATES, CRS, MAP_OUT, REGIONS
    p = f"{MAP_OUT}/coverage_data.js"
    if not os.path.exists(p):
        raise SystemExit(f"{AREA}: no {p}: 11e_coverage.py first")
    o, clip = shapely.union_all([box(*r["bbox"]) for r in REGIONS.values()]), areaclip.outline(CRS)
    o = o if clip is None else shapely.make_valid(o.intersection(clip))
    add(p, set(AREA_STATES), gpd.GeoSeries([o], crs=CRS).to_crs(4326).iloc[0])
