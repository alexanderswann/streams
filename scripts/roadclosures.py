"""The roads a closure closes (08_hike.py, 09_drive.py; 07_road_closures.py draws the closures).

A closure comes as a line drawn along its road: the feed's own line, or 07's route between its two ends. The road it
closes is the stretch of each road line that runs along it: within BUF_M of it, for as far along the closure as
ALONG_M, or as most (MOST) of the road line's own length or of the closure's (a short piece of the closed road between
two junctions, a closed bridge). "Along" is measured on the closure (the distance between where the stretch's ends fall
on it), so a road that only meets or crosses the closure stays open. Cutting BUF_M around the closure out of every road
severed the roads it met: Teton Park Road where the Jenny Lake Loop joins it, Lower Gros Ventre Road at the foot of
Mormon Row (2026-11-22).
A spot closure (07 draws a point closure as a ring 60 m round it: a bridge, a gate) closes one road at the point, not every road through the
ring (it did until 2026-12-30: a bridge of MLK Jr. Drive shut the Schuylkill Expressway beside it, a town bridge Vermont's Route 12): the road
it names, by name or number; else the nearest small road without a number; none where all are bigger. An agency's gate stands at the mouth of its
own service road, and shuts neither a street nor the public road it opens on (spot_roads).
"""
import datetime as dt, re
import numpy as np, shapely, shapely.ops

BUF_M, ALONG_M, MOST = 25.0, 100.0, 0.8
RING_M = 85.0         # a ring's reach: its 60 m and BUF_M
SPOT_MAX = 400.0      # 07's rings are 2 pi x 60 m = 377 m round; a closed loop shorter than this is a spot closure


def ring(g):
    """07's ring round a point closure, as a line, or None. (GeoPackages of mixed layers give it back as a multi-line of one part.)"""
    if g is not None and g.geom_type == "MultiLineString" and shapely.get_num_geometries(g) == 1:
        g = shapely.get_geometry(g, 0)
    return g if g is not None and g.geom_type in ("LineString", "LinearRing") and g.is_ring and g.length < SPOT_MAX else None


def is_spot(g):
    """True for 07's ring round a point closure."""
    return ring(g) is not None


_BIG = {f"{c}{x}" for c in ("motorway", "trunk", "primary", "secondary") for x in ("", "_link")}
_SMALL = {"service", "track", "path", "footway", "cycleway", "bridleway"}
_TYPES = re.compile(r"(?i)\b(?:state game lands?|road|rd|street|st|avenue|ave|drive|dr|lane|ln|highway|hwy|parkway|pkwy|route|rte|rt|trail|bridge|gate|the|north|south|east|west|[nsew]|"
                    r"closed|state|county|township|twp|town|forest|service|co|sr|cr|us|tr|fs|fr|over|near|jr|sr)\b\.?")


def words_of(name):
    """The words of a road's name that tell it from another ("T-328 CREPS ROAD" -> {"creps"}), and its numbers ("SR 1456" -> {"1456"})."""
    t = re.sub(r"\([^)]*\)", " ", str(name or "")).lower()
    return {w for w in re.findall(r"[a-z]{3,}", _TYPES.sub(" ", t))}, set(re.findall(r"\d+", t))


def spot_roads(p, road, gate, lines, cand, names, classes, refs=None):
    """The road lines (of `cand`, indices into lines) a spot closure at p closes. refs: 02e's roads near by (name, ref, geometry), which carry the
    numbers a range's own roads don't."""
    cand = [i for i in cand if lines[i] is not None and not lines[i].is_empty]
    if not cand:
        return []
    far = {i: shapely.distance(lines[i], p) for i in cand}
    want, nums = words_of(road)
    name = lambda i: names[i] if isinstance(names[i], str) else ""
    # by name: every line of that name through the ring
    hit = [i for i in cand if want and want & words_of(name(i))[0] and len(want & words_of(name(i))[0]) >= min(len(want), len(words_of(name(i))[0]))]
    if not hit and nums and not gate and refs is not None and len(refs):      # by number
        for r in refs[refs.ref.notna() & refs.geometry.distance(p).lt(RING_M)].itertuples():
            if nums & set(re.findall(r"\d+", str(r.ref))) and ("interstate" in str(road).lower() or not re.match(r"I[ -]?\d", str(r.ref))):
                hit += [i for i in cand if same_road(lines[i], r.geometry, p)]
    if hit:
        return sorted(set(hit))
    if gate:
        near = [i for i in cand if classes[i] in _SMALL or classes[i] == "unclassified" and not name(i)]
    else:
        numbered = refs[refs.ref.notna()].geometry.values if refs is not None and len(refs) else []
        near = [i for i in cand if classes[i] not in _BIG and not any(same_road(lines[i], g, p) for g in numbered)]
    if not near:
        return []
    k = min(near, key=lambda i: far[i])
    # ... and the other pieces and copies of that road (a way is split at its bridges; two ranges carry the same one)
    return [i for i in near if i == k or same_road(lines[i], lines[k], p) or name(k) and name(i) == name(k)]


def same_road(a, b, p, tol=3.0):
    """True where two lines are the same road at p: the nearest point of either lies on the other."""
    q = shapely.line_interpolate_point(a, shapely.line_locate_point(a, p)) if a.geom_type == "LineString" else shapely.ops.nearest_points(a, p)[0]
    return shapely.distance(b, q) < tol and shapely.distance(p, q) < RING_M


def closing(lines, closures, roads=None, said=None, refs=None):
    """For each road line of `lines`: the indices of the `closures` (lines) that close it, by the module's rule. roads: (names, classes) of the
    lines; said: (road, gate) of the closures; refs: see spot_roads. Without roads and said a spot closes every road through its ring."""
    lines = np.asarray(lines, dtype=object)
    out = [[] for _ in range(len(lines))]
    if not len(lines):
        return out
    tree = shapely.STRtree(lines)
    for j, cg in enumerate(np.asarray(closures, dtype=object)):
        if cg is None or cg.is_empty:
            continue
        if (rg := ring(cg)) is not None:
            hit = tree.query(shapely.Polygon(rg).buffer(BUF_M), predicate="intersects")
            if roads is not None and said is not None:
                hit = spot_roads(shapely.Polygon(rg).centroid, said[0][j], said[1][j], lines, hit, roads[0], roads[1], refs)
            for i in hit:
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
    return [shapely.Polygon() if g is None or g.is_empty else (g if ring(g) is None else shapely.Polygon(ring(g))).buffer(BUF_M) for g in np.asarray(closures, dtype=object)]


def cut(lines, closures, roads=None, said=None, refs=None):
    """The road lines with the stretches their closures close taken out (other lines unchanged)."""
    lines = np.asarray(lines, dtype=object).copy()
    bufs = buffers(closures)
    for i, js in enumerate(closing(lines, closures, roads, said, refs)):
        if js:
            lines[i] = lines[i].difference(shapely.union_all([bufs[j] for j in js]))
    return lines


def closed_parts(lines, closures, pad=5.0, roads=None, said=None, refs=None):
    """(row indices, the closed stretch of each of those lines, `pad` m longer at the ends)."""
    lines = np.asarray(lines, dtype=object)
    bufs = buffers(closures)
    rows, geoms = [], []
    for i, js in enumerate(closing(lines, closures, roads, said, refs)):
        if js:
            rows.append(i)
            geoms.append(lines[i].intersection(shapely.union_all([bufs[j].buffer(pad) for j in js])))
    return np.array(rows, dtype=int), geoms


# ---- the roads no visitor's car may use in mid-July, whatever closure lists say ----
SHUT_TAGS = {"no", "private", "forestry", "agricultural", "permit", "official", "emergency", "delivery"}        # OSM's access and motor_vehicle


def open_on(dates, md="07-15"):
    """True where the Forest Service's vehicle map opens a road to cars on the day md ("cars 04/01-12/15,..."; a window may run over New Year),
    False where not, None where it gives no dates or a stub of a few days ("01/01-01/02"), which says nothing."""
    m = re.match(r"cars ([\d/,\- ]+)$", str(dates or "").strip())
    w = re.findall(r"(\d\d)/(\d\d)-(\d\d)/(\d\d)", m[1]) if m else []
    if not w:
        return None
    w = [(f"{a}-{b}", f"{c}-{d}") for a, b, c, d in w]
    day = lambda x: (int(x[:2]) - 1) * 30.4 + int(x[3:])
    if sum((day(b) - day(a)) % 365 for a, b in w) < 10:
        return None
    return any(a <= md <= b if a <= b else md >= a or md <= b for a, b in w)


def fs_ridden(roads):
    """Which of a range's roads (OSM's: highway, access) a Forest Service record can turn into a ride: the small ones, a private one never (a ski resort's
    service road at Teton Village, private in OSM and closed to cars in the record, was ridden like a public one, 20 minutes too fast): [bool]."""
    return (roads.highway.isin(["service", "unclassified"]) & ~roads.access.fillna("").eq("private")).to_numpy()


def fs_shut(ar):
    """The Forest Service's roads (02e's access_roads.gpkg) shut to cars in mid-July: on its record of roads closed to the public (class "bike"
    there), or open by its vehicle map in other months only. Its small roads: not a street or a highway it also has a number for."""
    fs = ar.fs_id.notna().to_numpy() & ~ar.highway.isin(_BIG | {"tertiary", "tertiary_link", "residential", "living_street", "cycleway"}).to_numpy()
    off = np.array([open_on(d) is False for d in ar.open_dates], bool) if "open_dates" in ar else np.zeros(len(ar), bool)
    return ar[fs & (ar.cls.eq("bike").to_numpy() | off)]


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
         "National Forests in North Carolina": "https://www.fs.usda.gov/r08/northcarolina/about-area/faqs/seasonal-closures",
         "PennDOT bridge list": "https://gis.penndot.gov/paprojects/", "SCDOT closed bridge list": "https://www.scdot.org/content/dam/scdot-legacy/inside/pdf/planning/ClosedBridgeList.pdf",
         "FHWA National Bridge Inventory": "https://www.fhwa.dot.gov/bridge/nbi.cfm"}


def weather_only(words, end):
    """A closure for weather with no end: the Parkway's gates shut for ice and open days later, so it is said of the day it was read, not of today."""
    return end is None and bool(re.search(r"(?i)\bweather\b", str(words or ""))) and not re.search(r"(?i)\bwinter closure\b|\bseason", str(words or ""))


_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


# (whole names or their short forms: "to Marion", "through Augusta" are places)
_M = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?"
_END = re.compile(rf"(?i)(?:\b(?:to|until|till|through|thru)\s*|\b{_M}\s*(?:\d{{1,2}})?(?:st|nd|rd|th)?\s*[-\u2013\u2014]\s*)(?:(mid|early|late)[\s-]*)?({_M})\s*(\d{{1,2}})?(?!\d)"
                  r"(?:st|nd|rd|th)?(?:,?\s*(20\d\d))?")
_SHUTS = re.compile(r"(?i)\b(?:clos(?:ed|ure|ures|es|ing)|unplowed|not (?:be )?open|won't open|(re)?open\w*)\b")


def text_end(words, now):
    """The day a closure's own words give for its end, and how to say it ("closed November 1 to April 30" -> Apr 30, "Apr 30"; "until mid-May" ->
    May 15, "mid-May"), or (None, None). Only what is said of the closure counts: "groomed road is open to skiing from mid-December to mid-March. The
    road is closed to vehicles Nov. 1-Apr. 30" ends on April 30 (Teton Park Road, until 2026-12-30: March 15). Of several days the last. Without a
    year it is the next such day, or the last one if that was under two months ago (notes not yet updated after the reopening)."""
    found = []
    for part in re.split(rf"\s\u00b7\s|(?<=[.;!?])(?<!\b(?i:jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\.)(?<!(?i:sept)\.)\s+(?=[A-Z])", str(words or "")):
        for m in _END.finditer(part):
            before = [x for x in _SHUTS.finditer(part[:m.start(2)])]
            of = "open" if before and re.match(r"(?i)open", before[-1][0]) else "shut" if before else ""
            if of == "open":
                continue
            mon = _MONTHS.index(m[2][:3].lower()) + 1
            last = (dt.date(2001, mon % 12 + 1, 1) - dt.timedelta(days=1)).day
            day = int(m[3]) if m[3] and 1 <= int(m[3]) <= last else {"early": 5, "mid": 15, "late": 25}.get((m[1] or "").lower(), last)
            end = dt.datetime(int(m[4]), mon, day, 23, 59) if m[4] else \
                min(d for d in (dt.datetime(y, mon, day, 23, 59) for y in (now.year - 1, now.year, now.year + 1)) if d >= now - dt.timedelta(days=60))
            name = dt.date(2001, mon, 1).strftime("%b")
            found.append((of == "shut", end, f"{m[1].lower()}-{name}" if m[1] and not m[3] else f"{name} {day}" if m[3] else name))
    return max(found)[1:] if found else (None, None)


def said_end(words, now):
    """The day alone (text_end)."""
    return text_end(words, now)[0]


def read_day(src, fetched):
    """The day a closure's list was read, "2026-12-18": its last good copy's (netfetch.asof: "(as of Dec 18)") or the build's."""
    f = moment(str(fetched)[:16])
    m = re.search(r"\(as of ([A-Z][a-z]{2})[a-z]* (\d{1,2})(?:, (\d{4}))?\)", str(src or ""))
    if not m or f is None:
        return str(fetched)[:10]
    d = dt.datetime(int(m[3]) if m[3] else f.year, _MONTHS.index(m[1].lower()) + 1, int(m[2]))
    return f"{d.replace(year=d.year - 1) if not m[3] and d > f + dt.timedelta(days=1) else d:%Y-%m-%d}"
