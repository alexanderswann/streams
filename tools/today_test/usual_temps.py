"""Makes data/today/<area>.json, which gives a map its "Today" choice (scripts/todaylive.py): the usual daily high of the
water at the map's USGS thermometers and the usual air temperature at a coarse grid of points, both by half-month.

    python usual_temps.py <area> <its map3d_core.js> [out file, default data/today/<area>.json]

USGS: one request a thermometer and one per 40 gauges, without a key (1,000 an hour an address). Open-Meteo: four points a
minute (its free archive counts by days asked), so about five minutes for 20 points. No key, no name, no place but the
map's own grid goes out."""
import datetime as dt, json, math, os, sys, time, urllib.error, urllib.parse, urllib.request
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import todaylive

area, core = sys.argv[1:3]
out = sys.argv[3] if len(sys.argv) > 3 else f"{ROOT}/data/today/{area}.json"
s = open(core).read()
glist = json.JSONDecoder().raw_decode(s, s.index("{"))[0]["lbl"]["gauge_list"]
lat, lon = [g[2] for g in glist], [g[3] for g in glist]


def ask(url, params, tries=4):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1:
                raise
            wait = min(3600, int((getattr(e, "headers", None) or {}).get("Retry-After") or 60)) + 1       # (a used-up limit says how long)
            print(f"  {e}: again in {wait} s", flush=True)
            time.sleep(wait)


get = lambda what, p: ask(f"https://api.waterdata.usgs.gov/ogcapi/v0/collections/{what}/items", dict(f="json", skipGeometry="true", limit=10000, **p))["features"]
water = todaylive.temps([str(g[0]) for g in glist if str(g[0]).isdigit()], get)
print(f"{len(water)} thermometers with a usual", flush=True)
grid = lambda a, b, d: np.linspace(a, b, max(2, min(5, int(math.ceil((b - a) / d)) + 1)))
pts = [(round(a, 2), round(b, 2)) for a in grid(min(lat), max(lat), .7) for b in grid(min(lon), max(lon), .8)]
end = dt.date.today() - dt.timedelta(days=8)
mid = [dt.date(2027, h // 2 + 1, 23 if h % 2 else 8).timetuple().tm_yday for h in range(24)]
air = []
for i in range(0, len(pts), 4):
    p = pts[i:i + 4]
    r = ask("https://archive-api.open-meteo.com/v1/archive", dict(latitude=",".join(str(a) for a, _ in p), longitude=",".join(str(b) for _, b in p), start_date=str(end.replace(year=end.year - 4, day=1)),
                                                                 end_date=str(end), daily="temperature_2m_mean", temperature_unit="fahrenheit", timezone="auto"))
    for (a, b), v in zip(p, r if isinstance(r, list) else [r]):
        doy = pd.DatetimeIndex(v["daily"]["time"]).dayofyear.values
        t = np.array([np.nan if x is None else x for x in v["daily"]["temperature_2m_mean"]], float)
        air.append([a, b, [round(float(np.nanmean(t[np.abs((doy - m + 182) % 365 - 182) <= todaylive.WIN])), 1) for m in mid]])
    print(f"{len(air)} of {len(pts)} weather points", flush=True)
    if i + 4 < len(pts):
        time.sleep(61)
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
about = (f"usual daily high of the water (deg F, USGS thermometers, 2018-{end.year}) and usual daily mean of the air (deg F, Open-Meteo ERA5 archive, "
         f"{end.year - 4}-{end.year}, CC BY 4.0), by half-month: todaylive.py")
json.dump({"about": about, "water": water, "air": air}, open(out, "w"), separators=(",", ":"))
print(out)
