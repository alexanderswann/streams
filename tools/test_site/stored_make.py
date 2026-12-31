"""Make stored_answers.json (stored.py) from numbers this project already holds; it asks no service.
    python stored_make.py <the maps' output folder> <a data/raw folder> <Open-Meteo's past days, a file per map> <map> ...
flow, level: each gauge's reading in the maps' own data (LBL.gauge_list, from the build); its usual by the daily record's percentiles for that date;
a thermometer's: its usual daily high for the date (today_data.js), as no reading is held; weather: 17 real days of the first map's points."""
import csv
import glob
import gzip
import json
import os
import sys

out, raw, wx, *maps = sys.argv[1:]


def first(path, key=None):
    s = open(path, encoding="utf-8").read()
    i = s.index("{") if key is None else s.index(f'"{key}":') + len(key) + 3
    return json.JSONDecoder().raw_decode(s, i)[0]


G, nws, times = {}, {}, []
for m in maps:
    L = first(f"{out}/{m}/map3d_data.js", "gauge_list")
    for r in L:
        lv = (r[9] if len(r) > 9 else None) or {}
        if lv.get("k") == "nws":
            nws[lv["l"]] = r[10]
        elif r[0][0].isdigit():
            g = G.setdefault(r[0], {})
            if r[4] is not None:
                g["q"] = r[4]
                times.append(r[5])
            if len(r) > 10 and r[10] is not None:
                g["h"] = r[10]
    day = max(times)[5:10]
    h = 2 * (int(day[:2]) - 1) + (int(day[3:]) > 15)
    if os.path.exists(f"{out}/{m}/today_data.js"):
        for s, _y, _x, _r, u in first(f"{out}/{m}/today_data.js")["w"]:
            G.setdefault(s, {})["w"] = round((u[h] - 32) / 1.8, 1)
    rec = {}
    with gzip.open(f"{raw}/{m}/_shared/flow/gauges_daily.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["date"][5:10] == day and r["cfs"]:
                rec.setdefault(r["site_no"], []).append(float(r["cfs"]))
    for s, v in rec.items():
        if s in G and len(v) >= 5:
            v.sort()
            G[s]["p"] = [round(v[round(p * (len(v) - 1))], 2) for p in (.1, .25, .5, .75, .9)]
W = json.load(gzip.open(sorted(glob.glob(f"{wx}/{maps[0]}*past.json.gz"))[0]))
P = [{k: v[-17:] for k, v in p["daily"].items() if k != "time"} for p in W]
D = W[0]["daily"]["time"][-17:]
got = {"about": f"flow and level: USGS and the Weather Service, as the maps' build read them, {min(t for t in times if t[:7] == max(times)[:7])} to {max(times)} (older where a gauge "
                f"had stopped); usual flow: USGS's daily record; water temperature: the thermometers' usual for the date, no reading; weather: Open-Meteo (CC BY 4.0), {D[0]} to {D[-1]}",
       "gauges": {s: g for s, g in sorted(G.items()) if g}, "nws": nws, "cwms": 1000.0, "weather": {"n": 17, "points": P}}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stored_answers.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(got, separators=(",", ":")).replace('},"', '},\n"') + "\n")
print(got["about"])
print(len(got["gauges"]), "gauges:", {k: sum(k in g for g in got["gauges"].values()) for k in "qhwp"}, len(nws), "of the Weather Service;", len(P), "weather points")
