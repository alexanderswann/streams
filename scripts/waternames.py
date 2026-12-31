"""Stream names as the agencies and the map write them: when two names are one stream's (same_water; 11_context.py's and
stocked.py's matching), and when a stocking report's water is a section a state maps (fit; troutdata.py's _section_of)."""
import difflib, json, os, re, sys
import pandas as pd

_SHORT = (("R", "River"), ("Cr", "Creek"), ("Fk", "Fork"), ("N", "North"), ("S", "South"), ("E", "East"),
          ("W", "West"), ("MF", "Middle Fork"), ("NF", "North Fork"), ("SF", "South Fork"), ("L", "Lake"),
          ("Lk", "Lake"), ("Res", "Reservoir"), ("Pd", "Pond"), ("Ltl", "Little"))
_PART = (("Lwr", "Lower"), ("Upr", "Upper"), ("Mid", "Middle"))
def in_full(w, turned=False):
    """A list's water as the maps name it: "BLUE R" Blue River, "FALL CR (WILLAMETTE R)" Fall Creek, "POWDER R-2" Powder River
    (its basin and section dropped). turned: the list puts a name's first word last, "TWIN LK, LWR" Lower Twin Lake; a lone letter
    there stays ("CINCHA LK, L": little or lower, the list doesn't say)."""
    n = re.sub(r"\s*\(.*?\)|-\d+\b", "", str(w)).strip()
    if turned:
        n = re.sub(r"^(.+?),\s*(LWR|UPR|MID|LTL|LOWER|UPPER|MIDDLE|LITTLE|BIG|NORTH|SOUTH|EAST|WEST)$", r"\2 \1", n, flags=re.I)
        if re.search(r",\s*\w$", n):
            return n
    n = re.sub(r"'S\b", "'s", n.title())
    for a_, b_ in _SHORT + _PART * turned:
        n = re.sub(rf"(?<!')\b{a_}\b", b_, n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip()


KIND_WORDS = {"creek", "ck", "cr", "river", "r", "brook", "bk", "branch", "br", "run", "stream", "kill", "canyon", "cyn",
              "wash", "the", "of", "to"}
SHORT = {"n": "north", "s": "south", "e": "east", "w": "west", "m": "middle", "nb": "north", "sb": "south", "eb": "east",
         "wb": "west", "mb": "middle", "nf": "north fork", "sf": "south fork", "ef": "east fork", "wf": "west fork",
         "mf": "middle fork", "trib": "tributary", "unt": "tributary", "mt": "mount", "mtn": "mountain", "st": "saint", "ste": "sainte", "ft": "fort"}
def water_words(n):
    """A stream name's own words: not the ones that say what kind of stream it is, a state's site codes ("Guys Run,
    10GUY-01T") or notes in brackets ("(rm 13.86 - modena)"); short forms written out ("Simpson Creek, NB")."""
    n = re.sub(r"\(.*?\)|\[.*?\]", " ", ("" if pd.isna(n) else str(n)).lower().replace("'", ""))
    n = " ".join(w for w in n.split() if not re.search(r"\d", w))
    return sorted(set(" ".join(SHORT.get(w, w) for w in re.sub(r"[^a-z ]", " ", n).split()).split()) - KIND_WORDS)


def channel_key(name):
    """A name for comparing: a creek and its wash or channel are one water ("Big Rock Creek", "Big Rock Wash")."""
    return re.sub(r"\s+(?:creek\s+|river\s+)?(?:wash|channel|creek)$", "", name.lower())


_former = {}


def former_name(name):
    """NHD's older name of a stream the maps call by its newer official one (02i_gnis_names.py: the area's former_names.json), or
    None. The trout records and the states' lists still use it."""
    where = getattr(sys.modules.get("config"), "SHARED_DERIVED", None)
    if where not in _former:
        try:
            with open(os.path.join(where, "former_names.json")) as f:
                _former[where] = json.load(f)
        except (OSError, ValueError, TypeError):
            _former[where] = {}
    return _former[where].get(name) if isinstance(name, str) else None


def same_water(a, b):
    """True when two names are one stream's: the same own words in any order ("Bitch Creek, South" is South Bitch
    Creek), or nearly the same letters ("Suga Creek"), also by the name either had before the Board on Geographic Names gave it
    a newer one. "Camp Creek Trib" is not Camp Creek, nor "Little Toccoa Creek" Toccoa Creek. False when either has no name."""
    return any(_alike(u, v) for u, v in ((a, b), (former_name(a), b), (a, former_name(b))) if u is not None and v is not None)


def _alike(a, b):
    x, y = water_words(a), water_words(b)
    return bool(x) and bool(y) and (x == y or difflib.SequenceMatcher(None, " ".join(x), " ".join(y)).ratio() >= 0.85)


_ARMS = {"north", "south", "east", "west", "middle", "left", "right", "upper", "lower", "little", "big"}
SPELT = 0.9          # how alike two spellings of one creek's name are at least: Belden and Beldin Hollow Run (0.92), not Dark and Dry Hollow Run (0.86)


def one_creek(a, b):
    """same_water() more strictly, for the names that a state's lines alone give a reach (statestreams.py): the same own words, or but
    for a slip of the pen, and of the same arm: Left Branch Bark Shanty Hollow Run is not the Right Branch, nor South Branch Little
    Portage Creek the Little Portage. An older official name does as before."""
    if not same_water(a, b):
        return False
    x, y = water_words(a), water_words(b)
    if not _alike(a, b):            # (the same by an older name)
        return True
    return _ARMS & set(x) == _ARMS & set(y) and (x == y or difflib.SequenceMatcher(None, " ".join(x), " ".join(y)).ratio() >= SPELT)


_SIDE = {"n": "north", "s": "south", "e": "east", "w": "west", "m": "middle"}
_ARM = {"f": "fork", "b": "branch", "p": "prong"}
_KIND = {"cr": "creek", "ck": "creek", "crk": "creek", "br": "branch", "bk": "brook", "brk": "brook", "fk": "fork", "frk": "fork", "pr": "prong",
         "r": "river", "rvr": "river", "riv": "river"}
_FIRST = {"st": "saint", "ste": "sainte", "ft": "fort", "mt": "mount"}
_WATER = {"fork", "branch", "prong", "river", "creek", "brook", "run"}


def long_name(name):
    """A stream's name with its short forms written out, small letters: "Back Creek, NF" and "Spy Run, N. Fork" are "back creek north
    fork" and "spy run north fork", "MP Little River" the Middle Prong, "M Fk S Fk New R" "middle fork south fork new river", "Howard
    Br" Howard Branch. A letter alone is a direction at the name's start, before the word it goes with or after a comma; "Cr", "Br"
    and "R" are the kind of stream only after a name (2026-12-29: Virginia's trout of "Back Creek, NF" stood on Back Creek, and North
    Fork Back Creek's card said that no trout were found)."""
    n = re.sub(r"['\u2019]", "", ("" if pd.isna(name) else str(name)).lower())
    n = re.sub(r"\b([nsewm])\s*\.\s*([fbp])\s*\.", r"\1\2 ", n)          # "N.F."
    w = re.findall(r"[a-z]+|,", n)
    out = []
    for i, x in enumerate(w):
        nxt = _KIND.get(w[i + 1], w[i + 1]) if i + 1 < len(w) else ""
        if x in _SIDE and len(nxt) != 1 and (not out or nxt in _WATER or w[i - 1] == ","):
            out.append(_SIDE[x])
        elif len(x) == 2 and x[0] in _SIDE and x[1] in _ARM:
            out += [_SIDE[x[0]], _ARM[x[1]]]
        elif x in _KIND and out and not (x == "r" and nxt in _WATER):
            out.append(_KIND[x])
        elif x in _FIRST and nxt and nxt != ",":          # "St. Marys River" is the Saint Marys River
            out.append(_FIRST[x])
        elif x != ",":
            out.append(x)
    return " ".join(out)


_NOT_A_PLACE = {*_SIDE.values(), "fork", "branch", "prong", "left", "right", "trib", "tributary", "tributaries", "lake", "pond", "reservoir"}


def short_name(name, long):
    """Whether a name is the start of a longer one that goes on with the water it flows into or a place on it: "Soda Fork" of "Soda
    Fork South Santiam River", "Elk Creek" of "Elk Creek below the falls". Not "Rock Creek" of "Rock Creek West Fork", which is another
    creek, or of "Rock Creek Pond"."""
    n, w = long_name(name).split(), long_name(long).split()
    rest = w[len(n):]
    return len(n) >= 2 and w[:len(n)] == n and bool(rest) and rest[0] not in _NOT_A_PLACE - set(_SIDE.values()) and not set(rest) <= _NOT_A_PLACE


def side_stream(name):
    """The creek a stream with no name of its own flows into ("Unnamed Tributary 1 of Little Rock Creek", "UT Laurel Creek",
    "Fenton River, tributary to"), as the name says it ("Little Rock Creek"; "" where it says none); None for any other
    name ("Yuba River and tributaries", "Olallie Creek (McKenzie River tributary)": those are the creek's own)."""
    n = re.sub(r"\(.*?\)|\[.*?\]", " ", "" if pd.isna(name) else str(name))
    if not re.search(r"(?i)\b[un]nt\b|^\s*ut\b|\btrib(?:utary)?\b", n):       # ("Baker Brook, NNT to": Connecticut's no-name tributary)
        return None
    n = re.sub(r"(?i)\bun-?named\b|\bno[- ]name\b|\b[un]nt\b|^\s*ut\b|\btrib(?:utary)?\b|\bsprings?\b(?= to\b)|\b(?:to|of|the|at river mile)\b|[\d#.,-]+", " ", n)
    return " ".join(n.split())


# ---- a stocking report's water and a state's stocked section ----
STREAM = {"creek", "river", "brook", "run", "branch", "fork", "stream", "kill", "prong"}
_LONG = {**SHORT, "ck": "creek", "cr": "creek", "bk": "brook", "br": "branch", "r": "river", "rvr": "river", "rt": "route", "rte": "route",
         "tw": "tailwater", "tailwaters": "tailwater", "rr": "rail", "railroad": "rail"}
# words that tell no stretch from another (above and below only beside the place they go with: against())
_NO_STRETCH = {"the", "of", "to", "and", "from", "at", "in", "on", "near", "a", "section", "sections", "area", "only", "stocking",
               "stockings", "stocked", "double", "above", "below", "upstream", "downstream", "mile", "county", "park",
               "proper", "youth", "event", "kids", "day", "children", "class", "for"} | STREAM
_PHRASES = ((r"c\s*&(?:amp;)?\s*r\b|catch[\s-]*(?:and|&)[\s-]*release", "catchrelease"), (r"\bdh\b|delayed[\s-]*harvest", "delayedharvest"),
            (r"\bspec(?:ial)?\.?\s+reg(?:ulation)?s?\b\.?", "specialreg"), (r"\bt\.\s*w\.?", "tw"), (r"\b([nsew])\.\s*f\.", r"\1f"),
            (r"\b([a-z])\.\s*([a-z])\.(?=\s+[a-z]{3})", r"\1\2"),       # "R. D. Bailey Tailwaters"
            (r"\bgold\s+rush\b", " "))                               # West Virginia's stocking event, no water's name
KINDS = {"catchrelease", "delayedharvest", "specialreg"}      # a stretch by its rules, in brackets or not ("Chattooga DH")


def words(text):
    """A text's words in order, lower case, short forms written out ("S. Fork": south, fork; "C&R": catchrelease)."""
    t = ("" if pd.isna(text) else str(text)).lower().replace("'", "").replace("’", "")
    for a, b in _PHRASES:
        t = re.sub(a, b, t)
    return [w for x in re.sub(r"[^a-z0-9 ]", " ", t).split() for w in _LONG.get(x, x).split()]


def split(name):
    """(the words of a water's name in order, the words of its brackets)."""
    n = "" if pd.isna(name) else str(name)
    return [w for w in words(re.sub(r"\(.*?(?:\)|$)", " ", n)) if w not in ("the", "of")], words(" ".join(re.findall(r"\((.*?)(?:\)|$)", n)))


def fit(report, listed):
    """How a stocking report's name of a water and a state's name of a stocked section go together: (rank, the report's
    words for the stretch, the section's), None for two waters. Rank 0: one name ("Rock Castle Creek", "Rockcastle
    Creek"); 1: one name goes on where the other ends ("Pedlar River Upper", "Peak Creek-Town of Pulaski"); 2: nearly the
    same letters ("Howard Creek", "Howards Creek"); 3: the section's name says which creek of that name it is ("Laurel
    Creek of Cherry River", "Piney River, SF") and the report doesn't. A report that names the creek it means ("Laurel
    Creek Cherry River") is not another Laurel Creek."""
    (a, x), (b, y) = split(report), split(listed)
    if not a or not b:
        return None
    own = lambda n: sorted(set(n) - KIND_WORDS)
    if own(a) and own(a) == own(b) or "".join(a) == "".join(b):
        return 0, x, y
    dam = lambda n, z: set(n + z) - {"lake", "reservoir", "dam"}          # "Summersville Tailwaters", "Summersville Lake (Tailwaters)"
    if not set(a + b) & STREAM and len(dam(a, x)) > 1 and dam(a, x) == dam(b, y):
        return 0, x, y
    k = next((i for i, (u, v) in enumerate(zip(a, b)) if u != v), min(len(a), len(b)))
    while k and a[k - 1] not in STREAM:       # the name both begin with, to its stream word
        k -= 1
    if k > 1:
        more = a[k:] + b[k:]
        if not set(more) & STREAM or y and set(y) <= set(a[k:]) or x and set(x) <= set(b[k:]):
            return 1, x + a[k:], y + b[k:]       # (or the one's brackets say what the other's name goes on with)
        return None if set(a[k:]) & STREAM else (3, x + a[k:], y + b[k:])
    big = lambda n: re.sub(r"(?i)^\s*big\s+(?=\w+\s+\w)", "", str(n))        # "Big Stoney Creek", the map's Stony Creek
    return (2, x, y) if same_water(report, listed) or same_water(big(report), big(listed)) else None


def stretch(ws, skip=()):
    """The words that tell a stretch of a water from another ("upper", "natural", "chimneys", "623")."""
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in ws} - _NO_STRETCH - set(skip)


def against(a, b):
    """Two stretches on two sides: "Below Powerhouse" and "above Powerhouse", "Upper" and "Lower"."""
    return any(u in a and v in b or v in a and u in b for u, v in (("above", "below"), ("upper", "lower")))
