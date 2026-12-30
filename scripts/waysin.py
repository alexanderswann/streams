"""What the way in from the car goes along (06_map.py): the roads on it that are closed to cars, by name and by whose word, the gates it
passes, and the closed areas it crosses.

The approach times ride and walk roads closed to cars (08_hike.py; the user: fire roads are bikeable), and the access line said only "on closed
roads, fire roads or bike trails". read() follows each route (approach_routes.py's segments) over the lines that hold the closure:
  in force   a closure of today's lists the times count (07_road_closures.py: Angeles Crest Highway since December 2025)
  agency     a road or a gate an agency keeps closed to public vehicles (closuretable.GATES)
  Forest Service, OpenStreetMap   02e_access.py's class "bike" (closed to cars, open to bikes) and OSM's own tags
A road its Motor Vehicle Use Map opens to cars is open, whatever OSM's tag says (02e_access.py's class). Nothing is said of a road nobody calls closed.
"""
import os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
import roadclosures

STEP_M, ON_M = 15.0, 12.0     # a route is asked every STEP_M; a line within ON_M is the road it is on (approach_routes.SNAP_M draws it there)
SAY_M = 160.0                 # 0.1 mile: a closed road shorter than this on the way isn't named
GATE_M = 40.0                 # a gate this near the way in stands on it
OSM_SHUT = {"no", "private"}
PUBLIC = {f"{c}{x}" for c in ("motorway", "trunk", "primary", "secondary", "tertiary") for x in ("", "_link")} | {"residential", "living_street"}


def _name(v):
    return v.strip() if isinstance(v, str) and v.strip() else None


def lines(shared, raw_dirs, closures, crs):
    """The lines closed to cars: a GeoDataFrame (name, who, why, rank: the lower the better the source, gate: a gate's own point), in crs."""
    out = []
    ar_p = f"{shared}/access_roads.gpkg"
    open_ = None
    if os.path.exists(ar_p):
        a = gpd.read_file(ar_p).to_crs(crs)
        b = a[a.cls.eq("bike") & ~a.highway.eq("cycleway")]
        # the Forest Service's record closes its own small roads, not a street or a highway it has a number for (Ingleside Road, 13 miles of state
        # secondary in Virginia, is "closed" in it); where OSM's own tag closes one of those, the roads below have it
        b = b[b.fs_id.isna() | ~b.highway.isin(PUBLIC)]
        fs = b.fs_id.notna().to_numpy()
        out.append(gpd.GeoDataFrame({"name": b["name"].map(_name).to_numpy(), "who": np.where(fs, "Forest Service", "OpenStreetMap"), "rank": np.where(fs, 2, 3)}, geometry=b.geometry.values, crs=crs))
        open_ = a[a.cls.isin(["paved", "graded", "high_clearance"]) & a.open_dates.notna()]     # the Forest Service's map opens it to cars
    for d in raw_dirs:
        p = f"{d}/osm_roads.gpkg"
        if not os.path.exists(p):
            continue
        r = gpd.read_file(p).to_crs(crs)
        r = r[r.motor_vehicle.isin(OSM_SHUT) | (r.access.isin(OSM_SHUT) & ~r.motor_vehicle.isin(["yes", "permissive", "designated"]))]
        out.append(gpd.GeoDataFrame({"name": r["name"].map(_name).to_numpy(), "who": np.where(r.access.eq("private"), "private", "OpenStreetMap"), "rank": 4}, geometry=r.geometry.values, crs=crs))
    if closures is not None and len(closures):
        c = closures[closures.severity.eq("full closure") & closures.placed.astype(bool) & closures.in_season.astype(bool)].to_crs(crs)
        c = c[np.array([spot(x) is None for x in c.geometry], bool)]           # (a gate or a bridge is a point: gates())
        ag = c.gate.fillna("").ne("").to_numpy() if "gate" in c else np.zeros(len(c), bool)
        out.append(gpd.GeoDataFrame({"name": c.road.map(_name).to_numpy(), "who": c.source.to_numpy(), "rank": np.where(ag, 1, 0), "why": c.reason.to_numpy()}, geometry=c.geometry.values, crs=crs))
    out = [x for x in out if len(x)]
    if not out:
        return gpd.GeoDataFrame({"name": [], "who": [], "rank": [], "why": []}, geometry=[], crs=crs)
    g = pd.concat(out, ignore_index=True)
    if "why" not in g:
        g["why"] = None
    g = gpd.GeoDataFrame(g, crs=crs)
    if open_ is not None and len(open_):          # OSM's tag against the Forest Service's own map
        i, j = shapely.STRtree(open_.geometry.values).query(g.geometry.values, predicate="dwithin", distance=3)
        ov = {}
        O = open_.geometry.values
        for a_, b_ in zip(i, j):
            if g["rank"].iat[a_] >= 3 and a_ not in ov and shapely.length(shapely.intersection(g.geometry.iat[a_], shapely.buffer(O[b_], 3))) > 0.8 * shapely.length(g.geometry.iat[a_]):
                ov[a_] = True
        g = g[~np.isin(np.arange(len(g)), list(ov))].reset_index(drop=True)
    return g


def _follow(g, L):
    """For each of the routes' segments (g: LineStrings from the start toward the trailhead): [(line of L, metres on it)], from the trailhead's end."""
    geoms = g.geometry.to_numpy()
    n = np.maximum(np.ceil(shapely.length(geoms) / STEP_M).astype(int), 1)
    seg = np.repeat(np.arange(len(geoms)), n)
    k = np.concatenate([np.arange(x) for x in n]) if len(n) else np.zeros(0, int)
    step = shapely.length(geoms)[seg] / n[seg]
    pts = shapely.line_interpolate_point(geoms[seg], (k + 0.5) * step)
    i, j = shapely.STRtree(L.geometry.to_numpy()).query(pts, predicate="dwithin", distance=ON_M)
    out = [[] for _ in range(len(geoms))]
    if not len(i):
        return out
    d = np.round(shapely.distance(pts[i], L.geometry.to_numpy()[j]), 1)
    o = np.lexsort((d, L["rank"].to_numpy()[j], L["name"].isna().to_numpy()[j] & (L["rank"].to_numpy()[j] > 1), i))
    i, j = i[o], j[o]
    first = np.r_[True, i[1:] != i[:-1]]
    i, j = i[first], j[first]
    for p, q in zip(i[::-1].tolist(), j[::-1].tolist()):       # (the far end first: from the trailhead)
        s, m = int(seg[p]), float(step[p])
        if out[s] and out[s][-1][0] == q:
            out[s][-1][1] += m
        else:
            out[s].append([q, m])
    return out


def spot(g):
    """07's ring round a point closure as that point, or None for a stretch of road. (A file that holds lines of several parts gives the ring
    back as a line of one part, which roadclosures.is_spot doesn't know.)"""
    g = shapely.get_geometry(g, 0) if g is not None and g.geom_type == "MultiLineString" and shapely.get_num_geometries(g) == 1 else g
    g = shapely.linestrings(shapely.get_coordinates(g)) if g is not None and g.geom_type == "LinearRing" else g
    return shapely.centroid(g) if roadclosures.is_spot(g) else None


def _by(src):
    """A source inside brackets: "Cherokee NF (USFS) (as of Dec 17)" -> "Cherokee NF, as of Dec 17"."""
    return re.sub(r"\s*\((as of [^)]*)\)$", r", \1", re.sub(r"\s*\((?!as of)[^)]*\)", "", src))


def gates(closures, crs):
    """The points on roads that are kept shut, an agency's gate (closuretable.GATES) or a closed bridge: (points, their words)."""
    if closures is None or not len(closures):
        return np.array([], dtype=object), []
    pts, say = [], []
    for r, g in zip(closures.itertuples(), closures.to_crs(crs).geometry):
        p, src = spot(g), re.sub(r", 20\d\d\)$", ")", str(r.source))          # (with the day of a copy: "(as of Dec 17)")
        if p is None or r.severity != "full closure" or not r.in_season:
            continue
        said = str(r.reason or "")
        bridge = said.startswith("Bridge closed to all traffic")          # (closedbridges.reason(): the state's list or the national one)
        over = re.search(r"(?i)\bover (?:over )?(.+) \([^()]*\bbridge (?:list|inventory)\b", said)
        by = re.search(r"(?i)\(([^(),;]*\bbridge (?:list|inventory)\b[^(),;]*)", said)
        pts.append(p)
        say.append(f"Gate{{}}: {r.road} ({_by(src)})" if getattr(r, "gate", "") == "closed" else
                   f"Closed bridge{{}}: {_short(r.road) or 'a road'}" + (f" over {over[1]}" if over else "") + f" ({by[1] if by else _by(src)})" if bridge else
                   f"Closed{{}}: {_short(r.road)} ({_by(src)})")
    return np.array(pts, dtype=object), say


def read(map_out, ranges, L, gates=(np.array([], dtype=object), []), areas=()):
    """{(what, id): dict(roads=[(name, who, why, rank, metres)] in the order the way in takes them, gate_names=[(gate, metres from the start)],
    areas={place in `areas`: metres})} for the routes that run along a line of L, pass a gate or cross one of `areas` (outlines in the routes'
    crs). what: 'stream', 'drop', 'lake' (hike_route_starts.csv)."""
    out, (gpts, gsay) = {}, gates
    names, who, why, rank = (L[c].to_numpy() for c in ("name", "who", "why", "rank")) if len(L) else (None,) * 4
    for r in ranges:
        p, c = f"{map_out}/{r}/hike_routes.gpkg", f"{map_out}/{r}/hike_route_starts.csv"
        if not (os.path.exists(p) and os.path.exists(c)):
            continue
        g = gpd.read_file(p).sort_values("seg").reset_index(drop=True)
        st = pd.read_csv(c, usecols=["what", "id", "seg"])
        on = _follow(g, L) if len(L) else [[] for _ in range(len(g))]
        ln, par = g.length.to_numpy(), g.parent.to_numpy()
        at = np.zeros(len(g))                       # metres from the trailhead to each segment's near end
        for s in range(len(g)):                     # (numbered parents first)
            if par[s] >= 0:
                at[s] = at[par[s]] + ln[par[s]]
        gate = [[] for _ in range(len(g))]
        if len(gpts):
            for a, b in zip(*shapely.STRtree(g.geometry.to_numpy()).query(gpts, predicate="dwithin", distance=GATE_M)):
                gate[b].append((int(a), float(at[b] + ln[b] - shapely.line_locate_point(g.geometry.iat[b], gpts[a]))))
        inside = [[] for _ in range(len(g))]
        for n, area in enumerate(areas):
            hit = shapely.STRtree(g.geometry.to_numpy()).query(area, predicate="intersects")
            for b, m in zip(hit, shapely.length(shapely.intersection(g.geometry.to_numpy()[hit], area))):
                if m > 0:
                    inside[b].append((n, float(m)))
        memo = {}

        def to(s):
            """What the way to segment s's far end goes along: ({(name, who): [metres, L's row, first metre]}, {gate: metre}, {area: metres})."""
            chain = []
            while s >= 0 and s not in memo:
                chain.append(s)
                s = int(par[s])
            got = memo.get(s, ({}, {}, {}))
            for s in reversed(chain):
                if on[s] or gate[s] or inside[s]:
                    a, b, c_ = {k: list(v) for k, v in got[0].items()}, dict(got[1]), dict(got[2])
                    for j, m in on[s]:
                        k = (names[j], "private" if who[j] == "private" else "")
                        if k in a:
                            a[k][0] += m
                            if rank[j] < rank[a[k][1]]:
                                a[k][1] = j
                        else:
                            a[k] = [m, j, at[s]]
                    for x, m in gate[s]:
                        b[x] = min(m, b.get(x, np.inf))
                    for x, m in inside[s]:
                        c_[x] = c_.get(x, 0.0) + m
                    got = (a, b, c_)
                memo[s] = got
            return got
        for w, i, s in zip(st.what, st.id.astype(str), st.seg):
            if s < 0:
                continue
            a, b, c_ = to(int(s))
            roads = [(k[0], who[v[1]], why[v[1]] if isinstance(why[v[1]], str) else None, int(rank[v[1]]), v[0]) for k, v in sorted(a.items(), key=lambda x: x[1][2])]
            if roads or b or c_:
                out[(w, i)] = dict(roads=roads, gate_names=[(gsay[x], m) for x, m in sorted(b.items(), key=lambda x: x[1])], areas=c_)
    return out


# ---- the words ----
_KIND = re.compile(r"(?i)\b(?:road|rd|street|st|drive|dr|lane|ln|way|avenue|ave|trail|tr|spur|loop|highway|hwy|parkway|motorway|truck|grade|boulevard|court|circle|pike|route|access|path|line|cutoff|bypass|connector|ramp|bridge|fr|fs|usfs|sr|sr-\d+|us|i-\d+)\b\.?")


def _short(name):
    """A road's name on a card: "SR-2 (North / South)" is SR-2, "T-328 CREPS ROAD" T-328 Creps Road, "ROAD" no name, a parkway without its mileposts."""
    if not isinstance(name, str) or re.fullmatch(r"(?i)\s*(?:road|street|unnamed road)?\s*", name):
        return None
    n = re.sub(r",? milepost [\d.\u2013-]+$", "", re.sub(r"\s*\((?:(?:North|South|East|West)[^)]*|CLOSED)\)\s*$", "", name)).strip()
    return re.sub(r"\b[A-Z]{3,}\b", lambda m: m[0].capitalize(), n) if n.upper() == n and re.search(r"[A-Z]{3}", n) else n


def closed_m(w):
    """The metres of a way in (read()) on roads closed to cars; private ones apart."""
    return sum(x[4] for x in w["roads"] if x[1] != "private") if w else 0.0


def ride_words(w, ride_m):
    """What a ride goes along: ' on roads closed to cars' where nearly all of it does, ' partly on ...' where some, else fire roads or bike trails."""
    m = min(closed_m(w), ride_m)
    n = len([x for x in w["roads"] if x[1] != "private" and x[4] >= SAY_M]) if w else 0
    if m < SAY_M:
        return " on fire roads or bike trails"
    return (" on " if m > 0.8 * ride_m else ", partly on ") + ("a road" if n == 1 else "roads") + " closed to cars"


def _same_name(a, b):
    """True for two spellings of a road's name, by the words and numbers that tell it from another."""
    long_ = lambda n: re.sub(r"(?i)\bmt\b\.?", "mountain", re.sub(r"(?i)\bck\b\.?|\bcr\b\.?(?=\s+(?:rd|road))", "creek", str(n or "")))
    x, y = roadclosures.words_of(long_(a)), roadclosures.words_of(long_(b))
    return bool(x[0] or x[1]) and x == y


def tail(w, mi):
    """What the access line says after its steps: ['Closed to cars on the way: Smith Creek Road 1.6 mi', 'Gate at the start: ...', ...]. mi: units.mi."""
    if not w:
        return []
    out, shut = [], {}
    for name, who, why, rank, m in w["roads"]:
        if who != "private":
            n = _short(name)
            k = (f"{n} (a road)" if n and rank >= 2 and not _KIND.search(n) else n, _by(who) if rank <= 1 else "")
            # one road under two spellings ("Round Mt Road" in the Forest Service's record, "Round Mountain Road" in OpenStreetMap) is told once
            k = next((o for o in shut if o[1] == k[1] and n and _same_name(o[0], k[0])), k)
            shut[k] = shut.get(k, 0.0) + m
    named = sorted(((k, m) for k, m in shut.items() if k[0] and m >= SAY_M), key=lambda x: -x[1])
    rest = sum(shut.values()) - sum(m for _, m in named[:2])
    if sum(shut.values()) >= SAY_M:
        say = [f"{k[0]} {mi(m / 1000)}" + (f" ({k[1]})" if k[1] else "") for k, m in named[:2]]
        if rest >= SAY_M:
            say.append(f"{mi(rest / 1000)} of {'other roads' if say else 'road without a name'}")
        out.append("Closed to cars on the way: " + (", ".join(say[:-1]) + " and " + say[-1] if len(say) > 1 else say[0]))
    own = sum(x[4] for x in w["roads"] if x[1] == "private")
    if own >= SAY_M:
        out.append(f"{mi(own / 1000)} of the way is a road marked private (OpenStreetMap)")
    for name, m in w.get("gate_names", [])[:2]:
        out.append(name.format(f" {mi(m / 1000)} from the start" if m >= SAY_M else " at the start"))
    return out


# ---- what depends on the day: rows of the page's list of dated rules (accesssites.orders: t the sentence, z its last day, y the days of each year) ----
_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_NOTE = re.compile(r"^(?P<road>.*?) (?P<listed>listed )?closed(?P<kind> for winter| for the season| \(mud\)| \(weather\))?(?P<rest>, reopening was due .*| until .*)?$")


def _day(d):
    return f"{_MON[d.month - 1]} {d.day}"


def _on(src, read):
    """The day a closure's list was read: a copy's own ("(as of Dec 17)"), else the build's (datetime)."""
    import datetime as dt
    return dt.datetime.fromisoformat(roadclosures.read_day(src, f"{read:%Y-%m-%d %H:%M}")) if read and "(as of " in str(src) else read


def drive_notes(text, closures, read):
    """09_drive.py's note on a trailhead ("Teton Park Road closed for winter until Apr 30 (as of Dec 19)": today's closures its drive runs on that the
    summer times don't count) as dated rules, one a road. closures: judged()'s; read: when their lists were read (datetime). A closure judged()
    left out, over within the day, says nothing."""
    out = []
    if not isinstance(text, str) or closures is None or not len(closures):
        return out
    for piece in re.sub(r"\s*\(as of [^)]*\)", "", text).split("; "):
        m = _NOTE.match(piece.strip())
        if not m:
            continue
        end = piece.strip()[len(m["road"]):]
        c = closures[closures.note.map(lambda x: isinstance(x, str) and x.endswith(end))] if "note" in closures else closures.iloc[:0]
        same = c[c.note.eq(piece.strip())]
        c = same if len(same) else c
        if not len(c):
            continue
        r = c.iloc[0]
        on = _on(r["source"], read)
        t1, road, src = roadclosures.moment(r["end"]), m["road"], roadclosures.source(r["source"])
        t1 = t1 or roadclosures.said_end(r["reason"], on)
        if m["kind"] == " (weather)" or roadclosures.weather_only(r["reason"], t1):
            t, e = f"On the way by car: {road} was closed for weather on {_day(on)}. Look it up before you go.", None
        elif m["listed"]:
            t, e = f"On the way by car: {road} was still on the list of closed roads on {_day(on)}, though it was to open{m['rest'][len(', reopening was due'):]}.", None
        else:
            why = {" for winter": " for the winter", " (mud)": " for mud"}.get(m["kind"], m["kind"] or "")
            t = f"On the way by car: {road} is closed{why}" + (f" until {_day(t1)}{f', {t1.year}' if t1.year > on.year + 1 or t1 - on > pd.Timedelta(days=300) else ''}." if t1 is not None else "; its list gives no day it opens.")
            e = f"On the way by car: {road} was to open {_day(t1)}. Look it up before you go." if t1 is not None else None
        out.append({"t": t, "s": src, "u": roadclosures.PAGES.get(src), "d": f"{_day(on)}, {on.year}", "k": "care", **({"z": f"{t1:%Y-%m-%d}", "e": e} if e else {})})
    return out


def _windows(v):
    """The Forest Service's "04/01-05/16,10/01-12/31" (its vehicle map's days open) as [((4, 1), (5, 16)), ...]; [] for a year-round one or none."""
    w = [(int(a), int(b), int(c), int(d)) for a, b, c, d in re.findall(r"(\d\d)/(\d\d)-(\d\d)/(\d\d)", str(v or ""))]
    return [] if not w or any(x == (1, 1, 12, 31) for x in w) else [((a, b), (c, d)) for a, b, c, d in w]


_N = [0, 31, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]        # (a leap year's days, so Feb 29 has its own)


def _shut_days(w):
    """The days of the year outside the windows, as the page reads them: ["12-16", "03-31"], a first and a last day for each stretch."""
    open_ = np.zeros(366, bool)
    for (a, b), (c, d) in w:
        i, j = _N[a - 1] + b - 1, _N[c - 1] + d - 1
        if i <= j:
            open_[i:j + 1] = True
        else:
            open_[i:] = open_[:j + 1] = True
    if open_.all() or not open_.any():
        return []
    md = lambda k: (lambda m: f"{m + 1:02d}-{k - _N[m] + 1:02d}")(max(x for x in range(12) if _N[x] <= k))
    out = []
    for k in range(366):
        if not open_[k] and open_[k - 1]:
            e = k
            while not open_[(e + 1) % 366]:
                e = (e + 1) % 366
            out += [md(k), md(e)]
    return out


def road_season(road, dates, who="car"):
    """A road's days by the Forest Service's vehicle map as a dated rule, or None: "Forest Road 3N17 is open to cars Apr 1 to Dec 15 only"."""
    w = _windows(dates)
    y = _shut_days(w) if w else []
    if not y:
        return None
    n = sum((_N[c - 1] + d) - (_N[a - 1] + b) + (1 if (a, b) <= (c, d) else 367) for (a, b), (c, d) in w)
    say = [f"{_MON[a - 1]} {b} to {_MON[c - 1]} {d}" for (a, b), (c, d) in w]
    cars = "high-clearance vehicles" if str(dates).startswith("high") else "cars"
    name = _short(road) or "The road"
    if n <= 7:         # (Plumas and Tahoe give "01/01-01/02": no season, a road opened by order only)
        return {"t": f"Where the way in starts, the Forest Service's vehicle map opens {name[0].lower() + name[1:] if name == 'The road' else name} to {cars} on {say[0]} only: ask the forest before you drive it.",
                "s": "Forest Service, motor vehicle use map", "k": "care"}
    return {"t": f"{name}, where the way in starts, is open to {cars} {', '.join(say[:-1]) + ' and ' + say[-1] if len(say) > 1 else say[0]} only.", "s": "Forest Service, motor vehicle use map", "k": "care", "y": y}


def start_seasons(lat, lon, roads, crs, near_m=20.0):
    """For each start point: its road's season (road_season), or None: where a road open all year is as near, the car stands on that one.
    roads: 02e_access.py's access_roads.gpkg."""
    out = [None] * len(lat)
    if roads is None or not len(roads) or not len(lat):
        return out
    r = roads[roads.cls.isin(["paved", "graded", "high_clearance", "dirt", "4wd"])].to_crs(crs)
    dated = r[r.open_dates.map(lambda v: bool(_windows(v)))]
    if not len(dated):
        return out
    rest = r[~r.index.isin(dated.index)]
    pts = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).to_crs(crs).values
    D, T = dated.geometry.to_numpy(), shapely.STRtree(dated.geometry.to_numpy())
    i, j = T.query_nearest(pts, max_distance=near_m, all_matches=False)
    d0 = shapely.distance(pts[i], D[j])
    d1 = np.full(len(i), np.inf)
    if len(rest):
        a, b = shapely.STRtree(rest.geometry.to_numpy()).query_nearest(pts[i], max_distance=near_m, all_matches=False)
        d1[a] = shapely.distance(pts[i][a], rest.geometry.to_numpy()[b])
    for k, q, near, other in zip(i, j, d0, d1):
        if near <= other - 1:
            out[k] = road_season(dated["name"].iat[q], dated.open_dates.iat[q])
    return out


def start_gates(lat, lon, closures, crs, read, near_m=20.0, seasons=None):
    """For each start point: the seasonal gate an agency keeps on its road (closuretable's "season"), as a dated rule, or None. A list known only
    from a copy ("(as of Dec 17)": fspages.py) says that day, and nothing where the vehicle map has the road's season (seasons: start_seasons). "Seasonal closure
    January 2nd - April 1st" gives the days of each year; one whose agency gives no days says so."""
    from closuretable import _window
    out = [None] * len(lat)
    g = closures[closures.gate.eq("season")] if closures is not None and len(closures) and "gate" in closures else None
    if g is None or not len(g) or not len(lat):
        return out
    pts = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).to_crs(crs).values
    for i, j in zip(*shapely.STRtree(g.to_crs(crs).geometry.to_numpy()).query_nearest(pts, max_distance=near_m, all_matches=False)):
        r, src = g.iloc[j], roadclosures.source(g.source.iat[j])
        held = "(as of " in str(r.source)
        if held and seasons is not None and seasons[i]:
            continue
        said = re.match(r"(?i)seasonal closure ([^(:]*)", str(r.reason or ""))
        w = _window(said[1]) if said else None
        name = _short(r.road) or "The road"
        t = {"t": f"{name}, where the way in starts, is closed to cars {_MON[w[0][0] - 1]} {w[0][1]} to {_MON[w[1][0] - 1]} {w[1][1]}.", "y": [f"{w[0][0]:02d}-{w[0][1]:02d}", f"{w[1][0]:02d}-{w[1][1]:02d}"]} if w else \
            {"t": f"{name}, where the way in starts, has a gate that is open only part of the year; the agency gives no days."}
        out[i] = {**t, "s": src, "u": roadclosures.PAGES.get(src), "k": "care", **({"d": f"{_day(on)}, {on.year}"} if (on := _on(r.source, read)) else {})}
    return out


def crossing(r, m, mi):
    """A closed area's rule on a way in that runs m metres through it."""
    return {**r, "t": f"The way in runs {mi(m / 1000)} through a closed area. " + r["t"], "k": "care"}


def asof(rc, day):
    """What the access times' line says of road closures (rc: 07's road_closures.json): the day the lists were read, and where they named none that they
    did, for a list that names none doesn't say that the roads are open."""
    d = f"{_MON[day.month - 1]} {day.day}"
    if not rc.get("feeds"):
        return "no list of road closures read for this area"
    if not rc.get("closures"):
        # ("feeds" counts the lists set up for the area, not those that answered: 07_road_closures.py)
        return f"no closed road here on the lists we could read on {d}; a forest, park or county road can be closed all the same"
    return f"road closures as of {d}, winter ones not counted"


def undated(text):
    """What th_closed says besides what the page says by its dates (drive_notes, start_gates): a start at a closed place or in closed land; None for nothing."""
    if not isinstance(text, str):
        return None
    keep = [x for x in text.split(" \u00b7 ") if not re.search(r"\(as of [^)]*\)$|has a gate that is open only part of the year \(|is closed (?:the )?(?:end |early |mid|late )?[- ]?(?:of )?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* .*\(", x)]
    return " \u00b7 ".join(keep) or None
