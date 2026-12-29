"""The "Today" choice of the fish score colours: today's score = the fish score x how the creek fishes today (the user,
2026-12-28: "i want one that its more live, like using live stream gauge data to judge water levels and water temperature
data to estimate the current fish score, like our calendar but live"; "historic water level in relation to its self is
super important along with temperature"). Prototype, one map first. The fish score itself and the calendar don't change.

today_data.js, beside the pages, is what the page needs for it and loads only when "Today" is picked (map_today.js does
the sum, in the visitor's own browser, from USGS's and Open-Meteo's live readings):
  g    the USGS gauges with their own history: each one's daily flow for the date (percentiles PC of the days within 15
       of it, all years since FIRST_YEAR), by half-month, so a reading is judged against that stream's own usual for the
       time of year, not against other streams
  w    the USGS water thermometers with their own usual daily high by half-month (temps())
  wx   the points the weather is asked at (a coarse grid over the map: no visitor's place is ever sent), each with its
       usual air temperature
  cols each reach (by its number in the map's tiles), a few characters: where it lies (a cell of CELL deg), its drainage,
       its summer water temperature, the sun on its water at five heights of the sun, its water term, its flags and
       order, its elevation and its drainage's name; own: the reaches with a gauge on their own creek
  par  the numbers below, so page and tests use the same

How a creek without a gauge is estimated: the nearby gauges' standing against THEIR usual for the date, blended by
distance and size (simple kriging: GP; tested by hiding each gauge, see tools/today_test). A creek below a dam that holds
back DAM_DAYS or more of its mean flow never takes a neighbour's reading, and such a gauge never speaks for another creek.
"""
import gzip, json, math, os, datetime as dt
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ALPHA = "".join(chr(c) for c in range(35, 126) if c != 92)          # 90 characters: one digit each, two make 0..8099
PC = [5, 10, 25, 50, 75, 90, 95]
FIRST_YEAR, MIN_DAYS, WIN = 1991, 3000, 15
DAM_DAYS = 30                  # upstream storage (NID normal storage) over the mean flow, in days
CELL = 0.04                    # deg: about 2.5 miles; the blends change over 60
DECL = [23, 20, 17, 14, 11]    # half-months whose sun stands for the year's (declinations -23, -16, 0, 16, 23.5 deg)
E = lambda v, top=89: ALPHA[int(min(max(round(v), 0), top))]
E2 = lambda v: ALPHA[int(min(max(round(v), 0), 8099)) // 90] + ALPHA[int(min(max(round(v), 0), 8099)) % 90]


def usual_flow(daily, sites):
    """{site: (yr, q)}: yr = log10 of its median day (cfs), q = 24 x len(PC) log10 percentiles of the days within WIN
    days of each half-month's middle."""
    d = daily[daily.date >= f"{FIRST_YEAR}-01-01"]
    d = d[d.site_no.isin(sites)]
    out = {}
    mid = [(dt.date(2027, h // 2 + 1, 8 if h % 2 == 0 else 23)).timetuple().tm_yday for h in range(24)]
    for s, t in d.groupby("site_no"):
        if len(t) < MIN_DAYS:
            continue
        L = np.log10(t.cfs.clip(lower=0.01).values)
        doy = np.minimum(pd.DatetimeIndex(t.date).dayofyear.values, 365)
        q = [np.percentile(L[np.abs((doy - m + 182) % 365 - 182) <= WIN], PC) if (np.abs((doy - m + 182) % 365 - 182) <= WIN).sum() > 200
             else np.full(len(PC), np.nan) for m in mid]
        if np.isfinite(q).all():
            out[s] = (float(np.median(L)), np.array(q))
    return out


def held_back(flow, dams):
    """(NHDPlus V2 lines with DAM_DAYS or more of their mean flow held behind dams upstream, all lines): each dam's normal
    storage put on the biggest line within 250 m (else the nearest within 1 km) and summed down the main path."""
    import geopandas as gpd
    v = gpd.read_file(f"{flow}/nhdplus_v2.gpkg", columns=["comid", "hydroseq", "dnhydroseq", "totdasqkm", "qe_ma"]).to_crs(5070)
    v = v.drop_duplicates("comid").reset_index(drop=True)
    own = pd.Series(dtype=float)
    if os.path.exists(dams):
        d = gpd.read_file(dams).to_crs(5070)
        d["st"] = pd.to_numeric(d.NORMAL_STORAGE, errors="coerce").fillna(0)
        d = d[d.st > 0]
        j = gpd.sjoin(gpd.GeoDataFrame(d[["st"]], geometry=d.buffer(250), crs=5070), v[["comid", "totdasqkm", "geometry"]])
        j = j.sort_values("totdasqkm").groupby(level=0).tail(1)
        k = gpd.sjoin_nearest(d.loc[~d.index.isin(j.index), ["st", "geometry"]], v[["comid", "geometry"]], max_distance=1000)
        own = pd.concat([j[["st", "comid"]], k[["st", "comid"]]]).groupby("comid").st.sum()
    acc = v.comid.map(own).fillna(0.0).to_numpy(float).copy()
    at = {h: i for i, h in enumerate(v.hydroseq)}
    for i in np.argsort(-v.hydroseq.values):
        k = at.get(v.dnhydroseq.values[i])
        if k is not None:
            acc[k] += acc[i]
    v["days"] = acc / (v.qe_ma.clip(lower=0.05) * 1.983471)          # acre-feet over acre-feet a day
    return v[v.days >= DAM_DAYS], v


def temps(sites, get):
    """The "water" of a new map's data/today/<area>.json (tools/today_test/README.md says how the first one was made):
    {site: [24 usual daily highs, deg F]}: the USGS gauges with a thermometer, their own mean daily high within WIN days
    of each half-month's middle since 2018 (500 days or more). get(path, params) -> the Water Data API's features."""
    out = {}
    mid = [(dt.date(2027, h // 2 + 1, 8 if h % 2 == 0 else 23)).timetuple().tm_yday for h in range(24)]
    for i in range(0, len(sites), 40):
        ids = ",".join("USGS-" + s for s in sites[i:i + 40])
        for s in sorted({f["properties"]["monitoring_location_id"][5:] for f in get("latest-continuous", dict(parameter_code="00010", monitoring_location_id=ids))}):
            v = [(f["properties"]["time"][:10], float(f["properties"]["value"]) * 9 / 5 + 32) for f in
                 get("daily", dict(parameter_code="00010", statistic_id="00001", monitoring_location_id="USGS-" + s,
                                   datetime=f"2018-01-01/{dt.date.today()}")) if f["properties"]["value"] is not None]
            u = usual_temp(v, mid)
            if u:
                out[s] = u
    return out


def usual_temp(v, mid=None):
    mid = mid or [(dt.date(2027, h // 2 + 1, 8 if h % 2 == 0 else 23)).timetuple().tm_yday for h in range(24)]
    x = np.array([b for _, b in v if 31 < b < 100])
    if len(x) < 500:
        return None
    doy = np.minimum(pd.DatetimeIndex([a for a, b in v if 31 < b < 100]).dayofyear.values, 365)
    m = [x[np.abs((doy - d + 182) % 365 - 182) <= WIN] for d in mid]
    return [round(float(k.mean()), 1) for k in m] if min(len(k) for k in m) > 40 else None


def write(map_out, shared, temp_file, out=None):
    """today_data.js into out (default map_out). None, and no file, where the map can't have it (no calendar, no gauges
    with a history, no whole data file)."""
    import geopandas as gpd, stocked, troutcal as tc
    out = out or map_out
    path, flow = f"{out}/today_data.js", f"{shared}/flow"
    need = [f"{map_out}/map3d_data.js", f"{flow}/gauges_daily.csv.gz", f"{flow}/nhdplus_v2.gpkg", temp_file]
    miss = [p for p in need if not os.path.exists(p)]
    if miss:
        if temp_file not in miss:            # (a map without its temperature file isn't meant to have the choice yet)
            print(f"no Today choice on this map: {', '.join(os.path.basename(p) for p in miss)} not there")
        if os.path.exists(path):
            os.remove(path)
        return None
    s = open(need[0]).read()
    D = json.JSONDecoder().raw_decode(s, s.index("{"))[0]
    del s
    cal = (D.get("lbl") or {}).get("cal")
    glist = {str(g[0]): g for g in (D.get("lbl") or {}).get("gauge_list") or []}
    feats = [f["properties"] for f in D["streams"]["features"] + ((D.get("streams_lake") or {}).get("features") or [])]
    n0 = len(D["streams"]["features"])
    del D
    if not cal:
        return None
    st = gpd.read_file(f"{flow}/gauge_sites.gpkg").drop_duplicates("site_no").set_index("site_no")
    st["km2"] = pd.to_numeric(st.drain_area_va, errors="coerce") * 2.589988
    live = [g for g in glist if g.isdigit() and g in st.index and st.km2[g] > 0]
    U = usual_flow(pd.read_csv(need[1], dtype={"site_no": str}), live)
    held, v2 = held_back(flow, f"{map_out}/context/nid_dams.gpkg")
    pt = gpd.GeoDataFrame({"s": live}, geometry=gpd.points_from_xy([glist[g][3] for g in live], [glist[g][2] for g in live]), crs=4326).to_crs(5070)

    def on_held(p, km2, m):         # the points on a held-back line of about their drainage
        j = gpd.sjoin(gpd.GeoDataFrame({"km2": km2}, geometry=p.geometry.buffer(m).values, crs=5070), held[["totdasqkm", "geometry"]])
        return set(j.index[np.abs(np.log(j.totdasqkm.clip(lower=0.05) / j.km2.clip(lower=0.05))) < 0.5])
    reg = on_held(pt, st.km2[live].values, 600)
    G = [[g, round(glist[g][2], 4), round(glist[g][3], 4), round(math.log10(st.km2[g]), 3), int(i in reg), round(U[g][0], 3),
          [int(round(100 * (x - U[g][0]))) for x in U[g][1].ravel()]] for i, g in enumerate(live) if g in U]
    TF = json.load(open(temp_file))
    T = TF["water"]
    held_g = {live[i] for i in reg}
    W = [[g, round(glist[g][2], 4), round(glist[g][3], 4), int(g in held_g), u] for g, u in T.items() if g in glist]
    # the reaches
    x, y = np.array([p["x"] for p in feats]), np.array([p["y"] for p in feats])
    rp = gpd.GeoDataFrame({"i": range(len(feats))}, geometry=gpd.points_from_xy(x, y), crs=4326).to_crs(5070)
    dam = on_held(rp, np.array([max(p["a"], 0.05) for p in feats]), 120)
    lon0, lat0 = math.floor(x.min() / CELL) * CELL, math.floor(y.min() / CELL) * CELL
    nx = int((x.max() - lon0) / CELL) + 1
    ny = int((y.max() - lat0) / CELL) + 1
    big = nx * ny > 8100                    # (a wider map: larger cells)
    cell = CELL * (math.ceil(math.sqrt(nx * ny / 8100) * 10) / 10 if big else 1)
    if big:
        nx = int((x.max() - lon0) / cell) + 1
    names = sorted({p.get("d") or "" for p in feats})
    di = {n: i for i, n in enumerate(names)}
    # what the calendar reads of each reach (troutcal.prep's own reading of fx and cz, without its blend of the gauges)
    n, az = len(feats), cal["az"]
    code = {ch: i for i, ch in enumerate(tc.CHARS)}
    num = lambda v: None if v in (None, "", "-") else float(v)
    ok, wt, wat, cp, fl = np.zeros(n, bool), np.full(n, np.nan), np.full(n, np.nan), np.zeros(n), np.zeros(n, int)
    hz = np.zeros((n, len(az)), "float32")
    for i, p in enumerate(feats):
        t, cz = (p.get("fx") or "").split(" "), p.get("cz")
        if len(t) < 8 or not isinstance(cz, str) or len(cz) < len(az):
            continue
        tw, v = "w" in t[8:], num(t[2])
        if v is None and not tw:
            continue
        ok[i] = True
        wt[i] = np.nan if v is None else v
        wat[i] = np.nan if num(t[0]) is None else num(t[0])
        cp[i] = min(max((num(t[3]) or 0) / 100, 0), 1)
        fl[i] = 1 * ("b" in t[8:]) + 2 * tw + 4 * (i in dam or tw)
        hz[i] = [code[ch] for ch in cz[:len(az)]]
    # the sun on the water at DECL (troutcal.sun_day's share of the day, all reaches of a tenth of a degree at once)
    la10 = np.floor(y * 10 + 0.5) / 10
    e5 = np.zeros((n, len(DECL)))
    for q, h in enumerate(DECL):
        for la in np.unique(la10):
            steps, up, _, _ = tc.sun_path(h, la)
            alt, a = np.array([v[1] for v in steps]), np.array([v[2] for v in steps])
            m = np.array([np.interp(a, az, row) for row in np.eye(len(az))])           # each step's horizon from the bearings'
            k = np.flatnonzero((la10 == la) & ok)
            e5[k, q] = (alt[None, :] > hz[k] @ m).sum(1) / max(up, 1)
    e5 *= (1 - 0.8 * cp)[:, None]
    ord_ = np.array([max(1, min(7, p.get("o") or 1)) for p in feats])
    cols = dict(c=[E2(int((b - lat0) / cell) * nx + int((a - lon0) / cell)) for a, b in zip(x, y)],
                a=[E((math.log10(max(p["a"], 0.01)) + 2) / 0.08) for p in feats],
                t=[E2(0 if not o else 8000 if np.isnan(v) else 1 + v * 100) for o, v in zip(ok, wt)],      # 0: no calendar, no Today
                e=["".join(E(89 * v) for v in r) for r in e5],
                w=[E(89 if np.isnan(v) else 88 * v) for v in wat],
                f=[E(a + 8 * b) for a, b in zip(fl, ord_)],
                l=[E((p.get("el") or 0) / 40) for p in feats],
                d=[E2(di[p.get("d") or ""]) for p in feats])
    own = {i: p["g"] for i, p in enumerate(feats) if ok[i] and p.get("g") in U}
    wx = TF["air"]                       # the weather's points, each with its usual mean air temperature by half-month
    data = dict(v=1, made=str(dt.date.today()), pc=PC, g=G, w=W, wx=wx, d=names, n0=n0, n=len(feats), decl=DECL,
                cell=[round(lat0, 4), round(lon0, 4), round(cell, 4), nx], own=own, par=dict(PAR, out=stocked.OUT_OF_SEASON), cols={k: "".join(v) for k, v in cols.items()})
    js = "window.TODAY=" + json.dumps(data, separators=(",", ":")) + ";\n"
    with open(path, "w") as f:
        f.write(js)
    print(f"today_data.js: {len(js):,} bytes ({len(gzip.compress(js.encode(), 9)):,} packed); {len(G)} gauges with a history of "
          f"their own ({sum(g[4] for g in G)} below dams), {len(W)} thermometers, {len(wx)} weather points; reaches {len(feats):,}: "
          f"{len(own)} with a gauge on their creek, {len(dam)} below dams, {int((~ok).sum())} without a calendar")
    return path


# ---- the numbers of the sum (map_today.js rate()). Where each comes from: tools/today_test/README.md
PAR = dict(
    gp=[60.0, 6.0, 0.08, 4.0],   # the blend of nearby gauges: miles, decades of drainage, noise, mean (hide-one test)
    reach=60, old=36, again=30,  # miles to the third gauge at most; a reading's age, hours; minutes between updates
    # flow. low: its ratio to the creek's own usual for the date -> 0..1. The user's rule (below its usual really bad,
    # about usual fine, a little above best), held to what studies show: harm to trout is clear by a quarter of the usual
    # flow and mixed near half (Hakala & Hartman 2004, WV; Harvey et al. 2006, CA). In the wet months, when a creek low
    # for the date still holds water, half the season's surplus counts (rate(): studies find little or no winter harm).
    # That above usual is best has thin support, so it is worth a tenth and no more
    low=[[0.1, 0.15], [0.25, 0.25], [0.5, 0.5], [0.7, 0.72], [1.0, 0.9], [1.3, 1.0]],
    # high: the ratio to the usual for the date; big: to the creek's typical day of the year. From trout records by day at
    # the maps' gauges (seen / expected: 0.77 at 2-3x the usual, 0.48 over 5x; 0.57 at 3.5-5x the typical day, 0.5 over)
    # with the mud that comes with it counted in clearness
    high=[[2, 1.0], [3, 0.8], [5, 0.5], [8, 0.25], [15, 0.1]], big=[[2.2, 1.0], [3.5, 0.65], [5, 0.4], [10, 0.15]],
    # clearness: turbidity over the season's = 10^(mud[0 or 1] x log ratio + mud[2] x log rise since yesterday), below
    # and above the usual: 31,000 state readings beside the gauges' flow of their day
    mud=[0.45, 0.67, 0.57],
    near=[0.94, 0.15, 0.14],     # water: yesterday's difference at the thermometers near, today's and yesterday's change in the air
    air=[0.186, 0.18, 0.157, 0.054],     # water by the air alone: today, yesterday, 2-4 and 5-9 days back
    # the flow's standing a day on: itself, itself if above, rain (in), rain over 0.5, rain x standing, rain in summer,
    # the day before's rain, that x standing, a constant
    step=[0.972, -0.159, 0.222, 0.108, 0.02, -0.014, 0.326, -0.14, -0.043],
    depth=0.247,                 # average depth goes as flow^0.247 (26 USGS gauges, SNAKE.md)
    stop=[65, 68], margin=2,     # deg F: brook, brown and rainbow trout; an estimate warns 2 deg sooner (94 % of 68+ readings caught)
    decl=[round(23.45 * math.sin(math.radians(360 * (284 + dt.date(2027, h // 2 + 1, 23 if h % 2 else 8).timetuple().tm_yday) / 365)), 1) for h in DECL],
)


def refresh(map_out, shared, temp_file):
    """write(), unless today_data.js is newer than all it reads (seconds saved on a page-only change)."""
    path = f"{map_out}/today_data.js"
    src = [f"{map_out}/map3d_data.js", temp_file, os.path.abspath(__file__), f"{shared}/flow/gauges_daily.csv.gz"]
    if os.path.exists(path) and all(os.path.exists(p) and os.path.getmtime(p) <= os.path.getmtime(path) for p in src):
        return path
    return write(map_out, shared, temp_file)
