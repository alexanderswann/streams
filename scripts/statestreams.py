"""The names on the states' own stream lines, for creeks that have none in the federal register, on NHD's lines or in OpenStreetMap.
Read along the map's reaches by 05_score.py.

SETS lists the lines, a set per state or pair of states, the most trusted list of a set first. They were read once from the agencies'
services and lie on the external drive; what the maps need of them is in git (data/state_streams_<set>.json.gz, made by
tools/state_streams.py): the lines near a creek of our maps, joined and simplified, with their names cleaned (clean()). A reach outside
the ground a file covers gets a NOTE: read that ground and make the file again.

  - A state's name never replaces one the map has.
  - A list's hollow, canyon, gulch or cove is no creek's name: the creek stays unnamed and its card says where it is ("Unnamed creek in
    Volcano Canyon"), so no list of stocked or closed creeks goes by it. Where another list of the set writes "Dry Hollow Run", that is
    the name.
  - Some lists write a creek's name on its tributaries too: at a junction a name goes up one way only (settle()).
  - A name with a word the Board on Geographic Names has struck is never taken (gnisnames.offensive).

What an unnamed creek runs into, which some lists say too ("UT 22 to Raven Fork"), is not read: our own lines and NHD's network tell it
better (nextwater.py; of 14,232 unnamed reaches where North Carolina's lines say it, one is left that nothing else tells)."""
import functools, gzip, json, os, re
import numpy as np, shapely
from gnisnames import offensive
from waternames import one_creek, same_water

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
# the set: its states; its lists, the most trusted first: (who, how near a reach runs on its lines, metres)
SETS = {
    "nc": (("NC",), [("North Carolina's stream map (ATLAS)", 20.0)]),
    "pa": (("PA",), [("Pennsylvania's Fish and Boat Commission", 30.0), ("Pennsylvania's Department of Environmental Protection", 30.0)]),
    "va": (("VA", "WV"), [("EPA's conductivity lines", 30.0), ("Virginia's wild trout streams", 30.0), ("Albemarle County", 30.0)]),
    "or": (("OR", "WA"), [("Pacific Northwest framework", 30.0), ("Washington's fish program", 30.0), ("Oregon's Private Forest Accord", 30.0)]),
    "wy": (("WY", "ID"), [("Teton Conservation District", 30.0), ("StreamNet", 30.0), ("Idaho's water quality report", 30.0)]),
    "ct": (("CT",), [("Connecticut's hydrography", 30.0)]),
    "ca": (("CA",), [("CAL FIRE's timber harvest hydrology", 30.0)]),
    "sc": (("SC",), [("South Carolina's water classes", 30.0)]),
}
STREAM = {"creek", "branch", "river", "fork", "prong", "brook", "run", "stream", "lick", "kill", "draft", "wash", "slough"}
VALLEY = {"hollow", "canyon", "gulch", "ravine", "cove", "draw", "coulee"}
SHORT = {"cr": "Creek", "crk": "Creek", "ck": "Creek", "br": "Branch", "riv": "River", "fk": "Fork"}
LETTERS = dict(n="North", s="South", e="East", w="West", m="Middle", l="Left", r="Right")
SIDES = {*LETTERS, "north", "south", "east", "west", "middle", "left", "right"}
FORKS = {a.upper() + b: f"{x} {y}" for a, x in LETTERS.items() for b, y in dict(F="Fork", B="Branch", P="Prong").items()}
_ARTICLE = re.compile(r"(los|las|el|la|rio|arroyo|arroyo (los|las|el|la))$", re.I)
_TRIBUTARY = re.compile(r"^\s*(u\.?n?\.?t\.?|unn?amed|trib\w*)(?=[\s.#(\d]|$)|\btrib(utary|s)?\.?$", re.I)


def clean(label):
    """What a list's label says: ("is", name) for a creek with a name, ("in", name) for one in a hollow or canyon, else None. Index numbers
    and remarks go ("Alarka Creek (2-69-(2.5))", "Mill Creek - hillsgrove"); names turned round are turned back ("Buffalo Creek, NF",
    "Alamos Creek, Los"); capitals and short forms are written out ("NORTH TOE RIVER", "Clear Cr")."""
    if not isinstance(label, str) or _TRIBUTARY.search(label):
        return None
    x = re.sub(r"\[.*", "", label.replace('"', " "))
    while re.search(r"\([^()]*\)", x):
        x = re.sub(r"\([^()]*\)", " ", x)
    x = re.sub(r"\(.*$|\s+-\s.*$", "", x)
    if "," in x:
        a, b = (q.strip() for q in x.split(",", 1))
        if b.upper() not in FORKS and not _ARTICLE.match(b):
            return None                              # "Tuckasegee River Arm of Fontana Lake, Little Tennessee River, below ..."
        x = f"{FORKS.get(b.upper(), b)} {a}"
    words = x.split()
    if x.upper() == x:
        words = [w[:1] + w[1:].lower() if w.lower() not in ("of", "the") or not i else w.lower() for i, w in enumerate(words)]
    words = [SHORT.get(w.lower().strip("."), w) for w in words]
    first = words[0].lower().strip(".") if words else ""
    if first in LETTERS and (first in "nsew" or words[1:2] and words[1].lower() in ("fork", "branch", "prong")):
        words[0] = LETTERS[first]                    # "S Fork Deer Creek", "E Gaddis Creek"
    x, last = " ".join(words), words[-1].lower() if words else ""
    if len(words) < 2 or last not in STREAM | VALLEY and words[0] not in ("Arroyo", "Rio") or re.search(r"\barm of\b|\band\b|[/&#\d]|ditch|canal|channel|lateral", x, re.I) or offensive(x):
        return None
    if all(w.lower() in SIDES | {"fork", "branch", "prong", "hand"} for w in words):
        return None                                  # "South Branch": of what?
    return ("in" if last in VALLEY else "is"), x


def path(key):
    return os.path.join(ROOT, f"state_streams_{key}.json.gz")


@functools.lru_cache(None)
def lines(key, crs):
    """(names, kinds ("is" or "in"), number of the list, lines in `crs`, the ground the file covers) of a set."""
    from pyproj import Transformer
    turn = Transformer.from_crs(4326, crs, always_xy=True).transform
    with gzip.open(path(key), "rt", encoding="utf-8") as f:
        d = json.load(f)
    name, kind, which, xy, n = [], [], [], [], []
    for label, k, w, parts in d["lines"]:
        for p in parts:
            q = np.cumsum(np.asarray(p).reshape(-1, 2), axis=0) / 1e5
            xy.append(q); n.append(len(q)); name.append(label); kind.append(k); which.append(w)
    x, y = turn(*np.concatenate(xy).T)
    g = shapely.linestrings(np.column_stack([x, y]), indices=np.repeat(np.arange(len(n)), n))
    ground = shapely.union_all([shapely.segmentize(shapely.box(*b), 0.01) for b in d["boxes"]])
    ground = shapely.transform(ground, lambda c: np.column_stack(turn(c[:, 0], c[:, 1])))
    shapely.prepare(ground)
    return np.array(name, object), np.array(kind, object), np.array(which), g, ground


def read(geoms, crs, states, names=None, area=None):
    """(names, valleys) for the reaches `geoms`: what the states' lists call each, and for one without a name the hollow or canyon it lies
    in. A list's word for a reach is the one two of its three quarter points agree on, read on the nearest line; the first list of a set
    that has a name is taken. names, area: the reaches' names on the map (None: unnamed) and their drainage: given, only unnamed reaches get
    one, and a name that is another creek's there is refused (settle())."""
    n = len(geoms)
    out, valley = np.full(n, None, object), np.full(n, None, object)
    if not n:
        return out, valley
    P = np.concatenate([shapely.line_interpolate_point(geoms, f, normalized=True) for f in (0.25, 0.5, 0.75)])
    for key, (of, lists) in SETS.items():
        if not set(of) & set(states) or not os.path.exists(path(key)):
            continue
        name, kind, which, g, ground = lines(key, str(crs))
        away = ~shapely.contains_xy(ground, shapely.get_x(P), shapely.get_y(P)).reshape(3, -1).all(axis=0)
        if away.any():
            print(f"NOTE: the ground of {away.sum():,} of {n:,} reaches was not read for the streams' names of {'/'.join(of)} (tools/state_streams.py)")
        for w, (who, near) in enumerate(lists):
            mine = np.flatnonzero(which == w)
            (i, j), _ = shapely.STRtree(g[mine]).query_nearest(P, max_distance=near, return_distance=True, all_matches=False)
            at = np.full(len(P), -1)
            at[i] = mine[j]
            for r in range(n):
                v = [(kind[k], name[k]) for k in at[[r, r + n, r + 2 * n]] if k >= 0]
                top = max(v, key=v.count) if len(v) > 1 else None
                if top and v.count(top) > 1:
                    to = valley if top[0] == "in" else out
                    if to[r] is None:
                        to[r] = top[1]
    if names is not None:
        out = np.array(settle(out, names, below(geoms), area, shapely.length(geoms)), object)
        valley[[isinstance(a, str) or isinstance(b, str) for a, b in zip(names, out)]] = None
    return out, valley


def below(geoms):
    """The reach each reach runs into (-1: none in this table): the one that starts where it ends."""
    first = {tuple(p): i for i, p in enumerate(shapely.get_coordinates(shapely.get_point(geoms, 0)).round(1))}
    return np.array([first.get(tuple(p), -1) for p in shapely.get_coordinates(shapely.get_point(geoms, -1)).round(1)])


def settle(said, names, down, area, length=None):
    """Which of the names a state's lines give to unnamed reaches are the reaches' own. Some lists write a creek's name on its tributaries
    too (Virginia's wild trout streams: "Doyles River" on Jones Run). At a junction a creek's name goes up one way: the way that has it
    on our map; else the biggest of those the list gives it to, and not that one either where the list writes the name on a bigger creek
    there that we know by another name. Nor does a feeder of another water that joins the creek further down have the creek's name (Idaho's
    "Mahogany Creek" above the South Fork of Mahogany Creek). Nor the head of a creek that the list calls so further down over a longer
    stretch and our map by another name (Pennsylvania's Ludington Run is our Middle Branch Genesee River): the lists' records of it would
    leave the river for the head. A creek our map names above or below keeps our map's
    spelling ("Dutch Hollow", not "Dutch Hollow Run"). What is refused at a junction is refused all the way up.
    said: the state's names (None: none); names: the map's (None: unnamed); down: the reach below each (-1: none); area: their drainage;
    length: their length (1 each where not given)."""
    n = len(said)
    down, area = np.asarray(down), np.nan_to_num(np.asarray(area, float))
    length = np.ones(n) if length is None else np.asarray(length, float)
    said = [x if isinstance(x, str) else None for x in said]
    has = [x if isinstance(x, str) else None for x in names]
    alike = functools.lru_cache(None)(lambda a, b: a == b or one_creek(a, b))
    into = {}
    for i, k in enumerate(down):
        if k >= 0:
            into.setdefault(int(k), []).append(i)
    def own_way(i, out):
        """False where the creek runs into another water and further down into itself, unless it is the biggest way there all along (the
        other name is then a stray one on a piece of it)."""
        a, k, other, biggest, steps = i, down[i], False, True, 0
        while k >= 0 and steps < 3000:
            biggest = biggest and all(j == a or area[j] <= area[a] and not (has[j] and alike(has[j], said[i])) for j in into[int(k)])
            if out[k] and alike(out[k], said[i]):
                return biggest or not other
            other, a, k, steps = other or bool(out[k]), k, down[k], steps + 1
        return True
    def ours_otherwise(i, k):
        """Whether the list's name goes on below reach i over a longer stretch that our map calls by another name than it has above."""
        L = U = 0.0
        while k >= 0 and has[k] and said[k] and alike(said[k], said[i]) and not alike(has[k], said[i]):
            L, k = L + length[k], down[k]
        at = [i] if L else []
        while at:
            j = at.pop()
            U += length[j]
            at += [q for q in into.get(int(j), []) if said[q] and not has[q] and alike(said[q], said[i])]
        return L > 0 and L >= U
    out, no = list(has), [False] * n          # out: the name a reach goes by now; no: the state's name for it was refused
    seen, order = np.zeros(n, bool), []
    for i in range(n):                        # each reach after the one below it (a loop is cut where it closes)
        way = []
        while i >= 0 and not seen[i]:
            seen[i] = True
            way.append(i)
            i = down[i]
        order += way[::-1]
    for i in order:
        if has[i] or not said[i]:
            continue
        k, junctions = down[i], [(i, down[i])]
        while k >= 0 and len(junctions) < 6 and not out[k] and not said[k]:          # over a few reaches that nobody names
            junctions.append((k, down[k]))
            k = down[k]
        if k >= 0 and no[k] and alike(said[k], said[i]):
            no[i] = True
            continue
        if not (k >= 0 and out[k] and alike(out[k], said[i])):
            junctions.pop()                   # another water comes next: whatever else joins there is no rival
            no[i] = not own_way(i, out) or ours_otherwise(i, k)
        for a, b in junctions:
            for j in into.get(int(b), []):
                if j != a and (has[j] and alike(has[j], said[i]) or area[j] > area[a] and said[j] and alike(said[j], said[i])):
                    no[i] = True
        if not no[i]:
            out[i] = said[i]
    ours = list(has)                          # our map's own spelling, carried along the creek, up and down
    for way in (order, order[::-1], order):
        for i in way:
            if out[i] and not ours[i]:
                near = [*([down[i]] if down[i] >= 0 else []), *into.get(int(i), [])]
                ours[i] = next((ours[q] for q in near if ours[q] and alike(ours[q], out[i])), None)
    return [None if has[i] else ours[i] or out[i] for i in range(n)]


ON_M, JOIN_M = 300.0, 150.0      # a record lies on a creek this near; a creek's pieces lie this near one another


def given(s):
    """Which reaches of a table have their name from a state's lines alone (05_score.py's name_by)."""
    return s["name_by"].notna().to_numpy() if "name_by" in s else np.zeros(len(s), bool)


def calls(name, by_state, water):
    """Whether a reach's name is the water a record or a list names: waternames.same_water; a name that a state's lines alone give (by_state:
    given()) is held to the letter (one_creek)."""
    return (one_creek if by_state else same_water)(name, water)


def lands(geoms, d, own, mapped, sel):
    """Which reaches a record that names its creek counts for (a survey, a stocking site), once a state's lines name reaches our map had no
    name for. The lists find a creek by its name some miles from the record, and there may be two of a name. sel: the reaches it counts for
    where those have no name (None: none); mapped: those of them that are its creek by our map's own name; own: the reaches that a state
    alone calls by its name; d: how far each lies (m). Added are the pieces of own that go on from mapped, one to the next; where the map
    has no creek of the name, the record goes to the nearest one of own, if it lies on that (ON_M). A second creek of the name takes
    nothing (the record's own may lie in the box beside this one: West Virginia's two Spruce Lick Runs), and no record leaves the creek
    it lies on for one further off."""
    own = np.asarray(own, bool)
    if not own.any():
        return sel
    d, mapped = np.asarray(d, float), np.zeros(len(own), bool) if mapped is None else np.asarray(mapped, bool)
    at = np.flatnonzero(own | mapped)
    parts = shapely.get_parts(shapely.union_all(shapely.buffer(geoms[at], JOIN_M / 2)))
    j, i = shapely.STRtree(parts).query(geoms[at], predicate="intersects")[::-1]
    creek = np.full(len(own), -1)
    creek[at[i]] = j
    if mapped.any():
        return np.asarray(sel, bool) | own & np.isin(creek, creek[mapped])
    near = np.flatnonzero(own)[np.argmin(d[own])]
    return own & (creek == creek[near]) if d[near] <= ON_M else sel
