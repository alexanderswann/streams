"""Stream flow measured by the states' and other agencies' own crews at the stream stations on the maps: handflow.py takes USGS's places
from USGS, these from here (states()).

    python tools/stateflows.py <folder> [<source> ...]      the sources' answers go into the folder, what it lacks of them (one request at a
                                             time), and from them their rows in data/state_flows.csv.gz: place, map, name, lat, lon, date,
                                             cfs, how (measured, calculated, estimated), source, drainage_sqmi, off_m (how far the station
                                             may be off its point; blank: it was read off a map or a GPS). A source not named keeps the rows
                                             it has. Run by hand, once a year, and then tools/stateflow_programs.py
Sources (all of them where none is named):
    portal   the Water Quality Portal, characteristic Flow, providers STORET (inventory row US-585ce187)
    owrd     Oregon's hydrographers' measurements at places without a gauge, since 1904 (OR-440b4140); a point is the middle of a sixteenth
             of a section, a quarter mile square
    blm_or   the Bureau of Land Management's in Oregon and Washington (the row blm_or_discharge of scripts/permanence_sets.csv)
    ceden    California's survey crews' (CEDEN: the Analyte Discharge of its habitat and chemistry results on data.ca.gov; CA-c89bea0f, CA-f11e7265)
Checked against USGS's places and the cards by audit/scripts/state_flows.py. No person's name is in what is kept.
"""
import csv, gzip, io, os, re, sys, time, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/state_flows.csv.gz"
PORTAL = "https://www.waterqualitydata.us/data/{}/search"
AGENT = "stream-map-research/0.1 (automated reader; academic)"
KINDS = "Flow;Stream flow;Stream flow, instantaneous;Flow rate;Flow rate, instantaneous;Discharge, River/Stream;Discharge (stage unknown);Base flow discharge"
BATCH = 25                  # stations a request: a map's whole box at once has the portal hang up
COLS = ["place", "map", "name", "lat", "lon", "date", "cfs", "how", "source", "drainage_sqmi", "off_m"]
CFS = {"cfs": 1, "ft3/s": 1, "ft3/sec": 1, "m3/s": 35.3147, "m3/sec": 35.3147, "l/s": .0353147, "l/sec": .0353147, "l/day": .0353147 / 86400,
       "gal/min": .00222801, "gpm": .00222801, "mgd": 1.547229}
SQMI = {"sq mi": 1, "mi2": 1, "sq km": .386102, "km2": .386102, "acres": 1 / 640, "acre": 1 / 640, "ha": .00386102, "hectares": .00386102}


def flow(value, unit):
    """A result in cubic feet a second; None for one that is no number, or whose unit is not known."""
    k = CFS.get(str(unit).strip().lower())
    try:
        v = float(str(value).replace(",", ""))
    except ValueError:
        return None
    return None if k is None or not 0 <= v * k < 1e6 else v * k


def table(stations, results, area):
    """The rows of COLS from the portal's stations and results of one map, one a place, day, flow and maker."""
    at, out = {s["MonitoringLocationIdentifier"]: s for s in stations}, {}
    for r in results:
        s, q = at.get(r["MonitoringLocationIdentifier"]), flow(r["ResultMeasureValue"], r["ResultMeasure/MeasureUnitCode"])
        # (a month's or a record's median, least or most is no day's flow; a day's mean is)
        if s is None or q is None or r["StatisticalBaseCode"] not in ("", "Mean") or r["ResultTimeBasisText"] not in ("", "1 Day"):
            continue
        a = flow_area(s)
        how = {"Actual": "measured", "Calculated": "calculated", "Estimated": "estimated"}.get(r["ResultValueTypeName"], "")
        k = (r["MonitoringLocationIdentifier"], r["ActivityStartDate"])
        out.setdefault(k, []).append([k[0], area, s["MonitoringLocationName"], round(float(s["LatitudeMeasure"]), 5), round(float(s["LongitudeMeasure"]), 5), k[1],
                                      float(f"{q:.4g}"), how, s["OrganizationFormalName"], a, ""])
    yield from one_a_day(out)


def one_a_day(out):
    """out: (place, date) -> its rows; the same day twice (by the hour, or the same visit in two units): its middle"""
    for v in out.values():
        v.sort(key=lambda x: x[6])
        yield v[len(v) // 2]


def flow_area(s):
    try:
        a = float(s["DrainageAreaMeasure/MeasureValue"]) * SQMI[s["DrainageAreaMeasure/MeasureUnitCode"].strip().lower()]
        return round(a, 3) if a > 0 else ""
    except (ValueError, KeyError, AttributeError, TypeError):
        return ""


def ask(what, **q):
    import requests
    r = requests.get(PORTAL.format(what), params=dict(q, characteristicName=KINDS, mimeType="csv"), headers={"User-Agent": AGENT}, timeout=300)
    r.raise_for_status()
    time.sleep(2)
    return r.content


def kept(path, get):
    """The answer in the folder, or get()'s, put there."""
    import json
    if not os.path.exists(path):
        x = get()
        with open(path + ".tmp", "w") as f:
            json.dump(x, f)
        os.replace(path + ".tmp", path)
    with open(path) as f:
        return json.load(f)


def asked(url, **q):
    import requests
    r = requests.get(url, params=q, headers={"User-Agent": AGENT}, timeout=300)
    r.raise_for_status()
    time.sleep(2)
    r = r.json()
    if "error" in r:
        raise RuntimeError(f"{url}: {r['error']}")
    return r


def features(url, fields, box):
    """A map service's rows in the box, each once (its pages overlap where it cuts them short), with x and y."""
    import json
    out, n = {}, 0
    while True:
        r = asked(url + "/query", where="1=1", geometry=json.dumps(dict(zip(("xmin", "ymin", "xmax", "ymax"), box))), geometryType="esriGeometryEnvelope", inSR=4326,
                  outSR=4326, spatialRel="esriSpatialRelIntersects", outFields="OBJECTID," + fields, returnGeometry="true", orderByFields="OBJECTID",
                  resultOffset=n, resultRecordCount=1000, f="json")
        for x in r["features"]:
            if x.get("geometry"):
                out[x["attributes"]["OBJECTID"]] = dict(x["attributes"], x=x["geometry"]["x"], y=x["geometry"]["y"])
        n += len(r["features"])
        if not r["features"] or not r.get("exceededTransferLimit"):
            return list(out.values())


def at_a_point(x, y):
    return f"{y:.5f}_{abs(x):.5f}"


def owrd(rows):
    """Oregon's: rows of COLS without the map. A canal's or a pump's isn't a creek's; a point is good to half a quarter mile's diagonal."""
    for r in rows:
        name, q = (r["source"] or "").strip(), flow(r["discharge"], "cfs")
        if q is None or not name or r["source_type"] in ("CANAL", "DIVERSION") or not r["measure_date_string"]:
            continue
        k = re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")
        yield [f"OWRD-{k}_{at_a_point(r['x'], r['y'])}", name, r["y"], r["x"], r["measure_date_string"][:10], q, "measured", "Oregon Water Resources Department",
               flow_area({"DrainageAreaMeasure/MeasureValue": r["drain_area"], "DrainageAreaMeasure/MeasureUnitCode": "sq mi"}), 285 if r["qtr40"] else 570 if r["qtr160"] else 1140]


def blm_or(rows):
    import datetime
    for r in rows:
        q = flow(r["DISCHARGE_CFS"], "cfs")
        if q is None or not r["SAMPLE_DT"]:
            continue
        day = datetime.datetime.fromtimestamp(r["SAMPLE_DT"] / 1000, datetime.timezone.utc).strftime("%Y-%m-%d")
        yield [f"BLM_OR-{r['SAMPLE_ID']}", (r["SAMPLE_GRP"] or "").strip(), r["y"], r["x"], day, q, "estimated" if "estimate" in (r["DI_METH"] or "").lower() else "measured",
               "Bureau of Land Management (Oregon and Washington)", "", ""]


CEDEN_KEEP = ("Program", "StationName", "StationCode", "SampleDate", "LocationCode", "MethodName", "Unit", "Result", "ResultQualCode", "QACode", "ComplianceCode", "SampleAgency",
              "Latitude", "Longitude", "DataQuality")


def ceden(rows):
    """California's: a program is the crew's agency. A visit with several values is one measured cell by cell, which don't say their sum."""
    visits = {}
    for r in rows:
        visits.setdefault((r["StationCode"], r["SampleDate"][:10]), []).append(r)
    for (station, day), v in visits.items():
        r = v[0]
        q = flow(r["Result"], r["Unit"])
        try:
            y, x = float(r["Latitude"]), float(r["Longitude"])
        except (TypeError, ValueError):
            continue
        if len(v) > 1 or q is None or r["DataQuality"] == "Reject record" or r["ComplianceCode"] == "Rej":
            continue
        who = re.sub(r"[^A-Za-z0-9]+", "_", r["SampleAgency"] or "unknown")
        flags = set(re.split(r"[ ,]+", f"{r['QACode']} {r['ResultQualCode']}"))
        yield [f"CEDEN_{who}-{station}", (r["StationName"] or "").strip(), y, x, day, q, "estimated" if flags & {"J", "JF"} else "measured",
               f"California's {r['Program'].strip()}", "", ""]


def ceden_rows(raw):
    import json
    api, out = "https://data.ca.gov/api/3/action/", []
    for p in ("surface-water-habitat-results", "surface-water-chemistry-results"):
        for r in kept(f"{raw}/{p}.json", lambda: asked(api + "package_show", id=p)["result"]["resources"]):
            if r["format"] != "CSV" or not r.get("datastore_active"):
                continue
            def get():
                t = []
                while True:
                    x = asked(api + "datastore_search", resource_id=r["id"], limit=5000, offset=len(t), filters=json.dumps({"Analyte": "Discharge"}))["result"]
                    t += [{k: v.get(k) for k in CEDEN_KEEP} for v in x["records"]]
                    if not x["records"] or len(t) >= x["total"]:
                        return t
            out += kept(f"{raw}/{r['id']}.json", get)
    return out


def portal(on, raw):
    import shapely
    for m in on:
        p = f"{raw}/{m}_stations.csv"
        if not os.path.exists(p):
            b = ask("Station", bBox=",".join(f"{x:.4f}" for x in on[m].bounds), siteType="Stream", providers="STORET")
            open(p, "wb").write(b)
        with open(p, encoding="utf-8", errors="replace") as f:
            S = [s for s in csv.DictReader(f) if shapely.contains_xy(on[m], float(s["LongitudeMeasure"]), float(s["LatitudeMeasure"]))]
        R = []
        for i in range(0, len(S), BATCH):
            z = f"{raw}/{m}_{i}.zip"
            if not os.path.exists(z):
                b = ask("Result", siteid=";".join(s["MonitoringLocationIdentifier"] for s in S[i:i + BATCH]), dataProfile="narrowResult", zip="yes")
                open(z, "wb").write(b)
            with zipfile.ZipFile(z) as q:
                for n in q.namelist():
                    R += list(csv.DictReader(io.TextIOWrapper(q.open(n), encoding="utf-8", errors="replace")))
        t = sorted(table(S, R, m), key=lambda x: (x[0], x[5]))
        print(f"{m}: {len(S)} stations, {len(R):,} results, {len(t):,} days at {len({x[0] for x in t})} places")
        yield from t


OWRD = "https://gis.wrd.state.or.us/server/rest/services/dynamic/Surface_Water_Misc_Measurements_WGS84/FeatureServer/2"
OWRD_FIELDS = "source,source_type,drain_area,discharge,qtr40,qtr160,measure_date_string"
BLM_OR = "https://services1.arcgis.com/KbxwQRRfWyEYLgp4/arcgis/rest/services/BLM_OR_Water_Quality_and_Quantity_Stream_Discharge_Sample_Publication_Point_Hub/FeatureServer/1"
BLM_FIELDS = "SAMPLE_ID,SAMPLE_GRP,SAMPLE_DT,DISCHARGE_CFS,DI_METH"
SOURCES = {"portal": None, "owrd": ("OWRD-", ("OR",)), "blm_or": ("BLM_OR-", ("OR", "WA")), "ceden": ("CEDEN_", ("CA",))}


def source_of(place):
    return next((k for k, v in SOURCES.items() if v and str(place).startswith(v[0])), "portal")


def on_maps(rows, on):
    """The rows of owrd(), blm_or(), ceden() on a map, with its name; a station on two maps stands under the first."""
    import shapely
    out, which = {}, {}
    for place, name, y, x, day, q, how, who, sqmi, off in rows:
        if (x, y) not in which:
            which[x, y] = next((m for m in on if shapely.contains_xy(on[m], x, y)), None)
        if which[x, y]:
            out.setdefault((place, day), []).append([place, which[x, y], name, round(y, 5), round(x, 5), day, float(f"{q:.4g}"), how, who, sqmi, off])
    return sorted(one_a_day(out), key=lambda r: (r[1], r[0], r[5]))


def main(folder, names):
    sys.path[:0] = [f"{ROOT}/audit/scripts", f"{ROOT}/scripts"]
    import coverage_matrix as cm, derive
    cm.new_areas()
    on = cm.outlines(list(cm.NAMES))
    states = {m: set(derive.states(on[m])[0]) for m in on}
    have = []
    if os.path.exists(OUT):
        with gzip.open(OUT, "rt", newline="") as f:
            have = [[r.get(c) or "" for c in COLS] for r in csv.DictReader(f)]
    rows = []
    for k in SOURCES:
        if k not in names:
            t = [r for r in have if source_of(r[0]) == k]
        else:
            raw = f"{folder}/{k}"
            os.makedirs(raw, exist_ok=True)
            its = {m: o for m, o in on.items() if not SOURCES[k] or states[m] & set(SOURCES[k][1])}
            if k == "portal":
                t = list(portal(its, raw))
            elif k == "ceden":
                t = on_maps(ceden(ceden_rows(raw)), its)
            else:
                url, fields, read = (OWRD, OWRD_FIELDS, owrd) if k == "owrd" else (BLM_OR, BLM_FIELDS, blm_or)
                t = on_maps((x for m, o in its.items() for x in read(kept(f"{raw}/{m}.json", lambda: features(url, fields, o.bounds)))), its)
        rows += t
        print(f"{k}: {len(t):,} days at {len({r[0] for r in t}):,} places{'' if k in names else ' (as they were)'}")
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(COLS)
    w.writerows(rows)
    with open(OUT + ".tmp", "wb") as f:
        f.write(gzip.compress(b.getvalue().encode(), mtime=0))
    os.replace(OUT + ".tmp", OUT)
    print(f"{len(rows):,} days -> {OUT}")


if __name__ == "__main__":
    if len(sys.argv) < 2 or set(sys.argv[2:]) - set(SOURCES):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:] or list(SOURCES))
