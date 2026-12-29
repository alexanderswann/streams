"""The states' fishing rules on the drawn creeks: which creek is closed, from when to when, and which has a rule of its own (2026-12-29:
the cards named a rule's number, "CCR title 14, 7.50(b)(111)", on creeks closed to all fishing all year, and Oregon's, Idaho's and
Wyoming's rules were on no card at all).

A rule says nothing of how good a creek is for trout: no score reads this module.

  rows(...)     every rule we hold for the map's states: the states' own lines and areas (California, Pennsylvania, Washington, Vermont,
                North Carolina, Georgia, West Virginia, Virginia, Maryland, Delaware) and their books' lists (data/seed/rules/)
  closure(...)  what a rule's words close: all year, from when to when, or only a part of the water. A closure for salmon, steelhead or
                bull trout alone closes no trout fishing
  Placer        where a rule lies: on the state's own line; else the listed creek (its county, zone or basin, the state's landmark points)
                and the stretch between the two landmarks its words give. A stretch that can't be found is said to be "a stretch of this
                creek", a creek that can't be told from another of its name "a creek of this name": nothing is guessed, and a closure is
                never left out
  table(...)    a line for each reach: fishing_rule (the card's words), rule_closed ("all year", "season", "part"), rule_year, rule_book,
                rule_link
  check(...)    the publish gate's count by state: listed closed waters on drawn creeks, and whether each says so

Seeds (data/seed/rules/): books.csv, vt.csv, ca_text.csv (tools/fishrules_books.py, from the states' files), lists.csv (waters listed on
web pages, entered by hand in the page's words), types.csv (what a layer's regulation type means, in the book's words), or_points.csv
(ODFW's landmark points of its regulations). All stream rules; a lake's rule is not read."""
import functools, glob, os, re, datetime as dt
import geopandas as gpd, numpy as np, pandas as pd, shapely
from waternames import same_water as _alike, water_words, words as _words

SEED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "seed", "rules")
ALL, SEASON, PART = "all year", "season", "part"
ON_LINE = 55.0                  # m: a drawn reach this near a state's line lies on it (stockcheck.NEAR)
COLS = ["state", "zone", "water", "county", "basin", "stretch", "rule", "year", "book", "link", "geometry", "loose", "src"]
READ = " (read the rule)"

# ---- what a rule closes ----
_MON = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b\.?"
_DAY = r"(?:Mon|Tues?|Wed(?:nes)?|Thu(?:rs)?|Fri|Sat(?:ur)?|Sun)(?:day)?s?\b\.?"
_DATE = (rf"(?:(?:the )?(?:{_DAY} before the )?(?:\d(?:st|nd|rd|th)|first|second|third|fourth|last) {_DAY}(?: in {_MON})?|(?:the )?{_DAY} (?:before|preceding|of) Memorial Day(?: Weekend)?"
         rf"|(?:the )?last day (?:in|of) {_MON}|(?:\d+ ?[ap]\.?m\.? (?:on )?)?(?:the )?(?:April )?opening day(?: of (?:the )?(?:regular )?(?:trout )?(?:season)?(?: for trout)?)?(?: in April)?"
         rf"|(?:the day after )?Labor Day|{_MON} ?\d{{1,2}}(?:, \d{{4}})?|{_MON}(?= (?:through|to)))")
_OTHER = (r"(?:salmon|steelhead|sturgeon|chinook|coho|sockeye|bull trout|kokanee|bass|shad|herring|whitefish|smelt|eulachon|lamprey|crayfish|walleye|"
          r"catfish|pike|muskellunge|perch|crappie|mussels?|clams?|bait ?fish)")


def _clauses(rule):
    """A rule's sentences: the lists' " · " and the book's full stops (not those of "Sat.", "Nov." or "approx.")."""
    out = []
    for c in re.split(r"\s+·\s+|\s*\|\s*", str(rule or "")):
        out += re.split(r"(?<=[a-z)\d]{2})(?<!Sat)(?<!Sun)(?<!Fri)(?<!Jan)(?<!Feb)(?<!Mar)(?<!Apr)(?<!Jun)(?<!Jul)(?<!Aug)(?<!Sep)(?<!Sept)(?<!Oct)(?<!Nov)(?<!Dec)"
                        r"(?<!approx)(?<!Co)(?<!St)(?<!Cr)(?<!ft)(?<!No)(?<!Rd)(?<!a\.m)(?<!p\.m)\.\s+(?=[A-Z\d])", c)
    return [re.sub(r"\s+", " ", c).strip(" .") for c in out if c.strip(" .")]


def _shuts(c):
    """What one sentence closes to all fishing (or to trout fishing): ALL, SEASON, PART or None."""
    if not re.search(r"(?i)\bclosed\b|\bclosure\b|\bno (?:fishing|angling)(?: (?:is )?allowed\b|$)|fishing is (?:not allowed|prohibited)|prohibit fishing", c):
        return None
    if re.search(r"(?i)\bnot closed|no closed season|hours? (?:before|after) (?:official )?sun|\bnight closure|(?:now|has|have|listed as|gate is) closed|floating device|\bboats?\b", c):
        return None
    if re.search(rf"(?i)^(?:closure (?:for|of) )?(?:(?:all|wild|hatchery|adult|angling|fishing|for|and|retention|of|the|native)\W+)*{_OTHER}\b", c) or \
            re.search(rf"(?i)\bclos(?:ed|ure)\b(?:[ -]*(?:all year|year[ -]round))?[ ,]*(?:to|for)\s+(?:(?:the|all|any|angling|fishing|harvest|retention|take|taking|for|of|and|or|wild|hatchery|adult|native)\s+)*{_OTHER}\b", c) or \
            re.search(rf"(?i)\b(?:no angling|no fishing) for (?:\w+ )?{_OTHER}", c):
        return None
    dated = re.search(rf"(?i){_DATE}", c) or re.search(rf"(?i)closed (?:to (?:all )?fishing )?(?:on |every )?{_DAY}", c)
    if re.search(rf"(?i)\bclosed\b(?: to (?:all )?(?:fishing|angling|trout fishing))?(?: all year| year-round)?[ ,–-]*(?:within|between|in(?! the)|in the|at|above|below|upstream|"
                 rf"downstream|from(?! (?:about )?(?:\d+ ?[:\d]* ?[ap]\.?m|{_DATE}))|for \d|approx|\d+ ?(?:ft|feet|yards|mi))\b", c) or \
            re.search(r"(?i)^\W*(?:thermal refuges?|areas? within|within)\b|within (?:\d+|one hundred) feet|closure area|\baround the mouth\b", c):
        return PART
    return SEASON if dated else ALL


_RANK = {ALL: 0, SEASON: 1, PART: 2}
def closure(rule):
    """(what the rule closes, the sentences that close it), the strictest first; ("", []) where it closes nothing."""
    got = sorted(((k, c) for c in _clauses(rule) if (k := _shuts(c))), key=lambda x: _RANK[x[0]])
    return (got[0][0], [c for k, c in got]) if got else ("", [])


_LONG = dict(Jan="January", Feb="February", Mar="March", Apr="April", Jun="June", Jul="July", Aug="August", Sep="September", Sept="September",
             Oct="October", Nov="November", Dec="December", Sat="Saturday", Fri="Friday", Sun="Sunday", Mon="Monday")
def _dates_nice(t):
    t = re.sub(r"\b(" + "|".join(_LONG) + r")\b\.?(?=\s*\d|\s|$|,)", lambda m: _LONG[m[1]], str(t))
    t = re.sub(r"(?i)\b(Saturday|Friday) (?:preceding|before) Memorial Day", r"the \1 before Memorial Day", t)
    t = re.sub(r"\bthe the\b", "the", re.sub(r"(?<=[a-z])(?=\d)", " ", t))
    t = re.sub(r"(?i)\b(last|first|fourth) Saturday in", lambda m: f"the {m[1].lower()} Saturday in", t)
    return re.sub(r"\bthe the\b", "the", re.sub(r"\s+", " ", t)).strip()


def _when(c):
    """The dates of a closing sentence ("November 1 through July 31"), else ""."""
    m = re.search(rf"(?i)({_DATE})\s*(?:through|thru|until|to|-|–|—)\s*(?:\d+ ?a\.?m\.? )?(?:on )?({_DATE})", c)
    dates = " to ".join(_dates_nice(x) for x in m.groups()) if m else ""
    m = re.search(rf"(?i)closed (?:to (?:all )?fishing )?(?:on )?((?:the )?{_DAY}(?: and {_DAY})?)(?! before)", c)
    return ", ".join(x for x in (f"on {m[1]}s" if m and not re.match(r"(?i)the ", m[1]) else "", dates) if x)


# ---- California's rules: "water | season | limit | season | limit"; a listed water is closed to all fishing outside its season (7.50(a)(1))
def _doy(t, year):
    """The day of the year a season's date means, None where it isn't read."""
    mem = max(d for d in (dt.date(year, 5, k) for k in range(25, 32)) if d.weekday() == 0)
    if m := re.search(r"(?i)\b(sat|fri)\w*\.? (?:preceding|before) (?:the )?memorial day", t):
        return (mem - dt.timedelta(days=2 if m[1].lower() == "sat" else 3)).timetuple().tm_yday
    mon = re.search(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", t)
    if not mon:
        return None
    k = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(mon[1].lower()) + 1
    last = (dt.date(year + k // 12, k % 12 + 1, 1) - dt.timedelta(days=1))
    if re.search(r"(?i)last day", t):
        return last.timetuple().tm_yday
    if m := re.search(r"(?i)\b(first|second|third|fourth|last) (sat|sun)", t):
        ds = [d for d in (dt.date(year, k, i) for i in range(1, last.day + 1)) if d.weekday() == {"sat": 5, "sun": 6}[m[2].lower()]]
        return ds[{"first": 0, "second": 1, "third": 2, "fourth": 3, "last": -1}[m[1].lower()]].timetuple().tm_yday
    m = re.search(r"(\d{1,2})", t[mon.end():])
    return dt.date(year, k, min(int(m[1]), last.day)).timetuple().tm_yday if m else None


def ca_parts(text):
    """[(season, gear, limit)] of a rule's row; [] where it has no season."""
    out = []
    for s in [x.strip() for x in str(text).split("|")[1:] if x.strip()]:
        if re.search(r"(?i)\ball year\b|\bthrough\b|closed to all", s) and not re.match(r"(?i)\d+ (?:hatchery )?(?:trout|salmon)", s):
            a = re.split(r"(?i)\.\s*(?=only|artificial|minimum|for )", s, maxsplit=1)
            out.append([a[0].strip(" ."), a[1].strip(" .") if len(a) > 1 else "", ""])
        elif out and not out[-1][2]:
            out[-1][2] = s.strip(" .")
    return out


def ca_shut(parts, year):
    """True where the row's seasons leave part of the year out (more than 3 days: their ends are "the Friday before")."""
    if not parts or any(re.search(r"(?i)all year|closed", p[0]) for p in parts):
        return False
    open_ = np.zeros(367, bool)
    for s, _, _ in parts:
        a, b = (re.split(r"(?i)\bthrough\b", s, maxsplit=1) + [""])[:2]
        a, b = _doy(a, year), _doy(b, year)
        if a is None or b is None:
            return False                                   # (a season not read closes nothing: the rule's own words are on the card)
        open_[a:b + 1] = True if a <= b else open_[a:b + 1]
        if a > b:
            open_[a:] = open_[:b + 1] = True
    return int((~open_[1:366]).sum()) > 3


def ca_plain(text, year):
    """A California rule in plain words."""
    out = []
    parts = ca_parts(text)
    for s, gear, lim in parts:
        lim = re.split(r"\.\s+(?=\d)", lim.replace("**", ""))[0].strip(" .")
        lim = re.sub(r"^0 (?:hatchery )?trout\b.*", "catch and release (0 trout)", lim)
        lim = re.sub(r"(?i)^(\d+) (trout|hatchery trout)(?: or hatchery steelhead)?$", lambda m: f"{m[1]} {m[2].lower()} a day", lim)
        gear = re.sub(r"(?i)^only (.*?) may be used$", r"only \1", gear)
        gear = gear[:1].lower() + gear[1:]
        w = "; ".join(x for x in (gear, lim) if x)
        out.append(w if re.fullmatch(r"(?i)all year", s) else f"{_dates_nice(s).replace(' through ', ' to ')}: {w}" if w else _dates_nice(s))
    w = ". ".join(x[:1].upper() + x[1:] for x in out if x)
    return w + (". Closed to all fishing the rest of the year" if ca_shut(parts, year) else "")


# ---- a rule in plain words ----
_DROP = re.compile(rf"(?i)\bstamp\b|floating device|two rod|anti-snagging|^see \w|\bbobber\b|two-rod|current trout permit|taking of? ?baitfish|watercraft|all zone regulations apply")
def plain(rule, most=230):
    """The rule's sentences that matter to a trout angler, shortened at a sentence's end: those that only speak of other fish are left out,
    and so are those that close something (table() says them first)."""
    keep = []
    for c in _clauses(rule):
        if _shuts(c) or _DROP.search(c) or (re.search(rf"(?i)\b{_OTHER}\b", c) and not re.search(r"(?i)(?<!bull )\btrout\b", c)):
            continue
        c = re.sub(r"(?i),? minimum (?:length|size) limit\b", " minimum size", re.sub(r"\bmin(?:imum)? length\b", "minimum size", c))
        keep.append(_dates_nice(c[:1].upper() + c[1:]) if re.search(_MON, c) else c[:1].upper() + c[1:])
    keep = list(dict.fromkeys(keep))
    out = ""
    for i, c in enumerate(keep):
        if out and len(out) + len(c) > most:
            return out + "; and more" + READ
        out += ("; " if out else "") + (c if not out else c[:1].lower() + c[1:] if not re.match(r"[A-Z][a-z]+ \d|[A-Z]{2}", c) else c)
    return out if len(out) <= 1.6 * most else out[:out.rfind(" ", 0, most)] + " ..." + READ


# ---- the rules we hold ----
RUNNING = r"(?i)\b(?:brook|river|creek|stream|run|branch|fork|prong|kill|tributar(?:y|ies)|streams)\b"
STILL = r"(?i)\b(?:lakes?|ponds?|reservoir|pool|canal|slough|bay|race)\b"
# Idaho's fishing regions as counties (its book names a region, no county), where a map reaches them
ID_REGION = {"Upper Snake Region": ("Bonneville", "Butte", "Clark", "Fremont", "Jefferson", "Madison", "Teton"),
             "Southeast Region": ("Bannock", "Bear Lake", "Bingham", "Caribou", "Franklin", "Oneida", "Power")}
NO_LIST = {"MA": "the 2026 guide and 321 CMR 4 are on mass.gov, which refuses programs: a person has to open them",
           "NY": "no map draws New York's creeks now"}
_seed = functools.lru_cache(maxsize=None)(lambda f: pd.read_csv(f"{SEED}/{f}.csv", dtype=str, keep_default_na=False))


def _row(state, water, rule, stretch="", geometry=None, zone="", county="", basin="", year="", book="", link="", loose=False, src="layer"):
    return dict(state=state, zone=zone, water=water, county=county, basin=basin, stretch=stretch, rule=rule, year=str(year), book=book, link=link,
                geometry=geometry, loose=loose, src=src)


def listed(states):
    """The rows of the books and of the hand list, of these states: streams only."""
    out = []
    for f in ("books", "lists"):
        for x in _seed(f).itertuples():
            if x.state in states and re.search(RUNNING, x.water) and (not re.search(STILL, re.sub(RUNNING + ".*", "", x.water)) or re.search(r"(?i)creek|brook|river|run\b", x.water)):
                m = re.match(r"^(\w+ River), ((?:\w+ Fork(?:, and |, | and |$)){2,})(.*)$", x.water)
                for n in ([f"{f_} {m[1]} {'and Tributaries' if 'ribut' in m[3] else ''}".strip() for f_ in re.findall(r"\w+ Fork", m[2])] if m else []):
                    out.append({**_row(x.state, n, x.rule, x.stretch, None, x.zone, x.county, x.basin, x.year, x.book, x.link, src=f), "lines": ""})
                if m:
                    continue
                r = _row(x.state, x.water, x.rule, x.stretch, None, x.zone, x.county, x.basin, x.year, x.book, x.link, src=f)
                r["lines"] = getattr(x, "lines", "") if f == "lists" else ""
                out.append(r)
    return out


def _type(state, name):
    """The book's words for a layer's regulation type (types.csv), None where it has none."""
    t = _seed("types")
    return next((x for x in t[t.state.eq(state)].itertuples() if re.search(x.type, str(name or ""), re.I)), None)


CA_REG = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/regLinkFishing/FeatureServer"
CA_BOOK = dict(year=2026, book="CDFW's map of its fishing regulations (CCR title 14)", link="https://wildlife.ca.gov/Fishing/Inland")
WA_REG = "https://services.arcgis.com/rcya3vExsaVBGUDp/arcgis/rest/services/Trout_Rules_WDFW/FeatureServer"
WA_BOOK = dict(book="WDFW's trout rules map, season 2025/2026", link="https://wdfw.wa.gov/fishing/regulations")
VT_REG = "https://anrmaps.vermont.gov/arcgis/rest/services/map_services/MAP_ANR_ANRATLASFISHWILDLIFE_WM_NOCACHE/MapServer/31"
GA_REG = "https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Georgia_Trout_Streams_Public_Download_All_Layers/FeatureServer/3"
MD_REG = "https://services.arcgis.com/njFNhDsUCentVYJW/arcgis/rest/services/Fisheries_Management_Areas_view/FeatureServer/0"
NPS = ("https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/NPS_Land_Resources_Division_Boundary_and_Tract_Data_Service/"
       "FeatureServer/2")
_pick = lambda q, keep: q[np.fromiter(keep, bool, count=len(q))]           # (rows of a frame, an empty one too)
_txt = lambda v: "" if v is None or (isinstance(v, float) and np.isnan(v)) else re.sub(r"\s+", " ", str(v)).strip()


def california(g, text=None):
    """CDFW's lines and areas (feat_desc, reg_number) with the rule's own words by number. Sections 7.40(b) and 7.50(b): the waters with a
    rule of their own (the others are bait, crayfish and report-card rules). A number with no words says so: its line is still a rule."""
    if text is None:
        text = dict(zip(_seed("ca_text").code, _seed("ca_text").text))
    out = []
    for x in g.itertuples():
        n = _txt(x.reg_number)
        if not re.match(r"7\.[45]0\(b\)", n):
            continue
        t = text.get(n, "")
        if re.search(r"(?i)pending review|covered under statewide", t) or (t and "|" not in t and not re.search(r"(?i)closed to all fishing", t)):
            continue
        shut = re.search(r"(?i)closed to all fishing all year", t)
        parts = ca_parts(t)
        rule = "Closed to all fishing all year" if shut else t if parts else ""
        see = re.search(r"\|\s*See (.*?)(?: \|)?$", t)
        if not rule:
            rule = f"CCR title 14, {n}: see the rule's own words"
        r = _row("CA", _txt(x.feat_desc) or t.split("|")[0].strip(), rule, geometry=x.geometry, **CA_BOOK)
        r.update(number=n, area=x.geometry.geom_type.endswith("Polygon"))
        if parts and not shut:
            r["plain"], r["shut"] = ca_plain(t, CA_BOOK["year"]), ca_shut(parts, CA_BOOK["year"])
        if see is None or shut:
            out.append(r)
    return out


def washington(g):
    """WDFW's lines: a row a stretch, its closures and its trout season together."""
    out = {}
    for x in g.itertuples():
        k = (_txt(x.Pamphlet_Name), _txt(x.Pamphlet_Description))
        a, b = _txt(x.Rule_Begins), _txt(x.Rule_Ends)
        when = "" if not a or (a, b) == ("July 1", "June 30") else f"{a} through {b}"
        got = out.setdefault((k, shapely.to_wkb(shapely.normalize(x.geometry))), [x.geometry, [], _txt(x.Season)])
        if _txt(x.Closed_YesNo) == "Yes":
            w = f"Closed to fishing {when}" if when else "Closed to fishing all year"
        elif _txt(x.Species) == "Trout":
            lim = "catch and release" if _txt(x.CatchRelease_YesNo) == "Yes" else "; ".join(
                v for v in (f"{_txt(x.Daily_Limit)} trout a day" if _txt(x.Daily_Limit) else "",
                            f"minimum size {_txt(x.Minimum_Size_in_Inches)} inches" if _txt(x.Minimum_Size_in_Inches) else "") if v)
            gear = _txt(x.Waterbody_Restrictions)
            w = f"Trout open {when or 'all year'}, {lim}" + (f"; {gear[:1].lower()}{gear[1:]}" if gear and "CLOSED" not in gear else "")
        else:
            continue
        if w not in got[1]:
            got[1].append(w)
    return [_row("WA", k[0], " · ".join(sorted(ws, key=lambda w: not w.startswith("Closed"))), k[1], geom, year=(re.search(r"\d{4}$", yr) or [""])[0], **WA_BOOK)
            for (k, _), (geom, ws, yr) in out.items() if ws]


def vermont(g):
    t = _seed("vt").set_index("id")
    out = []
    for x in g.rename(columns=lambda c: c.split(".")[-1]).itertuples():
        i = (re.search(r"ID=(\d+)", _txt(getattr(x, "FeatureDetailURL", ""))) or ["", ""])[1]
        if i not in t.index:
            print(f"FISHING RULE WITH NO WORDS: Vermont, {_txt(x.WaterbodyName)} (FishingRegulations.aspx?ID={i}): not in data/seed/rules/vt.csv")
        out.append(_row("VT", _txt(x.WaterbodyName), t.rule[i] if i in t.index else "Special regulation water: see the state's page", _txt(x.SectionDescription),
                        x.geometry, year=2026, book="Vermont Fish & Wildlife, fishing regulations by water", link=f"https://anrweb.vt.gov/FWD/FW/FishingRegulations.aspx?ID={i}"))
    return out


def pennsylvania(g, stocked):
    """PFBC's special regulation lines (every type that concerns trout, and every closure) and its stocked trout sections, closed from
    February 16 to opening day unless in the year-round program or under a special regulation."""
    out = []
    for x in g.itertuples():
        kind = _txt(x.Spec_Reg_1)
        if not re.search(r"(?i)trout", _txt(x.Reg_Type)) and not re.search(r"(?i)closed|trout", kind):
            continue
        t = _type("PA", kind)
        name = _txt(x.WtrName)
        out.append(_row("PA", name, t.rule if t else kind, " to ".join(v for v in (_txt(x.SecUpper_1), _txt(x.SecLower_1)) if v), x.geometry, year=t.year if t else 2026,
                        book=t.book if t else "Pennsylvania Fish and Boat Commission", link=t.link if t else "https://www.pa.gov/agencies/fishandboat"))
        out[-1]["kind"] = kind
    t = _type("PA", "Stocked Trout Waters")
    for x in stocked[stocked.Reg_Name.fillna("").str.fullmatch(r"\s*Stocked Trout Waters?\s*")].itertuples() if len(stocked) else ():
        out.append(_row("PA", _txt(x.WtrName), t.rule, geometry=x.geometry, year=t.year, book=t.book, link=t.link, src="class"))
    return out


def carolina(g):
    out = []
    for x in g.itertuples():
        t = _type("NC", x.FIRST_WRC_CLASS)
        name = _txt(x.Displ_Name) or _txt(x.FIRST_Reg_Name)
        if t:
            every = re.search(r"(?i)unless otherwise noted", _txt(x.FIRST_Reg_Descri))
            out.append(_row("NC", "" if every else name, t.rule, "" if every else _txt(x.FIRST_Reg_Descri), x.geometry, year=t.year, book=t.book, link=t.link,
                            src="class" if every else "layer"))
    return out


def with_lines(rows, lines):
    """The book's rows of a state that maps its special waters, each on the state's line of that water (rows: _row dicts; lines: state, name,
    kind, county, geometry). A rule whose water has lines of two rules nothing tells apart is on one of them (loose); a line no row
    names keeps its own type's words."""
    used = set()
    for r in rows:
        x = lines[(lines.state.eq(r["state"]) & [_same(n, _name(r["water"])) for n in lines.name]).to_numpy()] if len(lines) else lines
        k = r.pop("lines", "")
        if not len(x) or r["geometry"] is not None or k.startswith("park:"):
            r["park"] = k[5:] if k.startswith("park:") else ""
            continue
        r["park"] = ""
        want = k.split(":", 1)[1] if ":" in k else KIND.get(r["state"], lambda r: "")(r)
        y = x[x.kind.str.contains(want, case=False)] if want else x
        if r["county"] and len(y) and y.county.ne("").any():
            cs = {c.strip().lower() for c in re.split(r"[;/,]| and ", r["county"])}
            y = _pick(y, (not c or bool(cs & set(c.lower().split("; "))) for c in y.county))
        if len(y):
            r["geometry"], r["src"] = shapely.union_all(y.geometry.values), "layer"
            r["loose"] = sum(q["state"] == r["state"] and _same(q["water"], r["water"]) and q["county"] == r["county"] and
                             (KIND.get(r["state"], lambda r: "")(q)) == (KIND.get(r["state"], lambda r: "")(r)) for q in rows) > 1
            used |= set(y.index)
    return [i for i in lines.index if i not in used]


KIND = {"VA": lambda r: "DH" if "October 1" in r["rule"] else "SR|FF",
        "WV": lambda r: "Delayed" if "November 1" in r["rule"] else "Fly" if "Fly" in r["rule"] else "Catch",
        "DE": lambda r: "fly",
        "CT": lambda r: "Class 1" if "Class 1" in r["stretch"] else "Class 2" if "Class 2" in r["stretch"] else "Class 3" if "Class 3" in r["stretch"]
        else "Trophy Trout Stream" if "Trophy" in r["rule"] else "Trout Park" if "Trout Park" in r["rule"] else "Trout Management Area"}


def rows(T, states):
    """(every rule we hold for these states, [(state, why)] of what could not be read). T: troutdata, for its fetch (cached, with the last
    good copy)."""
    out, gone = listed(states), []
    def get(state, key, url, **kw):
        try:
            return T.fetch(key, url, **kw)
        except Exception as e:                                # noqa: BLE001 (NetworkDown among them: the map is built, the gate says what is missing)
            gone.append((state, f"{key}: {type(e).__name__}"))
            print(f"FISHING RULES NOT READ: {state}, {key} ({type(e).__name__}: {str(e)[:120]})")
            return T._EMPTY
    if "CA" in states:
        for n in (2, 3):
            out += california(get("CA", f"ca_rules_{n}", f"{CA_REG}/{n}", fields="feat_desc,reg_number"))
    if "WA" in states:
        out += washington(get("WA", "wa_rules_1", f"{WA_REG}/1"))
    if "VT" in states:
        out += vermont(get("VT", "vt_rules", VT_REG))
    if "PA" in states:
        yr, svc = T._pfbc_stocked()
        out += pennsylvania(get("PA", "pa_rules", f"{T.PFBC}/Special_Regulations/MapServer/2", fields="WtrName,Spec_Reg_1,Reg_Type,SecUpper_1,SecLower_1"),
                            get("PA", f"pa_stocked_{yr}", f"{T.PFBC}/{svc}/MapServer/0") if svc else T._EMPTY)
    if "NC" in states:
        yr, svc = T._ncwrc_newest("Streams")
        out += carolina(get("NC", f"nc_pmtw_streams_{yr}", f"{T.NCWRC}/{svc}/FeatureServer/0",
                            fields="Displ_Name,FIRST_Reg_Name,FIRST_Reg_Descri,FIRST_WRC_CLASS,FIRST_MHTW_City"))
    ln = []
    def lines(state, g, name, kind, county=""):
        if len(g):
            ln.append(gpd.GeoDataFrame(dict(state=state, name=[_txt(v) for v in name], kind=[_txt(v) for v in kind], county=county if isinstance(county, str) else list(county)),
                                       geometry=g.geometry.values, crs=g.crs))
    if "GA" in states:
        g = get("GA", "ga_rules", GA_REG, fields="Name,Regs,Delay_har")
        lines("GA", g, g.get("Name", []), g.get("Regs", []))
    if "WV" in states:
        g = get("WV", "wv_stocked", T.WV_STOCKED, fields="Name,StockCode,StockExtent,County_1,County_2,County_3,RegType")
        g = g[g.RegType.fillna("General").ne("General")] if len(g) else g
        lines("WV", g, g.get("Name", []), g.get("RegType", []), ["; ".join(_txt(c) for c in cs if _txt(c)) for cs in g[["County_1", "County_2", "County_3"]].values] if len(g) else "")
    if "VA" in states:
        g = get("VA", "va_stock_reaches_n", f"{T.VA}/DWR_Stocked_Trout_Reaches/FeatureServer/0", fields="Waterbody,Designation,StockSched,RainbowTrout,BrownTrout,BrookTrout,Notes,County")
        g = g[g.Designation.isin(["SR", "DH", "FF"])] if len(g) else g
        lines("VA", g, g.get("Waterbody", []), g.get("Designation", []), [re.sub(r"(?i)\s*county", "", _txt(c)) for c in g.County] if "County" in g else "")
    if "CT" in states:
        g = get("CT", "ct_mgmt", f"{T.CT}/Fisheries_management_Areas/FeatureServer/0", where="MGMT_AREA LIKE '%Trout%'", fields="MGMT_AREA,FISH_TYPE,STREAM")
        lines("CT", g, g.get("STREAM", []), g.get("MGMT_AREA", []))
    if "MD" in states:
        g = get("MD", "md_rules", MD_REG, fields="LOCATION,TYPE,CLOSECODE")
        lines("MD", g, g.get("LOCATION", []), g.get("TYPE", []))
    if "DE" in states:
        g = get("DE", "de_trout", T.DE, fields="WATERBODYNAME,RESTRICTION")
        g = g[g.RESTRICTION.fillna("").str.contains("Fly", case=False)] if len(g) else g
        lines("DE", g, g.get("WATERBODYNAME", []), g.get("RESTRICTION", []))
    for r in out:
        r.setdefault("lines", "")
    ln = gpd.GeoDataFrame(pd.concat(ln, ignore_index=True), crs=ln[0].crs) if ln else gpd.GeoDataFrame(dict(state=[], name=[], kind=[], county=[]), geometry=[])
    for i in with_lines(out, ln):                              # a mapped special water that no row of the book names: its type's words
        x = ln.loc[i]
        t = _type(x.state, x.kind)
        words = t.rule if t else x.kind if x.state == "GA" else ""
        if words:
            b = t if t else next((q for q in _seed("lists").itertuples() if q.state == x.state))
            out.append({**_row(x.state, x["name"], words, "", x.geometry, county=x.county, year=b.year, book=b.book, link=b.link), "park": ""})
    if any(r["park"] for r in out):
        g = get("US", "nps_units", NPS, fields="UNIT_CODE,UNIT_NAME")
        for r in out:
            if r["park"]:
                p = g[g.UNIT_NAME.fillna("").str.contains(r["park"], case=False)] if len(g) else g
                r["geometry"], r["area"] = (shapely.union_all(p.geometry.values), True) if len(p) else (None, True)
    if len(out) and "CA" in states and not any(r["state"] == "CA" for r in out):
        gone.append(("CA", "no rule on the map"))
    return out, gone


# ---- where a rule lies ----
CREEK_NEAR = 500.0              # m: a state's landmark point this near a creek of the listed name is on it
_TRIBS = r"(?i)\s*,?\s*\(?\b(?:and|including|&)\s+(?:all\s+)?(?:of\s+)?(?:its\s+|their\s+|the\s+)?tribut\w+\)?"
_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "½": .5, "¼": .25, "¾": .75, "one-half": .5, "one-quarter": .25}
_UNIT = {"ft": .3048, "feet": .3048, "foot": .3048, "yard": .9144, "yards": .9144, "mi": 1609.344, "mile": 1609.344, "miles": 1609.344}


_KINDS = {"river", "creek", "brook", "run", "branch", "fork", "stream", "kill", "prong"}


@functools.lru_cache(maxsize=None)
def _same(a, b):
    """Two names of one stream, told apart by its kind where both say it: Fall River is not Fall Creek, and Canyon Creek is a name though
    "canyon" is a kind of stream too."""
    x, y = set(_words(a)), set(_words(b))
    if not water_words(a) or not water_words(b):
        return bool(x) and x == y
    return _alike(a, b) and (not x & _KINDS or not y & _KINDS or bool(x & y & _KINDS))


def _name(water):
    """A listed water's own name: no "and tributaries", no brackets."""
    return re.sub(r"\s+", " ", re.sub(r"\s*\(.*?\)", " ", re.sub(_TRIBS, " ", str(water)))).strip(" ,-–")


def parse_water(water):
    """What a list calls a water: names to look for (its own, then the one in its brackets), the basin it gives, whether its tributaries are
    in ("tribs") or are all that is meant ("only"), and a stretch written into the name."""
    w = str(water)
    m = re.match(r"(?i)^(.*?\btributar\w+) (above|below|upstream|downstream)\b(.*)$", w)
    stretch = f"{m[2]}{m[3]}" if m else ""
    w = m[1] if m else w
    inside = re.findall(r"\((.*?)\)", w)
    only = bool(re.search(r"(?i)(?<!and )(?<!its )(?<!their )(?<!all )\btributaries\b", re.sub(r"\(.*?\)", "", w)))
    names, basin = [_name(re.sub(r"(?i)\btributaries\b", "", w) if only else w)], ""
    for x in inside:
        if re.match(r"(?i)includes?\b|see\b|above|below|from|mainstem|upstream", x) or re.search(r"(?i)\btributar", x):
            continue
        if re.search(RUNNING, x) and not re.search(r"(?i)river\b", x) and not re.search(r"(?i)\bfork\b", names[0]):
            names.append(x)
        basin = x
    if m := re.match(r"(?i)^(.+? (?:river|creek|run|fork|branch)) of (?:the )?(.+)$", names[0]):
        names.append(m[1]); basin = basin or m[2]
    if (m := re.match(r"^(.+ (?:Branch|Creek)) ((?:\w+ )?\w+ River)$", names[0])) and water_words(m[1]):        # "Clear Branch Hood River"
        names.append(m[1]); basin = basin or m[2]
    if m := re.match(r"(?i)^(\w+ section) of (.+)$", names[0]):
        names, stretch, basin = [m[2]], m[1], ""
    return dict(names=names, basin=basin, only=only, tribs=only or bool(re.search(_TRIBS, w)), stretch=stretch)


def _ends(words):
    """The two ends a stretch's words give, as phrases: (upper or lower in any order), None for an open end ("up": all above; "down": all
    below). None where they are no stretch between landmarks; "all" for the whole creek."""
    t = re.sub(r"\s*\([^)]*\)", "", re.sub(r"\s+", " ", str(words)).strip(" .*"))
    t = re.sub(r"(?i)^(?:(?:wild )?trout management area(?: \(?class \d\)?)?|trophy trout stream|that portion (?:of (?:the )?(?:stream|river|[A-Z][\w' ]+?))?(?: and its tributaries)?|"
               r"the portion|the \S+ section extending|[\d.]+-(?:mile|yard) section(?: beginning)?|proper|(?:the )?mainstem(?: and (?:all )?tributaries)?|(?:and )?(?:all )?tributaries|the section)\s*", "", t).strip(" ,-–")
    t = re.sub(r"(?i),? (?:including|excluding|except|not including|as posted|a distance of|for a distance|approximately [\d.]+ miles?).*$", "", t).strip(" ,")
    if not t or re.match(r"(?i)^(?:the )?(?:entire|all sections|whole|all of)\b(?!.*\b(?:upstream|downstream|above|below|from)\b)|^the following apply", t):
        return "all"
    t = re.sub(r"(?i)^(?:the )?entire (?:brook|river|creek|stream|length)\s*", "", t)
    if m := re.match(r"(?i)^(?:from |water from )?(?:the )?mouth(?: of .+?)?(?: extending)?(?: upstream)?(?: from)? (?:to|up to) (?:the )?(.+)$", t):
        return ("mouth", m[1])
    if m := re.match(r"(?i)^(?:above|upstream (?:of|from)|everything above|beginning at|from) (?:the )?((?:(?! to | upstream| downstream| down | up ).)+)(?: upstream| and above)?$", t):
        return (m[1], "source")
    if m := re.match(r"(?i)^(?:below|downstream (?:of|from)) (?:the )?((?:(?! to ).)+)$", t) or re.match(r"(?i)^from (?:the )?(.+?) downstream$", t):
        return ("mouth", m[1])
    if m := re.match(r"(?i)^(?:from |between )?(?:the )?(.+?)(?: extending| continuing)?(?:,? (?:upstream|downstream|up|down))?(?: [\d./½¼¾]+ (?:miles?|mi))? (?:to|until) (?:the )?(.+)$", t):
        return (m[1], m[2])
    if m := re.match(r"(?i)^between (?:the )?(.+?) and (?:the )?(.+)$", t):
        return (m[1], m[2])
    return None


_ROAD = r"(?i)\b(?:route|rt|rte|hwy|highway|sr|s\.r\.|us|u\.s\.|interstate|i|nc|ga|sc|md|pa|va|wv|state road|county (?:route|road)|forest service (?:road|bridge)|fs road|usfs rd)\b\.?(?: hwy| highway| route)?\s*-?(?:no\. )?(\d+\w*)"
def _toks(t):
    t = re.sub(r"\bst\b\.?", "street", re.sub(r"\brd\b\.?", "road", re.sub(r"\bcr\b\.?", "creek", re.sub(r"\bres\b\.?", "reservoir", str(t).lower()))))
    return set(re.sub(r"[^a-z0-9 ]", " ", t.replace("'", "").replace("’", "")).split()) - {"the", "at", "on", "in", "of", "near", "and", "a", "posted", "markers", "odfw", "marker"}


def _places(row):
    """The counties or towns a list gives, in its own column or in the water's brackets ("(Wasco Co.)")."""
    c = row["county"] or (re.search(r"(?i)\(?\b([A-Z][\w ]+?) Co(?:\.|unty)?\)?$", row["basin"]) or ["", ""])[1]
    return [p.strip() for p in re.split(r"[;/,]| and | to |(?<=[a-z])-(?=[A-Z])", c) if p.strip()]


class Placer:
    """reaches: the whole map's (sid, name, area_km2, in_lake), in metres, each line running downstream. ground(state, places, zone): the
    polygon of a list's counties or towns, of its zone, or (with neither) of the state; None where the map has none of it. gnis: USGS's named
    features (name, kind, state, county, source, geometry); marks: a state's own landmark points (state, water, place, geometry); roads:
    (name, ref, geometry)."""

    def __init__(self, reaches, ground=None, gnis=None, marks=None, roads=None):
        r = self.r = reaches.reset_index(drop=True)
        self.ground = ground or (lambda *a: None)
        self.gnis, self.marks, self.roads = gnis, marks, roads
        g = r.geometry.values
        self.len, n = shapely.length(g), len(r)
        area = pd.to_numeric(r.area_km2, errors="coerce").fillna(0).to_numpy() if "area_km2" in r else np.zeros(n)
        a, b = shapely.get_point(g, 0), shapely.get_point(g, -1)
        down, at = np.full(n, -1), np.zeros(n)                     # the reach each runs into, and how far down it that is
        ta, tl = shapely.STRtree(a), shapely.STRtree(g)
        i, j = ta.query(b, predicate="dwithin", distance=1.0)
        for i_, j_ in zip(i, j):
            if i_ != j_ and (down[i_] < 0 or area[j_] > area[down[i_]]):
                down[i_] = j_
        free = np.where(down < 0)[0]
        i, j = tl.query(b[free], predicate="dwithin", distance=30.0)
        d = shapely.distance(b[free][i], g[j])
        for k in np.argsort(d, kind="stable"):
            i_, j_ = free[i[k]], j[k]
            if i_ != j_ and down[i_] < 0 and down[j_] != i_ and area[j_] >= 0.98 * area[i_]:
                p = shapely.line_locate_point(g[j_], b[i_])
                if p < self.len[j_] - 1:
                    down[i_], at[i_] = j_, p
        self.down, self.up = down, [[] for _ in range(n)]
        for i_, j_ in enumerate(down):
            if j_ >= 0:
                self.up[j_].append(i_)
        self.end = np.full(n, np.nan)                               # metres from each reach's lower end to where its water leaves the map
        todo = list(np.where(down < 0)[0])
        self.end[todo] = 0
        while todo:
            i_ = todo.pop()
            for k in self.up[i_]:
                if np.isnan(self.end[k]):
                    self.end[k] = self.end[i_] + self.len[i_] - at[k]
                    todo.append(k)
        self.end[np.isnan(self.end)] = 0
        self.name = [x if isinstance(x, str) and x.strip() else "" for x in r["name"]] if "name" in r else [""] * n
        self.mid = shapely.line_interpolate_point(g, 0.5, normalized=True)
        self.tree, self.by = tl, {}
        for i_, x in enumerate(self.name):
            if x:
                self.by.setdefault(x, []).append(i_)
        self.keys = {x: water_words(x) for x in self.by}
        self._seen = {}

    def creeks(self, name):
        """The drawn creeks of a name, each the indices of its reaches: one creek is what flows from one reach of the name to the next, through
        a lake or a piece with another name too."""
        if name in self._seen:
            return self._seen[name]
        ws = water_words(name)
        got = [x for x, k in self.keys.items() if k == ws and _same(x, name)]
        if not got and ws:                                          # nearly the same letters; NHD's North Santiam River is the North Fork Santiam River
            got = [x for x, k in self.keys.items() if k and k[0][:2] == ws[0][:2] and _same(x, name)] or \
                [x for x, k in self.keys.items() if "fork" in ws and k == [w for w in ws if w != "fork"] and set(ws) & {"north", "south", "east", "west", "middle"} and "river" in x.lower()]
        idx = sorted(i for x in got for i in self.by[x])
        own, root = set(idx), {i: i for i in idx}
        def top(i):
            while root[i] != i:
                i = root[i]
            return i
        for i in idx:
            j, k = self.down[i], 0
            while j >= 0 and j not in own and k < 60:
                j, k = self.down[j], k + 1
            if j >= 0 and j in own:
                root[top(i)] = top(j)
        out = {}
        for i in idx:
            out.setdefault(top(i), []).append(i)
        self._seen[name] = [np.array(v) for v in sorted(out.values(), key=lambda v: -self.len[v].sum())]
        return self._seen[name]

    def path(self, G):
        """The names of the waters a creek runs into, down to the map's edge."""
        i, out, k = G[np.argmin(self.end[G])], [], 0
        while (i := self.down[i]) >= 0 and k < 5000:
            k += 1
            if self.name[i] and self.name[i] not in out:
                out.append(self.name[i])
        return out

    def above(self, idx, G=()):
        """Every reach that runs into these, not the creek's (G) own further up."""
        out, todo, stop = set(idx), list(idx), set(G) - set(idx)
        while todo:
            for k in self.up[todo.pop()]:
                if k not in out and k not in stop:
                    out.add(k); todo.append(k)
        return out

    def pos(self, G, pt, tol):
        """Metres above the map's foot of the point of a creek nearest a point; None where it is further off than tol."""
        d = shapely.distance(self.r.geometry.values[G], pt)
        k = G[int(np.argmin(d))]
        return self.end[k] + self.len[k] - shapely.line_locate_point(self.r.geometry.values[k], pt) if d.min() <= tol else None

    def landmark(self, G, t, state, own=()):
        """Where on a creek (metres above the foot) a stretch's words put one end; -inf its mouth, inf its source, None not found."""
        t = re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", t)).strip(" .,")
        if re.fullmatch(r"(?i)(?:its |the )?mouth", t):
            return -np.inf
        if re.fullmatch(r"(?i)(?:its |the )?(?:source|headwaters?|origin)", t):
            return np.inf
        if len(own):                                                 # the state's own landmark points of this water's rules
            k, n = _toks(t), set(re.findall(r"\d+", t))
            for x, pl in zip(own.geometry, own.place):
                y = _toks(pl)
                if (k <= y or y <= k and len(y) > 1) and set(re.findall(r"\d+", pl)) == n:
                    if (p := self.pos(G, x, CREEK_NEAR)) is not None:
                        return p
                    g = self.r.geometry.values                        # on this river, but past the map: below its foot or above its head
                    lo, hi = G[int(np.argmin(self.end[G]))], G[int(np.argmax(self.end[G] + self.len[G]))]
                    a, b = shapely.distance(shapely.get_point(g[lo], -1), x), shapely.distance(shapely.get_point(g[hi], 0), x)
                    if min(a, b) <= shapely.distance(g[G], x).min() + 200:
                        return self.end[lo] - 1 if a < b else self.end[hi] + self.len[hi] + 1
        m = re.match(r"(?i)^(?:a (?:point|sign|marker) |(?:odfw )?markers? |posted markers? |approx\w*\.? |about |at )*([\d.,]+|½|¼|¾|one-half|one-quarter|one|two|three|four|five|six)(?: \(\S+\))? ?"
                     r"(ft|feet|foot|yards?|miles?|mi)\b\.? ?(above|below|upstream|downstream)(?: of| from)? (?:the )?(.+)$", t)
        if m:
            p = self.landmark(G, m[4], state, own)
            n = _NUM.get(m[1].lower()) or float(re.sub(r"[^\d.]", "", m[1]).strip(".") or 0)
            return None if p is None or not np.isfinite(p) else p + (1 if m[3].lower() in ("above", "upstream") else -1) * n * _UNIT[m[2].lower()]
        k = _toks(t)
        c = re.sub(r"(?i)^(?:its |the )?(?:confluence|junction|mouth|intersection)(?: point)? (?:with|of|and)? ?(?:the )?", "", t)
        if re.search(RUNNING, c) and not re.search(r"(?i)\b(?:bridge|dam|falls|road|street|campground|trailhead|ladder|hatchery|ramp|park)\b", c):
            if any(_same(c, x) for x in self.path(G)[:1]):
                return -np.inf
            own = set(G)
            for T in self.creeks(_name(c)):
                k_ = T[int(np.argmin(self.end[T]))]
                if self.down[k_] in own:
                    return self.end[k_]
            return None
        if re.search(r"(?i)\bstate (?:line|boundary)\b|\bstateline\b|\bborder$", t):
            area = self.ground(state, (), "")
            if area is None:
                return None
            hit = [i for i in G if area.boundary.distance(self.r.geometry.values[i]) == 0]
            ps = [p for i in hit for x in shapely.get_parts(shapely.intersection(area.boundary, self.r.geometry.values[i])) if (p := self.pos(G, shapely.centroid(x), 5)) is not None]
            return float(np.median(ps)) if ps and max(ps) - min(ps) < 800 else None
        if self.gnis is not None and len(self.gnis):
            q = self.gnis[(self.gnis.state.eq(state) & ~self.gnis.kind.eq("Stream")).to_numpy()]
            q = _pick(q, (_toks(n) == k for n in q["name"]))
            tol = [2500.0 if x in ("Lake", "Reservoir") else 1000.0 if x in ("Park", "Locale") else 400.0 for x in q.kind]
            ps = [p for x, d in zip(q.geometry, tol) if (p := self.pos(G, x, d)) is not None]
            if ps:
                return ps[0] if max(ps) - min(ps) < 800 else None
        return self.crossing(G, t)

    def crossing(self, G, t):
        """Where one road of a stretch's words crosses the creek; None where none does, or where it crosses in places further apart."""
        if self.roads is None or not len(self.roads):
            return None
        refs = {x.lstrip("0") for x in re.findall(_ROAD, t)}
        k = _toks(re.sub(r"(?i)\b(?:bridge|crossing)\b", "", t)) - {"bridge", "crossing"}
        line = shapely.union_all(self.r.geometry.values[G])
        q = self.roads.iloc[self.roads.sindex.query(line, predicate="intersects")]
        if refs:
            q = _pick(q, (bool(refs & {re.sub(r"\D*(\d+\w*).*", r"\1", x).lstrip("0") for x in re.split(r"[;,/]", f"{a or ''}")}) or
                   bool(refs & {x.lstrip("0") for x in re.findall(_ROAD, f"{b or ''}")}) for a, b in zip(q.ref, q["name"])))
        elif len(k) > 1:
            q = _pick(q, (isinstance(n, str) and (_toks(n) == k or "bridge" in t.lower() and _toks(n) - {"road", "street", "drive", "lane"} == k) for n in q["name"]))
        else:
            return None
        ps = [p for x in q.geometry for y in shapely.get_parts(shapely.intersection(x, line)) if (p := self.pos(G, shapely.centroid(y), 5)) is not None]
        return float(np.median(ps)) if ps and max(ps) - min(ps) < 400 else None

    def own_marks(self, row, w):
        """The state's landmark points of this very water, in its zone."""
        if self.marks is None or not len(self.marks):
            return ()
        z = row["zone"].split(" ")[0]
        return _pick(self.marks, (s == row["state"] and (not z or not zz or z == zz) and _same(_name(x), w["names"][0]) for s, x, zz in zip(self.marks.state, self.marks.water, self.marks.zone)))

    def find(self, row):
        """(the drawn creeks a listed water can be, whether that is sure, why not). The county, zone or basin the list gives rules out the
        others of its name; the state's landmark points and the basin's river say which one it is."""
        w = parse_water(row["water"])
        got = next((c for n in w["names"] if (c := self.creeks(n))), [])
        if not got:
            return [], False, "no creek of that name drawn"
        places = _places(row)
        area = self.ground(row["state"], places, row["zone"])
        if area is None:
            return [], False, "its place is outside the map"
        shapely.prepare(area)
        inside = [G for G in got if shapely.contains(area, self.mid[G]).any()]
        if not inside:
            return [], False, "a creek of that name elsewhere, not the listed one"
        m = self.own_marks(row, w)
        if len(m):
            d = [min(shapely.distance(self.r.geometry.values[G], p).min() for p in m.geometry) for G in inside]
            if min(d) > 3000:
                return [], False, "a creek of that name elsewhere, not the listed one"
            if near := [G for G, x in zip(inside, d) if x <= CREEK_NEAR]:
                inside = near
                if len(near) == 1:
                    return near, True, ""
        if w["basin"] and not re.search(r"(?i)\bCo(?:\.|unty)?\)?$", w["basin"]):
            b = _name(w["basin"])
            flows = [G for G in inside if any(_same(b, x) or set(water_words(b)) <= set(water_words(x)) for x in self.path(G)) and water_words(b)]
            if flows:
                return flows, len(flows) == 1, ""
            if self.creeks(b) or self.creeks(b + " River"):       # the basin's river is on the map and none of them runs into it
                return [], False, f"a creek of that name, not in the basin of the {b}"
            if self.gnis is not None and len(self.gnis):
                q = self.gnis[(self.gnis.state.eq(row["state"]) & ~self.gnis.kind.eq("Stream")).to_numpy()]
                q = _pick(q, (_toks(n) == _toks(b) for n in q["name"]))
                if len(q):
                    near = [G for G in inside if min(shapely.distance(self.r.geometry.values[G], p).min() for p in q.geometry) <= 10_000]
                    if not near:
                        return [], False, f"a creek of that name, not near {b}"
                    return near, len(near) == 1, ""
        # is there another creek of the name in the place, off the map?
        off = 0
        if self.gnis is not None and len(self.gnis):
            q = self.gnis[(self.gnis.state.eq(row["state"]) & self.gnis.kind.eq("Stream")).to_numpy()]
            q = _pick(q, (n[:2] == w["names"][0][:2] and _same(n, w["names"][0]) for n in q["name"]))
            cs = {p.lower() for p in (places or ID_REGION.get(row["zone"], ()))}
            q = _pick(q, (c.lower() in cs for c in q.county) if cs and row["state"] != "CT" else (area.covers(x) for x in q.geometry))
            every = np.concatenate(got)
            off = sum(shapely.distance(self.r.geometry.values[every], x).min() > 1500 for x in q.source)
        return inside, len(inside) == 1 and off == 0, "" if len(inside) == 1 and off == 0 else f"{len(inside) + off} creeks of that name there"

    def place(self, row):
        """[(the reaches, how)], why: how is "here" (the rule is this reach's), "trib" (of a water whose tributaries it names), "stretch" (somewhere
        on this creek) or "name" (a creek of this name)."""
        r, geom = self.r, row["geometry"]
        w = parse_water(row["water"])
        words = " ".join(x for x in (w["stretch"], row["stretch"]) if x)
        tribs = w["tribs"] or bool(re.search(_TRIBS, words)) and not re.search(r"(?i)(?:excluding|except|not including) (?:all |its )?tributar", words)
        out = lambda idx, how: [(sorted(int(i) for i in idx), how)] if len(idx) else []
        if geom is not None:
            near = np.sort(self.tree.query(geom, predicate="dwithin", distance=ON_LINE))
            if not len(near):
                return [], "outside the map or on no drawn creek"
            if row.get("area"):
                share = shapely.length(shapely.intersection(r.geometry.values[near], geom)) / np.maximum(self.len[near], 1)
                m = re.search(r"(?i)\b(?:except|excluding)\b(?: for)?(?: the)? (.*)", f"{row['water']} {row['stretch']}")
                but = [x for x in re.split(r"[;,]| and ", re.sub(r"(?i)\band their tributaries\b", "", m[1])) if re.search(r"[A-Z]", x)] if m else []
                keep = [i for i, s in zip(near, share) if s >= 0.5 and not any(_same(self.name[i], x) for x in but)]
                if m and re.search(r"(?i)and their tributaries", m[1]):
                    keep = sorted(set(keep) - self.above([i for x in but for G in self.creeks(_name(x)) for i in G if i in set(near)]))
                return out(keep, "here"), "" if keep else "on no drawn creek"
            zone = shapely.buffer(geom, ON_LINE)
            share = shapely.length(shapely.intersection(r.geometry.values[near], zone)) / np.maximum(self.len[near], 1)
            n = _name(row["water"])
            own = np.array([not self.name[i] or not n or any(_same(self.name[i], x) for x in w["names"]) or water_words(self.name[i]) == water_words(n.split(" from ")[0].split(",")[0]) for i in near])
            tight = shapely.length(shapely.intersection(r.geometry.values[near], shapely.buffer(geom, 35))) / np.maximum(self.len[near], 1)
            hit = (share >= 0.5) & own | (tight >= 0.8)
            if hit.any():
                return out(near[hit], "stretch" if row["loose"] else "here"), ""
            some = near[own & (share * self.len[near] >= 25) & np.array([bool(self.name[i]) for i in near])]
            return out(some, "stretch"), "" if len(some) else "on no drawn creek"
        if row.get("area"):
            return [], "its area could not be read"
        got, sure, why = self.find(row)
        if not got:
            return [], why
        area = self.ground(row["state"], _places(row), row["zone"])
        got = [G[shapely.contains(area, self.mid[G])] for G in got]
        if not sure:
            return out(np.concatenate(got), "name"), why
        G = got[0]
        m = re.match(r"^((?:[A-Z][\w'’.]*\s+){0,4}(?:Fork|River|Creek))\b(?: and [Tt]ributaries)?\s*(.*)$", words)       # "Oak Grove Fork and tributaries between ...": a branch
        if m and not any(_same(m[1], x) for x in w["names"]) and re.search(r"(?i)\btributar", words[:len(m[1]) + 18]):
            sub = next((H for x in (m[1], f"{m[1]} {w['names'][0]}") for H in self.creeks(x) if set(H) <= self.above(G)), None)
            if sub is not None:
                G, words = sub, m[2]
            elif not set(water_words(m[1])) <= set(water_words(w["names"][0])):
                return [], f"{m[1]} is not drawn"
            else:
                words = m[2]
        ends = _ends(words)
        if w["only"] or re.fullmatch(r"(?i)(?:all )?tributaries\W*", row["stretch"]):
            but = re.findall(r"(?:exception of|except(?: for)?) ([A-Z][\w' ]*?(?:Creek|Cr|River|Fork|Brook))\b", row["rule"])
            but = self.above([i for x in but for H in self.creeks(re.sub(r"\bCr$", "Creek", x)) for i in H if i in self.above(G)])
            return out(self.above(G) - set(G) - but, "trib"), ""
        own = self.own_marks(row, w)
        idx = None
        if ends == "all":
            idx = G
        elif ends:
            a, b = (np.inf if e == "source" else self.landmark(G, e, row["state"], own) for e in ends)
            if a is not None and b is not None and a != b:
                lo, hi = sorted((a, b))
                inside = np.clip(np.minimum(self.end[G] + self.len[G], hi) - np.maximum(self.end[G], lo), 0, None)
                idx = G[inside >= 0.5 * self.len[G]]
                if not len(idx):                                  # shorter than a reach: that reach has it somewhere
                    return out(G[inside > 0], "stretch"), "" if (inside > 0).any() else "its stretch is outside the map"
        if idx is None:
            return out(G, "stretch"), "its stretch could not be placed"
        return out(idx, "here") + (out(self.above(idx, G) - set(idx), "trib") if tribs else []), ""


# ---- what a reach's card says ----
RULE_COLS = ["fishing_rule", "rule_closed", "rule_year", "rule_book", "rule_link"]
_LEVEL = {"here": 0, "stretch": 1, "name": 1, "trib": 2}


def says(row, how):
    """(the closing words, what they close, the rule's other words) of one rule on one reach."""
    kind, cs = closure(row["rule"]) if "shut" not in row else ((SEASON, []) if row["shut"] else ("", []))
    w = parse_water(row["water"])
    name = w["names"][0]
    at = re.sub(r"\s*\*$", "", " ".join(x for x in (w["stretch"], row["stretch"]) if x))
    at = "" if _ends(at) == "all" else at
    at = f" ({at[:120].rstrip() + ('...' if len(at) > 120 else '')})" if at else ""
    other = row.get("plain") or plain(row["rule"])
    shut = ""
    if kind and not row.get("shut"):
        when = _when(cs[0])
        c = re.sub(r"(?i)^closed(?: to (?:all )?fishing)?[ :,–-]*", "", cs[0]).strip()
        what = "closed to all fishing all year" if kind == ALL else f"closed to all fishing {when}" if kind == SEASON and when else f"closed to fishing: {cs[0]}" if kind == SEASON else f"closed to fishing: {c}"
        shut = {"here": what[:1].upper() + what[1:] if kind != PART else f"Part of this creek is {what}", "trib": f"{what[:1].upper()}{what[1:]}, as a tributary of {_the(name)}",
                "stretch": f"Part of this creek is {what}{at}: read the rule", "name": f"A creek of this name{_which(row, w)} is {what}: read the rule"}[how]
        if how == "trib" and kind == PART:                     # a closed place on the river itself
            shut, kind = "", ""
        more = [c_ for c_ in cs[1:] if c_ != cs[0]]
        if more and how == "here":
            shut += ". Also: " + "; ".join(c_[:1].lower() + c_[1:] for c_ in more[:2])
    if row.get("shut"):
        kind = SEASON
    if other:
        other = {"here": f"Special rule: {other}", "trib": f"Rule of {_the(name)} and its tributaries: {other}", "stretch": f"A stretch of this creek has its own rule{at}: {other}",
                 "name": f"A creek of this name{_which(row, w)} has its own rule: {other}"}[how]
    return shut, (PART if kind and how in ("stretch", "name") else kind), other


_the = lambda n: f"the {n}" if re.search(r"(?i)\b(?:river|fork|branch)$|river, ", n) else n
def _which(row, w):
    x = w["basin"] or row["county"] or row["zone"]
    return f" ({x})" if x else ""


def table(placer, rules, most=430):
    """The card's columns (RULE_COLS) by sid, and the rules with where each was placed (how, n, mi, why). On a reach its own rule counts before one of
    the river it runs into, that before an area's or a class of water's; a closure is said first."""
    hits, r = {}, placer.r
    for k, row in enumerate(rules):
        got, why = placer.place(row)
        row["why"], row["how"] = why, "+".join(h for _, h in got)
        row["n"], row["mi"] = sum(len(i) for i, _ in got), float(sum(placer.len[i].sum() for i, _ in got)) / 1609.344
        row["at"] = got
        for idx, how in got:
            lvl = _LEVEL[how] + (3 if row.get("area") else 4 if row["src"] == "class" else 0)
            said = says(row, how)
            for i in idx:
                hits.setdefault(i, []).append((lvl, k, how, said))
    out = {}
    for i, h in hits.items():
        sure = [x for x in h if x[2] in ("here", "trib")]
        best = min((x[0] for x in sure), default=None)
        h = [x for x in sure if x[0] == best] + [x for x in h if x[2] in ("stretch", "name")]
        zone = {_name(rules[x[1]]["water"]) for x in h if x[2] != "stretch" and re.search(r"(?i)\bzone regulations apply", rules[x[1]]["rule"])}
        h = [x for x in h if not (rules[x[1]]["stretch"].startswith("The following apply") and _name(rules[x[1]]["water"]) in zone)] or h
        shut = sorted({(_RANK[x[3][1]], x[3][1], x[3][0], x[1]) for x in h if x[3][1]}, key=lambda x: (x[0], x[3]))
        first = [x[2] for x in shut if x[2]]
        rest = [x[3][2] for x in sorted(h, key=lambda x: (x[2] in ("stretch", "name"), x[0], x[1])) if x[3][2]]
        if shut and shut[0][1] == ALL:
            rest = []                                          # closed all year: nothing else matters there
        parts = list(dict.fromkeys(first[:3] + rest))
        text, n = "", 0
        for p in parts:
            if text and len(text) + len(p) > most:
                break
            text, n = text + (". " if text else "") + p, n + 1
        if n < len(parts):
            text += f". {len(parts) - n} more rules on this creek" if len(parts) - n > 1 else ". One more rule on this creek"
        top = rules[shut[0][3] if shut else min(h, key=lambda x: (x[2] in ("stretch", "name"), x[0], x[1]))[1]]
        out[r.sid[i]] = (text, shut[0][1] if shut else None, top["year"], top["book"], top["link"])
    return pd.DataFrame([(k, *v) for k, v in out.items()], columns=["sid", *RULE_COLS])


CHECK = ["state", "rules", "placed", "closed", "closed_drawn", "closed_shown", "missed", "closed_mi", "season_mi", "part_mi", "rule_mi", "ok", "why"]
def check(placer, rules, tab, states, gone=()):
    """A row a state for the publish gate: every listed water closed all year that has a creek of its name (in its state) or a line on the map must
    be said to be closed on a card there, unless the list itself says it is another creek. A state whose rules could not be read, or that has
    none here with no reason given, is out of range too."""
    r = placer.r
    says_ = tab.set_index("sid")
    text = r.sid.map(says_.fishing_rule).fillna("")
    shut = r.sid.map(says_.rule_closed)
    st = placer.state_of(states) if hasattr(placer, "state_of") else None
    out = []
    for s in sorted(states):
        mine = [x for x in rules if x["state"] == s]
        closed = [x for x in mine if closure(x["rule"])[0] == ALL and "shut" not in x]
        drawn, shown, missed = 0, 0, []
        for x in closed:
            if x["geometry"] is not None:
                near = placer.tree.query(x["geometry"], predicate="dwithin", distance=ON_LINE)
                along = shapely.length(shapely.intersection(r.geometry.values[near], shapely.buffer(x["geometry"], ON_LINE)))
                on = [i for i, a in zip(near, along) if a >= 25 and (not placer.name[i] or a >= 0.5 * placer.len[i])]
            else:
                on = [i for n in parse_water(x["water"])["names"] for G in placer.creeks(n) for i in G]
                if re.match(r"a creek of that name|its place is outside", x.get("why", "")):
                    on = []
            if not on:
                continue
            drawn += 1
            if any(re.search(r"(?i)closed", text[i]) for i in on):
                shown += 1
            else:
                missed.append(x["water"] + (f" ({x['stretch'][:40]})" if x["stretch"] else ""))
        here = (st == s) if st is not None else np.ones(len(r), bool)
        mi = lambda k: round(float(placer.len[here & shut.eq(k).to_numpy()].sum()) / 1609.344, 1)
        why = [f"not read: {w}" for q, w in gone if q == s]
        if missed:
            why.append(f"{len(missed)} of {drawn} closed waters on drawn creeks do not say so: {', '.join(missed[:6])}")
        if not mine and s not in NO_LIST and not why:
            why.append("no rule list for this state (fishrules.NO_LIST gives a reason where there is none)")
        out.append(dict(state=s, rules=len(mine), placed=sum(x.get("n", 0) > 0 for x in mine), closed=len(closed), closed_drawn=drawn, closed_shown=shown,
                        missed="; ".join(missed), closed_mi=mi(ALL), season_mi=mi(SEASON), part_mi=mi(PART), rule_mi=round(float(placer.len[here & text.ne("").to_numpy()].sum()) / 1609.344, 1),
                        ok=not why, why="; ".join(why) or (NO_LIST.get(s, "") if not mine else "")))
    return pd.DataFrame(out, columns=CHECK)


def placer(T, reaches, states):
    """The Placer of a build: its counties, towns and zones (troutdata's census outlines, ODFW's zones), USGS names, ODFW's landmark points
    (or_points.csv) and the area's roads."""
    from config import CRS, NATIONAL, SHARED
    fips = {**{v: k for k, v in T._STATE_ABBR.items()}, "DE": "10", "RI": "44"}
    @functools.lru_cache(maxsize=None)
    def ground(state, places, zone):
        if state not in fips:
            return None
        if places:
            return T._place_area(places if state in ("CT", "RI", "MA", "VT") else (), places, fips[state])
        if state == "OR" and zone:
            g = T.fetch("or_angling_zones", "https://nrimp.dfw.state.or.us/arcgis/rest/services/ODFW_Regs/AnglingZones/MapServer/0", fields="Zone")
            g = g[g.Zone.fillna("").str.contains(zone.split(" Zone")[0], case=False)] if len(g) else g
            return g.buffer(300).union_all() if len(g) else None
        if state == "ID" and zone in ID_REGION:
            return T._place_area((), ID_REGION[zone], fips[state])
        if state == "ID" and zone:
            return None
        p = T._places(fips[state])
        p = p[p.kind.eq("county")]
        return p.union_all() if len(p) else None
    names = []
    for st in states:
        f = sorted(glob.glob(f"{NATIONAL}/gnis/{st}_Features_*.txt"))
        if f:
            q = pd.read_csv(f[-1], sep="|", dtype=str, encoding="utf-8-sig", usecols=["FEATURE_NAME", "FEATURE_CLASS", "COUNTY_NAME", "PRIM_LAT_DEC", "PRIM_LONG_DEC", "SOURCE_LAT_DEC", "SOURCE_LONG_DEC"])
            q = q[q.FEATURE_CLASS.isin(["Stream", "Falls", "Dam", "Bridge", "Lake", "Reservoir", "Park", "Locale", "Rapids", "Populated Place"]) & q.COUNTY_NAME.notna()]
            xy = q[["PRIM_LONG_DEC", "PRIM_LAT_DEC", "SOURCE_LONG_DEC", "SOURCE_LAT_DEC"]].astype(float).to_numpy()
            xy[:, 2:] = np.where(np.isfinite(xy[:, 2:]) & (xy[:, 2:] != 0), xy[:, 2:], xy[:, :2])
            pt = lambda k: gpd.GeoSeries(gpd.points_from_xy(xy[:, k], xy[:, k + 1]), crs=4326).to_crs(CRS).values
            a, b = pt(0), pt(2)
            names.append(gpd.GeoDataFrame(dict(state=st, name=q.FEATURE_NAME.values, kind=q.FEATURE_CLASS.values, county=q.COUNTY_NAME.values, source=[shapely.LineString([u, v]) for u, v in zip(a, b)]), geometry=a, crs=CRS))
    pts = _seed("or_points")
    marks = gpd.GeoDataFrame(dict(state="OR", zone=pts.zone, water=pts.water, place=pts.place), geometry=gpd.points_from_xy(pts.lon.astype(float), pts.lat.astype(float)), crs=4326).to_crs(CRS)
    roads = None
    for f in (f"{SHARED}/access_roads.gpkg",):
        if os.path.exists(f):
            roads = gpd.read_file(f, columns=["name", "ref"], where="name IS NOT NULL OR ref IS NOT NULL").to_crs(CRS)
    p = Placer(reaches.to_crs(CRS), lambda st, pl, z: ground(st, tuple(pl), z), pd.concat(names, ignore_index=True) if names else None, marks if "OR" in states else None, roads)
    def state_of(sts):
        out = np.full(len(p.r), "", object)
        for st in sts:
            a = ground(st, (), "")
            if a is not None:
                shapely.prepare(a)
                out[(out == "") & shapely.contains(a, p.mid)] = st
        return out
    p.state_of = state_of
    return p
