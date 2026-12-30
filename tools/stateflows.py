"""Stream flow measured by the states' and other agencies' own crews (Water Quality Portal, characteristic Flow, providers STORET;
inventory row US-585ce187), at the stream stations on the maps: handflow.py reads USGS's alone.

    python tools/stateflows.py <folder>      the portal's answers go into the folder, what it lacks of them (one request at a time), and
                                             from them data/state_flows.csv.gz: place, map, name, lat, lon, date, cfs, how (measured,
                                             calculated, estimated), source, drainage_sqmi. Run by hand, once a year
Checked against USGS's places and the cards by audit/scripts/state_flows.py. No person's name is in what the portal gives here.
"""
import csv, gzip, io, os, re, sys, time, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/state_flows.csv.gz"
PORTAL = "https://www.waterqualitydata.us/data/{}/search"
AGENT = "stream-map-research/0.1 (automated reader; academic)"
KINDS = "Flow;Stream flow;Stream flow, instantaneous;Flow rate;Flow rate, instantaneous;Discharge, River/Stream;Discharge (stage unknown);Base flow discharge"
BATCH = 25                  # stations a request: a map's whole box at once has the portal hang up
COLS = ["place", "map", "name", "lat", "lon", "date", "cfs", "how", "source", "drainage_sqmi"]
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
                                      float(f"{q:.4g}"), how, s["OrganizationFormalName"], a])
    for v in out.values():                       # (the same day twice: by the hour, or the same visit in two units: its middle)
        v.sort(key=lambda x: x[6])
        yield v[len(v) // 2]


def flow_area(s):
    try:
        a = float(s["DrainageAreaMeasure/MeasureValue"]) * SQMI[s["DrainageAreaMeasure/MeasureUnitCode"].strip().lower()]
        return round(a, 3) if a > 0 else ""
    except (ValueError, KeyError, AttributeError):
        return ""


def ask(what, **q):
    import requests
    r = requests.get(PORTAL.format(what), params=dict(q, characteristicName=KINDS, mimeType="csv"), headers={"User-Agent": AGENT}, timeout=300)
    r.raise_for_status()
    time.sleep(2)
    return r.content


def main(folder):
    sys.path[:0] = [f"{ROOT}/audit/scripts"]
    import coverage_matrix as cm, shapely
    cm.new_areas()
    raw = f"{folder}/portal"
    os.makedirs(raw, exist_ok=True)
    maps, rows = list(cm.NAMES), []
    on = cm.outlines(maps)
    for m in maps:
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
        rows += t
        print(f"{m}: {len(S)} stations, {len(R):,} results, {len(t):,} days at {len({x[0] for x in t})} places")
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(COLS)
    w.writerows(rows)
    with open(OUT + ".tmp", "wb") as f:
        f.write(gzip.compress(b.getvalue().encode(), mtime=0))
    os.replace(OUT + ".tmp", OUT)
    print(f"{len(rows):,} days -> {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
