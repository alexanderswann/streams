"""Which stretch of creek a measuring station stands on, and whether its own name agrees (watertemp.py with SUMMERS on).

The nearest line alone is wrong where it matters most, at mouths: a creek's thermometer a few yards from the river took the
river's drainage and set the river's temperature (Port Kennedy Run the Schuylkill, a brook in Connecticut the Hop River;
review of 2026-12-29: about 65 of 4,112 stations in use). One rule for every map: the station stands on the drawn reach
nearest to it, within REACH_M, that doesn't contradict what the station says of itself:
  its name        a reach named as the station is comes first; one that stands in the name as a landmark only ("Lacey Spring
                  above Smith Creek") or as the river its creek runs into ("UNT to Otter Creek", "War Branch tributary near
                  ...") is out; a station that names a creek of its own, with no reach of that name near, may stand on an
                  unnamed reach (UNNAMED_M), never on one with another name
  its code        Virginia DEQ's three letters after the basin number are one creek's (1BHDY: Honey Run)
  its drainage    as its agency prints it, or as NHDPlus gives the very line the station was put on (NorWeST's are)
  its point       a gauge's old map point can lie farther from its creek than REACH_M: where no reach near answers, the drawn reach
                  within FAR_M that bears its own name and has the drainage its agency prints (within SAME) is its reach (2026-12-30:
                  Flat Creek below Cache Creek in Jackson, 530 ft off; its 17 summers spoke for no stretch)
  its original    the Chesapeake Bay Program's copy of another agency's station, standing over COPY_KM from the original
A station whose name and place disagree, or that stands as near to one creek as to another and says nothing, speaks for
no stretch and isn't in the fit. Where the map draws no reach near (its margin), the same with NHDPlus's lines."""
import difflib, re
import numpy as np, pandas as pd

REACH_M, V2_M = 150.0, 200.0      # how near a drawn reach, an NHDPlus line
FAR_M = 600.0                     # ... where both its name and its printed drainage say which creek it is
UNNAMED_M = 60.0                  # how near an unnamed reach must be to be the creek a station names
APART_M, OTHER = 15.0, 2.72       # a silent station between two creeks (one OTHER times the other's drainage or more): the
                                  # nearer by this much, else it can't be told
FIT, SAME = 2.0, 1.25             # a printed drainage within this factor agrees; within SAME it outweighs another name
ON_LINE_M = 1.0                   # a station this near an NHDPlus line was put on it
COPY_KM = 1.6
CUT = 0.6                         # a word this share of another's letters or shorter, and its beginning, is that word cut short

_KIND = {"creek": "creek", "crk": "creek", "cr": "creek", "ck": "creek", "c": "creek", "river": "river", "riv": "river", "r": "river",
         "branch": "branch", "br": "branch", "brook": "brook", "brk": "brook", "bk": "brook", "fork": "fork", "fk": "fork", "f": "fork",
         "run": "run", "rn": "run", "prong": "prong", "lick": "lick", "draft": "draft", "kill": "kill", "stream": "stream",
         "spring": "spring", "springs": "spring", "slough": "slough", "gulch": "gulch", "canyon": "canyon", "wash": "wash",
         "hollow": "hollow", "arroyo": "arroyo", "bayou": "bayou"}
_FULL = {"n": "north", "s": "south", "e": "east", "w": "west", "m": "middle", "no": "north", "so": "south", "mid": "middle", "lit": "little",
         "ltl": "little", "saint": "st", "mountain": "mtn", "mt": "mtn", "mount": "mtn"}
_FORKS = {"nf": ("north", "fork"), "sf": ("south", "fork"), "ef": ("east", "fork"), "wf": ("west", "fork"), "mf": ("middle", "fork"),
          "nb": ("north", "branch"), "sb": ("south", "branch"), "eb": ("east", "branch"), "wb": ("west", "branch")}
_PART = {"north", "south", "east", "west", "middle", "little", "big", "fork", "branch", "prong", "left", "right", "first", "second", "third", "dry"}
_FAR = {"above", "abv", "ab", "abov", "below", "blw", "bl", "blo", "upstream", "upstr", "ups", "us", "downstream", "downstr", "dnstr", "dwnstrm", "dns", "ds",
        "confluence", "confl", "conf", "junction", "jct", "between", "btwn"}
_NEAR = {"at", "near", "nr", "a", "by", "off", "along", "nea"}
_ON = {"on", "over", "mouth"}
_TRIB = {"unt", "ut", "xut", "trib", "tribs", "tributary"}
_BRIDGE = {"water", "rr", "railroad", "covered", "road", "rd", "rt", "route", "hwy", "highway", "street", "st", "ave", "low"}
_ROAD = {"road", "rd", "lane", "ln", "drive", "dr", "street", "ave", "avenue", "hwy", "highway", "trail", "campground", "cg", "park",
         "school", "church", "farm", "farms", "ranch", "parkway", "pkwy", "wma", "valley", "gap", "reservoir", "lake", "dam", "mill"}


def words(name):
    """The words of a name, abbreviations written out as USGS and the states shorten them, a plural's s dropped; without
    the network's own words before it ("CTVOLMON logger ...", "SE brook trout logger 10")."""
    t = re.sub(r"^.*?\b(?:logger|monitor:)\s*", "", str(name)) if isinstance(name, str) else ""
    usgs = t.upper() == t                       # (USGS's capitals: "W BR CHESTER C"; else a C is a county's or a site's letter)
    t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t).lower().replace("@", " at ").replace("'", "")
    t = t.replace("u/s", " upstream ").replace("d/s", " downstream ").replace("d.s.", " downstream ")
    out = []
    for w in re.findall(r"[a-z]+|\d+", t):
        if w in _FORKS:
            out += _FORKS[w]
        elif w in ("c", "f"):
            out.append(_KIND[w] if usgs and out and len(out[-1]) > 2 else w)
        elif w == "br" and out and (out[-1] in _BRIDGE or out[-1].isdigit()):
            out.append("bridge")
        elif w in _KIND and (out or len(w) > 2):
            out.append(_KIND[w])
        elif w in _FULL:
            out.append(_FULL[w])
        elif w not in ("of", "the"):
            out.append(w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w)
    return out


_KINDS = set(_KIND.values())
_NAMES_ONE = _KINDS - {"stream", "wash", "canyon"}          # (words that make a name a creek's, for says())
_LIKE = 0.82                                                # two spellings of one name (difflib's ratio): Kelly, Kelley


def _core(w):
    return [x for x in w if x not in _KINDS and x not in _PART]


def _find(water, w):
    """Where the water's name (words) stands in the words w -> (positions, exactly?). Exactly: the same words, in any
    order ("Naaman Creek South Branch"), the last (creek, river) may be missing. Else nearly: its own word spelled another
    way or with another kind of water after it (Kelly, Kelley; Loves Run, Loves Creek), said less fully (West Branch)."""
    if not water:
        return [], False
    out = []
    for n in ([water, water[:-1]] if len(water) > 1 and water[-1] in _KINDS and len("".join(water[:-1])) > 3 else [water]):
        for i in range(len(w) - len(n) + 1):
            if sorted(w[i:i + len(n)]) == sorted(n):
                after, before = w[i + len(n)] if i + len(n) < len(w) else "", w[i - 1] if i else ""
                if len(n) < len(water) and after in _KINDS:          # (another kind of water: Mill Run is not Mill Creek)
                    continue
                if after in _ROAD or (before in _PART and before not in n):        # (Mill Creek Road; Little Mill Creek)
                    continue
                out.append(i)
        if out:
            return out, True
    core = _core(water)
    whole = "".join(core)
    if len(whole) > 3:
        for k in range(max(1, len(core) - 1), len(core) + 2):
            for i in range(len(w) - k + 1):
                x = w[i:i + k]
                if any(y in _KINDS or y in _PART or y.isdigit() for y in x) or "".join(x)[0] != whole[0] \
                        or difflib.SequenceMatcher(None, "".join(x), whole).ratio() < _LIKE:
                    continue
                part, j = set(), i - 1
                while j >= 0 and (w[j] in _PART or w[j] in _KINDS):
                    part, j = part | {w[j]}, j - 1
                after = w[i + k] if i + k < len(w) else ""
                if (part - _KINDS) <= set(water) and after in _NAMES_ONE and (w[i + k + 1] if i + k + 1 < len(w) else "") not in _ROAD:
                    out.append(i)
    return out, False


def says(name):
    """What a station's name says: (its words, the position from which waters are landmarks only, the words of the river
    its creek runs into, the words of the water it names as its own)."""
    w = words(name)
    far = next((i for i, x in enumerate(w) if x in _FAR), len(w))
    near = next((i for i, x in enumerate(w) if x in _NEAR), len(w))
    t = next((i for i, x in enumerate(w) if x in _TRIB), None)
    parent, own = [], []
    if t is not None and t < min(far, near):
        rest = w[t + 1:]
        while rest and (rest[0] in _TRIB or rest[0] in ("to", "2", "number") or rest[0].isdigit()):
            rest = rest[1:]
        named = [x for x in w[:t] if x not in ("unnamed", "unn", "unamed", "un", "an")]
        k = next((i for i, x in enumerate(rest) if x in _NEAR or x in _FAR), len(rest))
        parent = named if any(x in _KINDS for x in named) else rest[:k]
    if not parent:
        for i in range(1, min(far, near)):
            if w[i] in _NAMES_ONE and not w[i - 1].isdigit() and w[i - 1] not in ("unnamed", "un") \
                    and (w[i + 1] if i + 1 < len(w) else "") not in _ROAD:
                if w[i] == "spring" and i + 1 < min(far, near):
                    continue
                own = [x for x in w[max(0, i - 3):i + 1] if not x.isdigit()]
    if own:
        land = min(far, near)
    else:                       # ("Bridge at Smith Creek", "at the mouth of Smith Creek" stand on it; "above Smith Creek" doesn't)
        on = next((i for i, x in enumerate(w) if x in _ON), None)
        land = len(w) if on is not None and on < far + 2 else far
    return w, land, parent, own


def role(water, said):
    """How the reach's name (text or None) stands in a station's: "own", "like" (nearly), "not" (a landmark, or the river
    its creek runs into), "" (not in it, or the reach has no name)."""
    if not isinstance(water, str) or not water:
        return ""
    w, land, parent, own = said
    n = words(water)
    if parent:
        return "not" if _find(n, parent)[0] else ""
    at, exact = _find(n, w)
    if at:
        return ("own" if exact else "like") if min(at) < land else "not"
    if len(own) > 1 and set(own) <= set(n):          # ("West Branch" on West Branch Little Northeast Creek; "Mill Creek" on its North Fork)
        return "own" if set(own) <= _PART else "like"
    # (its own word cut short, beside the fork's: "WB Sus River" on West Branch Susquehanna River; never by the short word alone:
    # Cat Creek is not Catawba Creek)
    cut = [x for x in own if x not in n]
    return "own" if cut and set(own) & _PART & set(n) and all(
        len(x) > 2 and x not in _KINDS and x not in _PART and any(y.startswith(x) and len(x) <= CUT * len(y) for y in n) for x in cut) else ""


def choose(name, dist, area, water, printed=np.nan, snapped=False):
    """The candidate a station stands on -> (its position in dist, or -1; why). dist (m, any order), area (km2), water (the
    candidates' names, None where unnamed); printed: the station's drainage as stated (km2), NaN when it isn't; snapped: that
    is only the drainage of the NHDPlus line it was put on, which counts where the station names no water."""
    dist, area = np.asarray(dist, float), np.asarray(area, float)
    if not len(dist):
        return -1, "no line near"
    said, order = says(name), np.argsort(dist, kind="stable")
    r = [role(x, said) for x in water]
    if snapped and (said[2] or said[3] or any(x in ("own", "like") for x in r)):
        printed = np.nan
    stated = np.isfinite(printed) and printed > 0
    off = np.abs(np.log(np.maximum(area, 0.01) / max(printed, 0.01))) if stated else np.zeros(len(dist))
    fits = off <= np.log(FIT)
    named = [isinstance(x, str) and bool(x) for x in water]

    def apart(i, j):
        return abs(np.log(max(area[i], 0.01) / max(area[j], 0.01))) >= np.log(OTHER)

    def main(c):               # (of one creek's pieces at one spot the main one, not a side channel's; nor the piece of a river's name that
        #                      drains next to nothing where the river itself, BESIDE_TIMES as large, is in reach: it holds the river's water)
        same = [i for i in c if water[i] == water[c[0]] and named[i] and area[i] > area[c[0]]
                and (dist[i] - dist[c[0]] < APART_M and apart(i, c[0]) or area[i] >= BESIDE_TIMES * max(area[c[0]], 0.01))]
        return max(same, key=lambda i: area[i]) if same else c[0]
    if said[2]:                                              # a tributary of the river its name gives
        big = max([area[i] for i in order if r[i] == "not"], default=np.inf)
        c = [i for i in order if r[i] != "not" and not named[i] and area[i] < big and fits[i]]
        return (c[0], "a tributary, by its name") if c else (-1, "a tributary that isn't drawn")
    for kind, far, why in (("own", np.inf, "its name"), ("like", UNNAMED_M, "its name, nearly")):
        own = [i for i in order if r[i] == kind and dist[i] <= far]
        if own:
            c = [i for i in own if fits[i]]
            return (main(c), why) if c else (-1, "its stated drainage is another creek's")
    if stated:
        c = [i for i in order if r[i] != "not" and off[i] <= np.log(SAME)]
        if c:
            return c[0], "its stated drainage"
    if said[3]:                                              # it names a creek, and no reach of that name is near
        c = [i for i in order if not named[i] and dist[i] <= UNNAMED_M and fits[i]]
        return (c[0], "an unnamed reach") if c else (-1, "its name is another creek's")
    c = [i for i in order if r[i] != "not" and fits[i]]
    if not c:
        return -1, "its stated drainage is another creek's" if stated else "a landmark in its name"
    k = main(c)
    if not stated:             # (a named creek a little nearer than an unnamed rill is taken)
        if [i for i in c if i != k and dist[i] - dist[c[0]] < APART_M and apart(i, k) and water[i] != water[k] and (named[i] or not named[k])]:
            return -1, "as near to one creek as to another"
    return k, "its place"


def _spells(code, name):
    i = iter(re.sub(r"[^a-z]", "", str(name).lower()))
    return all(c in i for c in code[-3:].lower())


def code_of(ids):
    """Virginia DEQ's creek code among a station's ids ("21VASWCB-1BHDY001.00" -> "1BHDY"), or None."""
    for i in ids:
        m = re.match(r"21VASWCB-(.*?[A-Z]{3})\d{3}\.\d", str(i))
        if m:
            return m.group(1)
    return None


def _others(a, b):
    """Do two stations at one spot name different creeks? a, b: (the code's creek, its own words, the words of the river its creek
    runs into, for a tributary)."""
    if a[0] and b[0]:
        return a[0] != b[0]
    if bool(a[2]) != bool(b[2]):           # ("Alder Brook trib at mouth" beside "Alder Brook above VT 289")
        return bool(a[1] or b[1])
    if not a[1] or not b[1]:
        return False
    x, y = ("".join(_core(w)) for w in (a[1], b[1]))
    p, q = ({z for z in w if z in _PART and z not in _KINDS} for w in (a[1], b[1]))
    if x and y and x not in y and y not in x and difflib.SequenceMatcher(None, x, y).ratio() < _LIKE:
        return True
    return bool(p and q and not (p <= q or q <= p))


def split(key, ids, names):
    """The spots (key: one a reading, coordinates to 0.001 degree) with stations of two creeks parted by creek: "Rt. 658 Bridge"
    is South River's and, 200 ft off, Pine Run's. The first creek's stations (by id) and those that say nothing keep the key."""
    t = pd.DataFrame(dict(k=np.asarray(key, object), i=np.asarray(ids, object).astype(str), n=np.asarray(names, object)))
    d = t.drop_duplicates(["k", "i"])
    new = {}
    for k, q in d[d.groupby("k").i.transform("size") > 1].sort_values(["k", "i"]).groupby("k"):
        said = [(code_of([i]), says(n)[3], says(n)[2]) for i, n in zip(q.i, q.n)]
        creeks = []
        for i, a in zip(q.i, said):
            at = next((j for j, c in enumerate(creeks) if not any(_others(a, b) for b in c)), None)
            if at is None:
                creeks.append([])
                at = len(creeks) - 1
            creeks[at].append(a)
            if at:
                new[(k, i)] = f"{k}|{at + 1}"
    return [new.get(x, x[0]) for x in zip(t.k, t.i)]


def codes(code, water):
    """The creek each code stands for, from where its stations stand (code, water: one a station): the name most of them
    have, else the only one the letters spell. {code: name}"""
    d = pd.DataFrame(dict(c=list(code), n=list(water))).dropna()
    out = {}
    for c, q in d.groupby("c"):
        t = q.n.value_counts()
        fit = [n for n in t.index if _spells(c, n)]
        if len(t) > 1 and t.iloc[0] * 2 > t.sum():
            out[c] = t.index[0]
        elif len(t) == 1 or len(fit) == 1:
            out[c] = fit[0] if len(fit) == 1 else t.index[0] if len(q) > 1 else None
    return {c: n for c, n in out.items() if n}


def copies(st):
    """The ids of the Chesapeake Bay Program's copies that stand over COPY_KM from their original (st: the Portal's stations:
    id, lat, lon), the original being another agency's station with the same number."""
    st = st.drop_duplicates("id")
    num = st.id.astype(str).str.extract(r"^(.*?)-(.+)$")
    st = st.assign(org=num[0], num=num[1])
    a, b = st[st.org.eq("CBP_WQX")], st[~st.org.eq("CBP_WQX")]
    j = a.merge(b, on="num", suffixes=("", "_o"))
    km = np.hypot((j.lat - j.lat_o) * 111.2, (j.lon - j.lon_o) * 111.2 * np.cos(np.radians(j.lat.astype(float))))
    near = km.groupby(j.id).min()
    return set(near.index[near > COPY_KM])


BESIDE_M = 1000.0        # a named water this near the unnamed reach a station of that name was put on ...
BESIDE_TIMES = 10.0      # ... that drains this many times as much is the one it names, not the rill beside it
SIDE_M, RIVER_KM2 = 300.0, 259.0      # a river (100 sq mi or more) this near the side channel of its name that a station was put on ...
SIDE_TIMES = 100.0       # ... that drains a hundredth of the river's or less (more is a creek of its own: Temescal Wash above its river's lake)
_LAKE = re.compile(r"^\s*(?:lake\s+\w+|[\w.' ]*?\w\s+(?:lake|pond|reservoir)\b)", re.I)
_FLOWS = re.compile(r"\b(?:creek|crk?|ck|river|riv|r|brook|bk|run|branch|br|fork|stream|outlet|inlet|below|bel|blw|downstream|ds|dws|near|nr|above|abv|at|"
                    r"trib\w*|unt|dam|spillway|tailrace)\b", re.I)


def is_lake(name):
    """Is a station named for a lake and nothing that flows ("Struble Lake - Western Shoreline"; not "Moon Lake Outlet")?"""
    return isinstance(name, str) and bool(_LAKE.search(name)) and not _FLOWS.search(name)


def farther(name, point, geoms, area, water, printed, tree):
    """The nearest reach within FAR_M that bears the station's own name and drains what its agency prints (within SAME); -1: none."""
    import shapely
    said = says(name)
    if said[2] or not printed > 0:
        return -1
    j = tree.query(point, predicate="dwithin", distance=FAR_M)
    j = [x for x in j if abs(np.log(max(area[x], 0.01) / printed)) <= np.log(SAME) and role(water[x], said) == "own"]
    return min(j, key=lambda x: shapely.distance(geoms[x], point)) if j else -1


def place(sites, reaches, v2):
    """sites (a GeoDataFrame with name, ids, printed), reaches (the drawn ones: geometry, name, area, comid), v2 (NHDPlus's
    lines: geometry, name, area, comid; both in the sites' CRS) -> one row a site: area (km2), comid, water (the reach's
    name), why, ok (False: it speaks for nothing), drawn (does it stand on a drawn reach?)."""
    import shapely
    pts, lay = sites.geometry.values, []
    for g, far in ((reaches, REACH_M), (v2, V2_M)):
        lay.append((g, far, shapely.STRtree(g.geometry.values) if len(g) else None))
    stated = pd.to_numeric(sites["printed"], errors="coerce").to_numpy(float).copy()
    out, cand, snapped = [], [], np.zeros(len(sites), bool)
    for k, (p, name) in enumerate(zip(pts, sites["name"])):
        got = None
        if lay[1][2] is not None and not np.isfinite(stated[k]):
            j = lay[1][2].query(p, predicate="dwithin", distance=ON_LINE_M)
            if len(j) == 1:                                   # (put on NHDPlus's line by whoever made the table)
                stated[k], snapped[k] = lay[1][0].area_.iloc[j[0]], True
        for n, (g, far, tree) in enumerate(lay):
            j = tree.query(p, predicate="dwithin", distance=far) if tree is not None else []
            if not len(j):
                continue
            d = shapely.distance(g.geometry.values[j], p)
            nm = [x if isinstance(x, str) and x else None for x in g.name_.to_numpy()[j]]
            i, why = choose(name, d, g.area_.to_numpy(float)[j], nm, stated[k], snapped[k])
            if got is None or (i >= 0 and why in ("its name", "its stated drainage")):    # (the drawn reach first; NHDPlus's
                got = (n, j, d, nm, i, why)                                               # line where only it has the creek)
            if got[4] >= 0:
                break
        if (got is None or got[0] == 1 or got[4] < 0) and np.isfinite(stated[k]) and not snapped[k] and lay[0][2] is not None:
            i = farther(name, p, reaches.geometry.values, reaches.area_.to_numpy(float), reaches.name_.to_numpy(object), stated[k], lay[0][2])
            if i >= 0:
                got = (0, np.array([i]), np.array([shapely.distance(reaches.geometry.values[i], p)]), [reaches.name_.iloc[i]], 0, "its name and its stated drainage, farther off")
        if got is None:
            out.append((np.nan, np.nan, None, "no line near", True, False)), cand.append(None)
            continue
        n, j, d, nm, i, why = got
        g = lay[n][0]
        cand.append((n, j, d, nm))
        out.append((g.area_.iloc[j[i]], g.comid.iloc[j[i]], nm[i], why, True, n == 0) if i >= 0 else (np.nan, np.nan, None, why, False, n == 0))
    out = pd.DataFrame(out, columns=["area", "comid", "water", "why", "ok", "drawn"], index=sites.index)
    # a station that names a big river, put on the unnamed rill beside it (the Delaware at Morrisville on 1.9 sq mi)
    for k, (p, name) in enumerate(zip(pts, sites["name"])):
        if is_lake(name):
            out.iloc[k] = [np.nan, np.nan, None, "a lake, by its name", False, out.drawn.iloc[k]]
            continue
        said = says(name)
        if not out.ok.iloc[k] or out.water.iloc[k] is not None or not said[3] or said[2]:
            continue
        for g, _, tree in lay:
            for x in tree.query(p, predicate="dwithin", distance=BESIDE_M) if tree is not None else []:
                if g.area_.iloc[x] >= BESIDE_TIMES * out.area.iloc[k] and role(g.name_.iloc[x], said) == "own":
                    out.iloc[k] = [np.nan, np.nan, None, "its name is a river's beside it", False, out.drawn.iloc[k]]
                    break
            if not out.ok.iloc[k]:
                break
    # ... and one put on the side channel that bears its river's name (the West Branch Susquehanna at Jersey Shore on 2.6 sq mi)
    for k, p in enumerate(pts):
        w = out.water.iloc[k]
        if not out.ok.iloc[k] or not isinstance(w, str) or np.isfinite(stated[k]) and not snapped[k]:
            continue
        best = None
        for n, (g, _, tree) in enumerate(lay):
            for x in tree.query(p, predicate="dwithin", distance=SIDE_M) if tree is not None else []:
                if g.name_.iloc[x] == w and g.area_.iloc[x] >= max(SIDE_TIMES * out.area.iloc[k], RIVER_KM2):
                    best = min(best or (9, 0, 0), (n, shapely.distance(g.geometry.values[x], p), x))
        if best:
            g = lay[best[0]][0]
            out.iloc[k] = [g.area_.iloc[best[2]], g.comid.iloc[best[2]], w, "its river's main line", True, best[0] == 0]
    code = [code_of(i) for i in sites["ids"]]
    right = codes(code, out.water)
    for k, c in enumerate(code):
        if c not in right or cand[k] is None or not isinstance(out.water.iloc[k], str) or out.water.iloc[k] == right[c]:
            continue
        n, j, d, nm = cand[k]
        q = [x for x in np.argsort(d) if nm[x] == right[c]]
        g = lay[n][0]
        out.iloc[k] = [g.area_.iloc[j[q[0]]], g.comid.iloc[j[q[0]]], nm[q[0]], "its code", True, n == 0] if q \
            else [np.nan, np.nan, None, "its code is another creek's", False, n == 0]
    return out


def disagree(name, water, area, printed):
    """Does what a station says of itself contradict the stretch it speaks for (its reach's name and drainage)? The test the
    on-site part is held to: "" when not, else in a few words."""
    said = says(name)
    area, printed = (np.nan if v is None else float(v) for v in (area, printed))
    if role(water, said) == "not":
        return "the stretch is a landmark in its name" if not said[2] else "the stretch is the river it runs into"
    if np.isfinite(printed) and printed > 0 and np.isfinite(area) and abs(np.log(max(area, 0.01) / printed)) > np.log(FIT):
        return "its stated drainage is another"
    if said[3] and isinstance(water, str) and water and role(water, said) not in ("own", "like") and not (
            np.isfinite(printed) and printed > 0 and np.isfinite(area) and abs(np.log(max(area, 0.01) / printed)) <= np.log(SAME)):
        return "it names another creek"
    return ""
