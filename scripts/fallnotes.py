"""What the sources say of a waterfall or swimming hole besides its rules (placerules.py), read at the map step (06_map.py): its height, a
survey's figure that is a length and not a height, a survey's code or remark that stands where a name should, a place that is only roughly
known, and falls that are no longer there. By the words and fields of a source, for every map alike, never by a place's name.

  height       listed_height(note): "40-ft fall", "40 ft high", "drops 40 ft"; no distance ("a drop 90 ft away", our own "nearest terrain drop
               420 ft") and no figure of a survey that wrote lengths (LENGTHS). Else OpenStreetMap's height tag (osm_heights)
  lengths      the Forest Service's survey after Helene (2025, in the National Aquatic Barrier Inventory) wrote how far a whole stretch of
               cascades runs, in round metres, in the inventory's field for a drop: its remarks say so ("Endless chain of waterfalls and cascades
               culminating at Upper Creek Falls", 1,640 ft; "40 meter waterfall at upper end", 213 ft), "no barrier" to fish stands beside 105 ft,
               and lidar's drop there is under half its figure at 62% of its falls of 20 ft and more, against 5 to 26% for every other list
               (audit/scripts/falls_rules.py counts it for each list, so the next such survey shows). Its figure is never a height
  names        name_of(name, src, creek): "Instream Barrier - LC6.9a", "Brush Creek Dam Reach RM 1.24", "Excessive Gradient", "Unnamed Waterfall"
               are no names: the fall is "Falls, unnamed", the survey's words go into the small print. "Jacks River Falls 80" is Jacks River Falls
  roughly      rough(...): a place swimmingholes.org itself calls approximate or general, or one looked up by hand as approximate
  gone         gone(note, name): the World Waterfall Database's "Inundated", USGS's "(historical)"; flat(...): a big river whose surface doesn't
               drop at all for 3,300 ft around listed falls, in the elevation data (not a gorge: its point is often the lake above it)
"""
import json, os, re
import numpy as np, shapely
from agencyfalls import LENGTHS, length_words

FT_PER_M = 3.28084
# ---- heights
_AWAY = r"(?!\s*(?:away|off|upstream|downstream|up|down|from|below|above|along|north|south|east|west|wide|long|across|deep|of (?:trail|road|creek|path))\b)"
_HEIGHT = [re.compile(r"(\d+(?:\.\d+)?)[- ](?:ft|foot|feet)[- ](?:tall |high |double |triple |two-tiered |tiered )?"
                      r"(?:fall|falls|waterfall|cascade|cascades|drop|slide|plunge)\b", re.I),
           re.compile(r"(\d+(?:\.\d+)?)\s?(?:ft|foot|feet|['’]) (?:high|tall)\b", re.I),
           re.compile(r"(?<!terrain )\b(?:drops?|falls|plunges) (?:about |some |nearly )?(\d+(?:\.\d+)?)\s?(?:ft|feet)\b" + _AWAY, re.I)]
_HEIGHT_M = re.compile(r"(\d+(?:\.\d+)?)\s?(?:m|meters?|metres?) (?:high|tall)\b", re.I)
# a length survey's figure (agencyfalls.LENGTHS) in the notes written before 2026-12-30: 02f_known_falls.py writes own_words' words itself since
_LENGTH = re.compile(r"(\d+(?:\.\d+)?) ft high, (?=\(National Aquatic Barrier Inventory, from (?:" + LENGTHS.pattern + r")[^)]*\))", re.I)
_LONG = re.compile(r"A stretch of cascades about ([\d,]+) ft long")


def own_words(note):
    """(the note with a length survey's figures in plain words, no longer as heights; the longest stretch in feet, or None)."""
    if not isinstance(note, str):
        return note, None
    note = _LENGTH.sub(lambda m: length_words(float(m[1])) + " ", note)
    ft = [float(x.replace(",", "")) for x in _LONG.findall(note)]
    return note, max(ft) if ft else None


def listed_height(note):
    """A fall's height in metres as its source's note writes it, or None."""
    if not isinstance(note, str):
        return None
    note = _LENGTH.sub("", note)
    for rx in _HEIGHT:
        m = rx.search(note)
        if m:
            return float(m[1]) / FT_PER_M
    m = _HEIGHT_M.search(note)
    return float(m[1]) if m else None


def _tag_m(t):
    """OpenStreetMap's height tag in metres and whether it names its unit: "12", "12.5 m", "40 ft", "40'"."""
    m = re.fullmatch(r"~?\s*(\d*[.,]?\d+)\s*(m|meters?|metres?|ft|feet|foot|')?\s*(?:(\d+)\s*(?:\"|''|in))?", str(t).strip().lower())
    if not m:
        return None, False
    v = float(m[1].replace(",", "."))
    return (v / FT_PER_M if (m[2] or "")[:1] in ("f", "'") else v), bool(m[2])


def osm_heights(shared):
    """[(lon, lat, height in m, whether the tag names its unit)] of the waterfalls in the saved copy of OpenStreetMap (osm_falls.json)."""
    p, out = f"{shared}/osm_falls.json", []
    if os.path.exists(p):
        with open(p) as f:
            d = json.load(f)
        for e in d["data"] if isinstance(d, dict) else d:
            t = e.get("tags") or {}
            if "lat" in e and "height" in t and "waterfall" in (t.get("waterway"), t.get("natural")):
                h, unit = _tag_m(t["height"])
                if h and 0.5 <= h <= 800:
                    out.append((e["lon"], e["lat"], h, unit))
    return out


def osm_height(h, unit, lidar):
    """The tag's height, or None where a bare number is most likely feet: it is over three times lidar's whole drop there as metres, and fits as feet."""
    if h and not unit and lidar and h > 3 * lidar and h / FT_PER_M <= 1.6 * lidar:
        return None
    return h


# ---- names
UNNAMED = {"cascade": "Cascade, unnamed", "rapids": "Rapids, unnamed", "gorge": "Gorge, unnamed", "swimming hole": "Swimming hole, unnamed"}


NO_FALL = "Barrier to fish, unnamed"


def unnamed(kind, words):
    """What a fall without a name is called, by the survey's words for it: a riffle, a steep stretch or a row of boulders that stops fish is no fall."""
    if re.search(r"riffle|gradient|\blimit\b|habitat|boulders?\b|cobbles?\b|log ?jam|low[- ]flow barrier", words, re.I) and not re.search(r"falls?\b|waterfalls?\b|cascade|chute|plunge", words, re.I):
        return NO_FALL
    return UNNAMED.get(kind, "Falls, unnamed")


_NONE = re.compile(r"\s*(?:un-?named|no name|unknown|n/?a)(?: (?:water)?falls?| cascades?| rapids?| swimming hole)?\s*", re.I)
# a survey's code: a river mile (RM 1.24), a creek's letters and mile after a dash (MF44.9a, R5.2, 5L0.2), a barrier's number, a running number
_CODE = re.compile(r"\bRM ?\d+(?:\.\d+)?|- ?[A-Z0-9]{0,5}\d+\.\d+[a-z]?\b|\b[A-Z]{1,4}\d+\.\d+[a-z]?\b|#\d{2,}\b|\b[A-Z]{2}-\d{1,3}\b|(?<=[a-z])-\d\d\b")
_WORDS = set("""a above across an and anadromy appears approximately area at barrier barriers bedrock below between boulder boulders bottom by cascade cascades cascading channel chute
chutes cliff cluster cobble cobbles complete complex concrete critical debris definite deep dewatered distribution distributional downstream drop drops estimated excessive fall falls falling few feet fish
flow flows foot for from ft gradient grade habitat head high historic historical in inlet instream insufficient is jam large ledge length limit limits limiting location log logs low lower-most m meter meters metres
migration modified mound mouth multiple narrow natural near no of on or outlet over partial passage plunge point points pool pools possible potential probable pt pts reach riffle riffles rock rocks rocky
section sections series shale sheet short simple single site slab slide slides sluice small small-scale steep steepchut step steps stream structure survey surveyed tall temporal temporary the three to total turbulent
two unknown unnamed upper-most upstream vertical very water waterfall waterfalls wide with""".split())
_REMARK = re.compile(r"^\s*(?:historical|limit|excessive|steep|low|natural|instream|dewatered|critical|small|large|possible|potential|barrier|gradient|upstream|downstream)\b", re.I)
_ASIDE = re.compile(r"\s*[(\[][^)\]]*(?:\b[A-Z]{2}-\d|(?i:limit|anadromy))[^)\]]*[)\]]")
# the agencies' surveys of what stops fish, as the cards name them: their "names" are often codes and remarks
SURVEYS = re.compile(r"barrier|aquatic organism|geomorphic assessment|^USGS waterfalls and rapids|^USGS NHD$", re.I)
_SITE = re.compile(r"\b(?:creek|cr|river|fork|brook|branch|run|canyon|gulch|wash|stream|reach|dam|reservoir|inlet|afterbay|interbay|diversion|confluence|north|south|east|west|middle|nf|sf|mf|ef|wf|the|of|above|below|near|at)\b", re.I)


def name_of(name, src="", creek=None):
    """(the name to show, or None where the source gave none; the survey's own words for the small print, or None). src: the fall's sources, as
    its card names them: what a guide or a map calls "High Falls" or "Boulder Falls" is its name, what a survey writes may be a remark."""
    if not isinstance(name, str) or not name.strip():
        return None, None
    n = name.strip()
    if _NONE.fullmatch(n):
        return None, None
    survey = all(SURVEYS.search(s) for s in str(src).split(" · "))
    # what 02f put behind a survey's words: ", <the creek>"
    head, _, tail = n.rpartition(", ")
    if not head or not re.search(r"\b(?:creek|river|canyon|brook|branch|fork|wash|run|sequit|ravine|gulch)\b", tail, re.I):
        head, tail = n, ""
    bare = re.sub(r"\s*[(\[][^)\]]*[)\]]?", " ", head)          # its words outside brackets
    code = _CODE.search(bare) if survey or tail else None
    left = [w for w in re.findall(r"[A-Za-z][A-Za-z'’-]*", _CODE.sub(" ", re.sub(r"\b\d+(?:[.,]\d+)?['’]?", " ", bare))) if w.lower() not in _WORDS]
    own = [w for w in left if not _SITE.fullmatch(w)]
    if code or tail and (not left or _REMARK.match(head)):
        return None, n                       # a code, or nothing but a survey's words on its creek
    if survey and (re.match(r"(?:steep|excessive) gradient|(?:historical|limit of)\b", bare.strip(), re.I)
                   or not tail and not left and not re.search(r"\bthe\b", n, re.I) and not re.search(r"\w \W*(?:Falls|Cascades?)$", bare.strip())):
        return None, n                       # "Excessive Gradient", "Waterfall" (but "Chute Falls" and "The Cascades" are names)
    if tail and re.search(r"[A-Za-z] \d{1,2}$", bare.rstrip()) and not re.search(r"\b(?:falls?|waterfalls?|cascades?)\b", bare, re.I) and (
            {w.lower().rstrip("s") for w in own} <= {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]+", f"{tail} {creek or ''}")}):
        return None, n                       # "Wolf 1, Wolf Creek": the survey's running number on its creek
    # a remark in brackets behind a name: "Cow Creek Upper Falls (Waterfall OC-11), Old Cow Creek"
    said = _ASIDE.findall(head)
    if said:
        return re.sub(r"\s{2,}", " ", _ASIDE.sub("", head)).strip() + (f", {tail}" if tail else ""), " ".join(said).strip(" ()[]")
    # a height behind a name ("Jacks River Falls 80", "Emery Creek Upper Falls (3,4,5) 15, 40, 15"): the name without it
    m = re.fullmatch(r"(.*\b(?:Falls?|Cascades?)\b(?:.*?[A-Za-z)])?)\s+\d{2,3}\+?(?:, ?\d{2,3}\+?)*", n)
    return (m[1], None) if m else (n, None)


def no_swim_name(name):
    """A swimming area's name that says it is none: "Non Swimmer Area", "No Swim Zone"."""
    return isinstance(name, str) and bool(re.search(r"\bnon[- ]?swim|\bno[- ]swim", name, re.I))


# ---- places
_ROUGH = re.compile(r"\bPoint: .{0,400}?(?:; |\()approximate\b", re.I | re.S)
GUIDE_ROUGH = {"AP": "Approximate place: swimmingholes.org gives this spot only roughly.", "GN": "Approximate place: swimmingholes.org gives only the general area."}


def swimholes_rough(shared):
    """[(lon, lat, words)] of the places swimmingholes.org itself calls approximate (AP) or a general area (GN), from the map's kept copy."""
    p, out = f"{shared}/agency_swimholes.json", []
    if os.path.exists(p):
        with open(p) as f:
            d = json.load(f)
        for q in (d.get("data") or d)["features"]:
            w = GUIDE_ROUGH.get(str(q["properties"].get("accuracy") or "").strip().upper()[:2])
            if w and q.get("geometry"):
                out.append((*q["geometry"]["coordinates"][:2], w))
    return out


def rough_note(note):
    """The words where a place was looked up by hand and its note calls the point approximate."""
    return "Approximate place: looked up by hand, not taken from a survey." if isinstance(note, str) and _ROUGH.search(note) else None


ROUGH_JOIN_M, ALONE_M, ONE_M = 5 * 1609.344, 15 * 1609.344, 2000


def written(name):
    """A name as it is written, to compare: "THREE POOLS" and "Three Pools", "Punch Bowl Falls" and "Punchbowl Falls"."""
    return "".join(w for w in re.sub(r"[^a-z0-9 ]", "", re.sub(r"[-/]", " ", name.lower())).split() if w != "the") if isinstance(name, str) else ""


def rough_pairs(names, src, rough, xy):
    """[(metres apart, i, j)]: the points of one place that a guide knows only roughly (rough) and another source, up to 5 miles away, has under the
    same name as it is written: a name of two words or more, and nowhere else within 15 miles (two "High Falls", or "the gorge", stay apart).
    xy: the points in metres."""
    w = np.array([written(n) for n in names], dtype=object)
    words = np.array([len([x for x in re.findall(r"[a-z0-9]+", str(n).lower()) if x != "the"]) for n in names])
    out = []
    for i in np.flatnonzero(np.asarray(rough, bool) & (words >= 2)):
        same = np.flatnonzero(w == w[i])
        far = np.hypot(*(xy[same] - xy[i]).T)
        other = [(d, j) for d, j in zip(far, same) if j != i and src[j] != src[i] and d <= ROUGH_JOIN_M]
        if not other:
            continue
        d, j = min(other)
        # its name once more: neither here nor there
        if any(f <= ALONE_M and f > ONE_M and np.hypot(*(xy[k] - xy[j])) > ONE_M for f, k in zip(far, same) if k != i):
            continue
        out.append((float(d), int(min(i, j)), int(max(i, j))))
    return sorted(set(out))


# ---- falls that are no longer there
FLAT_M, FLAT_NEAR_M, FLAT_KM2 = 1000, 400, 100


def falls_name(name):
    """Whether a listed place is falls by its name, or has none: "Falls of Schuylkill", not "Tallulah Gorge"."""
    return not isinstance(name, str) or bool(re.search(r"\b(?:water)?falls?\b|cascade|rapid|unnamed", name, re.I))


def gone(note, name):
    """(sentence, whose word it is) where a source has the falls under water or gone, or None."""
    if isinstance(note, str) and re.search(r"World Waterfall Database, Inundated\)", note):
        return "These falls are under water now, behind a dam.", "World Waterfall Database"
    if isinstance(name, str) and re.search(r"\(historical\)\s*$", name, re.I):
        return "These falls are no longer there: USGS lists the name as historical.", "USGS GNIS"
    return None


FLAT = ("Flat water in the elevation data: the falls are gone, or under the water behind a dam.", "USGS 3DEP elevation data")


def flat(pts, lines, top, low, length, km2):
    """For points in metres (listed falls with no height from anyone): whether the river there is flat water: a drainage of FLAT_KM2 or more, and
    its reaches within FLAT_NEAR_M, FLAT_M or more in all, don't drop by a metre. lines, top, low, length, km2: the drawn reaches', in metres."""
    out = np.zeros(len(pts), bool)
    if not len(pts) or not len(lines):
        return out
    tree = shapely.STRtree(lines)
    for i, p in enumerate(pts):
        near = tree.query(p, predicate="dwithin", distance=FLAT_NEAR_M)
        if not len(near):
            continue
        d = shapely.distance(p, lines[near])
        a = km2[near[np.argmin(d)]]
        if d.min() > 150 or not a >= FLAT_KM2:
            continue
        same = near[np.abs(km2[near] - a) <= 0.05 * a]          # the river's own reaches, not its side creeks'
        t, l = top[same], low[same]
        out[i] = np.isfinite(t).all() and np.isfinite(l).all() and t.max() - l.min() < 1 and np.nansum(length[same]) >= FLAT_M
    return out
