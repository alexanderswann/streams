"""Summer water temperatures measured in streams by services that watertemp.py's sources don't reach, for its loggers' step
(tempsites.added() and added_readings(): the table `data/stream_temp_more.csv.gz`, columns as data/raw/_national/stream_temp_added.csv).

    python tools/streamtemps.py <folder> [<source> ...]      the sources' answers go into the folder, what it lacks of them (one request at a
                                             time, a pause between), and from them their rows in the table. A source not named keeps
                                             the rows it has. Run by hand, once a year after August
Sources (all of them where none is named), for the streams of every map of config.AREAS:
    cwms     the Corps of Engineers' water-management data (cwms-data.usace.army.mil; inventory row US-a776b907): the thermometers its
             districts keep on at stream gauges below their dams, many of them after the USGS record of the place ended (the Jackson River
             below Gathright Dam: USGS daily means to 2003, the Corps' readings since 2011). A location's "long name" is the USGS name
    epscor   the Vermont EPSCoR Streams Project's visits (epscor.w3.uvm.edu; VT-7b90b337): single readings, with the hour
    globe    GLOBE's school readings at streams (api.globe.gov; US-2a67f935)
Not among them: Monitor My Watershed (US-0eb29b38), which refused the fifth file asked of it (429, 2026-12-30).
A logger's month is the mean of its daily means in July or August, from days with DAY_SHARE of the usual readings; a day whose readings are
all one number is a stuck thermometer's. One row a logger and month, or a reading. No person's name is in what is kept."""
import csv, gzip, io, json, os, re, statistics, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/stream_temp_more.csv.gz"
AGENT = "stream-map-research/0.1 (automated reader; academic)"
COLS = ["place", "lat", "lon", "year", "month", "mean_f", "days", "kind", "by", "show", "source", "date", "hour", "dam"]
CWMS = "https://cwms-data.usace.army.mil/cwms-data"
EPSCOR = "https://apps.epscor.w3.uvm.edu/web/streams/index_plain.php"
GLOBE = "https://api.globe.gov/search/v1/measurement/protocol/measureddate/lat/lon/"
FIRST = 1995                # tempsites.START_YEAR
DAY_SHARE = 0.75            # tempsites.DAY_SHARE
BAD = 4 | 8 | 16            # CWMS's quality marks: missing, questionable, rejected
STILL = re.compile(r"\b(seepage|forebay|penstock|intake|lake|pond|reservoir|pool|well)\b", re.I)          # no stream's water, by the place's own name
F = lambda c: c * 9 / 5 + 32


def ask(url, **kw):
    """One request, and a pause; stops the run where the server refuses."""
    import requests
    r = requests.request(kw.pop("method", "GET"), url, headers={"User-Agent": AGENT, **kw.pop("headers", {})}, timeout=300, **kw)
    if r.status_code in (401, 403, 429):
        sys.exit(f"{url}: refused ({r.status_code}); not asked again")
    time.sleep(1.5)
    return r


def kept(path, get):
    """The text in the folder, or get()'s, put there."""
    if not os.path.exists(path):
        t = get()
        with open(path + ".tmp", "w") as f:
            f.write(t)
        os.replace(path + ".tmp", path)
    with open(path) as f:
        return f.read()


def months(values):
    """Readings [(local datetime, C)] of one logger -> [(year, month, mean F, days)] for its Julys and Augusts."""
    day = {}
    for t, c in values:
        if t.month in (7, 8) and 0 < c <= 40:
            day.setdefault(t.date(), []).append(c)
    if not day:
        return []
    usual = statistics.median(len(v) for v in day.values())
    out = {}
    for d, v in day.items():
        if len(v) >= DAY_SHARE * usual and (len(v) < 4 or max(v) > min(v)):
            out.setdefault((d.year, d.month), []).append(sum(v) / len(v))
    return [(y, m, round(F(sum(v) / len(v)), 2), len(v)) for (y, m), v in sorted(out.items())]


# ---- the Corps' loggers ----
def cwms_name(loc):
    """A location's name: the USGS one its long name bears ("USGS 02011800 JACKSON RIVER BL ..."), else the Corps' own."""
    t = re.sub(r"^USGS\s*\d{6,}\s*", "", (loc.get("long-name") or "").strip())
    t = t if len(t) > 5 else (loc.get("public-name") or loc["name"])
    return re.sub(r"\s+", " ", t).strip(" ,").title().replace("Nr ", "near ").replace("Bl ", "below ").replace("Abv ", "above ")


def cwms_series(names):
    """A location's series of the water's temperature, the ones most likely to answer first: revised before raw, 15 minutes before hours;
    no forecasts, none at a depth (a lake's string of thermometers)."""
    k = []
    for n in names:
        p = n.split(".")
        if len(p) == 6 and p[1] in ("Temp-Water", "Temp-Water-TW") and p[2] in ("Inst", "Ave") and "FCST" not in p[5].upper():
            k.append(("RAW" in p[5].upper(), {"15Minutes": 0, "30Minutes": 1, "1Hour": 2}.get(p[3], 3), n))
    return [n for *_, n in sorted(k)]


def cwms_values(js, zone):
    """[(local datetime, C)] of an answer of the service, its missing, questionable and rejected readings left out"""
    import datetime as dt
    out = []
    for t, v, q in js.get("values") or []:
        if v is not None and not (int(q) & 0xFFFFFFFF) & BAD:
            out.append((dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=zone), v))
    return out


def cwms(raw, its):
    import datetime as dt, shapely
    head = {"Accept": "application/json;version=2"}

    def catalog(kind, off, **q):
        def get():
            out, page = [], None
            while True:
                r = ask(f"{CWMS}/catalog/{kind}", headers=head, params={"office": off, "page-size": 5000, **q, **({"page": page} if page else {})})
                if r.status_code == 404:
                    return "[]"
                r.raise_for_status()
                j = r.json()
                out += j.get("entries") or []
                page = j.get("next-page")
                if not page:
                    return json.dumps(out)
        return json.loads(kept(f"{raw}/{kind.lower()}_{off}.json", get))
    offices = json.loads(kept(f"{raw}/offices.json", lambda: ask(f"{CWMS}/offices", headers=head, params={"has-data": "true"}).text))
    offices = offices if isinstance(offices, list) else offices.get("offices", [])
    last = dt.date.today().year if dt.date.today().month >= 9 else dt.date.today().year - 1
    for off in sorted({o["name"] for o in offices}):
        ser = {}
        for e in catalog("TIMESERIES", off, like=r".*\.Temp-Water.*"):
            ser.setdefault(e["name"].split(".")[0], {})[e["name"]] = (e.get("extents") or [{}])[0]
        for loc in catalog("LOCATIONS", off) if ser else []:
            x, y, names = loc.get("longitude"), loc.get("latitude"), cwms_series(ser.get(loc["name"], {}))
            if not names or x is None or y is None or STILL.search(cwms_name(loc)) or loc.get("kind") == "PROJECT" and "-TW." not in names[0]:
                continue
            if not any(o.contains(shapely.Point(x, y)) for o in its.values()):
                continue
            zone, rows, dry = round(x / 15), [], 0
            for n in names[:4]:
                a, b = (int((ser[loc["name"]][n].get(k) or "0")[:4]) for k in ("earliest-time", "latest-time"))
                for yr in reversed(range(max(a, FIRST), min(b, last) + 1)):
                    js = json.loads(kept(f"{raw}/{off}_{re.sub(r'[^A-Za-z0-9]+', '_', n)}_{yr}.json", lambda: ask(f"{CWMS}/timeseries", headers=head, params={
                        "office": off, "name": n, "begin": f"{yr}-07-01T00:00:00Z", "end": f"{yr}-09-02T00:00:00Z", "unit": "SI", "page-size": 50000}).text))
                    v = cwms_values(js, zone)
                    rows += months(v)
                    dry = 0 if v else dry + 1
                    if dry >= 2 and not rows:           # (the catalog lists series whose values the service doesn't give out)
                        break
                if rows:
                    break
            for yr, m, f, d in sorted(rows):
                yield dict(place=f"{cwms_name(loc)} (CWMS {off} {loc['name']})", lat=round(y, 6), lon=round(x, 6), year=yr, month=m, mean_f=f, days=d, kind="logger",
                           by="U.S. Army Corps of Engineers", show="yes", source=CWMS, dam="yes" if re.search(r"\b(dam|tailwater)\b", cwms_name(loc), re.I) else "")


# ---- single readings ----
def cells(page):
    """[[cell, ...], ...] of a page's table rows (they leave their closing tags out)"""
    import html
    return [[html.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ").strip() for x in re.findall(r"<t[dh][^>]*>(.*?)(?=<t[dh]|$)", r, re.S | re.I)]
            for r in re.findall(r"<tr[^>]*>(.*?)(?=<tr|</table)", page, re.S | re.I)]


def reading(place, lat, lon, c, when, **kw):
    """One row for a July-August reading by day ("2010-07-15 10:20"), None for any other. An hour before 7 in a crew's sheet is the afternoon's
    ("03:30" for half past three) or no hour at all ("00:00"): the hour is left empty, which the fit takes as a day's reading of unknown hour."""
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)[T ](\d\d):", when)
    if not m or m.group(2) not in ("07", "08") or int(m.group(1)) < FIRST or not 1 < c <= 35:
        return None
    h = int(m.group(4))
    return dict(place=place, lat=lat, lon=lon, year=int(m.group(1)), month=int(m.group(2)), mean_f=round(F(c), 2), days=1, kind="reading",
                date="-".join(m.group(1, 2, 3)), hour=h if 7 <= h <= 18 else "", **kw)


def epscor(raw, its):
    import shapely
    form = kept(f"{raw}/page.html", lambda: ask(EPSCOR, params=dict(Content="pages/download_data.inc")).text)
    ids = re.findall(r"<option value='(\d+)'>", form)

    def report(kind, some, name):
        return kept(f"{raw}/{name}.html", lambda: ask(EPSCOR, method="POST", params=dict(Content="pages/download_data.inc"), data=[("Streams_Site_ID_No[]", i) for i in some] + [
            ("datatypeSelected", kind), ("Start_Date", "2006-01-01"), ("End_Date", time.strftime("%Y-12-31")), ("submit", "Generate Report")]).text)
    at = {r[0]: r for r in cells(report("SiteInfoData2", ids, "sites")) if len(r) == 7 and r[0] != "Site Code"}
    for i in range(0, len(ids), 40):
        for r in cells(report("WaterQuality", ids[i:i + 40], f"WaterQuality_{i}")):
            s = at.get(r[0]) if len(r) == 19 else None
            try:
                y, x, c = float(s[4]), float(s[5]), float(r[11])
            except (TypeError, ValueError):
                continue
            if any(o.contains(shapely.Point(x, y)) for o in its.values()):
                yield reading(f"{s[2]} at {s[3]} ({r[0]})", y, x, c, r[4], by="Vermont EPSCoR Streams Project", show="yes", source="https://epscor.w3.uvm.edu")


def globe(raw, its):
    import shapely
    for m, o in its.items():
        w, s, e, n = o.bounds
        js = json.loads(kept(f"{raw}/{m}.json", lambda: ask(GLOBE, params=dict(protocols="water_temperatures", startdate=f"{FIRST}-01-01", enddate=time.strftime("%Y-12-31"),
                                                            minlat=s, maxlat=n, minlon=w, maxlon=e, geojson="TRUE", sample="FALSE")).text))
        for f in js.get("features") or []:
            p, g = f["properties"], f.get("geometry")
            name = p["siteName"]
            # (a site called by the school's place alone, or by its number, is the school's; a dock, a pond or a lake is no stream)
            if not g or STILL.search(name) or re.match(r"school location", name, re.I) or p.get("watertemperaturesWaterBodyState") in ("dry", "frozen"):
                continue
            x, y = g["coordinates"][:2]
            try:
                c = float(p["watertemperaturesWaterTempC"])
            except (TypeError, ValueError):
                continue
            if o.contains(shapely.Point(x, y)):
                yield reading(f"{name.split(':SWS')[0]} (GLOBE {p['siteId']})", y, x, c, p["watertemperaturesMeasuredAt"], by="GLOBE Program", show="yes", source="https://www.globe.gov")


SOURCES = {"cwms": cwms, "epscor": epscor, "globe": globe}
WHOSE = {"cwms": "U.S. Army Corps of Engineers", "epscor": "Vermont EPSCoR Streams Project", "globe": "GLOBE Program"}


def whose(row):
    return next((k for k, v in WHOSE.items() if row["by"] == v), None)


def main(folder, names, maps=None):
    sys.path[:0] = [f"{ROOT}/audit/scripts", f"{ROOT}/scripts"]
    import coverage_matrix as cm
    cm.new_areas()
    its = cm.outlines(maps or list(cm.NAMES))
    have = []
    if os.path.exists(OUT):
        with gzip.open(OUT, "rt", newline="") as f:
            have = list(csv.DictReader(f))
    rows = []
    for k, read in SOURCES.items():
        if k in names:
            os.makedirs(f"{folder}/{k}", exist_ok=True)
            seen, t = set(), []
            for r in read(f"{folder}/{k}", its):
                key = r and (r["place"], r["year"], r["month"], r.get("date"), r.get("hour"))
                if r and key not in seen:
                    seen.add(key)
                    t.append({c: r.get(c, "") for c in COLS})
        else:
            t = [r for r in have if whose(r) == k]
        rows += t
        print(f"{k}: {len(t):,} rows at {len({r['place'] for r in t}):,} places{'' if k in names else ' (as they were)'}")
    b = io.StringIO()
    w = csv.DictWriter(b, COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    with open(OUT + ".tmp", "wb") as f:
        f.write(gzip.compress(b.getvalue().encode(), mtime=0))
    os.replace(OUT + ".tmp", OUT)
    print(f"{len(rows):,} rows -> {OUT}")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--maps=")]
    only = [x[7:].split(",") for x in sys.argv[1:] if x.startswith("--maps=")]
    if not a or set(a[1:]) - set(SOURCES):
        sys.exit(__doc__)
    main(a[0], a[1:] or list(SOURCES), only[0] if only else None)
