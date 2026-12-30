"""What each road is to a visitor's car: which Forest Service record is its own, what it takes to get up it, whether cars may use it in mid-July,
and its season in words. 02e_access.py asks as it makes the road layers; drivenet.py, 06_map.py and the checks (audit/scripts/roads_say.py) read the
same rules. No area settings here, so tests load it alone.

1. WHOSE RECORD (marks). A Forest Service line lies along the road it is a record of, and also beside and across others: the nearest line within
   80 ft over most of a road was taken for its record whatever either was called, so 2.6 miles of Southeast Bull Run Road, a county road, were
   "closed to cars" by the record of spur 1010056 "Camp Howard", and West Virginia's Route 112 by that of Forest Road 112. Now the names and the
   numbers are compared too, and the record must run along the road, not across it (its length on the road).
2. WHAT IT TAKES (classes). The vehicle map's "open to passenger vehicles" says who may drive, not what gets through. The order of the evidence,
   by the 3,800 miles of forest road on the 14 maps whose surface OpenStreetMap's mappers wrote down (miles, 2026-12-30):
       kept up as        smooth enough for any car   rough, normal cars pass   high clearance or worse
       level 2 (2,340)              2 %                       15 %                      83 %
       level 3   (870)             22 %                       59 %                      19 %
       level 4   (200)             62 %                       37 %                       1 %
   a gravel surface alone doesn't lift a level 2 road (263 miles of it: 13 %, 44 %, 43 %), nor does track grade 2 (196 miles: 9 %, 51 %, 40 %).
   So: a fire closure; closed to cars; paved (by OpenStreetMap or the Forest Service); how smooth its mappers found it; the maintenance level;
   the vehicle map where it is for high-clearance vehicles only; then OpenStreetMap's track grade and surface.
3. CARS IN MID-JULY (car): "no" closed to them, by its tags, the Forest Service's record or the months of its vehicle map; "yes"; "" nothing says.
4. SEASONS (season, words_open, words_shut): the vehicle map's dates and OpenStreetMap's conditions as a visitor reads them.
"""
import difflib, re
import numpy as np, pandas as pd, shapely

MATCH_M, STEP_M = 25.0, 25.0       # a record's line is this near its road; read at points this far apart
SHARE, SHARE_ELSE = 0.6, 0.8       # ... over this share of the road; over this one where their names differ (a track known by a trail's name)
ALONG = 0.5                        # ... and running its way: this share of the road's length, measured on the record
SHARE_LOW = 0.25                   # a level that holds on this share of a road is what it takes to get up it
SEASON_DAY = "07-15"               # the times are for mid-July
BIG = {"motorway", "trunk", "primary", "secondary", "tertiary"}
HIGHWAYS = BIG - {"tertiary"}      # through roads, which are the Forest Service's own only where they are called so
CROSSING_M = 100.0                 # a piece this short beside a record of another name is a bridge over that road, or a crossing
DRAWN = 1.5                        # a record's line this many times as long as the record says lies on other roads too

# ---- 1. names and numbers ----
_TYPES = re.compile(r"\b(?:road|rd|drive|dr|street|st|avenue|ave|av|lane|ln|highway|hwy|parkway|pkwy|route|rte|rt|trail|trl|tr|way|loop|lp|spur|spr|"
                    r"circle|cir|court|ct|place|pl|boulevard|blvd|turnpike|pike|national|forest|forestry|service|development|public|private|fire|truck|"
                    r"usfs|nfsr|nfs|fs|fr|nf|fdr|fsr|sr|cr|county|state|access|acc|to|the|of|and|old|new|upper|lower|up|lo|main|mainline|"
                    r"north|south|east|west|northeast|northwest|southeast|southwest|ne|nw|se|sw|[nsew]|alt|alternate|alternative|ext|extension|jct|junction)\b")
_ABBR = {"cr": "creek", "crk": "creek", "ck": "creek", "mtn": "mountain", "mt": "mountain", "mtns": "mountain", "mountains": "mountain", "fk": "fork",
         "frk": "fork", "rdg": "ridge", "rg": "ridge", "br": "branch", "spg": "spring", "spgs": "spring", "sprgs": "spring", "springs": "spring", "lk": "lake",
         "lks": "lake", "lakes": "lake", "r": "river", "rvr": "river", "riv": "river", "cg": "campground", "cmpgrd": "campground", "cpgd": "campground",
         "ltl": "little", "lil": "little", "bg": "big", "lkt": "lookout", "lo": "lookout", "mdw": "meadow", "mdws": "meadow", "meadows": "meadow",
         "cyn": "canyon", "cnyn": "canyon", "cany": "canyon", "hol": "hollow", "holw": "hollow", "hlw": "hollow", "gul": "gulch", "flt": "flat",
         "flats": "flat", "pt": "point", "pk": "peak", "vly": "valley", "bch": "beach", "is": "island", "wf": "fork", "nf": "fork", "sf": "fork", "ef": "fork"}
# the words many roads share: they tell no road from another
_WEAK = {"creek", "mountain", "fork", "ridge", "branch", "spring", "lake", "river", "campground", "little", "big", "lookout", "meadow", "canyon", "hollow",
         "gulch", "flat", "point", "peak", "valley", "beach", "island", "run", "gap", "knob", "butte", "hill", "draft", "camp", "bridge", "park", "picnic", "area",
         "trailhead", "top", "side", "cutoff", "tie", "through", "thru", "saddle", "summit", "basin", "pass", "house", "left", "right", "middle", "horse"}
_FS_NO = re.compile(r"\b(?:NF|F ?R|FS|FSR|NFSR|FDR|NFD|NFS|USFS)[ -]?#?(\d[\w.\-/]*)|"
                    r"\b(?:national\s+)?(?:forest|public|usfs|fs|fr)\s+(?:service\s+|development\s+)?(?:road|rd|route|highway)?\s*#?(\d[\w.\-/]*)", re.I)
_TOWNSHIP_NO = re.compile(r"(?<![\w.])(\d{1,3}[NSEW]\d{1,3}\w*)(?![\w.])", re.I)          # California's forests: 24S50, 2N16Y
_OTHER_NO = re.compile(r"\b(?:US|I|SR|CR|SH|CH|TH|SSR|SC|[A-Z]{2})[ -]?\d+", 0)


def _key(no):
    return re.sub(r"[^0-9A-Z]", "", str(no or "").upper())


def _runs(no):
    """A number by its parts, without their leading zeros: 7S78 is the record's 07S078, 85-02-02 its 0085-002-02."""
    return tuple(int(x) if x.isdigit() else x for x in re.findall(r"\d+|[A-Z]+", str(no or "").upper()))


def fs_numbers(name, ref):
    """The Forest Service numbers a road's own name and ref give ("Forest Road 1010", "NF 3520-620", "24S50")."""
    out = set()
    for t in (name, ref):
        if isinstance(t, str):
            out |= {(a or b).upper() for a, b in _FS_NO.findall(t)} | {x.upper() for x in _TOWNSHIP_NO.findall(t)}
    return {x for x in out if _key(x)}


def other_number(ref):
    """True where a road's ref is another system's number: a state's, a county's, a US highway's ("WV 112", "SR 658")."""
    return isinstance(ref, str) and any(not re.match(r"(?:NF|FR|FS|TR|FH|FD)\b", x[0]) for x in re.finditer(_OTHER_NO, ref))


def same_number(mine, fsid):
    """Do the numbers a road carries hold the record's? Oregon and Washington write a road's last three figures alone (NF 620 for 3520620) and its first figures
    for the main road (NF 1010 for 1010000, NF 12 for 1200000); the Rockies' forests put a district's figure first (264 for 20264)."""
    k = _key(fsid)
    if k and any(_runs(a) == _runs(fsid) for a in mine):
        return True
    return bool(k) and any(a.lstrip("0") == k.lstrip("0") or a.ljust(len(k), "0") == k or (len(a) in (3, 4) and len(k) >= 5 and k.endswith(a)) for a in map(_key, mine))


def words(name):
    """(the words of a name that tell a road from others, the common ones), abbreviations written out."""
    t = re.sub(r"[_./]+", " ", str(name).lower()) if isinstance(name, str) else ""
    t = re.sub(r"'s\b|'", "", t)
    got = [_ABBR.get(w, w) for w in re.findall(r"[a-z]+", re.sub(r"\b\w*\d\w*\b", " ", t)) if not _TYPES.fullmatch(w) or w in ("lo", "nf") and w in _ABBR]
    got = [w for w in got if len(w) > 2]
    return [w for w in got if w not in _WEAK], [w for w in got if w in _WEAK]


def _alike(a, b):
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a))) or \
        (min(len(a), len(b)) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8)


def same_road(name, ref, fsid, fsname):
    """1 where a road's name or number is the record's, -1 where they are different roads' names or numbers, 0 where one of them has none."""
    mine = fs_numbers(name, ref)
    if same_number(mine, fsid):
        return 1
    (a, aw), (b, bw) = words(name), words(fsname)
    if (a and b and (any(_alike(x, y) for x in a for y in b) or _alike("".join(a), "".join(b)))) or len(set(aw) & set(bw)) >= (2 if a and b else 1):
        return 1
    if (a or aw) and (b or bw) or mine or other_number(ref):
        return -1
    return 0


def marks(roads, ref, closing=False):
    """For each road (rows with name, ref, highway, geometry) the row of `ref` (a Forest Service layer: id, name, geometry, and seg_length, the record's own
    length in miles) that is its record, or -1, and the share of the road it runs along: (rows, shares). A record in several pieces counts whole; the row
    is the piece with most of the road. Where the two are called differently (OpenStreetMap has Cold Spring Road, the Forest Service "Doublecamp-Jake
    Best") the record still tells how the road is kept, if it runs along SHARE_ELSE of it and its line is no longer than the record says it is (Camp
    Howard: 1.3 miles by its record, drawn along 3.3 miles of two county roads), but never for a road with another system's number; and a record
    of roads closed to the public (`closing`) closes no highway and no street of another name. A highway (HIGHWAYS) takes a record only by its own name or
    number and never for a piece of CROSSING_M or less, and no other road's piece that short takes one of another name: the bridge that takes it over a forest road lies all along that road's record (Bobblets
    Gap Road's season cut the Blue Ridge Parkway in two, and Forest Road 112 Interstate 64, 2026-12-30)."""
    n = len(roads)
    best, got = np.full(n, -1), np.zeros(n)
    if not n or not len(ref):
        return best, got
    lines, recs = roads.geometry.values, ref.geometry.values
    tree = shapely.STRtree(recs)
    near = np.unique(tree.query(lines, predicate="dwithin", distance=MATCH_M)[0])
    if not len(near):
        return best, got
    L = shapely.length(lines[near])
    k = np.maximum(2, (L // STEP_M).astype(int) + 1)
    own = np.repeat(np.arange(len(near)), k)
    at = np.concatenate([np.linspace(0, 1, x) for x in k]) * np.repeat(L, k)
    pts = shapely.line_interpolate_point(np.repeat(lines[near], k), at)
    i, j = tree.query(pts, predicate="dwithin", distance=MATCH_M)
    d = pd.DataFrame({"w": own[i], "j": j, "p": i, "s": shapely.line_locate_point(recs[j], pts[i])})
    ids = ref["id"].astype(object).where(ref["id"].notna(), None)
    d["id"] = pd.factorize(ids.fillna("row" + pd.Series(np.arange(len(ref)).astype(str), index=ref.index)))[0][d.j.values]
    share = d.groupby(["w", "id"]).p.nunique().rename("pts").reset_index()
    share["share"] = share.pts.values / k[share.w.values]
    share["all"] = share.w.map(d.groupby("w").p.nunique()).values / k[share.w.values]      # by any record: a road may run over two of them
    # how far the record runs along the road: the steps between its nearest points, piece by piece
    d = d.sort_values(["w", "j", "p"])
    step = np.where((d.w.values[1:] == d.w.values[:-1]) & (d.j.values[1:] == d.j.values[:-1]) & (np.diff(d.p.values) == 1), np.abs(np.diff(d.s.values)), 0.0)
    d["run"] = np.r_[0.0, np.minimum(step, 2 * STEP_M)]
    run = d.groupby(["w", "id"]).run.sum().rename("run").reset_index()
    piece = d.groupby(["w", "id", "j"]).size().rename("c").reset_index().sort_values("c").drop_duplicates(["w", "id"], keep="last")
    s = share.merge(run).merge(piece)
    s["along"] = s.run.values / np.maximum(L[s.w.values], 1.0)
    s = s[(s.share >= 0.4) & (s.along >= ALONG * np.minimum(s.share, 1.0))].copy()
    if not len(s):
        return best, got
    nm, rf, hw = (roads[c].to_numpy(object)[near] if c in roads else np.full(len(near), None, object) for c in ("name", "ref", "highway"))
    ri, rn = ref["id"].to_numpy(object), (ref["name"] if "name" in ref else pd.Series(None, index=ref.index)).to_numpy(object)
    s["same"] = [same_road(nm[w], rf[w], ri[j], rn[j]) for w, j in zip(s.w, s.j)]
    own_no, big = np.array([other_number(rf[w]) for w in s.w], bool), np.array([closing and (str(hw[w]).split("_")[0] in BIG or hw[w] == "residential") for w in s.w], bool)
    through, short = np.array([str(hw[w]).removesuffix("_link") in HIGHWAYS for w in s.w], bool), L[s.w.values] <= CROSSING_M
    long_ = np.zeros(len(s), bool)
    if "seg_length" in ref:
        drawn, said = shapely.length(recs[s.j.values]) / 1609.344, pd.to_numeric(ref.seg_length, errors="coerce").to_numpy(float)[s.j.values]
        long_ = (said > 0) & (drawn > DRAWN * said) & (drawn - said > 0.3)
    s = s[(s.same.eq(1) & ~(through & short) & ((s.share >= 0.5) | (s["all"] >= SHARE))) | (s.same.eq(0) & ~through & (s["all"] >= SHARE)) | (s.same.eq(-1) & ~own_no & ~big & ~long_ & ~through & ~short & (s.share >= SHARE_ELSE))]
    s = s.sort_values(["w", "same", "share", "c"]).drop_duplicates("w", keep="last")
    best[near[s.w.values]], got[near[s.w.values]] = s.j.values, s.share.values
    return best, got


def along(roads, rows, ref, col):
    """For each road and its record's id (rows: marks' rows into ref), the share of the road beside each value of `col` in that id's pieces:
    a DataFrame (w: the road, v: the value, share). A road's level and its dates change from one piece of the record to the next."""
    on = np.flatnonzero(rows >= 0)
    out = []
    if len(on):
        by = {k: g for k, g in ref.groupby(ref["id"].fillna(""), sort=False)}
        lines, ids = roads.geometry.values, ref["id"].fillna("").to_numpy(object)
        for w in on:
            g = by.get(ids[rows[w]])
            if g is None or len(g) == 1 or g[col].nunique(dropna=False) == 1:
                out.append((w, ref[col].iat[rows[w]], 1.0))
                continue
            n = max(2, int(lines[w].length // STEP_M) + 1)
            pts = shapely.line_interpolate_point(lines[w], np.linspace(0, lines[w].length, n))
            dist = np.array([shapely.distance(x, pts) for x in g.geometry.values])
            j = dist.argmin(axis=0)[dist.min(axis=0) <= MATCH_M]
            for v, c in pd.Series(g[col].to_numpy(object)[j]).value_counts(dropna=False).items():
                out.append((w, v, c / max(len(j), 1)))
    return pd.DataFrame(out, columns=["w", "v", "share"])


# ---- 4. seasons ----
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_doy = lambda m, d: sum(_DAYS[:m - 1]) + d


def _whole(m, d):
    """A month and day that exist, or None ("02/29" is the end of February)."""
    return (m, d) if 1 <= m <= 12 and 1 <= d <= _DAYS[m - 1] else None


def _covers(windows, md):
    day = _doy(*map(int, md.split("-")))
    return any(a <= day <= b if a <= b else day >= a or day <= b for a, b in ((_doy(*x), _doy(*y)) for x, y in windows))


def _join(windows):
    """Windows in the year's order, those that meet made one (12/31 and 01/01 too); None for the whole year."""
    day = np.zeros(367, bool)
    for x, y in windows:
        a, b = _doy(*x), _doy(*y)
        day[a:b + 1] = True
        if a > b:
            day[a:367], day[1:b + 1] = True, True
    if day[1:].sum() >= 360:
        return None
    back = {}
    for m in range(1, 13):
        for d in range(1, _DAYS[m - 1] + 1):
            back[_doy(m, d)] = (m, d)
    runs, on = [], np.flatnonzero(day[1:]) + 1
    for x in np.split(on, np.flatnonzero(np.diff(on) > 1) + 1):
        runs.append([x[0], x[-1]])
    if len(runs) > 1 and runs[0][0] == 1 and runs[-1][1] == 366:
        runs[-1][1] = runs.pop(0)[1]
    return [(back[a], back[b]) for a, b in runs]


def _say(windows):
    d = lambda x: "the end of February" if x[0] == 2 and x[1] > 27 else f"{MONTHS[x[0] - 1]} {x[1]}"
    got = [f"{d(a)} to {d(b)}" for a, b in windows]
    return got[0] if len(got) == 1 else ", ".join(got[:-1]) + " and " + got[-1]


STUB_DAYS = 10       # a year's opening of fewer days than this ("01/01-01/02") is a slip of the record, not a season


def windows(dates):
    """The vehicle map's dates, "cars 05/01-11/30" or "high-clearance ...": (whom, [((5, 1), (11, 30)), ...]); (whom, None) for all year; None where it gives
    none, dates that don't exist or a stub of a few days, which can't be right."""
    m = re.match(r"(cars|high-clearance) ([\d/,\- ]+)$", str(dates or "").strip())
    got = re.findall(r"(\d\d?)/(\d\d?)-(\d\d?)/(\d\d?)", m[2]) if m else []
    w = [(_whole(int(a), int(b)), _whole(int(c), int(d))) for a, b, c, d in got]
    if not w or any(x is None or y is None for x, y in w):
        return None
    if sum((_doy(*y) - _doy(*x)) % 366 + 1 for x, y in w) < STUB_DAYS:
        return None
    return m[1], _join(w)


def words_open(dates):
    """The vehicle map's dates as a card says them after "Open to ": "cars May 1 to November 30", "cars all year"; None for none."""
    w = windows(dates)
    return w and f"{'cars' if w[0] == 'cars' else 'high-clearance vehicles'} {'all year' if w[1] is None else _say(w[1])}"


_MON = {m[:3].lower(): i + 1 for i, m in enumerate(MONTHS)}
_M = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_SPAN = re.compile(rf"(?i)^(?:(\d{{4}}) )?{_M}(?: (\d\d?))?(?: ?- ?(?:(\d{{4}}) )?{_M}(?: (\d\d?))?)?$")
_CLOCK = re.compile(r"(?i)^(\d\d?:\d\d|dusk|dawn|sunset|sunrise) ?- ?(\d\d?:\d\d|dusk|dawn|sunset|sunrise)$")


def conditions(text):
    """OpenStreetMap's access:conditional read: [(closed?, windows or None, words, the day it is over (y, m, d) or None)], or [] where it is not one of the plain kinds: a season
    ("no @ (Nov 15-Apr 30)"), hours of the day ("no @ (dusk-07:00)"), a stretch of one year ("no @ (2026 Apr 01-2026 Apr 30)")."""
    t = " ".join(str(text or "").split())
    m = re.fullmatch(r"(?i)(no|private|yes|permissive|designated) @ ?\(?([^()@]+)\)?", t)
    if not m:
        return []
    shut, spans, say, year = m[1].lower() in ("no", "private"), [], [], None
    for p in (x.strip() for x in m[2].split(";")):
        if c := _CLOCK.match(p):
            clock = lambda x: x.lower() if x.isalpha() else (lambda h, q: f"{(h - 1) % 12 + 1}{':' + q if q != '00' else ''} {'am' if h % 24 < 12 else 'pm'}")(int(x.split(":")[0]), x.split(":")[1])
            say.append(f"{clock(c[1])} to {clock(c[2])}")
            continue
        s = _SPAN.match(p)
        if not s:
            return []
        a, b = _MON[s[2].lower()[:3]], _MON[(s[5] or s[2]).lower()[:3]]
        x, y = _whole(a, int(s[3] or 1)), _whole(b, int(s[6] or (s[3] if not s[5] and s[3] else _DAYS[b - 1])))
        if x is None or y is None:
            return []
        year = s[4] or s[1] or year
        spans.append((x, y))
        whole = not s[3] and not s[6]
        say.append((MONTHS[a - 1] + (f" to {MONTHS[b - 1]}" if b != a else "") if whole else _say([(x, y)])) + (f", {year}" if s[1] or s[4] else ""))
    return [(shut, None if year or not spans else spans, " and ".join(say), (int(year), *spans[-1][1]) if year else None)]


def words_shut(text, today=None):
    """OpenStreetMap's access:conditional as a card says it after the road's name: "closed November to May", "open August 1 to January 10"; None
    where it can't be read, or is over (a closure of one year)."""
    c = conditions(text)
    if not c:
        return None
    shut, _, say, last = c[0]
    now = today or pd.Timestamp.now()
    if last and last < (now.year, now.month, now.day):
        return None
    return f"{'closed' if shut else 'open'} {say}"


SEASONS = {"summer": "open in summer only", "autumn": "open in fall only", "spring": "open in spring only", "winter": "open in winter only",
           "yes": "open part of the year only", "dry_season": "open in dry weather only"}


def words_seasonal(v):
    """OpenStreetMap's seasonal tag of a road in words, or None."""
    p = [x.strip() for x in re.split(r"[;/,]", str(v or "")) if x.strip()]
    if len(p) > 1 and all(x in ("spring", "summer", "autumn", "winter") for x in p):
        p = ["fall" if x == "autumn" else x for x in p]
        return f"open in {', '.join(p[:-1])} and {p[-1]} only"
    return SEASONS.get(p[0]) if len(p) == 1 else None


def open_on(dates=None, cond=None, md=SEASON_DAY):
    """May cars use the road on the day md, by the vehicle map's dates, else by OpenStreetMap's condition: True, False, or None where neither says."""
    w = windows(dates)
    if w and w[0] == "cars":
        return w[1] is None or _covers(w[1], md)
    for shut, spans, _, _ in conditions(cond):
        if spans:
            return _covers(spans, md) != shut
    return None


def season(name, dates=None, cond=None, seasonal=None, today=None):
    """What a way in says of a road it is driven on: "Red Rock Ranch Road is open to cars May 1 to November 30"; None where the road is open all year or
    nothing says otherwise."""
    w = windows(dates)
    if w and w[1] is not None:
        return f"{name} is open to {words_open(dates)}"
    s = words_shut(cond, today) or (words_seasonal(seasonal) if w is None else None)
    return s and f"{name} is {s}"


def less(text, row):
    """An access line's words (09_drive.py's, " \u00b7 " between them) without the season of the road that a dated rule on the same card says already
    (row: {"t": "Red Rock Ranch Road, where the way in starts, is open to cars ..."}); None where nothing is left."""
    if not isinstance(text, str) or not row:
        return text
    road = row["t"].split(", where the way in starts")[0]
    return " \u00b7 ".join(x for x in text.split(" \u00b7 ") if not x.startswith((f"{road} is open to ", f"{road} is closed "))) or None


# ---- 2. what it takes, 3. cars ----
PAVED = {"paved", "asphalt", "concrete", "concrete:plates", "chipseal", "paving_stones", "sett", "metal", "wood"}
UNPAVED = {"unpaved", "gravel", "fine_gravel", "compacted", "dirt", "earth", "ground", "grass", "sand", "rock", "pebblestone", "mud", "woodchips"}
GRAVEL = {"gravel", "fine_gravel", "compacted"}
SHUT_TAGS = {"no", "private", "forestry", "agricultural", "permit", "official", "emergency", "delivery"}
OPEN_TAGS = {"yes", "permissive", "designated"}
SMOOTH, ROUGH, VERY = {"excellent", "good", "intermediate"}, {"bad"}, {"very_bad"}
AWFUL = {"horrible", "very_horrible", "impassable"}
_HARD = r"^(AC|BST|PCC|P)\b"


def fs_paved(rd):
    """Where the Forest Service's own records call a road's surface hard (asphalt, a bituminous treatment, concrete): a Series of True and False."""
    t = lambda n: (rd[n] if n in rd else pd.Series(None, index=rd.index, dtype=object)).fillna("").astype(str)
    return t("fs_surface").str.match(_HARD) | t("mv_surface").str.match(_HARD)


def classes(rd):
    """The class of each road (module docstring, 2) and whether cars may use it in mid-July ("yes", "no", "": nothing says): two Series. rd: 02e's roads,
    OpenStreetMap's tags beside fs_level, fs_surface, fs_closed, mv_car, mv_hc, mv_surface, open_dates, fire_closed, fire_cars."""
    c = lambda n: rd[n] if n in rd else pd.Series(None, index=rd.index, dtype=object)
    t = lambda n: c(n).fillna("").astype(str)
    b = lambda n: c(n).fillna(False).astype(bool)
    surf, track, smooth, grade, lv = t("surface"), rd.highway.eq("track"), t("smoothness"), t("tracktype"), pd.to_numeric(c("fs_level"), errors="coerce")
    osm = c("source").fillna("OSM").eq("OSM")
    hard = fs_paved(rd)
    soft = t("fs_surface").str.match(r"^(NAT|AGG|IMP)\b")
    # OpenStreetMap's untagged roads are paved; a Forest Service road is paved only where it says so, and one it keeps for high clearance only where
    # somebody does
    paved = surf.isin(PAVED) | ~surf.isin(UNPAVED) & (hard & ~grade.isin({"grade2", "grade3", "grade4", "grade5"}) |
                                                       ~track & (surf == "") & (grade == "") & ~soft & osm & ~lv.eq(2))
    may = t("motor_vehicle").isin(OPEN_TAGS) | t("motorcar").isin(OPEN_TAGS)
    shut_tag = t("motor_vehicle").isin(SHUT_TAGS) | t("motorcar").isin(SHUT_TAGS) | t("access").isin(SHUT_TAGS) & ~may
    mapped = b("mv_car") | b("mv_hc")                       # the vehicle map designates it: the official word
    listed = c("li_car").eq("no") & ~may & ~lv.ge(2)            # a state's or an agency's own list closes it (roadlists.py)
    shut = (shut_tag | b("fs_closed") | listed | rd.highway.eq("cycleway") & ~may) & ~mapped | b("fire_cars")
    four = t("4wd_only").eq("yes") | smooth.isin(AWFUL) | grade.eq("grade5") & ~smooth.isin(SMOOTH | ROUGH)
    very = smooth.isin(VERY) | grade.eq("grade5")
    fine = smooth.isin(SMOOTH)
    cars = lv.ge(3)                                          # kept up for passenger cars
    cls = np.select(
        [b("fire_closed"), shut, four & ~surf.isin(PAVED), very & ~surf.isin(PAVED), paved, fine, smooth.isin(ROUGH) & cars, smooth.isin(ROUGH),
         cars & grade.eq("grade4"), cars, lv.eq(2) | b("mv_hc") & ~b("mv_car"), grade.isin({"grade3", "grade4"}), grade.isin({"grade1", "grade2"}) | surf.isin(GRAVEL)],
        ["closed", "bike", "4wd", "high_clearance", "paved", "graded", "graded", "high_clearance",
         "high_clearance", "graded", "high_clearance", "high_clearance", "graded"], "dirt")
    worse = c("li_cls").notna() & np.isin(cls, ["paved", "graded", "dirt"]) & ~surf.isin(PAVED) & ~fine      # (Vermont's class 4: nobody keeps it up)
    cls = np.where(worse, c("li_cls").fillna(""), cls)
    day = np.array([open_on(d, q) for d, q in zip(c("open_dates"), c("access:conditional") if "access:conditional" in rd else c("access_conditional"))], object)
    off = np.array([x is False for x in day], bool)
    car = np.where(shut | b("fire_closed") | shut_tag | off, "no", np.where(mapped | may | lv.ge(2) | c("li_car").eq("yes") | ~track & osm, "yes", ""))
    return pd.Series(cls, index=rd.index), pd.Series(car, index=rd.index)
