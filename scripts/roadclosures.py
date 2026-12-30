"""The roads a closure closes (08_hike.py, 09_drive.py; 07_road_closures.py draws the closures).

A closure comes as a line drawn along its road: the feed's own line, or 07's route between its two ends. The road it
closes is the stretch of each road line that runs along it: within BUF_M of it, for as far along the closure as
ALONG_M, or as most (MOST) of the road line's own length or of the closure's (a short piece of the closed road between
two junctions, a closed bridge). "Along" is measured on the closure (the distance between where the stretch's ends fall
on it), so a road that only meets or crosses the closure stays open. Cutting BUF_M around the closure out of every road
severed the roads it met: Teton Park Road where the Jenny Lake Loop joins it, Lower Gros Ventre Road at the foot of
Mormon Row (2026-11-22).
A spot closure (07 draws a point closure as a ring SPOT_R m round it) closes every road through the ring, as before:
which road at the point is closed isn't known.
"""
import datetime as dt, re
import numpy as np, shapely

BUF_M, ALONG_M, MOST = 25.0, 100.0, 0.8
SPOT_MAX = 400.0      # 07's rings are 2 pi x 60 m = 377 m round; a closed loop shorter than this is a spot closure


def is_spot(g):
    """True for 07's ring round a point closure."""
    return g is not None and g.geom_type == "LineString" and g.is_ring and g.length < SPOT_MAX


def closing(lines, closures):
    """For each road line of `lines`: the indices of the `closures` (lines) that close it, by the module's rule."""
    lines = np.asarray(lines, dtype=object)
    out = [[] for _ in range(len(lines))]
    if not len(lines):
        return out
    tree = shapely.STRtree(lines)
    for j, cg in enumerate(np.asarray(closures, dtype=object)):
        if cg is None or cg.is_empty:
            continue
        if is_spot(cg):
            for i in tree.query(cg.buffer(BUF_M), predicate="intersects"):
                out[i].append(j)
            continue
        hit = {}
        for part in shapely.get_parts(cg):            # each piece of the closure measured on itself
            if part.geom_type != "LineString" or part.length == 0:
                continue
            buf = part.buffer(BUF_M)
            ii = tree.query(buf, predicate="intersects")
            for i in ii:
                ov = shapely.get_parts(lines[i].intersection(buf))
                ov = [p for p in ov if p.geom_type == "LineString" and p.length > 0]
                run = sum(abs(part.project(shapely.Point(p.coords[0])) - part.project(shapely.Point(p.coords[-1])))
                          for p in ov)
                need = min(ALONG_M, MOST * lines[i].length, MOST * part.length)
                if run >= need:
                    hit[i] = True
        for i in hit:
            out[i].append(j)
    return out


def buffers(closures):
    """The BUF_M buffer of each closure: the stretch of a road it closes is the part inside it."""
    return [g.buffer(BUF_M) if g is not None and not g.is_empty else shapely.Polygon() for g in np.asarray(closures, dtype=object)]


def cut(lines, closures):
    """The road lines with the stretches their closures close taken out (other lines unchanged)."""
    lines = np.asarray(lines, dtype=object).copy()
    bufs = buffers(closures)
    for i, js in enumerate(closing(lines, closures)):
        if js:
            lines[i] = lines[i].difference(shapely.union_all([bufs[j] for j in js]))
    return lines


def closed_parts(lines, closures, pad=5.0):
    """(row indices, the closed stretch of each of those lines, `pad` m longer at the ends)."""
    lines = np.asarray(lines, dtype=object)
    bufs = buffers(closures)
    rows, geoms = [], []
    for i, js in enumerate(closing(lines, closures)):
        if js:
            rows.append(i)
            geoms.append(lines[i].intersection(shapely.union_all([bufs[j].buffer(pad) for j in js])))
    return np.array(rows, dtype=int), geoms


# ---- what a closure's words say of its road (06_map.py; 07_road_closures.py asks named_in) ----
_CLOSED = re.compile(r"\b[A-Z][\w'.]+ (?:Road|Rd|Drive|Dr|Trail|Highway|Hwy|Parkway|Pkwy|Lane|Loop) (?:is|are|remains?) (?:\w+ )?closed\b")
_KIND = re.compile(r"(?i)\b(?:road|rd|drive|dr|motor nature trail|trail|highway|hwy|parkway|pkwy|lane|loop)\b\.?")


def _name(road):
    return " ".join(_KIND.sub(" ", str(road or "")).lower().split())


def tell(cl):
    """The closures (07's rows) without what isn't theirs: of one notice for several roads, a road's reason leaves out the sentence that says
    others are closed and not it ("Little Greenbrier Road: Heintooga Ridge Road, Parson Branch Road and Rich Mountain Road are closed"); and a
    road whose name is only the end of another's on the same notice (Greenbrier Road, of Little Greenbrier Road) and that no sentence names
    isn't on it."""
    if cl is None or not len(cl):
        return cl
    cl = cl.copy()
    names, gone = [_name(r) for r in cl.road], []
    same = [tuple(str(v) for v in x) for x in cl[["source", "reason", "start", "end"]].itertuples(index=False)]
    for i, (n, why) in enumerate(zip(names, cl.reason)):
        if not n or not isinstance(why, str):
            continue
        parts = why.split(" \u00b7 ")
        keep = [p for p in parts if not _CLOSED.search(p) or n in p.lower()]
        if len(keep) == len(parts):
            continue
        if any(j != i and same[j] == same[i] and names[j].endswith(" " + n) for j in range(len(names))):
            gone.append(i)
        cl.iloc[i, cl.columns.get_loc("reason")] = " \u00b7 ".join(keep)
    return cl.drop(cl.index[gone]).reset_index(drop=True) if gone else cl


def notice(words, names, key):
    """[(road, what the notice says of it)] of the roads of `names` that a notice for several roads names. words: its title and its texts; key(name): the
    pattern of a name. The longest names first, each taken out of the text once found: "Little Greenbrier Road" doesn't close Greenbrier Road.
    What it says of a road is the title and the sentence that names it, not another road's."""
    parts = [" ".join(re.sub(r"<[^>]+>|&nbsp;", " ", str(w or "")).split()) for w in words]
    left, out = " \u00b6 ".join(parts), []
    for nm in sorted(names, key=lambda n: (-len(str(n).split()), -len(str(n)), n)):
        k = key(nm)
        if not k or not re.search(k, left, re.I):
            continue
        left = re.sub(k, " \u00b6 ", left, flags=re.I)
        said = [s.strip() for p in parts[1:] for s in re.split(r"(?<=[.!?;])\s+", p) if re.search(k, s, re.I)]
        said = next((s for s in sorted(said, key=lambda s: ("closed" not in s.lower(), len(s))) if len(s) <= 300), None)
        out.append((nm, " \u00b7 ".join(dict.fromkeys(x for x in (parts[0], said) if x)) or None))
    return sorted(out)


# ---- what a list's words and dates say of a closure: 07_road_closures.py asks as it writes them, 06_map.py for the lists written before ----
EVENTS = {"Virginia 511", "TDOT SmartWay", "Georgia 511", "NCDOT (DriveNC)", "New England Compass (VTrans)", "Idaho 511 (ITD)", "Caltrans", "DelDOT", "MDOT SHA", "WSDOT"}
PASSING_DAYS = 2.0        # a closure shorter than this is over before a map built once a week is read
_INCIDENT = re.compile(r"(?i)\b(?:crash|accident|collision|disabled|stalled|overturned|jack-?knifed|incident|debris|vehicle fire|police activity|congestion)\b")
_WEATHER = re.compile(r"(?i)\b(?:weather|snow(?:fall)?|ice|icy|high water|flood(?:ed|ing)|fog|wind)\b")
_WINDOWS = re.compile(r"(\d+) scheduled windows")
_WAYS = r"(north|south|east|west)"
_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%m %d %y %I:%M %p", "%m/%d %y %I:%M %p", "%m/%d/%Y %I:%M %p", "%m/%d/%Y")


def source(s):
    """A closure's source without the day of its last good copy (netfetch.asof)."""
    return re.sub(r"\s*\(as of [^)]*\)$", "", str(s or ""))


def moment(v):
    """A list's date as every closure carries it, "2026-12-31 00:00": the counties write "12 31 26 12:00 AM", "01/15 23 06:31 PM", "12/01/2026
    03:20 PM"; None for none ("TBD", "indefinite", blank)."""
    t = " ".join(str(v or "").split())
    for f in _FORMATS:
        try:
            return dt.datetime.strptime(t, f)
        except ValueError:
            pass
    return None


def shuts(words):
    """What a message says is closed: "full closure", "full closure (one direction)", "lane / one-way", None where only a shoulder is, "" where it
    doesn't say. ("The west right shoulder is closed" was a closed interstate: 07 looked for "is closed", and the times went round it.)"""
    t = str(words or "")
    ways = {w.lower() for w in re.findall(rf"(?i)\ball {_WAYS}\w* lanes? (?:is|are) (?:closed|blocked)", t)}
    alone = rf"(?i)\bclosure of the {_WAYS}bound lanes?\b|\b{_WAYS}bound (?:lanes? )?(?:is |are )?closed\b"
    if re.search(r"(?i)\b(?:road|highway|bridge) (?:is |was |remains )?closed\b(?! at night)|\bclosed to (?:all |through |thru )?traffic\b|\ball (?:travel )?lanes (?:are |is )?(?:closed|blocked)\b", t) or len(ways) > 1:
        return "full closure"
    if ways or re.search(alone, t):
        return "full closure (one direction)"
    if re.search(r"(?i)\balternating\b|\blanes?\b[^.;]*\b(?:closed|closures?|blocked)\b|\bgetting by\b|\bone[- ]lane\b", t):
        return "lane / one-way"
    return None if re.search(r"(?i)\bshoulders?\b[^.;]*\bclosed\b", t) else ""


def passing(src, words, start, end, read):
    """Why a closure is over within hours or a day or two, or None: a crash, a disabled truck, a day's weather, one shift's work. A map built once a
    week can't tell of it, and the times (for mid-July) don't count it. start, end: datetimes or None; read: when the list was read."""
    if start is not None and end is not None:
        n = int(m[1]) if (m := _WINDOWS.search(str(words or ""))) else 1       # (07 joins a job's nights into one line)
        if (end - start) / n < dt.timedelta(days=PASSING_DAYS if n == 1 else 3):
            return "a job of hours"
    if end is None and source(src) in EVENTS and (start is None or read is None or read - start < dt.timedelta(days=7)):
        if _INCIDENT.search(str(words or "")):
            return "an incident"
        if _WEATHER.search(str(words or "")):
            return "the day's weather"
    return None


_homes = None


def at_home(src, geom, crs, near_m=300.0):
    """The part of a closure that lies on its own land: a park that closes roads by their names alone (data/outlines/parks.geojson) closes its own
    Rich Mountain Road, not the five others of that name 30 to 90 miles away. Any other closure as it is; None where nothing of it does."""
    global _homes
    if _homes is None:
        import geopandas as gpd, os
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "outlines", "parks.geojson")
        _homes = gpd.read_file(p) if os.path.exists(p) else gpd.GeoDataFrame({"source": []}, geometry=[], crs=4326)
    h = _homes[_homes.source.eq(source(src))]
    if not len(h) or geom is None:
        return geom
    land = h.to_crs(crs).geometry.iloc[0].buffer(near_m)
    keep = [p for p in shapely.get_parts(shapely.get_parts(geom)) if p.intersects(land)]
    return (keep[0] if len(keep) == 1 else shapely.union_all(keep)) if keep else None


def judged(cl, crs):
    """07's closures as a map may show them: (the rows, {why: how many left out}). Each keeps what its list says, with `start` and `end` as dates
    ("" for none), `severity` by its own words, `mi` its whole length in miles (the map cuts it at its edge), `est` 1 where the end is a list's
    guess or a long job's (it "was to end"), 0 where it ends with its hours. The gates (`gate`) pass as they are."""
    if cl is None or not len(cl):
        return cl, {}
    cl, out = cl.copy(), {}
    m = cl.to_crs(crs)
    gate = cl["gate"].fillna("").ne("").to_numpy() if "gate" in cl else np.zeros(len(cl), bool)
    keep, sev, a_, b_, est, geo = np.ones(len(cl), bool), list(cl.severity), list(cl.start), list(cl.end), [0] * len(cl), list(cl.geometry)
    for i, r in enumerate(cl.itertuples()):
        if gate[i]:
            continue
        src, start, end, read = source(r.source), moment(r.start), moment(r.end), moment(getattr(r, "fetched", None))
        a_[i], b_[i] = start and f"{start:%Y-%m-%d %H:%M}" or "", end and f"{end:%Y-%m-%d %H:%M}" or ""
        why = passing(src, r.reason, start, end, read)
        if why is None and src in ("Virginia 511", "San Bernardino County DPW"):
            s = shuts(r.reason)
            sev[i], why = (sev[i], "only a shoulder closed") if s is None else (s or sev[i], None)
        if why is None and src == "SCDOT" and not _WATER.search(str(r.reason)):
            why = "a bridge over another road"
        if why is None and src == "FHWA National Bridge Inventory" and re.match(r"(?i)\s*(?:I|US|Interstate)[ -]?\d", str(r.road)):
            why = "an interstate or US highway in the yearly bridge list only"
        if why is None:
            g = at_home(src, m.geometry.iat[i], crs)
            if g is None:
                why = "another road of the same name"
            elif g is not m.geometry.iat[i] and shapely.length(g) < 0.99 * shapely.length(m.geometry.iat[i]):
                geo[i] = gpd_one(g, crs, cl.crs)
        if why:
            keep[i] = False
            out[why] = out.get(why, 0) + 1
            continue
        est[i] = int(end is not None and (src not in EVENTS or start is None or end - start > dt.timedelta(days=7)))
    cl["severity"], cl["start"], cl["end"], cl["est"] = sev, a_, b_, est
    cl = cl.set_geometry(geo, crs=cl.crs)
    cl["mi"] = (cl.to_crs(crs).length / 1609.344).round(2)
    return cl[keep].reset_index(drop=True), out


def gpd_one(g, crs, to):
    import geopandas as gpd
    return gpd.GeoSeries([g], crs=crs).to_crs(to).iloc[0]


_WATER = re.compile(r"(?i)\b(creek|river|run|branch|fork|brook|stream|kill|cr\.?|riv\.?|br\.?|trib\w*)\b")      # (closuretable's bridges: over water only)


# where a list's own page is, for a closure's card and a way in's line
PAGES = {"Blue Ridge Parkway (NPS)": "https://www.nps.gov/blri/planyourvisit/roadclosures.htm", "Great Smoky Mountains NP": "https://www.nps.gov/grsm/planyourvisit/conditions.htm",
         "Grand Teton NP": "https://www.nps.gov/grte/planyourvisit/roads.htm", "Caltrans": "https://roads.dot.ca.gov/", "LA County DPW": "https://dpw.lacounty.gov/roadclosures/",
         "Virginia 511": "https://511.vdot.virginia.gov/", "NCDOT (DriveNC)": "https://drivenc.gov/", "TDOT SmartWay": "https://smartway.tn.gov/", "Georgia 511": "https://511ga.org/",
         "New England Compass (VTrans)": "https://newengland511.org/", "Idaho 511 (ITD)": "https://511.idaho.gov/", "Cherokee NF (USFS)": "https://www.fs.usda.gov/r08/cherokee/conditions/road-construction",
         "National Forests in North Carolina": "https://www.fs.usda.gov/r08/northcarolina/about-area/faqs/seasonal-closures"}


def weather_only(words, end):
    """A closure for weather with no end: the Parkway's gates shut for ice and open days later, so it is said of the day it was read, not of today."""
    return end is None and bool(re.search(r"(?i)\bweather\b", str(words or ""))) and not re.search(r"(?i)\bwinter closure\b|\bseason", str(words or ""))


_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def said_end(words, now):
    """The day a closure's own words give for its end ("closed November 1 to April 30", "until mid-May"), or None: 07_road_closures.py's text_end()."""
    m = re.search(r"(?i)\b(?:to|until|till|through|thru)\s+(?:(mid|early|late)[\s-]*)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*(\d{1,2})?(?!\d)(?:st|nd|rd|th)?(?:,?\s*(20\d\d))?", str(words or ""))
    if not m:
        return None
    mon = _MONTHS.index(m[2].lower()) + 1
    last = (dt.date(2001, mon % 12 + 1, 1) - dt.timedelta(days=1)).day
    day = int(m[3]) if m[3] and 1 <= int(m[3]) <= last else {"early": 5, "mid": 15, "late": 25}.get((m[1] or "").lower(), last)
    if m[4]:
        return dt.datetime(int(m[4]), mon, day, 23, 59)
    return min(d for d in (dt.datetime(y, mon, day, 23, 59) for y in (now.year - 1, now.year, now.year + 1)) if d >= now - dt.timedelta(days=60))


def read_day(src, fetched):
    """The day a closure's list was read, "2026-12-18": its last good copy's (netfetch.asof: "(as of Dec 18)") or the build's."""
    f = moment(str(fetched)[:16])
    m = re.search(r"\(as of ([A-Z][a-z]{2})[a-z]* (\d{1,2})(?:, (\d{4}))?\)", str(src or ""))
    if not m or f is None:
        return str(fetched)[:10]
    d = dt.datetime(int(m[3]) if m[3] else f.year, _MONTHS.index(m[1].lower()) + 1, int(m[2]))
    return f"{d.replace(year=d.year - 1) if not m[3] and d > f + dt.timedelta(days=1) else d:%Y-%m-%d}"
