#!/usr/bin/env python3
"""What the popup's calendar says of the hatches on one reach: every insect with its half-months, whether the card names it
then or leaves it off, its tick and its words, worked out by the page's own script (scripts/map_calendar.js, run by the
Mac's JavaScriptCore) from a built map's own files.

  .venv/bin/python tools/hatch_card.py MAP REACH [--maps DIR] [--cal FILE] [--json]

REACH: a reach id (box:s123; output/<map>/streams_drawn.gpkg), "lat,lon" (the nearest drawn reach), or a creek's name (its
reach with the most water). --maps: the folder of built maps (default: this checkout's output/); --cal: other tables than the
map's calendar.json. reaches() and run() serve checks over many reaches."""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
SCRIPT = os.path.join(HERE, "..", "scripts", "map_calendar.js")
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
KEEP = ("n", "k", "d", "a", "gr", "el", "x", "y", "fx", "cz", "sp", "spn", "dr", "ss", "fs", "g", "sid")


def reaches(folder):
    """The drawn reaches as the pages have them (map3d_data.js, both layers), each with its id (sid: the reach of
    streams_drawn.gpkg its middle, x and y, lies on; the pieces a lake shore cuts share one)."""
    s = open(f"{folder}/map3d_data.js").read()
    d, _ = json.JSONDecoder().raw_decode(s[s.index("{"):])
    out = [{k: f["properties"][k] for k in KEEP if f["properties"].get(k) is not None}
           for lay in ("streams", "streams_lake") for f in d[lay]["features"]]
    p = f"{folder}/streams_drawn.gpkg"
    if os.path.exists(p):
        import geopandas as gpd
        g = gpd.read_file(p)
        g = g.to_crs(g.estimate_utm_crs())
        pt = gpd.GeoDataFrame(geometry=gpd.points_from_xy([r["x"] for r in out], [r["y"] for r in out]), crs=4326).to_crs(g.crs)
        j = gpd.sjoin_nearest(pt, g, how="left", max_distance=60.0, distance_col="far").sort_values("far")
        sid = j[~j.index.duplicated()].sid
        for i, r in enumerate(out):
            r["sid"] = sid.get(i) if isinstance(sid.get(i), str) else None
    return out


def run(rows, cal, script=SCRIPT, half=range(24)):
    """[{off, h: {half-month: {water, show, on}}} per reach]: show: the hatches the card names, on: all those on, each as
    fly() gives them; rows: reaches(), cal: the map's calendar.json."""
    with tempfile.TemporaryDirectory() as t:
        json.dump(dict(cal=cal), open(f"{t}/lbl.json", "w"))
        json.dump(rows, open(f"{t}/rows.json", "w"))
        open(f"{t}/run.js", "w").write(f"""
            var window = globalThis; window.LBL = JSON.parse(read({json.dumps(t + '/lbl.json')})); load({json.dumps(os.path.abspath(script))});
            const H = {json.dumps(list(half))};
            for (const p of JSON.parse(read({json.dumps(t + '/rows.json')}))) {{
              const cal = troutCal.calendar(p);
              if (!cal) {{ print("null"); continue; }}
              const o = {{off: {{}}, h: {{}}}};
              for (const h of H) {{ const f = troutCal.fly(p, h); if (!f) break;
                Object.assign(o.off, f.off); o.h[h] = {{water: Math.round((cal[h].T * 9 / 5 + 32) * 10) / 10, show: f.show, on: f.hatch, words: f.words || ""}}; }}
              print(JSON.stringify(o)); }}""")
        r = subprocess.run([JSC, f"{t}/run.js"], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stdout[-2000:] + r.stderr[-2000:])
        return [json.loads(x) for x in r.stdout.splitlines()]


def when(hs):
    """Half-months in words: "May 16 - Jun 15" (over the new year too)."""
    out, hs = [], sorted(hs)
    if len(hs) == 24:
        return "all year"
    k = next((i for i, h in enumerate(hs) if (h - 1) % 24 not in hs), 0)
    for h in hs[k:] + hs[:k]:
        if out and (out[-1][1] + 1) % 24 == h:
            out[-1][1] = h
        else:
            out.append([h, h])
    last = lambda h: [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][h // 2] if h % 2 else 15
    return ", ".join(f"{MON[a // 2]} {16 if a % 2 else 1} - {MON[b // 2]} {last(b)}" for a, b in out)


def pick(rows, reach):
    """The reach an id, "lat,lon" or a name means."""
    for r in rows:
        if r.get("sid") == reach:
            return r
    try:
        la, lo = (float(v) for v in reach.split(","))
        return min(rows, key=lambda r: (r["y"] - la) ** 2 + ((r["x"] - lo) * 0.77) ** 2)
    except ValueError:
        named = [r for r in rows if str(r.get("n", "")).lower() == reach.lower()]
        if not named:
            raise SystemExit(f"no reach {reach!r}")
        return max(named, key=lambda r: r.get("a") or 0)


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("map"), a.add_argument("reach"), a.add_argument("--maps", default=os.path.join(HERE, "..", "output"))
    a.add_argument("--cal"), a.add_argument("--json", action="store_true"), a.add_argument("--script", default=SCRIPT)
    a = a.parse_args()
    folder = f"{a.maps}/{a.map}"
    p = pick(reaches(folder), a.reach)
    cal = json.load(open(a.cal or f"{folder}/calendar.json"))
    o = run([p], cal, a.script)[0]
    if a.json:
        print(json.dumps(dict(reach=p, **(o or {}))))
        return
    print(f"{p.get('n') or 'unnamed'} ({p.get('sid')}), {p['y']}, {p['x']}: {p['a'] / 2.58999:.1f} sq mi, slope {p.get('gr')}%, "
          f"{'tailwater, ' if ' w' in ' ' + ' '.join(p['fx'].split()[8:]) else ''}{p.get('dr', '')}")
    if o is None:
        print("no calendar on this reach")
        return
    print("water, F: " + " ".join(f"{MON[h // 2] if h % 2 == 0 else ''}{o['h'][str(h)]['water']:.0f}" for h in range(24)))
    by = {}
    for h in range(24):
        v = o["h"][str(h)]
        for x in v["on"]:
            e = by.setdefault((x["name"], x["sz"]), dict(shown=[], left=[], x=x, tb={}))
            e["shown" if any(y["k"] == x["k"] and y["name"] == x["name"] for y in v["show"]) else "left"].append(h)
            e["tb"].setdefault(x["tb"], []).append(h)
    how = dict(a="charts of the region and water", w="water", i="water and dated records", p="pupae in samples", c="the river's chart")
    for (n, sz), e in sorted(by.items(), key=lambda kv: min(kv[1]["shown"] + kv[1]["left"])):
        print(f"{n} {sz}: shown {when(e['shown']) or 'never'}" + (f"; on but left off {when(e['left'])}" if e["left"] else "")
              + (f" | ✓ {e['x']['smp']}" if e["x"].get("smp") else " | no tick")
              + " | timed by " + ", ".join(f"{how.get(k, k)} ({when(v)})" if len(e["tb"]) > 1 else how.get(k, k) for k, v in e["tb"].items()))
    for w in dict.fromkeys(v["words"] for v in o["h"].values() if v.get("words")):
        print("the card: " + w)
    if o["off"]:
        print("not here: " + "; ".join(f"{k} ({v})" for k, v in o["off"].items()))


if __name__ == "__main__":
    main()
