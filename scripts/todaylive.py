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
  sp   (a map with data/today/<area>_springs.csv.gz.b64) which creeks springs feed, a code a reach (SPRING_CODES); part: the
       reaches fed over a part of their length only; slow: each gauge's standing over the last month and the last year;
       cv, u: the usual water through the year where a thermometer has stood on the creek (or its kind's own); gk: the
       gauges' own kind
  ql   (a map with data/today/<area>_flow.csv.gz.b64) each creek's usual flow in cfs through the year, so the card can say
       today's in cfs and how far off that may be: flows(). Shown only, no part of the sum
  par  the numbers below, so page and tests use the same

How a creek without a gauge is estimated: the nearby gauges' standing against THEIR usual for the date, blended by
distance and size (simple kriging: GP; tested by hiding each gauge, see tools/today_test). A creek below a dam that holds
back DAM_DAYS or more of its mean flow never takes a neighbour's reading, and such a gauge never speaks for another creek.
A creek that springs feed swings less than its neighbours: their news is let through in part only (PAR["spring"]), the last
weeks' least, the long wet or dry spell's most (RESULTS-3: each river hidden, 9.1 marks off against 11.9).
"""
import base64, glob, gzip, io, json, math, os, re, datetime as dt
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ALPHA = "".join(chr(c) for c in range(35, 126) if c != 92)          # 90 characters: one digit each, two make 0..8099
PC = [5, 10, 25, 50, 75, 90, 95]
FIRST_YEAR, MIN_DAYS, WIN = 1991, 3000, 15
DAM_DAYS = 30                  # upstream storage (NID normal storage) over the mean flow, in days
# ... and with 10 to 30 days on a drainage under 95 sq mi, where more than half of it lies behind dams that hold 3 days of their own creek or
# more. Hidden gauges of the 14 maps (tools/today_test/gaps/t16b.py, t17r.py): with 3-10 or 30-90 days the gauges near were off by 1.05 times as
# much as at an ordinary creek where up to half lies behind dams (73 gauges), 1.26 times where more does (36); under 95 sq mi 1.12 and 1.44,
# and they missed 10 and 16 of 100 days of high water. Rivers over 95 sq mi with 10-30 days are as good as ordinary ones (41 gauges, 0.89)
# TO TEST AGAIN when more maps have the live score: under 25 sq mi this rests on five gauges of two maps (they came out at 1.01, no worse than an
# ordinary creek; the 14 from 25 to 95 at 1.33), and under 5 sq mi, more than half of the miles it takes in, no gauge says anything
SOME_DAYS, SOME_SQ, SOME_SHARE, HOLDS = 10, 95, 0.5, 3
CELL = 0.04                    # deg: about 2.5 miles; the blends change over 60
SPRING_RUN = 4                 # cfs a square mile and more over the year: a spring's run, not what the land gives (big_water())
RUN_SQ = 1                     # ... on a drainage under so many sq mi: a creek of 20 that carries as much has its snow's melt or a valley's ground water, and is big water
NEAR = 0.85                    # an estimate from here to the line may as well be over it (big_water())
BIG_RIGHT, BIG_FOUND = 80, 95    # big_ok(): of 100 half-months, really over the line where the estimate is; found from its "near" on
CFS_GAUGES, CFS_WITHIN50 = 8, 60       # cfs_ok(): what a map's hidden gauges must show before its cards say a flow in cfs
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


LAKE_ACRES, STORE = 20, 0.317             # a dam without a stated storage (held_back(); tools/today_test/gaps/t12.py)


def held_back(flow, dams, lakes=None):
    """(NHDPlus V2 lines with DAM_DAYS or more of their mean flow held behind dams upstream, or SOME_DAYS where most of a creek's drainage
    lies behind them, all lines): each dam's normal
    storage put on the biggest line within 250 m (else the nearest within 1 km) and summed down the main path. A dam whose storage
    the list gives as 0 or not at all (139 of 935 on three maps, 32 of Vermont's 56, Waterbury Dam among them) and that makes a lake of
    LAKE_ACRES or more counts as a store of a size nobody states: at least DAM_DAYS of its river right below it, or height x lake x
    STORE where that is more (within a factor of 2 of the stated storage at 76 of 100 dams, each map left out; too rough to tell on
    which side of 30 days a dam is, 84 of 100, so in doubt it is a store). One that stays under DAM_DAYS even at three times that is
    none (0 of 10 such dams with a stated storage was), nor is one without such a lake."""
    import geopandas as gpd
    v = gpd.read_file(f"{flow}/nhdplus_v2.gpkg", columns=["comid", "hydroseq", "dnhydroseq", "totdasqkm", "qe_ma"]).to_crs(5070)
    v = v.drop_duplicates("comid").reset_index(drop=True)
    own = stated = pd.Series(dtype=float)
    if os.path.exists(dams):
        d = gpd.read_file(dams).to_crs(5070)
        d["st"] = pd.to_numeric(d.NORMAL_STORAGE, errors="coerce").fillna(0)
        all_ = d
        d = d[d.st > 0]
        j = gpd.sjoin(gpd.GeoDataFrame(d[["st"]], geometry=d.buffer(250), crs=5070), v[["comid", "totdasqkm", "geometry"]])
        j = j.sort_values("totdasqkm").groupby(level=0).tail(1)
        k = gpd.sjoin_nearest(d.loc[~d.index.isin(j.index), ["st", "geometry"]], v[["comid", "geometry"]], max_distance=1000)
        own = pd.concat([j[["st", "comid"]], k[["st", "comid"]]]).groupby("comid").st.sum()
        stated = own
        if lakes and os.path.exists(lakes):
            e, w = all_[~(all_.st > 0)], gpd.read_file(lakes).to_crs(5070)
            w["acres_"] = w.area / 4046.86
            e = gpd.sjoin(gpd.GeoDataFrame({"h": pd.to_numeric(e.NID_HEIGHT, errors="coerce").fillna(0)}, geometry=e.buffer(250), crs=5070), w.loc[w.acres_ >= LAKE_ACRES, ["acres_", "geometry"]])
            e = e.sort_values("acres_").groupby(level=0).tail(1).drop(columns="index_right")
            e = gpd.sjoin(e, v[["comid", "totdasqkm", "qe_ma", "geometry"]]).sort_values("totdasqkm").groupby(level=0).tail(1)
            e["least"], e["st"] = 1.0001 * DAM_DAYS * e.qe_ma.clip(lower=0.05) * 1.983471, STORE * e.h * e.acres_
            e = e[3 * e.st >= e.least].copy()
            e["st"] = np.maximum(e.st, e.least)
            own = own.add(e.groupby("comid").st.sum(), fill_value=0)
            print(f"dams without a stated storage: {int((~(all_.st > 0)).sum())} of {len(all_)}, {len(e)} of them stores of a size nobody states")
    acc, said = (v.comid.map(o).fillna(0.0).to_numpy(float).copy() for o in (own, stated))
    top = said.copy()                                                 # the biggest single store above
    at = {h: i for i, h in enumerate(v.hydroseq)}
    km2, day, behind = v.totdasqkm.to_numpy(float), v.qe_ma.clip(lower=0.05).to_numpy(float) * 1.983471, np.zeros(len(v))      # behind: km2 behind dams
    holds = acc / day >= HOLDS
    for i in np.argsort(-v.hydroseq.values):
        behind[i] = km2[i] if holds[i] else min(behind[i], km2[i])
        k = at.get(v.dnhydroseq.values[i])
        if k is not None:
            acc[k] += acc[i]
            said[k] += said[i]
            top[k] = max(top[k], top[i])
            behind[k] += behind[i]
    v["days"] = acc / (v.qe_ma.clip(lower=0.05) * 1.983471)          # acre-feet over acre-feet a day
    v["said"] = said / (v.qe_ma.clip(lower=0.05) * 1.983471)         # ... by the storage the list states alone
    v["share"] = behind / np.maximum(km2, 0.01)
    v["one"] = top >= 0.8 * said                                      # one dam holds (nearly) all of it
    return v[(v.days >= DAM_DAYS) | (v.days >= SOME_DAYS) & (v.share > SOME_SHARE) & (km2 * 0.386102 < SOME_SQ)], v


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


# springs() -> a character a reach: what we hold on springs there, and what it rests on (map_today.js springWords)
SPRING_CODES = dict(limestone=1, steady=2, dam=3, spring_temp=4, spring_flow=5, spring_likely=6, partly=7, not_temp=8, not_flow=9, not_along=10,
                    not_rock=11, not_lime=12, spring_flow_not=13, ground=14, partly_likely=15, not_mapped=16)


def reach_ids(feats, map_out):
    """each drawn reach's sid (the page's features carry none): the ranked reach within 60 m of its label point with its
    drainage."""
    import geopandas as gpd, shapely
    c = pd.read_csv(f"{map_out}/stream_reaches_ranked.csv", usecols=["sid", "area_full_km2"], low_memory=False).drop_duplicates("sid").set_index("sid")
    st = gpd.read_file(f"{map_out}/streams_drawn.gpkg", columns=["sid"]).to_crs(5070)
    st = st[st.sid.isin(c.index)].reset_index(drop=True)
    ar, fa = c.area_full_km2.reindex(st.sid).values, np.array([p["a"] or 0 for p in feats])
    p = gpd.GeoSeries(gpd.points_from_xy([f["x"] for f in feats], [f["y"] for f in feats]), crs=4326).to_crs(5070).values
    i, j = shapely.STRtree(st.geometry.values).query(p, predicate="dwithin", distance=60)
    q = pd.DataFrame(dict(i=i, j=j, d=shapely.distance(p[i], st.geometry.values[j]), e=np.abs(ar[j] - fa[i])))
    q = q[q.e <= 0.0101 * np.maximum(1, fa[q.i])].sort_values("d").drop_duplicates("i")
    sid = np.full(len(feats), None, object)
    sid[q.i.values] = st.sid.values[q.j.values]
    return sid


def slow(daily, G):
    """(day, [[now, month, year]]): each gauge's log10 ratio to its usual for the date on the last day of its record, and that
    ratio's running means (half-lives 30 and 365 days), x 1000. None: too short or too old a record."""
    out, last = [], daily.date.max()
    mid = np.array([(dt.date(2027, h // 2 + 1, 8 if h % 2 == 0 else 23)).timetuple().tm_yday for h in range(24)])
    k = PC.index(50)
    for g in G:
        t = daily[daily.site_no == g[0]]
        d = pd.DatetimeIndex(t.date)
        v = pd.Series(np.log10(t.cfs.clip(lower=0.01).values), index=d)
        v = v[~v.index.duplicated()].asfreq("D")
        v = v[v.index >= v.index[-1] - pd.Timedelta(days=3650)]
        x = 2 * (v.index.month - 1) + (v.index.day - 8) / 15                    # as map_today.js place(), usualQ()
        a, f = np.floor(x).astype(int), (x - np.floor(x)).to_numpy()
        q = np.array(g[6]).reshape(24, len(PC))[:, k] / 100
        r = (v - g[5] - (q[a % 24] * (1 - f) + q[(a + 1) % 24] * f)).interpolate(limit=15)
        m, y = r.ewm(halflife=30, min_periods=60).mean(), r.ewm(halflife=365, min_periods=400).mean()
        ok = (pd.Timestamp(last) - v.index[-1]).days <= 10 and np.isfinite([r.iloc[-1], m.iloc[-1], y.iloc[-1]]).all()
        out.append([int(round(1000 * z.iloc[-1])) for z in (r, m, y)] if ok else None)
    return str(last)[:10], out


def cfs_ok(test):
    """Whether a map may show a creek's flow in cfs, by its own hidden gauges (test: how many gauges, each with its river hidden,
    and on how many of 100 July-October days the estimate came within 50 % of the real flow): (yes or no, why). A map without
    the test shows none. On the 14 maps of 2026-12-29 the share is 69 to 88 on ten and 6 to 48 on four."""
    if not test:
        return False, "it was never tested on hidden gauges"
    n, w = test["gauges"], test["within50"]
    say = f"within 50 % of the real flow on {w} of 100 late-summer days at {n} hidden gauges"
    return n >= CFS_GAUGES and w >= CFS_WITHIN50, say + ("" if n >= CFS_GAUGES else f", fewer than {CFS_GAUGES}") + ("" if w >= CFS_WITHIN50 else f", under {CFS_WITHIN50}")


def big_ok(j):
    """whether a map's cards may say "big water" by the estimate, and from which share of the line they say it may be: (yes or no,
    the share). j: the flow file's about. Its own test ("big"), apart from cfs_ok()'s: a map whose hidden gauges don't bear a figure
    in cfs can still know which rivers are too big to wade (Central Vermont, 2026-12-30: 59 late-summer days in 100 within 50 %,
    but where the estimate was over the line the real usual flow was too, 95 half-months in 100). near: the share from which on the
    estimate finds 95 in 100 of the half-months really over the line (Jackson 0.6: its snowmelt is estimated too low; elsewhere NEAR).
    A map without that test goes by cfs_ok()."""
    b = j.get("big")
    if not b:
        return cfs_ok(j.get("test"))[0], NEAR
    return b["gauges"] >= CFS_GAUGES and b["right"] >= BIG_RIGHT and b["found"] >= BIG_FOUND, min(b["near"], NEAR)


def flows(path, about, sid, n0):
    """what the page needs to say a creek's flow in cfs: its usual flow (ql: 100 ln cfs of the year's middle + 1000, 0 none;
    qs: which of the year's shapes; qk: 1 in limestone; qf: {reach: what the springs measured above it on three dated days or
    more give at their least, cfs}, which no figure for it may lie under) and how far today's figure may be off (fl). {}
    without the files.
    Shown only: the sum reads the ratio to the usual, not this. path: one row a reach, about: the shapes and the ranges, both
    from tools/today_test/flow_model (learned from all gauges and hand-measured places, each river hidden in its test).
    No estimate below a dam that holds back DAM_DAYS or more, nor (from n0 on) on a lake's own water, and none on a map
    whose own hidden gauges it fails (cfs_ok()). None on clay land either (the file's w: c) where the map's own hidden places on
    clay fail (tools/today_test/flow_model/claymap.py: in Central Vermont, on the plain by Lake Champlain, 8 of 8 were said too
    high, up to 25 times: such creeks nearly run dry in late summer): cl, the reaches' numbers as in big_water(), for the card's
    words. fl's alone: under so many sq mi the card gives the range without a number; untested: under so many no gauge stands."""
    if not (os.path.exists(path) and os.path.exists(about)):
        return {}
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read())))).drop_duplicates("sid").set_index("sid")
    j = json.load(open(about))
    ok, say = cfs_ok(j.get("test"))
    if not ok:
        print(f"no flow in cfs on this map: {say}")
        return {}
    z = d.reindex(sid)
    has = (z.l.notna() & (z.x == 0) & (np.arange(len(sid)) < n0)).values
    lev = np.where(has, np.clip(z.l.fillna(0) + 1000, 1, 8099), 0)
    print(f"usual flow in cfs on {int(has.sum()):,} of {len(sid):,} reaches")
    least = z.f.fillna(0).values / 100 if "f" in z else np.zeros(len(z))
    least = {int(i): float(np.floor(10 * least[i]) / 10 if least[i] >= 1 else np.floor(100 * least[i]) / 100) for i in np.flatnonzero(has & (least >= 0.05))}
    print(f"  {len(least):,} of them below springs measured on three dated days or more: no figure under the springs' least")
    clay = np.flatnonzero((z.w == "c").fillna(False).values & (np.arange(len(sid)) < n0)) if "w" in z else []
    if len(clay):
        print(f"  no figure on {len(clay):,} on clay land, not measured themselves")
    return dict(dict(cl=",".join(np.base_repr(int(v - w), 36).lower() for v, w in zip(clay, [0, *clay]))) if len(clay) else {}, ql="".join(E2(v) for v in lev), qf=least, qs="".join(E(v) for v in z.s.fillna(0)), qk="".join(E(v) for v in z.k.fillna(0)),
                fl=dict(shapes=j["shapes"], range=j["range"], sq_mi=j["sq_mi"], **{k: j[k] for k in ("alone", "untested", "wade") if j.get(k)}), **({"qc": "".join(E(v) for v in z.c.fillna(0))} if "c" in z and j.get("wade") else {}))


def side_arms(path, sid):
    """the reaches that are a river's side channel or a lake's second outlet (the flow file's w): how the water splits isn't
    known, so a gauge on the river isn't theirs."""
    if not os.path.exists(path):
        return []
    z = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read())))).drop_duplicates("sid").set_index("sid")
    return np.flatnonzero((z.w == "s").reindex(sid).fillna(False).values.astype(bool)).tolist() if "w" in z else []


def led_in(shared, feats, lines, glist):
    """{stretch: the canal's usual flow by half-month (cfs, nan: no record), or None}: where a canal brings water in below the gauge that
    speaks for the stretch, and on down the creek to the next gauge, a lake or 1.5 times the gauge's drainage. There the gauge says too
    little: a canal from the Snake adds 80 to 180 cfs from July to October to West Fork Granite Creek, half a mile below a gauge that read
    6 to 34 from late July on (Jackson, 2026-12-31: "measured here", and no word of danger). The canals: NHD's (336), by where they end.
    The canal's flow: the nearest USGS record along it, for the wading words only."""
    import geopandas as gpd, pyogrio, shapely
    files = sorted(glob.glob(f"{os.path.dirname(shared)}/*/nhd_flowlines.gpkg"))
    mine = {}
    for i, p in enumerate(feats):
        if p.get("g") in glist:
            mine.setdefault(p["g"], []).append(i)
    if not files:
        print("NOTE: no nhd_flowlines.gpkg beside the map's data: canals that bring water in below a gauge aren't looked for")
    if not files or not mine:
        return {}
    C = []
    for f in files:
        num = pyogrio.read_info(f)["dtypes"][list(pyogrio.read_info(f)["fields"]).index("ftype")] != "object"
        C.append(gpd.read_file(f, columns=["ftype"], where="ftype = 336" if num else "ftype in ('336', 'CanalDitch')").to_crs(5070))
    C = [q for g in pd.concat(C).geometry.drop_duplicates() for q in (g.geoms if g.geom_type.startswith("Multi") else [g])]
    top = {tuple(np.round(q.coords[0][:2])) for q in C}
    mouth = [q for q in C if tuple(np.round(q.coords[-1][:2])) not in top]
    if not mouth:
        return {}
    flat = lambda xy: gpd.GeoSeries(gpd.points_from_xy(*np.array(xy).T), crs=4326).to_crs(5070).values
    line = lambda i: shapely.LineString([(q.x, q.y) for q in flat([c[:2] for c in lines[i]])])
    ends, key, start, out = shapely.STRtree([shapely.Point(q.coords[-1]) for q in mouth]), lambda c: (round(c[0], 5), round(c[1], 5)), {}, {}
    for i, c in enumerate(lines):
        q = start.get(key(c[0]))
        if q is None or feats[i]["a"] > feats[q]["a"]:
            start[key(c[0])] = i
    for g, ids in mine.items():
        at = flat([[glist[g][3], glist[g][2]]])[0]
        L = {i: line(i) for i in ids}
        i = min(L, key=lambda q: L[q].distance(at))                     # the gauge's own stretch, then down the creek
        if L[i].distance(at) > 300:
            continue
        a0, from_, seen, canal = feats[i]["a"], L[i].project(at), set(), None
        while i is not None and i not in seen:
            seen.add(i)
            if canal is None and i in L:
                hit = [k for k in ends.query(L[i].buffer(40), predicate="intersects") if L[i].project(ends.geometries[k]) > from_ + 50]
                canal = [mouth[k] for k in hit] or None
            elif canal is None or feats[i]["a"] > 1.5 * a0 or "lake" in str(feats[i].get("fl") or "") or feats[i].get("g") not in (None, g):
                break
            if canal is not None:
                out[i] = canal_flow(shared, C, canal)
            i, from_ = start.get(key(lines[i][-1])), -51
    return out


def canal_flow(shared, C, canals):
    """the usual flow of the canals that end at a creek, by half-month: of each the USGS record nearest its mouth along it (or the canal
    that feeds it), the median of the days on record, 15 at least. None where one has no record."""
    import geopandas as gpd
    path, U = f"{shared}/flow/hand_sites.csv", np.zeros(24)
    if not os.path.exists(path):
        return None
    st = pd.read_csv(path, dtype={"site_no": str})
    st = st[[os.path.exists(f"{shared}/flow/daily_{s}.csv") for s in st.site_no]]
    xy = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(5070).values
    for c in canals:
        run, best = c, None
        for _ in range(6):                                              # up the canal, line by line
            d = [run.distance(q) for q in xy]
            near = [k for k in np.argsort(d) if d[k] <= 60]
            if near:
                best = max(near, key=lambda k: run.project(xy[k]))
                break
            up = [q for q in C if q.coords[-1][:2] == run.coords[0][:2]]
            if not up:
                break
            run = up[0]
        if best is None:
            return None
        v = pd.read_csv(f"{shared}/flow/daily_{st.site_no.iat[best]}.csv").dropna()
        t = pd.to_datetime(v.date)
        q = v.cfs.groupby(((t.dt.month - 1) * 2 + (t.dt.day > 15)).values).agg(["median", "size"])
        U += q["median"].where(q["size"] >= 15).reindex(range(24)).values
    return U


def dam_gaps(feats, lines, dam, natural):
    """the reaches, up to three in a row, between two of one river that are below a dam (each 0.8 times the next one's drainage or more),
    without a natural gauge of their own: below it too (tools/today_test/flow_model/damgap.py does the same for the flow)"""
    key, start, more = lambda c: (round(c[0], 5), round(c[1], 5)), {}, set()
    for i, c in enumerate(lines):
        q = start.get(key(c[0]))
        if q is None or feats[i]["a"] > feats[q]["a"]:
            start[key(c[0])] = i
    for u in dam:
        run, q, v = [], u, start.get(key(lines[u][-1]))
        while v is not None and v not in dam and v not in natural and v not in run and len(run) < 3 and feats[q]["a"] >= 0.8 * feats[v]["a"]:
            run.append(v)
            q, v = v, start.get(key(lines[v][-1]))
        if run and v in dam and feats[q]["a"] >= 0.8 * feats[v]["a"]:
            more |= set(run)
    return more


def below_dam(path, sid):
    """the reaches the flow file marks as below a dam (its w: d)"""
    if not os.path.exists(path):
        return []
    z = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read())))).drop_duplicates("sid").set_index("sid")
    return np.flatnonzero((z.w == "d").reindex(sid).fillna(False).values.astype(bool)).tolist() if "w" in z else []


ARM = (re.compile(r"^a side channel of .*?, which drains ([\d,.]+) sq mi beside it"),
       re.compile(r"^a second outlet of [^·]*?; it is scored on the size[^·]*?\(([\d,.]+) sq mi\)"))       # 06_map.side_text


def river_arms(feats, lines):
    """({arm: its river's stretch}, {the others: the river their card names}), as numbers of the page. A side channel takes its river's
    water where its upper end lies within 100 m of the river (the stretch of the drainage its card names, within 3 %) or at the lower
    end of such an arm; of the 437 side channels of three maps 275 do, the rest begin elsewhere, mostly creeks of their own on the
    river's flat. They and a lake's second outlets come back apart, with the river nearest within a mile. Only a dam's river matters
    here: its arms go by the river's gauge, and what may be one is not known today; neither ever has a number from creeks near. On an
    ordinary river an arm keeps its own: by the river's size its score moved by 1 to 2 points that nobody can check (no gauge stands
    on an arm), and wading warnings went (tools/today_test/gaps/arms24.py)."""
    import shapely
    size, km2, k = {}, np.array([p["a"] or 0 for p in feats]), np.cos(np.radians(np.median([p["y"] for p in feats]))) * 111320
    for i, p in enumerate(feats):
        for kind, a in enumerate(ARM):
            m = a.search(str(p.get("dq") or ""))
            if m:
                size[i] = (kind, float(m.group(1).replace(",", "")) * 2.589988)
    ends, arm, other, river = {i: np.array([lines[i][0][:2], lines[i][-1][:2]]) * [k, 110950] for i in size}, {}, {}, {}
    for i, (kind, s) in size.items():
        j = [int(q) for q in np.flatnonzero(np.abs(km2 / s - 1) <= 0.03) if int(q) not in size]
        d = [shapely.LineString(np.array([c[:2] for c in lines[q]]) * [k, 110950]).distance(shapely.Point(ends[i][0])) for q in j]
        if d and min(d) <= 1609:
            river[i] = j[int(np.argmin(d))]
            if kind == 0 and min(d) <= 100:
                arm[i] = river[i]
    more = True
    while more:
        more = {i: next(arm[q] for q in arm if np.hypot(*(ends[q][1] - ends[i][0])) <= 10) for i in size if size[i][0] == 0 and i not in arm
                and any(np.hypot(*(ends[q][1] - ends[i][0])) <= 10 for q in arm)}
        arm.update(more)
    return arm, {i: j for i, j in river.items() if i not in arm}


def river_gauges(path, about, sid, held, own, G, arm={}):
    """below a dam, on a stretch without a gauge of its own: the live gauge on the same river (the flow file's g, m), for the
    warning, the card's flow row and the sum (the overview, 2026-12-29: a gauge on the river is a measurement, not an estimate):
    [[the gauge, the reaches' numbers as in big_water(), one digit of base 36 for each: the miles of river to it, 1: it warns only]].
    None where a store of water lies between the two. It warns only on a river whose gauges, two and two, aren't high on the same
    days (the about file's river.warn: tools/today_test/flow_model/pairs.py). At Lexington's other 16 pairs, where one stood over
    2.5 times its usual the other was over 1.5 times on 98 to 100 days in 100, and where one stood under half, the other was
    under two thirds on 90 to 100; on Back Creek, between two pumped-storage lakes, 86 and 65."""
    if not os.path.exists(path):
        return []
    z = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read()))), dtype={"g": str}).drop_duplicates("sid").set_index("sid").reindex(sid)
    if "m" not in z:
        return []
    live, by, b36 = {g[0] for g in G} & set(own.values()), {}, lambda v: np.base_repr(int(v), 36).lower()
    for i in np.flatnonzero(np.asarray(held, bool) & z.m.notna().values & (z.m <= 35).fillna(False).values):
        if z.g.iat[i] in live and int(i) not in own:
            by.setdefault(z.g.iat[i], []).append((int(i), z.m.iat[i]))
    of = {i: (g, m) for g, q in by.items() for i, m in q}                 # a side arm of such a river goes by the river's gauge
    for i, j in arm.items():
        g, m = (own[j], 0) if j in own and own[j] in live else of.get(j, (None, 0))
        if held[i] and g and i not in own and i not in of:
            by.setdefault(g, []).append((i, m))
    by = {g: sorted(q) for g, q in by.items()}
    warn = set((json.load(open(about)).get("river") or {}).get("warn", [])) if os.path.exists(about) else set()
    print(f"below dams, a live gauge on the same river: {sum(map(len, by.values())):,} reaches, {len(by)} gauges")
    return [[g, ",".join(b36(i - j) for (i, _), j in zip(q, [0] + [i for i, _ in q])), "".join(b36(m) for _, m in q), int(g in warn)] for g, q in sorted(by.items())]


def second_gauges(feats, lines, daily, own, held, rv):
    """below dams, where a stretch's gauge sends nothing: the next gauge on the same river, up or down it, where the two stand high and
    low together: [[that gauge, the stretches, the miles to it]], as river_gauges() has them. Two gauges are a pair where the
    map's own lines lead from one to the other within FAR miles on a river of one name, and each way round is let by its own
    test on their days since 2020: the day's marks for flow by the other gauge are at most a third as far off as by "as usual", and
    of the days one stood at 2.5 times its usual the other stood at twice or more on 90 of 100 (from 1995 on where fewer than 10
    are later). A third, for a half on the page: there, on 166 real days, the whole score was up to 0.57 as far off where this test
    said 0.37 (Moose), and at most 0.40 where it said a third or less. A gauge that only warns takes no part. The Jackson River,
    Back Creek and Jackson Lake Dam don't pass: "not known today" stays there (tools/today_test/gaps/pair2.py, pair3.py, second2.py)."""
    FAR, k = 35, math.cos(math.radians(float(np.median([p["y"] for p in feats]))))
    key, start = lambda c: (round(c[0], 5), round(c[1], 5)), {}
    for i, c in enumerate(lines):
        q = start.get(key(c[0]))
        if q is None or feats[i]["a"] > feats[q]["a"]:
            start[key(c[0])] = i
    long = lambda c: 69.05 * sum(math.hypot((b[0] - a[0]) * k, b[1] - a[1]) for a, b in zip(c, c[1:]))
    of, warn = {}, {g for g, _, _, w in rv if w}                           # stretch -> its gauge and the miles to it
    for g, q, m, w in rv:
        v = 0
        for s, d in zip(q.split(","), m):
            v += int(s, 36)
            of[v] = (g, int(d, 36))
    of.update({i: (g, 0) for i, g in own.items() if held[i]})
    at, need = {}, {g for g, _ in of.values()}
    for i, g in own.items():
        if g not in at or feats[i]["a"] > feats[at[g]]["a"]:
            at[g] = i
    D = daily[daily.site_no.isin(list(at)) & (daily.date >= "1995-01-01")]
    D = D.assign(day=pd.to_datetime(D.date)).pivot_table(index="day", columns="site_no", values="cfs").clip(lower=0.01)

    def ratio(g):
        s = np.log10(D[g])
        u = s.groupby(s.index.dayofyear).median().rolling(31, center=True, min_periods=1).median()
        return s - u.reindex(s.index.dayofyear).values
    lin = lambda c, v: np.interp(v, np.log10([a for a, _ in c]), [b for _, b in c])
    mark = lambda r: 100 * lin(PAR["high"], r) * lin(PAR["low"], r)

    def stands_for(b, a):                     # may b speak for a?
        x = pd.concat([ratio(a), ratio(b)], axis=1).dropna()
        x.columns = ["a", "b"]
        y, up = x[x.index >= "2020"], lambda t: t.b[t.a >= math.log10(2.5)] >= math.log10(2)
        h = up(y) if len(up(y)) >= 10 else up(x)
        return len(y) >= 300 and np.abs(mark(y.a) - mark(y.b)).mean() <= np.abs(mark(y.a) - mark(np.zeros(1))[0]).mean() / 3 and (len(h) < 10 or h.mean() >= 0.9)
    best = {}
    for a, i in at.items():
        name, d, seen = feats[i].get("n"), 0.0, set()
        j = start.get(key(lines[i][-1]), -1)
        while name and j >= 0 and j not in seen and d < FAR:
            seen.add(j)
            b = own.get(j)
            if b and b != a:
                if feats[j].get("n") == name and a in D and b in D and not {a, b} & warn:
                    for s, by in ((a, b), (b, a)):
                        if s in need and d < best.get(s, (0, FAR))[1] and stands_for(by, s):
                            best[s] = (by, d)
                break
            d += long(lines[j])
            j = start.get(key(lines[j][-1]), -1)
    out, b36, size = {}, lambda v: np.base_repr(int(v), 36).lower(), lambda i: feats[i]["a"] or 0
    for i, (g, m) in sorted(of.items()):
        if g in best:
            by, d = best[g]
            lo, hi = sorted((size(at[g]), size(at[by])))
            m = d - m if lo < size(i) < hi else d + m                      # between the two, or beyond its own
            if own.get(i) != by and m <= FAR:
                out.setdefault(by, []).append((i, max(0, m)))
    print("below dams, a second gauge on the river: " + (", ".join(f"{b} for {a} ({d:.0f} mi)" for a, (b, d) in sorted(best.items())) or "none") + f"; {sum(map(len, out.values())):,} reaches")
    return [[g, ",".join(b36(i - j) for (i, _), j in zip(q, [0] + [i for i, _ in q])), "".join(b36(round(m)) for _, m in q)] for g, q in sorted(out.items())]


def small_lines(feats, n0, cal, held):
    """the zoomed-out lines (tiles.py streams-lo, under zoom 10) of the creeks below dams: {k: the fields, v: [[their values, one text,
    the reaches' numbers]]}. Such a line has no number of its own, so the page can't give it today's look by it: it knows it by all the
    line carries (LO_KEYS), which is what alike lines are merged by. An ordinary creek of the same drainage, order, scores and 24
    half-months is the same line there, and gets the look too, under zoom 10 only: on the safe side. The values as tiles.py makes
    them (tests/test_not_known_today.py)."""
    import stocked, tiles, troutcal
    keys, by = [k for k in tiles.LO_KEYS if k != "cd"], {}
    for i in np.flatnonzero(np.asarray(held, bool)[:n0]):
        p = feats[i]
        c = troutcal.calendar(p, cal) if tiles.stream_minzoom(p) > 5 else None
        if not c:
            continue
        q = {k: p[k] for k in keys if p.get(k) is not None and p[k] != ""}
        q["hm"] = "".join(tiles.ALPHA[max(0, min(100, int(math.floor((p.get("fs") or 0) * h["score"] / 100 + 0.5))))] for h in c)
        hv = stocked.when_values(p.get("ss"), p.get("sx"), c)
        if hv:
            q["hs"] = "".join(tiles.ALPHA[max(0, min(100, v))] for v in hv)
        q = tiles.lo_props(q)
        by.setdefault("|".join(str(q.get(k, "")) for k in keys), []).append(int(i))
    return {"k": keys, "v": [[k, q] for k, q in sorted(by.items())]}


def big_water(path, about, sid, n0, km2, own, G, held, led={}, over=None):
    """what a card says of wading before, and without, today's numbers: [[a mask of the 24 half-months, bit 0 early January; which
    words; the reaches' numbers, each as its distance from the one before, base 36]]. pages.py puts it into the page itself.
      0, 1  big water: the usual flow alone is over the line from which the card calls wading dangerous (PAR wade[1]); 1 a gauge on
            the river says so, 0 an estimate
      and where the answer isn't no but not known (the overview, 2026-12-29: silence must not read as safe), on a stretch that
      drains at least as much as the smallest one that is ever big water on this map:
      2     below a dam or a pond, no gauge on the river
      3     below a dam (held: map_today.js's too), its usual flow under the line, today's not known
      4     a side channel, or a lake's second outlet, of a river of that size (r)
      5     below a diversion, no gauge
      6     an estimate just under the line (NEAR of it and more)
      7     below a canal that brings water in, no gauge (led_in()); big water, 0, in the half-months in which the canal's record and
            the creek's own flow together are over the line
    [] without the flow files.
    The usual flow: the reach's own gauge's, else the estimate; below a dam, where there is none, that of a gauge on the same
    river by the square mile (g, q: rivergauge.py), at twice the line where the gauge's drainage is over 1.5 times apart. A
    lake's water has no words, and a spring's run that carries far more than its land gives (over SPRING_RUN cfs a square
    mile, on under RUN_SQ sq mi) isn't big water: the line is for a usual creek of that size. (Until 2026-12-30 at any size: 44 miles
    of Jackson's Fish, Teton, Berry and Darby Creeks and others said nothing at up to 7.9 times the line.)
    A warning that an earlier table gave goes only where a measurement backs the lower figure: the flow file's keep, keepq
    (tools/today_test/flow_model/keepwords.py), the half-months, bit 0 early January, in which the words, or the quiet line, stay. With each river hidden, the real usual flow was over the
    line in 93 of 100 half-months where the estimate is (59 of Lexington's gauges), in 45 where it is at 0.85 to 1 of the line
    (67), in 9 at 0.7 to 0.85 (81), in 2 at 0.5 to 0.7 and in none below."""
    if not (os.path.exists(path) and os.path.exists(about)):
        return []
    z = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read()))), dtype={"g": str}).drop_duplicates("sid").set_index("sid").reindex(sid)
    j = json.load(open(about))
    ok, near_ = big_ok(j)
    if not ok:
        return []
    k50, n = PC.index(50), len(sid)
    col = lambda c, v: z[c] if c in z else pd.Series(v, index=z.index, dtype=object if v is None else float)
    med = {g[0]: 10 ** (g[5] + np.array(g[6]).reshape(24, -1)[:, k50] / 100) for g in G}
    sq = np.maximum(np.array(km2, float), 0.01) * 0.386102
    use = np.full((n, 24), np.nan)
    has = (z.l.notna() & ((z.x == 0) | (col("w", None) == "c"))).values      # (on clay the estimate is too high, if anything: it warns, but is never said)
    use[has] = np.exp((z.l.values[has, None] + np.array(j["shapes"], float)[z.s.values[has].astype(int)]) / 100)
    far, sure = np.ones(n), np.zeros(n, int)
    for i, (g, q) in enumerate(zip(col("g", None), col("q", np.nan))):
        if isinstance(g, str) and g in med:
            sure[i] = 1
            if not has[i]:
                use[i], far[i] = med[g] * q / 100, 2 if not 1 / 1.5 <= q / 100 <= 1.5 else 1
    for i, g in own.items():
        if g in med:
            use[i], sure[i] = med[g], 1
    line = PAR["wade"][1] * sq ** PAR["wade"][2]
    dry, known = np.arange(n) < n0, np.isfinite(use).all(1)                      # (dry: no lake's water)
    creek = dry & ~((np.where(known[:, None], use, 0).mean(1) > SPRING_RUN * sq) & (sq < RUN_SQ))
    kept = [(pd.to_numeric(col(c, 0.0), errors="coerce").fillna(0).values.astype(int)[:, None] >> np.arange(24) & 1 > 0) & dry[:, None] for c in ("keep", "keepq")]
    with np.errstate(invalid="ignore"):
        big = (use >= (line * far)[:, None]) & creek[:, None] | kept[0]
        near = ((use >= near_ * line[:, None]) & (creek & has & (sure == 0))[:, None] | kept[1]) & ~big
    why, held = col("w", None).values, np.asarray(held, bool)
    size = sq[big.any(1)].min() if big.any() else np.inf
    large = dry & (sq >= size)
    river = pd.to_numeric(col("r", np.nan), errors="coerce").values * 0.386102
    code = np.zeros(n, int)
    code[near.any(1)] = 6
    code[large & (held | (known & (why == "d")))] = 3
    code[large & ~known & (why == "v")] = 5
    code[large & ~known & (why == "d")] = 2
    code[dry & (why == "s")] = 0
    with np.errstate(invalid="ignore"):
        code[dry & (why == "s") & (river >= size)] = 4
    for i, v in led.items():
        if dry[i]:
            code[i] = 7
            if v is not None and known[i]:
                with np.errstate(invalid="ignore"):
                    big[i] |= use[i] + v >= line[i]
    groups, bits = {}, lambda row: int(sum(1 << h for h in np.flatnonzero(row)))
    for i in np.flatnonzero(big.any(1)):
        groups.setdefault((bits(big[i]), int(sure[i])), []).append(int(i))
    for i in np.flatnonzero(code):
        m = bits(near[i] if code[i] == 6 else ~big[i])
        if m:
            groups.setdefault((m, int(code[i])), []).append(int(i))
    print(f"big water at the usual flow: {int(big.any(1).sum()):,} reaches in some half-month ({int((big.any(1) & (sure == 1)).sum()):,} on a river with a gauge), "
          f"the smallest drains {size:.1f} sq mi; not known: " + ", ".join(f"{int((code == c).sum()):,} {t}" for c, t in
          ((2, "below a dam without a gauge"), (3, "below a dam, today's flow"), (4, "side channels"), (5, "below a diversion"), (6, "just under the line by an estimate"), (7, "below a canal that brings water in"))))
    b36 = lambda v: np.base_repr(v, 36).lower()
    if over is not None:                    # (for a map without flows in cfs: from how many times its usual on a creek is over the line, over_line() in map_today.js)
        with np.errstate(invalid="ignore", divide="ignore"):
            up = np.where((creek & ~held)[:, None] & ~big & (use < line[:, None]) & (use >= line[:, None] / 2.5), np.ceil(10 * line[:, None] / use) - 10, 0).astype(int)
        q = np.flatnonzero(up.any(1)).tolist()
        over += [",".join(b36(v - w) for v, w in zip(q, [0] + q)), "".join(b36(v) for v in up[q].ravel())]
    return [[m, s, ",".join(b36(v - w) for v, w in zip(q, [0] + q))] for (m, s), q in sorted(groups.items())]


def springs(path, curves, feats, map_out, G, sid):
    """what the page needs of the spring map (path: one row a reach, the miles under each answer, the answer) and of the
    thermometers that stood on the creeks (curves). {} without the file."""
    if not os.path.exists(path):
        return {}
    # (as text, base64 of the .gz: tools/test_site/deploy.sh loses track of a binary file that a patch adds)
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read()))), low_memory=False).drop_duplicates("sid").set_index("sid")
    cv = json.load(open(curves)) if os.path.exists(curves) else dict(curves=[], reach={}, flow_ordinary=[])
    fo, C = set(cv["flow_ordinary"]), SPRING_CODES
    why = d.why.fillna("")
    flow = why.str.contains("flow|gauge")
    code = pd.Series(0, index=d.index)
    a = d.answer
    code[a == "not_known"] = C["limestone"]
    code[(a == "not_known") & why.str.startswith(("steady water", "water temperature", "single flow"))] = C["steady"]
    code[(a == "not_known") & why.str.startswith("below a dam")] = C["dam"]
    code[a == "spring_measured"] = np.where(flow[a == "spring_measured"], C["spring_flow"], C["spring_temp"])
    code[a == "spring_likely"] = C["spring_likely"]
    # (steady water where no rock known for springs is near: measured, without a cause; the sum counts it as not known)
    code[a == "partly_measured"] = np.where(why[a == "partly_measured"].str.startswith("ground water"), C["ground"], C["partly"])
    code[a == "partly_likely"] = C["partly_likely"]
    code[a == "not_measured"] = np.where(flow[a == "not_measured"], C["not_flow"], C["not_temp"])
    code[a == "not_likely"] = np.where(why[a == "not_likely"].str.startswith("no limestone"), C["not_rock"], np.where(why[a == "not_likely"].str.startswith("limestone near"), C["not_lime"], C["not_along"]))
    code[code.index.isin(fo)] = C["spring_flow_not"]
    # (a spring one of the lists has beside the stretch, with no flow or none that is dated: the card can't say it knows of none)
    if "spring_mapped" in d:
        code[(code == C["not_rock"]) & (d.spring_mapped > 0)] = C["not_mapped"]
    known = pd.Index(sid).isin(d.index)
    s = np.where(known, code.reindex(sid).fillna(0).values, 0).astype(int)
    share = (d.spring_measured + d.spring_likely) / d.mi
    pt = share[(share > 0.05) & (share < 0.95)]
    part = {i: [int(round(100 * pt[z])), int(d.spring_part[z] == "lower part")] for i, z in enumerate(sid) if z in pt.index}
    u = {i: cv["reach"][z][:2] + ([cv["reach"][z][3]] if cv["reach"][z][3] else []) for i, z in enumerate(sid) if z in cv["reach"]}
    # a cold spring somebody measured, beside the stretch (0) or up to a mile upstream: deg F, tenths of a mile
    cs = {i: [int(d.cold_spring_f[z]), int(round(10 * d.cold_spring_mi[z]))] for i, z in enumerate(sid)
          if z in d.index and d.cold_spring_f[z] == d.cold_spring_f[z]} if "cold_spring_f" in d else {}
    # what a spring answer rests on where that is one temperature station or two: stations, days read, the years, tenths of a mile,
    # and 1 where they leave a doubt (one station, near the cut-off or far off; two that disagree), 2 where one well read station says spring-fed
    rs = {i: [int(d.rests_n[z]), int(d.rests_days[z]), int(d.rests_from[z]), int(d.rests_to[z]), int(round(10 * d.rests_mi[z])), int(d.rests_doubt[z])]
          for i, z in enumerate(sid) if z in d.index and d.rests_n[z] <= 2 and code[z] in (C["spring_temp"], C["spring_likely"], C["partly"])} if "rests_n" in d else {}
    # of 100 measured creeks like it, how many were steady though nothing points to springs (no spring rock and no measured
    # spring; limestone), and of the creeks below measured springs that give half their low flow: how many of how many were fed
    # at least in part
    odds = [int(m[0]) if len(m) else 0 for m in (why[a == w].str.extract(rf"^{k}.* (\d+) in 100", expand=False).dropna().values
                                                for w, k in (("not_likely", "no limestone"), ("not_likely", "limestone near")))]
    m = why[a == "partly_likely"].str.extract(r"^measured springs.* (\d+) of (\d+) such", expand=True).dropna().values
    odds.append([int(v) for v in m[0]] if len(m) else 0)
    # the gauges' own creeks: s spring-fed, p partly, o ordinary, u not known
    x, y, la = np.array([p["x"] for p in feats]), np.array([p["y"] for p in feats]), np.log10([max(p["a"], 0.01) for p in feats])
    kinds, K = "", {**{C[k]: "s" for k in ("spring_temp", "spring_flow", "spring_likely", "spring_flow_not")}, C["partly"]: "p", C["limestone"]: "u", C["steady"]: "u", C["dam"]: "u", C["ground"]: "u", C["partly_likely"]: "u", 0: "u"}
    for g in G:
        m = np.hypot((x - g[2]) * 69 * math.cos(math.radians(g[1])), (y - g[1]) * 69)
        near = np.flatnonzero((m < 0.6) & (np.abs(la - g[3]) < 0.12))
        kinds += K.get(int(s[near[np.argmin(m[near])]]), "o") if len(near) else "u"
    print(f"springs ({os.path.basename(path)}): {int(known.sum()):,} of {len(feats):,} reaches; {(d.spring_measured + d.spring_likely).sum():.1f} mi spring-fed; "
          f"a thermometer's own year on {len(u):,} reaches; gauges on spring creeks {kinds.count('s')}, partly {kinds.count('p')}, ordinary {kinds.count('o')}, not known {kinds.count('u')}")
    return dict(sp="".join(E(v) for v in s), part=part, cs=cs, rs=rs, odds=odds, cv="".join(E((v - 31) / 0.6) for c in cv["curves"] for v in c), u=u, gk=kinds)       # (cv: 24 characters a curve)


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
    lines = [f["geometry"]["coordinates"] for f in D["streams"]["features"] + ((D.get("streams_lake") or {}).get("features") or [])]
    arm, other = river_arms(feats, lines)
    del D
    if not cal:
        return None
    st = gpd.read_file(f"{flow}/gauge_sites.gpkg").drop_duplicates("site_no").set_index("site_no")
    st["km2"] = pd.to_numeric(st.drain_area_va, errors="coerce") * 2.589988
    live = [g for g in glist if g.isdigit() and g in st.index and st.km2[g] > 0]
    daily = pd.read_csv(need[1], dtype={"site_no": str})
    U = usual_flow(daily, live)
    held, v2 = held_back(flow, f"{map_out}/context/nid_dams.gpkg", shared.replace("/raw/", "/derived/") + "/lakes.gpkg")
    pt = gpd.GeoDataFrame({"s": live}, geometry=gpd.points_from_xy([glist[g][3] for g in live], [glist[g][2] for g in live]), crs=4326).to_crs(5070)

    def on_held(p, km2, m, held=held):         # the points on a held-back line of about their drainage
        j = gpd.sjoin(gpd.GeoDataFrame({"km2": km2}, geometry=p.geometry.buffer(m).values, crs=5070), held[["totdasqkm", "geometry"]])
        return set(j.index[np.abs(np.log(j.totdasqkm.clip(lower=0.05) / j.km2.clip(lower=0.05))) < 0.5])
    reg = on_held(pt, st.km2[live].values, 600)
    # (2: only by a store whose size nobody states. Such a gauge says nothing of an ordinary creek's score, but goes on speaking for the
    # warning of high water: without it Vermont lost 1,190 miles of red lines on 2026-12-30, 42 of 100 such lines rightly there)
    sure = on_held(pt, st.km2[live].values, 600, held[held.said >= DAM_DAYS])
    G = [[g, round(glist[g][2], 4), round(glist[g][3], 4), round(math.log10(st.km2[g]), 3), (1 if i in sure else 2) if i in reg else 0, round(U[g][0], 3),
          [int(round(100 * (x - U[g][0]))) for x in U[g][1].ravel()]] for i, g in enumerate(live) if g in U]
    TF = json.load(open(temp_file))
    T = TF["water"]
    held_g = {live[i] for i in reg}
    W = [[g, round(glist[g][2], 4), round(glist[g][3], 4), int(g in held_g), u] for g, u in T.items() if g in glist]
    # the reaches
    x, y = np.array([p["x"] for p in feats]), np.array([p["y"] for p in feats])
    rp = gpd.GeoDataFrame({"i": range(len(feats))}, geometry=gpd.points_from_xy(x, y), crs=4326).to_crs(5070)
    km2_ = np.array([max(p["a"], 0.05) for p in feats])
    dam = on_held(rp, km2_, 120)
    # (a braided river's line on the map can lie further from the national one: the Snake's by 195 m on 23 miles, which so had a number
    # from ordinary creeks near, 2026-12-30. Up to 600 m off the nearest national line of the stretch's own size says it, from 50 sq mi
    # on: beside a small creek another of its size runs that near)
    off = np.array(sorted(i for i in on_held(rp, km2_, 600) - dam if km2_[i] >= 130), int)
    if len(off):
        j = gpd.sjoin(gpd.GeoDataFrame({"i": off}, geometry=rp.geometry.values[off].buffer(600), crs=5070), v2[["totdasqkm", "days", "geometry"]])
        j = j[np.abs(np.log(j.totdasqkm.clip(lower=0.05) / km2_[j.i])) < 0.5]
        j["far"] = gpd.GeoSeries(rp.geometry.values[j.i], crs=5070).distance(gpd.GeoSeries(v2.geometry.reindex(j.index_right).values, crs=5070)).values
        j = j.sort_values("far").drop_duplicates("i")
        dam |= set(j.i[j.days >= DAM_DAYS].astype(int))
    # (where no national line of its size lies at a stretch, this measure can't say: then the flow file's own mark counts)
    sid = reach_ids(feats, map_out) if any(os.path.exists(p) for p in more_files(temp_file)) else None
    told = np.array(sorted(set(below_dam(flow_files(temp_file)[0], sid)) - dam), int) if sid is not None else np.array([], int)
    if len(told):
        j = gpd.sjoin(gpd.GeoDataFrame({"i": told}, geometry=rp.geometry.values[told].buffer(np.where(km2_[told] >= 130, 600, 120)), crs=5070), v2[["totdasqkm", "geometry"]])
        dam |= set(told.tolist()) - set(j.i[np.abs(np.log(j.totdasqkm.clip(lower=0.05) / km2_[j.i])) < 0.5].astype(int))
    more = dam_gaps(feats, lines, dam, {i for i, p in enumerate(feats) if p.get("g") in U and p["g"] not in {live[q] for q in reg}})
    print(f"below a dam though off the national line: {len(dam & set(off.tolist()))} reaches; by the flow file alone: {len(dam & set(told.tolist()))}; between two such: {len(more)}")
    dam |= more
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
    for i, j in [*arm.items(), *other.items()]:         # a dammed river's arms, and what may be one: never a number from creeks near
        fl[i] |= fl[j] & 4
    print(f"side arms that take their river's water: {len(arm)}, {sum(bool(fl[j] & 4) for j in arm.values())} of them a dammed river's; other arms and outlets with a dammed river near: {sum(bool(fl[j] & 4) for j in other.values())}")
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
    for i in side_arms(flow_files(temp_file)[0], sid) if sid is not None else []:
        own.pop(i, None)                    # (data["own"] too: the river's gauge says nothing of its side arm)
    led = led_in(shared, feats, lines, glist)
    for i in led:                           # (nor a gauge of the creek below a canal's mouth)
        own.pop(i, None)
    if TF.get("off"):                       # how far off its water temperature is by hand readings (tools/today_test/hand_temps.py),
        data["off"] = TF["off"]             # deg F, and under a square mile; without it Lexington's 3 and 4
    if TF.get("heat"):                      # ... and where it missed water of 68 and more: from which estimate on the card says so
        data["heat"] = TF["heat"]
    data["cw"] = corps_gauges(temp_file, [g[0] for g in G])
    data.update(flows(*flow_files(temp_file), sid, n0))
    if data.get("fl"):
        data["sq"] = true_sizes([p["a"] or 0 for p in feats], data["fl"])
    over = None if data.get("fl") else []
    data.update(big=big_water(*flow_files(temp_file), sid, n0, [p["a"] or 0 for p in feats], own, G, (fl & 4) > 0, led, over) if sid is not None else [],
                rv=river_gauges(*flow_files(temp_file), sid, (fl & 4) > 0, own, G, arm) if sid is not None else [])
    if over:
        data["ov"] = over
    data["arm"] = [i for i, j in sorted(arm.items()) if fl[j] & 4]
    data["hd"] = held_days(rp, km2_, dam, held)
    data["rv2"] = second_gauges(feats, lines, daily, own, (fl & 4) > 0, data["rv"])
    data["lo"] = small_lines(feats, n0, cal, (fl & 4) > 0)
    more = springs(*spring_files(temp_file), feats, map_out, G, sid)
    if more:
        data.update(more, slow=slow(daily[daily.site_no.isin([g[0] for g in G])], G))
    js = "window.TODAY=" + json.dumps(data, separators=(",", ":")) + ";\n"
    with open(path, "w") as f:
        f.write(js)
    print(f"today_data.js: {len(js):,} bytes ({len(gzip.compress(js.encode(), 9)):,} packed); {len(G)} gauges with a history of "
          f"their own ({sum(g[4] > 0 for g in G)} below dams), {len(W)} thermometers, {len(wx)} weather points; reaches {len(feats):,}: "
          f"{len(own)} with a gauge on their creek, {len(dam)} below dams, {int((~ok).sum())} without a calendar")
    return path


# ---- the numbers of the sum (map_today.js rate()). Where each comes from: tools/today_test/README.md
PAR = dict(
    gp=[60.0, 6.0, 0.08, 4.0],   # the blend of nearby gauges: miles, decades of drainage, noise, mean (hide-one test)
    reach=60, old=36, again=30,  # miles to the third gauge at most; the oldest reading kept, hours; minutes between updates
    oldq=12,                     # ... the hours a creek's flow counts. On days the creeks rise by a quarter or more a reading 12 hours old is 11 marks
                                 # off in Virginia and 14 in Vermont, one 36 hours old 26 and 25, the gauges near 10 and 13; of the high water
                                 # a 36 hours old one misses 43 and 62 in 100, the gauges near 7 (103 gauges; tools/today_test/gaps/oldread.py)
    olddam=6,                    # ... its age below a dam: Gathright went from 200 to 2,657 cfs within a day (2026-12-29). In 42 builds
                                 # none of 26 such gauges' 130 readings was over 2 hours behind (tools/today_test/gaps/late.py)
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
    # high water: from wade[0] x (sq mi)^wade[2] cfs on the card says to wade with care, from wade[1] x that on that wading
    # is dangerous, below both that the water is high for this creek. There depth x speed in the deepest, fastest part of a
    # usual creek of that size reaches 3.2 sq ft a second (0.3 m2/s), up to which water is "generally safe for vehicles,
    # people and buildings", and 6.5 (0.6), from which it is "unsafe for vehicles, children and the elderly": Australian
    # Institute for Disaster Resilience, Guideline 7-3 (2017), table 2, the strictest lines with a number found. US field
    # crews stay out from 10 (New Mexico Environment Department, SOP 7.0). The Weather Service's "6 inches of fast-moving
    # flood water" names no speed. The creeks' width: 64,995 USGS measurements at 831 places of the Lexington map, each place
    # hidden (11.2 and 30.3, rounded down). High water under the first line: 2,237 visits, none over 10, crews waded 98.5 %;
    # between: 3,837, 2.6 % over 10, a quarter over 6.5, waded 93 %; over the second: waded 32 % (tools/today_test/wading.py)
    wade=[10.5, 30.0, 0.37],
    # a spring's run that carries over this many cfs a square mile, on under `run` sq mi, has no quiet "wade only with care" line (map_today.js careLine())
    care=SPRING_RUN, run=RUN_SQ,
    stop=[65, 68], margin=2,     # deg F: brook, brown and rainbow trout; an estimate warns 2 deg sooner (94 % of 68+ readings caught)
    # a spring creek's flow (limestone): the share of the neighbours' news let through: of the last weeks, the months before,
    # a year and longer; one share for all where the slow parts aren't known; and the share of the season's own swing. Each
    # river hidden: 9.3 marks off, today's way 14.6, "as usual" 13.4 (4 rivers)
    spring=dict(flow=[0.46, 0.56, 0.91], one=0.56, season=0.35, half=[30, 365]),
    # how sure the flow is without a gauge: 8 days in 10 the real flow is the estimate x these, when the neighbours are dry
    # for the date, about usual, wet (z -0.674, 0.674)
    sure=dict(spring=[[.73, 1.71], [.68, 1.31], [.55, 1.65]], partly=[[.76, 1.79], [.70, 1.42], [.54, 1.61]],
              ordinary=[[.63, 1.53], [.68, 1.41], [.60, 1.70]], unknown=[[.58, 1.90], [.64, 1.50], [.53, 1.64]]),
    # water: the share of the nearby thermometers' news let through where the creek's own year is known (own), another's
    # within a mile (mile), or only its kind's (kind)
    heat=dict(k=dict(spring=dict(own=.50, mile=.51, kind=.42), partly=dict(own=.74), ordinary=dict(own=.84), unknown=dict(own=.66)),
              # how sure, deg F below and above the estimate (it 58 F or less, above): the day's warmest lands in it 8 days in
              # 10, on spring creeks 9 in 10 (few hot readings there, so its warm end is set wider). A warning goes by the warm
              # end. Readings of 68 F and more caught, on creeks left out: spring 97 % (own), 84 % (kind); ordinary 90 to 97 %
              sure=dict(spring_own=[[-3.3, 4.4], [-4.4, 4.1]], spring_mile=[[-5.5, 5.2], [-7.8, 2.8]], spring_kind=[[-5.2, 5.6], [-6.5, 5.5]],
                        partly_own=[[-3.4, 4.3], [-3.6, 3.4]], partly_today=[[-3.3, 5.6], [-4.5, 3.6]], ordinary_own=[[-3.2, 3.7], [-3.8, 3.9]],
                        unknown_own=[[-3.2, 3.7], [-3.8, 3.9]], ordinary_today=[[-4.3, 3.7], [-3.4, 4.6]], unknown_today=[[-3.6, 5.5], [-4.5, 5.5]])),
    decl=[round(23.45 * math.sin(math.radians(360 * (284 + dt.date(2027, h // 2 + 1, 23 if h % 2 else 8).timetuple().tm_yday) / 365)), 1) for h in DECL],
)


def spring_files(temp_file):
    b = temp_file[:-len(".json")]
    return f"{b}_springs.csv.gz.b64", f"{b}_curves.json"


def flow_files(temp_file):
    b = temp_file[:-len(".json")]
    return f"{b}_flow.csv.gz.b64", f"{b}_flow.json"


def true_sizes(km2, fl):
    """{stretch: sq mi} where the page's size, held in steps of a fifth (cols a), falls in another size class of the flow table than its own: at 4.73 sq
    mi held as 5.09 the wading words went by the smaller margin of the creeks over 5 (2026-12-31: 129 stretches of Vermont, 47 miles)."""
    edges = sorted({*fl["sq_mi"], *(fl.get("wade") or {}).get("sq_mi", [])})
    sq = np.maximum(np.asarray(km2, float), 0.01) * 0.386102
    held = 10 ** (np.clip(np.round((np.log10(sq / 0.386102) + 2) / 0.08), 0, 89) * 0.08 - 2) * 0.386102
    k = np.flatnonzero(np.searchsorted(edges, sq, "right") != np.searchsorted(edges, held, "right"))
    return {int(i): float(f"{sq[i]:.6g}") for i in k}


def held_days(rp, km2, dam, held):
    """[[days, 1 where more than one dam holds it, stretches]] for the card of a creek without a number today: how many days of its mean flow the
    dams above hold, two figures, by the nearest line of about its drainage; only where the dams' list states (nearly) all of that storage.
    stretches: their numbers in base 36, each but the first as the step from the one before (as rv's)."""
    import geopandas as gpd
    i = np.array(sorted(dam), int)
    h = held[held.said >= 0.9 * held.days]
    if not len(i) or not len(h):
        return []
    j = gpd.sjoin(gpd.GeoDataFrame({"i": i}, geometry=rp.geometry.values[i].buffer(np.where(km2[i] >= 130, 600, 120)), crs=rp.crs), h[["totdasqkm", "said", "one", "geometry"]])
    j = j[np.abs(np.log(j.totdasqkm.clip(lower=0.05) / km2[j.i])) < 0.5]
    j["far"] = gpd.GeoSeries(rp.geometry.values[j.i], crs=rp.crs).distance(gpd.GeoSeries(h.geometry.reindex(j.index_right).values, crs=rp.crs)).values
    out = {}
    for n, d, one in j.sort_values(["i", "far"]).drop_duplicates("i")[["i", "said", "one"]].itertuples(index=False):
        out.setdefault((int(float(f"{d:.2g}")), int(not one)), []).append(int(n))
    return [[d, m, ",".join(np.base_repr(b - a, 36).lower() for a, b in zip([0] + k, k))] for (d, m), k in sorted(out.items())]


def corps_gauges(temp_file, sites):
    """{o: office, s: {USGS gauge: the series of the same gauge at that office of the US Army Corps of Engineers}} for a map's gauges: what the page may ask for when USGS
    doesn't answer (map_today.js corps()). data/today/corps_gauges.csv lists by USGS number those whose daily means were within 5 % of
    USGS's on 95 of 100 days (Oct 2 to Nov 30, 2026: tools/today_test/gaps/corps2.py), of the Corps' offices whose gauges were also checked at the
    same quarter hour (12 gauges, 72 moments of Dec 29 to 31, at most 1.2 % off: corps3.py). The Northwest office's (Wyoming's four) aren't checked yet.
    One office a map, the one with most of its gauges: the page makes one request, and one that names no office had no answer in 40 seconds, the
    same with the office named had all 20 gauges in 0.6 (Dec 31, 2026: corps4.py)."""
    p = os.path.join(os.path.dirname(temp_file), "corps_gauges.csv")
    if not os.path.exists(p):
        return {}
    c = pd.read_csv(p, dtype=str)
    c = c[c.site.isin(sites)]
    if c.empty:
        return {}
    o = c.office.value_counts().sort_index(kind="stable").idxmax()
    return dict(o=o, s=dict(c[c.office == o][["site", "series"]].values))


def more_files(temp_file):
    return spring_files(temp_file) + flow_files(temp_file)


def refresh(map_out, shared, temp_file):
    """write(), unless today_data.js is newer than all it reads (seconds saved on a page-only change)."""
    path = f"{map_out}/today_data.js"
    src = [f"{map_out}/map3d_data.js", temp_file, os.path.abspath(__file__), f"{shared}/flow/gauges_daily.csv.gz"]
    src += [p for p in (*more_files(temp_file), os.path.join(os.path.dirname(temp_file), "corps_gauges.csv")) if os.path.exists(p)]
    if os.path.exists(path) and all(os.path.exists(p) and os.path.getmtime(p) <= os.path.getmtime(path) for p in src):
        return path
    return write(map_out, shared, temp_file)
