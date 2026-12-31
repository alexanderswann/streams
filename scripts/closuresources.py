"""Road, trail and area closures of agencies whose lists are web pages, notices or a map's own file rather than an
ArcGIS layer (2026-12-30): what 07_road_closures.py's feeds and closuretable.py's layers don't have.

    rows(states, bbox, now)  -> [row], every closure in force (or starting within a week) of the sources on a map
    place(row, roads, places=None, more=None) -> its geometry along the roads, or None where it can't be told
    areas(states, bbox, now) -> [area], closures the agency draws as areas (closuretable.AREAS' kind: an area holds
                                open roads too, so it is never cut from the roads)

A row is a dict: source (the agency's short name; also the name netfetch's asof() knows its copy by), url (the page a
person can open), road, severity ("full closure", "lane / one-way", "trail closure"), reason (the agency's words, 300
characters at most), start, end (datetimes or None), gate (""), and where it is: `line` (EPSG:4326, the source's own),
or `name` with `frm` / `to` (cross roads or places; None where the notice gives none) and `within` (a polygon) or
`near` (lon, lat, miles). Besides the asked keys:
    also    other names the notice gives the same road ("Forest Service Road 18", "Highway 89")
    ends    ((lon, lat), (lon, lat)): the two ends, where the source gives points
    side    "east" ...: the closed part lies that way from `frm` ("Highway 180 east of Hume Lake Road")
    at      True: closed at `frm` only ("at the intersection with Geisler Run Road"): placed as a point
    beyond  True: closed past `frm`
    spot    "bridge": only a bridge of the road is closed, and the notice doesn't say where on it
    whole   True: the source calls the whole road closed; frm / to only narrow it where they can be found
    part    True: "a portion of" the road, and the notice doesn't say which so that it can be found: not placed. With a
            `line` (the Air Line Trail: "sections ... at times") the line is the whole trail the notice is about: show
            it, never as all of it closed
    days    "weekdays": closed on those only ("closed during the week, from Monday through Friday"); else None
    path    the whole road's own line (EPSG:4326) from the agency that keeps it, for a name the map's roads don't have

What the readers hold to:
  - only a sentence that says a road IS closed (or will be, from a day it gives) closes it. "May be closed", "subject
    to closure", "typically closes", "closed to ATVs / snowmobiles / firewood cutting", "was closed" close nothing.
  - an open road on the same page is no row, and no row is no statement that a road is open.
  - dates and reasons are the notice's own. A closure past its end is left out, as is one that lasts hours (a crash, a
    day's weather, daytime or night work).
  - the end a park's file carries for a closure "for the season" can be a stand-in (Tioga Road: December 31 of the next
    year, "usually reopen in late May or June"): an end past the coming mid-July gives way to the month the words name.
  - a page that no longer looks as it did raises Changed: the source is left out with a NOTE, never "nothing closed".
  - a road is looked for by name only on the agency's own land or county (data/outlines/closure_homes.geojson), and a
    closure whose ends the notice names but that can't be found isn't drawn along the whole road.
Every request goes through netfetch.py, one a source, with a pause between two of one host; the kept copy serves when a
page can't be read. The outlines come from the agencies' own layers (each names its source, `of`)."""
import datetime as dt, html, io, json, os, re, time
from html.parser import HTMLParser
import numpy as np, pandas as pd, shapely
from shapely.geometry import box, shape, LineString, Point
import netfetch

UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
PAUSE = 3.0                    # s between two requests to one host
AHEAD = dt.timedelta(days=7)   # 07's LOOKAHEAD: a closure that starts within a week is told too
HOURS = dt.timedelta(days=2)   # a closure shorter than this is over before a weekly map is read (roadclosures.passing)
HOMES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "outlines", "closure_homes.geojson")


class Changed(ValueError):
    """The page isn't laid out as it was when its reader was written."""


# ---------------------------------------------------------------- reading
_last = {}


def _fetch(url, what, ok, js=False, params=None, fresh=False):
    """A page's text (or its JSON), or its last good copy. ok(text or JSON): is it the whole page? fresh: ask past the
    host's own store of copies (nps.gov's gave one park's alerts of Dec 15, 23 and 25 within an hour on Dec 30, and called
    a closed Skyline Drive open): one new address an hour; the kept copy's name doesn't have it."""
    def get():
        host = url.split("/")[2]
        left = _last.get(host, 0) + PAUSE - time.time()
        if left > 0 and os.environ.get("NET_FAIL", "") != "1":
            time.sleep(left)
        try:
            r = netfetch.fetch("GET", url, tries=2, pause=10, headers=UA, timeout=60, params=dict(params or {}, _=f"{dt.datetime.now():%Y%m%d%H}") if fresh else params,
                               ok=lambda r: r.ok and ok(r.json() if js else r.text))
        finally:
            _last[host] = time.time()
        return r.json() if js else r.text
    return netfetch.last_good(f"closures-{netfetch.key(url, params)}", get, what)


def page(url, what):
    return _fetch(url, what, lambda t: "</html>" in t[-3000:].lower(), fresh="nps.gov/" in url)


def data(url, what, need, params=None):
    """JSON: need is a key the answer holds, or list."""
    return _fetch(url, what, lambda j: isinstance(j, list) if need is list else isinstance(j, dict) and need in j, js=True, params=params,
                  fresh="www.nps.gov/" in url)


_BLOCK = {"p", "li", "tr", "div", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "table", "ul", "ol", "section", "article", "option", "dt", "dd"}


class _Page(HTMLParser):
    """A page as blocks of text, [(tag, text)], and tables, [[[cell]]]. (By a parser, not by regular expressions: some
    pages carry whole notices, tags and all, inside an attribute.)"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.tables, self._buf, self._tag, self._skip, self._open = [], [], [], ["p"], 0, []

    def _end(self):
        t = squeeze("".join(self._buf))
        self._buf = []
        if t:
            self.blocks.append((self._tag[-1], t))

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "br":
            self._buf.append(" \n ")
            if self._open and self._open[-1] and self._open[-1][-1]:
                self._open[-1][-1][-1] += " \n "
        if tag in _BLOCK:
            self._end()
            self._tag.append(tag)
            if tag not in ("table", "tr", "td", "th") and self._open and self._open[-1] and self._open[-1][-1]:
                self._open[-1][-1][-1] += " \n "
        if tag == "table":
            self._open.append([])
        elif tag == "tr" and self._open:
            self._open[-1].append([])
        elif tag in ("td", "th") and self._open:
            if not self._open[-1]:
                self._open[-1].append([])
            self._open[-1][-1].append("")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
        if tag in _BLOCK:
            self._end()
            if tag in self._tag[1:]:
                while self._tag.pop() != tag:
                    pass
            if self._open and self._open[-1] and self._open[-1][-1]:
                self._open[-1][-1][-1] += " \n "
        if tag == "table" and self._open:
            self.tables.append([r for r in self._open.pop() if r])

    def handle_data(self, d):
        if self._skip:
            return
        self._buf.append(d)
        if self._open and self._open[-1] and self._open[-1][-1]:
            self._open[-1][-1][-1] += d


def squeeze(t):
    return " ".join(re.sub(r"[\u200b\u200c\u200d\ufeff\u00a0]", " ", str(t or "")).split())


def parse(text):
    p = _Page()
    p.feed(text)
    p.close()
    p._end()
    return p


def lines(cell):
    """A table cell's lines."""
    return [x for x in (squeeze(l) for l in cell.split("\n")) if x]


# ---------------------------------------------------------------- dates
_MON = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_M = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?"
_DAY = r"(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\.?,?\s+)?"
_WHEN = rf"{_DAY}(?:(?:the\s+)?(end of|early|mid|late|beginning of)[\s-]*)?{_M}(?:\s+of)?(?:\s*(\d{{1,2}})(?:st|nd|rd|th)?(?![\d/]))?(?:,?\s*(?:of\s+)?(20\d\d))?"
_NUM = r"(\d{1,2})/(\d{1,2})/(20\d\d|\d\d)(?!\d)"
SEASON = re.compile(r"(?i)\bwinters?\b|\bseason(?:al(?:ly)?)?\b|\bsnow\w*\b|\bice\b|\bicy\b|\bmuddy\b|\bmud season\b|\bannual(?:ly)?\b")


def _day(part, mon, day, year, last):
    m = _MON.index(mon[:3].lower()) + 1
    end = (dt.date(2001, m % 12 + 1, 1) - dt.timedelta(days=1)).day
    d = min(int(day), end) if day else {"early": 5, "mid": 15, "late": 25, "beginning of": 1}.get((part or "").lower(), end if last else 1)
    t = dt.datetime(int(year) if year else 2001, m, max(d, 1))
    return t.replace(hour=23, minute=59) if last else t


def _year(t, about, after):
    """A day given without its year: the one nearest `about`, or (after) the first from two months before it on."""
    c = [t.replace(year=about.year + k) for k in (-1, 0, 1, 2)]
    return min(x for x in c if x >= about - dt.timedelta(days=60)) if after else min(c, key=lambda x: abs(x - about))


def _num(m, last):
    try:
        t = dt.datetime(int(m[2]) + (2000 if int(m[2]) < 100 else 0), int(m[0]), int(m[1]))
    except ValueError:
        return None
    return t.replace(hour=23, minute=59) if last else t


def said_dates(text, posted):
    """(start, end) a notice's own words give; None for what they don't. posted: the day it was written (years left out
    are taken from it)."""
    t = squeeze(text)
    start = end = None
    rng = re.search(rf"(?i)\bfrom\s+{_WHEN}\s*(?:-|–|—|to|through|thru|until)\s*{_WHEN}", t) or re.search(rf"(?i)(?<![\w-]){_WHEN}\s*(?:-|–|—|to|through|thru)\s*{_WHEN}", t)
    if rng:
        g = rng.groups()
        end = _day(*g[4:8], last=True)
        end = end if g[7] else _year(end, posted, True)
        start = _day(*g[:4], last=False)
        start = start if g[3] else max((start.replace(year=end.year - k) for k in (0, 1) if start.replace(year=end.year - k) < end), default=None)
    m = re.search(rf"(?i)\b(?:effective|beginning|begins?|starting|starts?|since|as of|from|closed on|close on|closing on|will be closed .{{0,60}}? on|will close .{{0,60}}? on)\s+(?:on\s+)?(?:{_NUM}|{_WHEN})", t)
    if start is None and m:
        g = m.groups()
        start = _num(g[:3], False) if g[0] else _day(*g[3:7], last=False) if (g[5] or g[6]) else None
        if start is not None and not g[0] and not g[6]:
            start = _year(start, posted, False)
    if end is None:
        for pat in (rf"(?i)\b(?:through|thru|until|till|to reopen(?: in| on)?|reopen(?:s|ing)?(?: again)?(?: in| on)?)\s+(?:(?:{_NUM})|{_WHEN})",
                    rf"(?i)\b(?:estimated|expected|projected|anticipated)\b[^.]{{0,30}}?\b(?:completion|reopening|end)\b[^.]{{0,20}}?\s(?:(?:{_NUM})|{_WHEN})"):
            m = re.search(pat, t)
            if m:
                g = m.groups()
                end = _num(g[:3], True) if g[0] else _day(*g[3:7], last=True)
                if end is not None and not g[0] and not g[6]:
                    end = _year(end, start or posted, True)
                # "in late May or June": the later of the two
                o = re.match(rf"(?i)\s*or\s+{_WHEN}", t[m.end():])
                if o and end is not None and not g[0]:
                    e2 = _day(*o.groups(), last=True)
                    end = max(end, e2 if o.group(4) else _year(e2, start or posted, True))
                break
    if start is not None and end is not None and end < start:
        end = None
    return start, end


def seasonal_end(words, end, now):
    """A seasonal closure's end: one past the coming mid-July is a file's stand-in, and the month its words name for
    the reopening is told instead (None where they name none)."""
    july = dt.datetime(now.year + (now > dt.datetime(now.year, 7, 15)), 7, 15)
    if end is not None and end >= july and SEASON.search(words):
        w = said_dates(words, now)[1]
        return w if w is not None and w < july else None
    return end


# ---------------------------------------------------------------- what a sentence closes
_PART = r"(?:(?:a|the|some|these|several)\s+)?(?:(?:\w+\s+)?(?:portions?|sections?|parts?|segments?|stretch(?:es)?)|(?:first|last|upper|lower)[\w\s‑-]{0,20}?(?:mile|half)s?) of (?:the )?"
_TYPE = {"rd": "road", "dr": "drive", "hwy": "highway", "pkwy": "parkway", "ln": "lane", "ave": "avenue", "st": "street", "blvd": "boulevard", "rte": "route"}
_ONE = r"(?:Road|Rd|Drive|Dr|Highway|Hwy|Parkway|Pkwy|Lane|Ln|Avenue|Ave|Street|St|Boulevard|Blvd|Loop|Motorway|Trail|Byway|Grade)"
_MANY = r"(Roads|Rds|Drives|Highways|Trails|Lanes|Streets|Avenues)"
_W = r"(?:[A-Z][\w'’]*(?:[-‑][A-Za-z]\w*)*|(?:Mt|St|Ft|Jr|Dr)\.)"
_NAME = rf"{_W}(?:\s+(?:(?:of|the|la|de|and the)\s+)?(?:{_W}|\d+\w*))*?"
_FULL = re.compile(rf"\b({_NAME}\s+{_ONE}(?:(?:\s+{_W}){{0,2}}\s+Trail)?)\b\.?(?!\s+(?:{_ONE}|Trailhead|Campground|Picnic|Parking)\b)")
_LIST = re.compile(rf"\b({_NAME}(?:\s*,\s*{_NAME})*\s*,?\s+and\s+{_NAME})\s+{_MANY}\b")
_NUMBERED = re.compile(r"\b(Forest Service Road|Forest Road|FS Road|FSR|FR|NFSR|State Route|State Highway|Highway|Hwy|Route|Rte|County Road|CR|SR|US|OR|CA)[\s#-]*(\d+\w*)\b")
_ROADS_N = re.compile(r"\bRoads? ((?:\d+\w+)(?:\s*(?:,|and|&)\s*\d+\w+)*)\b")
_NOT = re.compile(r"(?i)\b(?:may|might|could|can|would|should) (?:\w+ )?(?:close\b|(?:be|remain) (?:\w+ )?clos\w+)|\bsubject to\b|\b(?:typically|usually|normally|often|sometimes|occasionally|periodically|frequently|intermittent\w*|at various times)\b[^.;]*\bclos|"
                  r"\b(?:when|whenever|if|once|unless|in case)\b[^,;]*\bclos|\b(?:was|were) (?:\w+ )?closed\b|\bnot closed\b|\bno longer closed\b|\bclosed (?:\w+ )?to (?:\w+ )?(?:atvs?|snowmobil\w*|ohvs?|utvs?|horses?|stock|equestrian\w*|bic?yc\w*|bikes?|commercial|trucks?|"
                  r"trailers?|rvs?|firewood|fuelwood|hunting|hunters?|camping|fishing|boating|dogs|drones|overnight|oversized?)\b|\b(?:clos\w+) (?:for|to) (?:firewood|camping|hunting)\b")
_SHUT = re.compile(r"(?i)\b(?:is|are|be|been|remains?|stays?|being)\s+(?:(?:now|currently|temporarily|indefinitely|also|still|fully|completely|all|both|again|officially)\s+)*(?:gated and locked\b|closed\b|closing\b)|\bwill\s+(?:\w+\s+)?close\b|\bhas closed\b|\bhave closed\b")
_HEAD = re.compile(r"(?i)\b(?:temporary |indefinite |seasonal |winter |full )*(?:closed|closure)\b")
_ABBR = re.compile(r"\b(Rd|Dr|St|Mt|Ft|Hwy|Rte|Ave|Blvd|Ln|Pkwy|Jr|Sr|No|approx|vs|a\.m|p\.m|U\.S|[A-Z]\.[A-Z]|" + "|".join(m.title() for m in _MON) + r"|Sept)\.(?=\s)")


def sentences(text):
    t = _ABBR.sub(lambda m: m.group(1) + "\u2024", squeeze(text))     # (a dot that ends no sentence)
    return [s.replace("\u2024", ".").strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“(*])|(?<=[.!?:;])\s*\n", t) if s.strip()]


_LIM = r"(?:the\s+)?(?:intersection|junction)\s+(?:of|with)\s+|the\s+"
_STOP = r"(?=\s*(?:,|;|\.(?:\s|$)|\(|\)|–|—| - |\s(?:is|are|will|has|have|remains?|was|were|due|for|in|on|until|through|beginning|starting|while|and\s+(?:is|will)|to\s+(?:all|the public|vehic|traffic))\b|$))"
_PLACE = r"((?:[A-Z0-9][\w'’.‑-]*|of|the|and|at|half|mile)(?:\s+(?:[A-Z0-9][\w'’.‑-]*|of|the|half|mile|trailhead|gate|boundary|bridge|lot|parking|entrance))*)"
_DATEWORD = re.compile(rf"(?i)^(?:{_M}|(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{{1,2}}(?::\d\d)?\s*(?:a|p)\.?m|\d{{1,2}}/\d|approximately|noon|now|spring|summer|fall|winter)")


def limits(text):
    """What a sentence says of where the closed part lies, as keys of a row, and the sentence without those words."""
    out = {}
    def put(m, **kw):
        nonlocal text
        kw = {k: (re.sub(r"(?i)^(?:the\s+)?(?:(?:intersection|junction)\s+(?:of|with)\s+)?(?:the\s+)?", "", v).strip(" .") if isinstance(v, str) else v) for k, v in kw.items()}
        if any(isinstance(v, str) and (not v or _DATEWORD.match(v)) for v in kw.values()):
            return False
        out.update(kw)
        text = text[:m.start()] + " " + text[m.end():]
        return True
    by = rf"(?:\s+(?:in|near|at|inside|outside) (?:the )?{_PLACE[1:-1].replace('(?:', '(?:', 1)})?"       # "Giant Forest in Sequoia National Park"
    m = re.search(rf"\b(?i:from|between)\s+((?i:{_LIM})?){_PLACE}{by}\s*(?:\([^)]*\)\s*)?(?i:to|and|through)\s+((?i:{_LIM})?){_PLACE}{by}{_STOP}", text)
    if m and put(m, frm=m.group(2), to=m.group(4)):
        return out, text
    m = re.search(rf"\b(north|south|east|west) of ((?i:{_LIM})?){_PLACE}{_STOP}", text)
    if m and not re.search(r"(?i)\blocated\b[^.]*$", text[:m.start()]) and put(m, frm=m.group(3), side=m.group(1)):
        return out, text
    m = re.search(rf"\b(?i:beyond|past) ((?i:{_LIM})?){_PLACE}{_STOP}", text)
    if m and put(m, frm=m.group(2), beyond=True):
        return out, text
    m = re.search(rf"\b(?i:beginning|starting) (?i:at|from) ((?i:{_LIM})?){_PLACE}{_STOP}", text)
    if m and put(m, frm=m.group(2)):
        return out, text
    m = re.search(rf"\b(?i:at) (?i:the\s+)?(?i:intersection|junction) (?i:of|with) (?i:the\s+)?{_PLACE}{_STOP}", text)
    if m and put(m, frm=m.group(1), at=True):
        return out, text
    return out, text


def names(text):
    """The roads and trails a phrase names, in its order: [(name, [other names])]. "Warner Valley, Juniper Lake, and
    Butte Lake Roads" are three; "Old CCC Camp Road / Forest Service Road 18" and "Muskrat Creek (FSR 18)" one each."""
    t, out = squeeze(text), []
    def take(m, found):
        nonlocal t
        out.extend((m.start(), n, a) for n, a in found)
        t = t[:m.start()] + "\u00b6" * (m.end() - m.start()) + t[m.end():]
    bare = lambda x: re.sub(r"\([^()]*\)", lambda b: "\u00b6" * len(b[0]) if not re.fullmatch(rf"\(\s*(?:{_NUMBERED.pattern}|{_FULL.pattern})\s*\)", b[0]) else b[0], x)
    t = bare(t)
    while m := _LIST.search(t):
        kind = m.group(2).rstrip("s")
        take(m, [(f"{n.strip()} {_TYPE.get(kind.lower(), kind.lower()).title()}", []) for n in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", m.group(1)) if n.strip()])
    while m := _FULL.search(t):
        n = re.sub(rf"^(?:(?i:{_PART})|All of (?:the )?|All |The |A )+", "", m.group(1))
        al = re.match(rf"\s*[/(]\s*(?:({_NUMBERED.pattern})|({_FULL.pattern}))\)?", t[m.end():])
        a = [re.sub(r"\s+", " ", al.group(1) or al.group(5) or "").strip(" .)")] if al else []
        if al:
            t = t[:m.end()] + "\u00b6" * al.end() + t[m.end() + al.end():]
        take(m, [(n, [x for x in a if x])])
    while m := re.search(rf"\b({_NAME})\s*\(({_NUMBERED.pattern})\)", t):
        take(m, [(re.sub(r"^(?:Additionally|Also|However|Currently)\b,?\s*", "", m.group(1)), [m.group(2)])])
    t = re.sub(r"\([^()]*\)", lambda b: "\u00b6" * len(b[0]), t)      # "The park road (Hwy 89)": another name, not another road
    while m := _ROADS_N.search(t):
        take(m, [(f"Road {n}", []) for n in re.findall(r"\d+\w+", m.group(1))])
    while m := _NUMBERED.search(t):
        take(m, [(squeeze(m.group(0)), [])])
    seen, res = set(), []
    for _, n, a in sorted(out, key=lambda x: x[0]):
        if n.lower() not in seen and not re.fullmatch(rf"(?i){_ONE}", n):
            seen.add(n.lower())
            res.append((n, a))
    return res


def closures_in(text, posted, title=False):
    """[(row keys, the sentence)] of what a notice's text closes. title: a heading ("Rock Run Road Bridge Closure",
    "Cunard and Glade Creek Roads Closed November thru March")."""
    out = []
    for s in ([squeeze(text)] if title else sentences(text)):
        if _NOT.search(s) or re.search(r"(?i)\bre-?open(?:s|ed|ing)?\b(?! (?:in|again|by|when|as|once|date)\b)", s) and not _SHUT.search(s):
            continue
        m = (_HEAD if title else _SHUT).search(s)
        if not m:
            continue
        lim, _ = limits(s)
        head = s[:m.start()]
        lh, subj = limits(head)
        # "The following ... are in effect: X is closed"; "These side roads are closed ...: A and B Roads"
        subj = subj.rsplit(": ", 1)[-1] if not re.search(r"^\s*\w+ \d{1,2}, \d{4}\s*:", subj) else subj.split(": ", 1)[1]
        found = names(subj)
        if not found and (o := re.match(r"\s+(the .+)", s[m.end():])) and re.search(r"(?i)\bha(?:s|ve) closed$", s[:m.end()]):
            found = names(re.sub(r"\b(?:hiking |walking |biking )?(trails|roads)\b", lambda x: x.group(1).title(), o.group(1)).split(" in the ")[0])      # "has closed the A and B hiking trails"
        if not found and ":" in s[m.end():]:
            found = names(s[m.end():].split(":", 1)[1])
        where = lambda n: re.search(rf"(?i)\b(?:with|along|off|near|on|via|by|onto|at|toward|north of|south of|east of|west of) (?:the )?{re.escape(n)}", subj) and not re.search(r"(?i)\bbridge\b", subj)
        found = [(n, a) for n, a in found if not where(n)]
        if not found:
            continue
        bridge = bool(re.search(r"(?i)\bbridge\b", subj)) and not re.search(r"(?i)\bfrom\b.*\bbridge\b", head) or bool(re.search(rf"(?i){_ONE} bridge", head))
        st, en = said_dates(s, posted)
        for i, (n, a) in enumerate(found):
            k = dict(road=n, name=n, also=a, start=st, end=en, reason=s)
            if lim and (i == len(found) - 1 or len(found) == 1):
                k.update(lim)
            if bridge:
                k["spot"] = "bridge"
            elif re.search(rf"(?i)^\W*{_PART}|\b{_PART}", head) and not (k.get("frm") or lim or re.search(r"\b(?:inside|within) (?:the )?(?:[A-Z][\w'’]* )*(?:[Pp]ark|[Ff]orest|WMA|boundar)", s)):
                k["part"] = True
            out.append((k, s))
    return out


def kind_of(road, words=""):
    """"trail closure" for a trail, else "full closure"."""
    return "trail closure" if re.search(r"(?i)\btrail\b(?!head| ridge)", road) or (re.search(r"(?i)\bloop$", road) and re.search(r"(?i)\btrail closures?\b", words)) else "full closure"


_WEEKDAYS = re.compile(r"(?i)\bon weekdays\b|\bweekdays only\b|\bduring the week\b|\bmon(?:day)?s? (?:to|through|thru|-) fri(?:day)?s?\b")


def row(source, url, now, road, reason, severity=None, start=None, end=None, **where):
    """A row of the shape 07_road_closures.py plugs in; None for a closure that is over, further off than a week, or
    over within hours."""
    reason = squeeze(reason)[:300]
    end = seasonal_end(reason, end, now)
    if end is not None and end < now or start is not None and start > now + AHEAD:
        return None
    if start is not None and end is not None and end - start < HOURS:
        return None
    r = dict(source=source, url=url, road=squeeze(road), severity=severity or kind_of(road, reason), reason=reason, start=start, end=end, gate="",
             line=None, name=squeeze(road), also=[], frm=None, to=None, near=None, within=None, ends=None, side=None, at=False, beyond=False, spot=None, whole=False, part=False, path=None,
             days="weekdays" if _WEEKDAYS.search(reason) else None)
    r.update({k: v for k, v in where.items() if k in r})
    return r


# ---------------------------------------------------------------- the outlines
_homes = None


def homes(kind, bbox=None):
    """{key: (name, polygon)} of the outlines of a kind that reach into the box."""
    global _homes
    if _homes is None:
        with open(HOMES, encoding="utf-8") as f:
            _homes = [(p["kind"], p["key"], p["name"], shape(x["geometry"])) for x in json.load(f)["features"] for p in [x["properties"]]]
    b = box(*bbox) if bbox is not None else None
    return {k: (n, g) for d, k, n, g in _homes if d == kind and (b is None or g.intersects(b))}


def notice(title, body, posted, dated=False):
    """[(row keys, reason)] of one notice: a heading and the text under it. The road is the one a sentence of the text
    says is closed; where none names it ("The bridge will be closed ...") the heading's. An end the sentence doesn't give
    is the one the rest of the notice does. dated: the notice opens with its own day, from which the closure runs."""
    got = [(k, s) for k, s in closures_in(body, posted)]
    if not got and title:
        shut = next((s for s in sentences(body) if _SHUT.search(s) and not _NOT.search(s)), None)
        if shut is not None or not body:
            st, en = said_dates(shut or title, posted)
            got = [(dict(k, start=st, end=en), " · ".join(x for x in (squeeze(title), shut) if x)) for k, _ in closures_in(title, posted, title=True)]
    ss = sentences(body)
    def late(s):
        """The end the sentence nearest to this one gives ("Crews will be working through November")."""
        i = next((i for i, x in enumerate(ss) if x in s or s in x), 0)
        return next((e for d in range(1, len(ss)) for j in (i + d, i - d) if 0 <= j < len(ss) and (e := said_dates(ss[j], posted)[1]) is not None), None)
    return [(dict(k, start=k["start"] or (posted if dated else None), end=k["end"] or late(r), reason=r), r) for k, r in got]


def add(out, source, url, now, k, **more):
    r = row(source, url, now, k.pop("road"), k.pop("reason"), start=k.pop("start"), end=k.pop("end"), **k, **more)
    if r is not None:
        out.append(r)


# ---------------------------------------------------------------- the sources
# ---- National Park Service: each park's alert file ----
# The parks whose roads 07 already reads (Great Smoky Mountains, Blue Ridge Parkway, Grand Teton's status layer) aren't
# asked. An alert with road_closure_event_type incident / roadwork names its roads itself (road_closure_road_names, impact
# 0: all lanes closed; 11: chains required); of the others, the sentences that say a road is closed.
PARKS = {"LAVO": "Lassen Volcanic NP", "SEKI": "Sequoia and Kings Canyon NP", "DEPO": "Devils Postpile NM", "YOSE": "Yosemite NP",
         "WHIS": "Whiskeytown NRA", "SAMO": "Santa Monica Mountains NRA", "SHEN": "Shenandoah NP", "VAFO": "Valley Forge NHP",
         "HOFU": "Hopewell Furnace NHS", "FRST": "First State NHP", "NERI": "New River Gorge NP", "CHAT": "Chattahoochee River NRA",
         "KEMO": "Kennesaw Mountain NBP", "ALPO": "Allegheny Portage Railroad NHS", "APCO": "Appomattox Court House NHP", "BLUE": "Bluestone NSR",
         "BOWA": "Booker T. Washington NM", "CEBE": "Cedar Creek and Belle Grove NHP", "FRSP": "Fredericksburg and Spotsylvania NMP", "CARL": "Carl Sandburg Home NHS",
         "COWP": "Cowpens NB", "FOVA": "Fort Vancouver NHS", "MANZ": "Manzanar NHS"}
# the parks whose alerts are asked for closed places too (nps_places()), their roads read elsewhere
PLACES = {**PARKS, "GRTE": "Grand Teton NP", "GRSM": "Great Smoky Mountains NP", "BLRI": "Blue Ridge Parkway"}
ALERTS = "https://www.nps.gov/{0}/park-alerts-{0}.json"
CONDITIONS = "https://www.nps.gov/{0}/planyourvisit/conditions.htm"


def _nps_day(v):
    try:
        return dt.datetime.strptime(squeeze(v), "%B, %d %Y %H:%M:%S") if squeeze(v) else None
    except ValueError:
        return None


def nps_alerts(js, code, now, home):
    if not isinstance(js, list) or any(not isinstance(a, dict) or "title" not in a or "is_active" not in a for a in js):
        raise Changed("the alert file's fields")
    src, out = PARKS[code], []
    for a in js:
        ends = [_nps_day(a.get(k)) for k in ("start_date", "end_date", "road_closure_start_date", "road_closure_end_date")]
        if str(a.get("is_active")) != "1" or ends[1] is not None and ends[1] < now:
            continue
        real = str(a.get("road_closure_event_type") or "no") != "no"
        start, end = (ends[2] or ends[0], ends[3] or ends[1]) if real else (ends[0], ends[1])
        start = None if start is not None and start.year < 1950 else start
        title, body = (re.sub(r"<[^>]+>", " ", html.unescape(str(a.get(k) or ""))) for k in ("title", "description"))
        more = squeeze(re.sub(r"<[^>]+>", " ", html.unescape(str(a.get("road_closure_description") or ""))))
        url = a.get("url") if str(a.get("url") or "").startswith("https://www.nps.gov/") and "road" in str(a.get("url")) else CONDITIONS.format(code.lower())
        got = closures_in(body, start or now)
        for k, _ in closures_in(title, start or now, title=True) + closures_in(more, start or now):
            if not any(same_name(k["name"], g["name"]) for g, _ in got):
                got.append((k, k["reason"]))
        listed = []
        if real and str(a.get("road_closure_vehicle_impact")) == "0" and re.search(r"(?i)\bclos", f"{title} {body} {more}"):
            listed = [squeeze(n) for n in str(a.get("road_closure_road_names") or "").split(",") if squeeze(n)]
        for n in listed:
            if not any(same_name(n, g["name"]) or n.lower() in (x.lower() for x in g["also"]) for g, _ in got):
                # the road the file itself names, under the words of its notice: "The park road (Hwy 89), is closed ..."
                said = next((s for s in sentences(body) + sentences(more) if _SHUT.search(s) and not _NOT.search(s) and (names(s) == [] or len(listed) == 1)), more or body)
                also = [x for _, x in re.findall(r"(?i)\b(park road) \(((?:Hwy|Highway|Route) \d+)\)", body)] if len(listed) == 1 else []
                gates = re.findall(rf"\broad closure at {_PLACE}{_STOP}", body) if len(listed) == 1 else []
                k = dict(road=re.sub(r"(?i)\bRd$", "Road", n), name=n, also=also, start=None, end=None, reason=said, whole=True)
                if len(gates) == 2:
                    k.update(frm=gates[0], to=gates[1])
                got.append((k, said))
        for k, s in got:
            why = s if squeeze(title).lower() in s.lower() else f"{squeeze(title)} · {s}"
            words = SEASON.search(f"{title} {body} {more}")
            en = k["end"] if k["end"] is not None and not real else end
            st = k["start"] if k["start"] is not None and (not real or start is None or k["start"] > start) else start
            if not real and re.search(r"(?i)\bweather\b|\b(?:snow|ice|icy|flood\w*)\b", s) and not re.search(r"(?i)\bseason\b|\bwinter closure", f"{title} {s}"):
                st = en = None                 # the notice's days, not the road's: it opens when the ice is off it
            if words and en is None:           # "They usually reopen in late May or June": the words a season is told by
                why = " · ".join([why, *(x for x in sentences(body) + sentences(more) if x not in why and re.search(r"(?i)\breopens?\b|\bfor the (?:\w+ )?(?:season|winter)\b", x))][:2])
            if words and en is not None and en >= dt.datetime(now.year + (now > dt.datetime(now.year, 7, 15)), 7, 15):
                en = seasonal_end(f"{title} {body} {more}", en, now)
            add(out, src, url, now, dict(k, start=st, end=en, reason=why),
                within=_round(k, home), severity=kind_of(k["road"], f"{title} {body}"))
    return out


# A place people start from or put in at, and what a notice may close with it in one breath ("Cunard Road/Launch/Restroom")
_SPOT = r"(?:[Tt]rail ?[Hh]eads?|(?:[Rr]iver |[Bb]oat )?[Ll]aunch(?:es)?|[Bb]oat [Rr]amps?|[Cc]ampgrounds?|[Pp]icnic [Aa]reas?|[Oo]verlooks?|[Pp]arking(?: [Aa]reas?| [Ll]ots?)?|(?:[Rr]iver |[Ff]ishing )?[Aa]ccess(?: [Aa]reas?| [Ss]ites?)?)"
_WITH = r"(?:[Rr]oads?|[Tt]rails?|[Rr]estrooms?)"
_CAPS = r"[A-Z][\w'\u2019-]*(?:\s+(?:of\s+(?:the\s+)?)?(?!(?:Trail ?[Hh]eads?|Launch|Boat|Campgrounds?|Picnic|Overlooks?|Parking|Roads?|Trails?|River Access|Fishing Access|Access)\b)[A-Z][\w'\u2019-]*)*"
_SPOTS = re.compile(rf"({_CAPS}(?:(?:,\s*(?:and\s+)?|\s+and\s+){_CAPS})*)\s+((?:{_SPOT}|{_WITH})(?:(?:\s*/\s*|,?\s+and\s+)(?:{_SPOT}|{_WITH})(?![\w'\u2019]))*)(?![\w'\u2019])")
_SAID = re.compile(rf"(?:{_SHUT.pattern[4:]})|\bclosed (?=due\b|until\b|for\b|through\b|to all\b)", re.I)
_BARE = {"the", "all", "park", "both", "national", "visitor", "area", "main", "lower", "upper", "road", "trail", "roads", "trails"}


def spots_in(sentence):
    """The places a sentence says are closed: the names of trailheads, launches, lots, picnic areas ... before its "are closed". A name after
    "from", "at" or "near" only says where the closed thing lies, but for "access points from ... to ..." (what they lead to is shut off then)."""
    m = _SAID.search(sentence)
    if not m or _NOT.search(sentence) or re.search(r"(?i)\b(?:except|open)\b", sentence[:m.start()]):
        return []
    said, out = sentence[:m.start()], []
    lead = bool(re.match(r"(?i)\W*(?:the )?(?:access|entry) (?:points?|to|from)\b", said))
    for x in _SPOTS.finditer(said):
        if not lead and re.search(r"(?i)\b(?:from|between|at|near|to|past|beyond|above|below|of|by)\s+(?:the\s+)?$", said[:x.start()]):
            continue
        kinds = re.split(r"\s*/\s*|,?\s+and\s+", x[2])
        spot = next((k for k in kinds if re.fullmatch(_SPOT, k)), None) or ("Trailhead" if lead and re.match(r"(?i)trail", kinds[0]) else None)
        if not spot:
            continue
        for n in re.split(r",\s*(?:and\s+)?|\s+and\s+", x[1]):
            n = re.sub(r"^(?:The|All|Both|Also)\s+", "", n)
            if n and not {w.lower() for w in n.split()} <= _BARE:
                out.append(f"{n} {re.sub(r'(?i)(?<=ead)s$|(?<=ground)s$|(?<=area)s$|(?<=lot)s$|(?<=ramp)s$|(?<=look)s$|(?<=launch)es$', '', spot).title()}")
    return list(dict.fromkeys(out))


def nps_places(js, code, now):
    """The trailheads, launches, lots and picnic areas a park's alerts call closed today: [{name, park, t, u, z}] (z: the day the alert ends, or
    None), for accesswords.py. The roads and trails they close are nps_alerts()'."""
    if not isinstance(js, list) or any(not isinstance(a, dict) or "title" not in a or "is_active" not in a for a in js):
        raise Changed("the alert file's fields")
    out = []
    for a in js:
        start, end = _nps_day(a.get("start_date")), _nps_day(a.get("end_date"))
        if str(a.get("is_active")) != "1" or end is not None and end < now or start is not None and start > now:
            continue
        title, body = (squeeze(re.sub(r"<[^>]+>", " ", html.unescape(str(a.get(k) or "")))) for k in ("title", "description"))
        for s in sentences(body) + ([f"{re.sub(r'(?i)[ -]*(?:[Cc]onstruction |[Tt]emporary )?clos(?:ed|ure)s?.*$', '', title)} is closed."] if re.search(r"(?i)\bclos(?:ed|ures?)\b", title) else []):
            st = said_dates(s, start or now)[0]
            if st is not None and st > now:
                continue
            for n in spots_in(s):
                if not any(n == x["name"] for x in out):
                    out.append(dict(name=n, park=code, t=short(s if len(s) > 60 or not body else body if s in body else f"{s} {body}"), u=CONDITIONS.format(code.lower()), z=end.date().isoformat() if end is not None else None))
    return out


def short(s, n=300):
    """Whole sentences of s, n characters at most, else cut at a word."""
    out = ""
    for x in sentences(s):
        if out and len(out) + len(x) > n:
            break
        out = f"{out} {x}".strip()
    return out if len(out) <= n + 40 else out[:n].rsplit(" ", 1)[0] + " ..."


def closed_places(bbox, now):
    """nps_places() of every park whose land reaches into the box, a park whose file can't be read left out with a note."""
    out = []
    for code in (c for c in PLACES if c in homes("park", bbox)):
        js = _read(f"{PLACES[code]}'s alerts", lambda: [data(ALERTS.format(code.lower()), PLACES[code], list)])
        out += _read(f"{PLACES[code]}'s closed places", lambda: nps_places(js[0], code, now)) if js else []
    return out


def _round(k, home, deg=0.15):
    """Where to look for an agency's road: on its land; one whose ends the notice names also on the way there, up to
    `deg` off (a park: 10 miles, "Highway 180 east of Hume Lake Road" is a junction in the national forest)."""
    return home.buffer(deg) if k.get("frm") and not k.get("whole") else home


# ---- Sequoia and Kings Canyon: the table of its roads, status by status (Mineral King, Crescent Meadow, Crystal Cave ...)
SEKI_ROADS = "https://www.nps.gov/seki/planyourvisit/road-conditions.htm"


def seki_roads(text, now, home):
    """(rows, the roads the table calls open and nowhere closed)."""
    p, out, n, shut, open_ = parse(text), [], 0, set(), set()
    heads = [t for tag, t in p.blocks if tag in ("h2", "h3")]
    for tb in p.tables:
        first = [squeeze(c) for c in tb[0]] if tb else []
        if len(first) < 2 or first[0] not in ("Road", "Road Segment") or first[1] != "Status":
            continue
        # a table of segments is of the road in the heading before it
        seg, road = first[0] == "Road Segment", None
        if seg:
            row0 = lines(tb[1][0])[0] if len(tb) > 1 else ""
            i = next((i for i, (_, t) in enumerate(p.blocks) if t == row0), None)
            road = next((t for tag, t in reversed(p.blocks[:i]) if tag in ("h2", "h3", "h4")), None) if i else None
        for r in tb[1:]:
            a, st = lines(r[0]), lines(r[1]) if len(r) > 1 else []
            if a and not seg and not re.search(rf"\b{_ONE}\b", re.sub(r"\bTrail\b", "", a[0])):
                n += bool(st and re.match(r"OPEN|CLOSED", st[0]))        # (a trail's parking lot)
                continue
            if not a or not st:
                continue
            m = re.match(r"(OPEN|CLOSED)\b", st[0])
            n += bool(m)
            nm = road if seg else a[0]
            if not m or not nm:
                continue
            said = " ".join(st)
            until = re.match(rf"(?i)OPEN UNTIL (\d+) ?(AM|PM) ON (\d+)/(\d+)", st[0])
            start = None
            if until:                          # "OPEN UNTIL 2PM ON 12/29 - CLOSED AFTER 2PM ON DECEMBER 29"
                start = _year(dt.datetime(2001, int(until[3]), int(until[4]), int(until[1]) % 12 + 12 * (until[2].upper() == "PM")), now, False)
                if start > now or not re.search(r"\bCLOSED\b", said):
                    continue
            if m[1] == "OPEN" and not until or re.match(r"CLOSED (?:AT NIGHT|OVERNIGHT|NIGHTLY)", st[0]):
                if not seg:
                    open_.add(nm)
                continue
            shut.add(nm)
            why = f"{nm}{': ' + a[0] if seg else ''}: {said}"
            also = re.findall(r"\(([^)]*(?:Drive|Road|Highway \d+))\)", nm)
            each = [f"{x}" for x in re.split(r"\s+and\s+", re.sub(r"\([^)]*\)", "", nm))]
            k = dict(start=start, end=said_dates(said, now)[1] if SEASON.search(said) else None, also=also)
            if seg:
                x = re.match(r"(.+?) to (?:the )?(?:Junction with )?(.+?)(?: \(.*)?$", a[0])
                k.update(frm=re.sub(r"^Junction with ", "", x[1]) if x else a[0], to=x[2] if x else None)
            for e in each:
                add(out, PARKS["SEKI"], SEKI_ROADS, now, dict(k, road=squeeze(e), name=squeeze(e), reason=why), within=_round(k, home))
    if n < 8:
        raise Changed(f"the road tables: {n} rows with a status")
    return out, {x for x in open_ if not any(same_name(x, y) for y in shut)}


# ---- Reds Meadow Road (Devils Postpile): the days it opened and closed, year by year ----
def depo_road(text, now):
    """(year, opened, closed) of the newest year in the park's list, as datetimes."""
    for tb in parse(text).tables:
        if [squeeze(c) for c in tb[0]][:3] != ["Year", "Open", "Close"]:
            continue
        got = []
        for r in tb[1:]:
            c = [squeeze(x) for x in r] + ["", "", ""]
            if re.fullmatch(r"20\d\d", c[0]):
                d = [re.match(rf"(?i){_M}\s*(\d{{1,2}})", x) for x in c[1:3]]
                got.append((int(c[0]), *[dt.datetime(int(c[0]), _MON.index(m[1][:3].lower()) + 1, int(m[2])) if m else None for m in d]))
        if got:
            return max(got)
    raise Changed("the list of opening and closing days")


def depo(text, js, now, home):
    y, opened, closed = depo_road(text, now)
    src, url = PARKS["DEPO"], CONDITIONS.format("depo")
    said = next((s for a in js if str(a.get("is_active")) == "1" for s in sentences(re.sub(r"<[^>]+>", " ", str(a.get("description") or "")))
                 if _SHUT.search(s) and "Reds Meadow Road" in s), None)
    if closed is None or closed > now or y < now.year - 1:
        if said is None:
            return []
        closed = None
    why = f"{said or 'Reds Meadow Road, the only road to access the monument'} · opened {opened:%B} {opened.day}, closed {closed:%B} {closed.day}, {y} (closed each winter)" if opened and closed else said
    r = row(src, url, now, "Reds Meadow Road", why, start=closed, near=(-119.075, 37.63, 6.0))
    return [r] if r else []


# ---- Plumas County, California: its winter road closures ----
PLUMAS = "https://www.plumascounty.us/1979/Winter-Road-Closures"


def plumas(text, now, home):
    p, out, n = parse(text), [], 0
    m = next((m for _, t in p.blocks if (m := re.search(rf"(?i)\bUPDATED:?\s*{_DAY}{_M}\s*(\d{{1,2}}),?\s*(20\d\d)", t))), None)
    if m is None:
        raise Changed("the day of the list")
    upd = dt.datetime(int(m[3]), _MON.index(m[1][:3].lower()) + 1, int(m[2]))
    got = []
    for tb in p.tables:
        for r in tb:
            c = [squeeze(x) for x in r]
            if len(c) >= 3 and re.match(r"\((?:CR|SS)\s*\w+\)$", c[1]) and re.match(r"(?i)(?:open|closed)\b", c[2]):
                n += 1
                if re.match(r"(?i)closed\b", c[2]):
                    got.append(c)
    if n < 10:
        raise Changed(f"the table of roads: {n} rows with a number and a status")
    july = dt.datetime(now.year - (now < dt.datetime(now.year, 7, 15)), 7, 15)
    if upd < july:                             # last winter's list, left standing
        netfetch.note(f"Plumas County's winter closures were last updated {upd:%Y-%m-%d}: not this winter's, left out")
        return []
    for c in got:
        nm = re.sub(r"\s*\([^)]*\)", "", c[0])
        two = nm.split("/") if "/" in nm else []        # "St Louis/Howland Flat Road"
        br = re.search(r"\(([^)]*)\)", c[0])
        k = dict(road=f"{c[0]} {c[1]}", name=nm, also=[c[1].strip("()"), *two[1:], *(f"{x} {nm.split()[-1]}" for x in two[:1])], start=None, end=None,
                 reason=f"Winter road closures: {c[0]} {c[1]} {' '.join(c[2:])} · list updated {upd:%B} {upd.day}, {upd.year}")
        if br and (x := re.match(r"(.+?) to (.+)$", br[1])):
            k.update(frm=x[1], to=x[2])
        elif br:
            k["also"].append(br[1])
        add(out, "Plumas County", PLUMAS, now, k, within=home)
    return out


# ---- Oregon DOT: the events of TripCheck's map ----
TRIPCHECK = "https://www.tripcheck.com/Scripts/map/data/INCD.js"


def tripcheck(js, now, bbox=None):
    """Severity 4 is a closure, 5 a seasonal one; the rest are delays, warnings and notes. Each event comes twice (its
    two ends' marks). The day's weather, a crash or a slide begun within a week is left out: open again before the map is read."""
    fs = js.get("features")
    if not isinstance(fs, list) or fs and "odotSeverityDescript" not in fs[0].get("attributes", {}):
        raise Changed("the events' fields")
    out, seen = [], set()
    for f in fs:
        a = f["attributes"]
        if a.get("incidentId") in seen or not re.fullmatch(r"(?i)(?:seasonal )?closure", squeeze(a.get("odotSeverityDescript"))):
            continue
        seen.add(a.get("incidentId"))
        ll = [(a.get(f"{e}Longitude"), a.get(f"{e}Latitude")) for e in ("start", "end")]
        ll = [p for p in ll if None not in p]
        if not ll or bbox is not None and not any(bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3] for x, y in ll):
            continue
        t = dt.datetime.fromisoformat(re.sub(r"\.\d+", "", str(a["startTime"]))).replace(tzinfo=None) if a.get("startTime") else None
        seas = "seasonal" in a["odotSeverityDescript"].lower()
        if not seas and (t is None or now - t < dt.timedelta(days=7)):
            continue
        words = " · ".join(x for x in (squeeze(a.get("comments")), squeeze(a.get("odotSeverityDescript")) if seas else squeeze(a.get("eventSubTypeName"))) if x)
        lanes = " ".join(a.get("lanesAffected") or [])
        num = re.match(r"([A-Z]+)-?(\d+)", str(a.get("route") or ""))
        nm = f"{num[1]} {num[2]}" if num else squeeze(a.get("locationName")).title()
        mid = np.mean(np.array(ll, float), axis=0)
        far = max(_miles(ll[0], ll[-1]) / 2 + 5, 5)
        r = row("Oregon DOT (TripCheck)", "https://www.tripcheck.com/", now, nm, words, "full closure" if not lanes or "All Lanes" in lanes else "lane / one-way", t, None,
                also=[f"{squeeze(a.get('locationName')).title()} Highway"] if a.get("locationName") else [], frm=a.get("beginMarker"), to=a.get("endMarker") if len(ll) == 2 else None,
                near=(float(mid[0]), float(mid[1]), far), ends=tuple((float(x), float(y)) for x, y in ll))
        if r:
            out.append(r)
    return out


# ---- Clackamas County, Oregon: the closures of its road works ----
CLACKAMAS = "https://www.clackamas.us/engineering/closures.html"


def clackamas(text, now, home):
    """Entries "SE Mildred St (between ... and ...)", then Duration, Traffic impacts, Work hours, Reason. "Daytime" or
    "Nightly" impacts open again each day: left out. (The contacts' names aren't kept.)"""
    b = [t for _, t in parse(text).blocks]
    if not any(re.search(r"(?i)road and lane closures", t) for t in b):
        raise Changed("the page's heading")
    out, cur, n = [], None, 0
    def done():
        if not cur or "duration" not in cur:
            return
        if re.search(r"(?i)\bday\s*time|\bnight(?:ly|time)?\b|\breopen(?:s|ed)? (?:every|each)", cur.get("traffic impacts", "") + " " + cur.get("work hours", "")):
            return
        d = re.findall(_NUM, cur["duration"])
        st, en = (_num(d[0], False), _num(d[-1], True)) if d else said_dates(cur["duration"], now)
        imp = cur.get("traffic impacts", "")
        sev = "lane / one-way" if re.search(r"(?i)\blanes?\b|\bflagg", imp) and not re.search(r"(?i)\bfull|\broad clos|\ball lanes", imp) else "full closure"
        k = dict(road=cur["name"], name=cur["name"], start=st, end=en, reason=" · ".join(x for x in (cur.get("reason"), imp, f"Duration: {cur['duration']}") if x))
        k.update({x: v for x, v in limits(cur["where"])[0].items()} if cur["where"] else {})
        add(out, "Clackamas County", CLACKAMAS, now, k, within=home, severity=sev)
    for t in b:
        m = re.match(rf"((?:[NS]?[EW]? )?[A-Z][\w'’. ]*?{_ONE}\.?)\s*(?:\((.*?)\))?\s*(?=Duration:|$)", t)
        if m:
            done()
            cur = dict(name=m[1].strip(), where=m[2] or "")
            n += 1
        for key, v in re.findall(r"(?i)\b(Duration|Traffic impacts|Work hours|Reason):\s*(.*?)(?=\s*(?:Duration|Traffic impacts|Work hours|Reason|Emergency services access|Local access|Contacts?|Detour):|$)", t):
            if cur is not None:
                cur.setdefault(key.lower(), squeeze(v))
    done()
    if not n and any(re.search(r"(?i)\bduration:", t) for t in b):
        raise Changed("the entries")
    return out


# ---- Georgia DNR, Wildlife Resources: alerts and closures of its wildlife management areas ----
GEORGIA = "https://georgiawildlife.com/closures"


def georgia(text, now, wmas):
    """The notices under each area's name, up to the shooting ranges and boat ramps; wmas: homes("ga_wma")."""
    b, out, area, part, n = parse(text).blocks, [], None, False, 0
    key = lambda s: re.sub(r"[^a-z]", "", re.sub(r"(?i)\bWMA\b|\bPFA\b.*|['’]s\b", lambda m: "s" if m[0][0] in "'’" else "", s).lower())
    by = {key(k): v for k, v in wmas.items()}
    notes = []
    for tag, t in b:
        if tag in ("h1", "h2", "h3", "h4", "h5"):
            part = True if re.match(r"(?i)WMA,? .*closures", t) else False if re.match(r"(?i)shooting ranges|education centers|boat ramps", t) else part
            area = t if part and re.search(r"\b(?:WMA|PFA)\b", t) and not re.match(r"(?i)WMA,? .*closures", t) else None
            n += area is not None
        elif part and area:
            # a paragraph holds one notice or more, each after its "Updated 12/1/26"
            for up, m, d, y, said in re.findall(r"(?is)(Updated|Posted)\s+(\d+)[/-](\d+)[/-](\d+)[^A-Z]*(.*?)(?=\bUpdated \d|\bPosted \d|$)", t):
                notes.append([area, _num((m, d, y), False), f"{up} {m}/{d}/{y}", squeeze(said)])
            if not re.search(r"(?i)\b(?:updated|posted)\s+\d", t) and notes and notes[-1][0] == area:
                notes[-1][3] = squeeze(f"{notes[-1][3]} {t}")
    if n < 3 or not notes:
        raise Changed(f"the areas' headings and dated notices ({n}, {len(notes)})")
    for area, day, up, said in notes:
        home = by.get(key(area))
        if home is None or day is None:
            continue
        for k, s in notice(None, said, day):
            add(out, "Georgia DNR", GEORGIA, now, dict(k, reason=f"{area}, {up}: {s}"), within=_round(k, home[1], 0.03))
    return out


# ---- Pennsylvania DCNR: each state forest's advisories ----
FORESTS = {k: k.lower().replace(" ", "-") for k in ("Bald Eagle", "Buchanan", "Elk", "Gallitzin", "Loyalsock", "Moshannon", "Rothrock", "Sproul", "Susquehannock",
                                                     "Tiadaghton", "Tioga", "Tuscarora", "William Penn", "Michaux", "Weiser", "Pinchot")}
ADVISORIES = "https://www.pa.gov/agencies/dcnr/recreation/where-to-go/state-forests/find-a-forest/{}/advisories"


def dcnr(text, forest, now, home):
    b = parse(text).blocks
    i = next((i for i, (_, t) in enumerate(b) if t == "Advisories"), None)
    j = next((j for j, (_, t) in enumerate(b) if i is not None and j > i and re.match(r"(?i)return to top|proudly founded", t)), None)
    if i is None or j is None or j - i < 2:
        raise Changed("the advisories between their heading and the page's foot")
    # a heading is a block of its own without a full stop; what follows it is its text
    notes, out = [], []
    for tag, t in b[i + 1:j]:
        if tag in ("h1", "h2", "h3", "h4", "h5") or len(t) < 110 and not re.search(r"[.:!?]$", t) and tag == "p":
            notes.append([t, []])
        elif notes:
            notes[-1][1].append(t)
        else:
            notes.append(["", [t]])
    src = f"PA DCNR, {forest} State Forest"
    for title, body in notes:
        said = " ".join(body)
        lead = re.match(rf"(?i){_DAY}{_M}\s*(\d{{1,2}}),?\s*(20\d\d)\s*:\s*", said)
        day = dt.datetime(int(lead[3]), _MON.index(lead[1][:3].lower()) + 1, int(lead[2])) if lead else None
        for k, s in notice(title, said[lead.end():] if lead else said, day or now, dated=day is not None):
            add(out, src, ADVISORIES.format(FORESTS[forest]), now, dict(k, reason=s if squeeze(title).lower() in s.lower() else f"{squeeze(title)}: {s}"), within=_round(k, home, 0.03))
    return out


# ---- Connecticut DEEP: the alert on a state park's own page ----
CT_PARK = "https://ctparks.com/parks/{}"
CT_PARKS = {                                            # the state's parks and forests on our map with roads or trails: (longitude, latitude); None: a trail that is the park, by its own line
    "Air Line State Park Trail": None, "Hop River State Park Trail": (-72.35, 41.74), "Moosup Valley State Park Trail": (-71.83, 41.72), "Natchaug State Forest": (-72.08, 41.84),
    "Nipmuck State Forest": (-72.17, 42.00), "Pachaug State Forest": (-71.87, 41.58), "James L. Goodwin State Forest": (-72.08, 41.78), "Mashamoquet Brook State Park": (-71.98, 41.86),
    "Bigelow Hollow State Park": (-72.13, 42.00), "Mansfield Hollow State Park": (-72.17, 41.76), "Shenipsit State Forest": (-72.40, 41.95), "Quaddick State Park": (-71.81, 41.95)}
DEEP_TRAILS = "https://services1.arcgis.com/FjPcSmEFuDYlIdKC/arcgis/rest/services/DEEP_Trails_Set/FeatureServer/3/query"


def ct_park(text, park, url, now, line=None, at=None):
    """The alert at the top of a park's page; a page without one has none today."""
    b = [t for _, t in parse(text).blocks]
    if not any(park.lower() in t.lower() for t in b):
        raise Changed("the park's name")
    out = []
    for i, t in enumerate(b[:-1]):
        if not re.fullmatch(r"(?i)alerts?|important alerts?", t):
            continue
        for k, s in notice(None, b[i + 1], now):
            why = " ".join(x for x in sentences(b[i + 1]) if x == s or re.search(r"(?i)\bclos", x))
            add(out, "CT DEEP", url, now, dict(k, reason=why), line=line if same_name(k["name"], park) else None, near=(*at, 8.0) if at else None)
    return out


# ---- the parks' areas closed for wildlife, and Sequoia's closed trails and burn units: the layers their maps draw ----
NPS_AGOL = "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services"
GRTE_WILD = f"{NPS_AGOL}/GRTE_BND_Wildlife_Closures_py_view/FeatureServer/0/query"
SEKI_SHUT = f"{NPS_AGOL}/SEKI_Administrative_Closures_Public/FeatureServer/{{}}/query"


def yearly(text, now):
    """(start, end) of a yearly window ("December 15 - March 31") now in force or starting within a week, else None."""
    m = re.match(rf"(?i)\s*{_M}\s*(\d{{1,2}})\s*(?:-|–|to|through)\s*{_M}\s*(\d{{1,2}})", text or "")
    if not m:
        return None
    for y in (now.year - 1, now.year, now.year + 1):
        a = dt.datetime(y, _MON.index(m[1][:3].lower()) + 1, int(m[2]))
        z = dt.datetime(y, _MON.index(m[3][:3].lower()) + 1, int(m[4]), 23, 59)
        z = z if z > a else z.replace(year=y + 1)
        if a - AHEAD <= now <= z:
            return a, z
    return None


def grte_areas(js, now):
    out = []
    for f in js["features"]:
        p = f["properties"]
        w = yearly(p.get("CLOSURE_DATE"), now)
        if not f.get("geometry") or squeeze(p.get("STATUS")).lower() != "closed" or squeeze(p.get("ACTIVITY")).lower() != "active":
            continue
        if w is None:
            if not re.match(rf"(?i)\s*{_M}\s*\d", p.get("CLOSURE_DATE") or ""):
                netfetch.note(f"Grand Teton's wildlife closure {p.get('NAME')}: its days not read ({squeeze(p.get('CLOSURE_DATE'))!r}), left out")
            continue
        out.append(dict(source="Grand Teton NP", url="https://www.nps.gov/grte/learn/management/wildlife-closures.htm", name=squeeze(p.get("NAME")),
                        kind="Wildlife closure", reason=f"Closed for {squeeze(p.get('SPECIES'))}. {squeeze(p.get('CLOSURE_DATE'))}.", start=w[0], end=w[1], geometry=shape(f["geometry"])))
    return out


def _seki(js, now):
    """The closures of the park's map now shown to the public: [(label, why, start, geometry)], one a label."""
    by = {}
    for f in js["features"]:
        p = f["properties"]
        if not f.get("geometry") or squeeze(p.get("IsVisible")).lower() != "yes" or squeeze(p.get("IsPublic")).lower() != "yes":
            continue
        until = p.get("GDB_To_Date")
        if until and dt.datetime.fromtimestamp(until / 1000) < now - dt.timedelta(days=1):
            continue
        k = (re.sub(r",? *(?:--)? *Closed Beginning.*$|\s*--\s*Beginning.*$", "", squeeze(p.get("MapLabel"))), squeeze(p.get("Notes")) or squeeze(p.get("MapLabel")))
        t = said_dates(squeeze(p.get("MapLabel")), now)[0]
        t = t if t is None or t <= now else t.replace(year=t.year - 1)
        by.setdefault(k, [t, [], squeeze(p.get("MapLabel"))])[1].append(shape(f["geometry"]))
    return [(a, m if b == m else f"{m} · {b}", t, shapely.union_all(g)) for (a, b), (t, g, m) in by.items()]


# ---------------------------------------------------------------- every source of a map
# ---- West Virginia DOH: the Road and Bridge Closure Report ----
# wv511.org's page links the state's list of closed roads and bridges by county, a PDF: name, route ("CO 0019 / 33" is County
# Route 19/33), the day it closed, why, the day it is to open, a comment, mileposts. Tree cutting by day and closures by
# night are left out. A milepost says a slip lies somewhere on the road and not where: the road's line has none, so such a
# row isn't placed.
WV511 = "https://wv511.org/emergencyClosures.aspx"
_WV_COLS = ("Local Name", "Route", "Status", "Closed Date", "Event", "Open Date", "Comments")
_WV_ROUTE = re.compile(r"\b([A-Z]{2,4}) (\d{4}) ?/ ?(\d{2})\b")


def wv_links(text):
    got = [(html.unescape(t), "https://wv511.org" + h) for t, h in re.findall(r'title="([^"]*(?:Closure|Bridge Report)[^"]*)"\s+href="(/wsvc/dfile/[^"]+\.pdf)"', text)]
    if not got:
        raise Changed("the page links no closure report")
    return got


def wv511(text, now, counties):
    """The report's text, laid out as on its pages (columns are centred under their headings)."""
    out, cols, county, cur, all_ = [], None, None, None, []
    for ln in text.split("\n"):
        if all(c in ln for c in _WV_COLS):
            at = [(ln.index(c) + len(c) / 2, c) for c in _WV_COLS] + ([(ln.rindex(" MP ") + 2, "MP")] if " MP " in ln else [])
            cols, cur = at, None
            continue
        parts = [(m.start(), m.end(), m.group(0).strip()) for m in re.finditer(r"\S+(?: \S+)*", ln)]
        if not cols or not parts:
            continue
        if len(parts) == 1 and parts[0][2] in _WV_COUNTIES and parts[0][0] > cols[1][0] - 12:
            county, cur = parts[0][2], None
            continue
        if m := _WV_ROUTE.search(ln):
            cur = {c: [] for _, c in cols}
            all_.append((county, m.groups(), cur))
        if cur is None:
            continue
        for a, b, t in parts:
            if a < cols[0][0] - 14 and re.fullmatch(r"(?:Road and|Emergency|Road|and|Bridge|Closure|Report|Flood)(?: \w+)?", t):
                continue                                    # (the report's name, down the left side)
            c = min(cols, key=lambda x: abs(x[0] - (a + b) / 2))[1]
            cur[c].append(t)
    if cols is None:
        raise Changed("the report has other columns")
    for county, (sys_, n, sub), c in all_:
        c = {k: re.sub(r"(?<=[A-Z])- (?=\d)", "-", squeeze(" ".join(v))) for k, v in c.items()}
        why = f"{c['Event']}. {c['Comments']}".strip(". ")
        d = {k: dt.datetime.strptime(m.group(0), "%m/%d/%Y") if (m := re.search(r"\d{1,2}/\d{1,2}/\d{4}", c[k])) else None for k in ("Closed Date", "Open Date")}
        if "Active" not in c["Status"] or county not in counties or re.search(r"(?i)\bnight|tree (?:canopy|cutting|trimming)|\bone lane\b|\blane closures?\b", why):
            continue
        num = f"{int(n)}/{int(sub)}" if int(sub) else str(int(n))
        ref = {"CO": f"CR {num}", "WV": f"WV {num}", "US": f"US {num}"}.get(sys_)
        name = re.sub(r"(?i)\s*(?:@|\bMP\b|\bnear\b|-).*$", "", c["Local Name"]).strip()
        lim, rest = limits(c["Local Name"])
        name = squeeze(re.sub(r"[()]", " ", rest)) if lim else name
        add(out, "West Virginia DOH", WV511, now, dict(dict(road=name or ref, name=name or ref, also=[ref] if ref else [], start=d["Closed Date"], end=d["Open Date"] and d["Open Date"].replace(hour=23, minute=59),
            reason=f"{c['Local Name']}, {county} County: closed, {why}", spot="bridge" if re.search(r"(?i)\bbridge\b", name) else None, part=bool(c.get("MP")) and not lim), **lim), within=counties[county][1])
    return out


_WV_COUNTIES = set("""Barbour Berkeley Boone Braxton Brooke Cabell Calhoun Clay Doddridge Fayette Gilmer Grant Greenbrier Hampshire Hancock Hardy Harrison
Jackson Jefferson Kanawha Lewis Lincoln Logan Marion Marshall Mason McDowell Mercer Mineral Mingo Monongalia Monroe Morgan Nicholas Ohio Pendleton Pleasants
Pocahontas Preston Putnam Raleigh Randolph Ritchie Roane Summers Taylor Tucker Tyler Upshur Wayne Webster Wetzel Wirt Wood Wyoming""".split())


def _pdf(url, what, name):
    """A PDF's text, laid out as on its pages. name: what its kept copy goes by (West Virginia's addresses change with each issue)."""
    import pypdf
    def get():
        r = netfetch.fetch("GET", url, tries=2, pause=10, headers=UA, timeout=60, ok=lambda r: r.ok and r.content[:5] == b"%PDF-")
        return "\n".join(p.extract_text(extraction_mode="layout") for p in pypdf.PdfReader(io.BytesIO(r.content)).pages)
    return netfetch.last_good(f"closures-{netfetch.key(name, None)}", get, what)


# ---- WYDOT: the closures and advisories page ----
# One table for the state: route, nearest town (both told once for the rows under them), "Between A and B", "Road Closed Due To
# Seasonal Closure". Closed for the day's weather, wind or a crash is left out.
WYOROAD = "https://www.wyoroad.info/highway/conditions/RoadClosures.html"
WY_TOWNS = {"Jackson": (-110.762, 43.480, 45.0)}        # the nearest town WYDOT gives the roads of our map, and how far they run from it (Flagg Ranch)


def wydot(text, now):
    t = max(parse(text).tables, key=len, default=[])
    if not t or [squeeze(x) for x in t[0]][:4] != ["Route", "Nearest Town", "Location", "Closure Reason"]:
        raise Changed("the table of roads has other headings")
    got, route, town = {}, None, None
    for r in t[1:]:
        r = [squeeze(x) for x in r]
        if r and re.fullmatch(r"(?:I|US|WY) \d+\w*", r[0]):
            route, r = r[0], r[1:]
        if r and r[0].endswith("NWS Forecast"):
            town, r = r[0].removesuffix("NWS Forecast").strip(), r[1:]
        if len(r) < 2 or town not in WY_TOWNS or not re.match(r"(?i)road closed", r[1]) or not re.search(r"(?i)seasonal|slide|wash|bridge|construction|repair|flood damage|sinkhole", r[1]):
            continue
        got.setdefault((r[0], r[1], town), []).append(route)
    out = []
    for (where, why, town), refs in got.items():
        m = re.search(r"(?i)between (?:the )?(.+?) and (?:the )?(.+)$", where)
        add(out, "WYDOT", WYOROAD, now, dict(road=refs[0], name=refs[0], also=refs[1:], frm=m and m[1], to=m and m[2], start=None, end=None, reason=f"{where}: {why}"), near=WY_TOWNS[town])
    return out


# ---- DelDOT: the traffic centre's advisories ----
# A line of capitals and a point each. Taken: a road CLOSED BETWEEN two others for road work (or a bridge, a washout), with the day it
# is to open or older than two days. A tree down, a crash, flooding and closed lanes are left out.
DELDOT = "https://tmc.deldot.gov/json/advisory.json"
DELDOT_PAGE = "https://deldot.gov/map/"


def deldot(js, now):
    out = []
    ev = js["advisories"]
    if ev and not all("where" in e and "timestampMS" in e for e in ev[:5]):
        raise Changed("the advisories have other fields")
    for e in ev:
        t = squeeze(e["where"].get("location"))
        m = re.search(r"^(.+?)(?: (?:NORTHBOUND|SOUTHBOUND|EASTBOUND|WESTBOUND)(?:/\w+)?)?(?: IS)? CLOSED(?: IN BOTH DIRECTIONS)?(?: FOR ROAD WORK)? BETWEEN (.+?) AND (.+?)(?: DUE TO| FOR | UNTIL |\.|$)", t) \
            or re.search(r"^(.+?) BETWEEN (.+?) AND (.+?):? (?:ROAD )?CLOSED\b", t)
        if not m or re.search(r"\b(?:LANES?|SHOULDER|RAMP|TURN|INTERMITTENT|TREE|CRASH|FLOOD\w*|WIRES?|POLE)\b", t) or not re.search(r"WORK|BRIDGE|CONSTRUCTION|SINKHOLE|WASH|REPLACE|REPAIR", t):
            continue
        said = squeeze(f"{t}. {e.get('impact') or ''}")
        start = dt.datetime.fromtimestamp(int(e["timestampMS"]) / 1000)
        end = said_dates(re.sub(r"(?i)\buntil (?:mon|tue|wed|thu|fri|sat|sun)\w*,? ", "until ", said).lower(), now)[1]
        if end is None and now - start < HOURS:
            continue
        cap = lambda x: re.sub(r"[A-Za-z][A-Za-z']*", lambda w: w[0] if re.fullmatch(r"DE|US|SR", w[0]) else w[0].capitalize(), x).strip()
        n = cap(re.sub(r" (?:NORTHBOUND|SOUTHBOUND|EASTBOUND|WESTBOUND)(?:/\w+)?$| \([^)]*\)", "", m[1]))
        add(out, "DelDOT", DELDOT_PAGE, now, dict(road=n, name=n, also=[cap(x) for x in re.findall(r"\(([^)]*)\)", m[1])], frm=cap(m[2]), to=cap(m[3]), start=start, end=end, reason=said),
            near=(float(e["where"]["lon"]), float(e["where"]["lat"]), 4.0))
    return out


# ---- Maryland's road closure service (counties' own entries) ----
# Cecil and Harford counties' roads on our Pennsylvania map. An end decades off is a stand-in: such an entry says nothing of today.
MD_ROADS = "https://mdgeodata.md.gov/appdata/rest/services/SHA_RoadClosure/RoadClosurePublic/MapServer/0/query"


def maryland(js, now):
    out = []
    for f in js["features"]:
        a = f["attributes"]
        if "ClosureTyp" not in a:
            raise Changed("the entries have other fields")
        day = lambda k: dt.datetime.fromtimestamp(a[k] / 1000) if a.get(k) else None
        st, en, why = day("ClosureSta"), day("ClosureEnd"), squeeze(a.get("Comments"))
        if squeeze(a["ClosureTyp"]).lower() != "closed" or not a.get("Pub") or a.get("TestRec") or en is None or st is None or en - st > dt.timedelta(1100) \
                or any(a.get(k) for k in ("Weather", "Accident", "Trees", "Water", "Ice", "Snow", "Parade", "Fire", "Wire", "Debris", "Hazmat")):
            continue
        n = squeeze(a["RoadName"]).title()
        cut = lambda k: squeeze(str(a.get(k) or "").split(",")[0]).title() or None
        add(out, "Maryland DOT", "https://chart.maryland.gov/", now, dict(road=n, name=n, frm=cut("CrossSt1") if cut("CrossSt2") else None, to=cut("CrossSt2") if cut("CrossSt1") else None, start=st, end=en,
            reason=f"{n}: closed, {why or 'no reason given'}"), near=(float(a["Long"]), float(a["Lat"]), 4.0))
    return out


# ---- Tennessee's state parks: the trails they call closed ----
TDEC = "https://services5.arcgis.com/bPacKTm9cauMXVfn/arcgis/rest/services/TDEC_Trail_Closures_Public/FeatureServer/0/query"


def tdec(js, now):
    out = []
    for f in js["features"]:
        p = f["properties"]
        if "TRSTAT" not in p:
            raise Changed("the trails have other fields")
        n = squeeze(p.get("TR_NAME")) or squeeze(p.get("SEGMNT_NAM"))
        if n and f.get("geometry") and re.match(r"(?i)(?:temporarily |permanently )?closed", squeeze(p["TRSTAT"])):
            d = dt.datetime.fromtimestamp(p["EditDate"] / 1000) if p.get("EditDate") else None
            add(out, "Tennessee State Parks", "https://tnstateparks.com/", now, dict(road=n, name=n, start=None, end=None, reason=f"{n}: {squeeze(p['TRSTAT']).lower()}" + (f" (the park's entry of {d:%B %-d, %Y})" if d else "")),
                severity="trail closure", line=shape(f["geometry"]))
    return out


# ---- South Carolina DNR: Jocassee Gorges ----
# The property's page is kept as an ArcGIS item: its cards, of which only those shown to everyone count (a card "CLOSED Until Further
# Notice" waits there for the staff's groups).
JOCASSEE = "https://www.arcgis.com/sharing/rest/content/items/244a7849c8f84d59a31b046ad40e9a8a/data"
JOCASSEE_PAGE = "https://www.arcgis.com/home/item.html?id=244a7849c8f84d59a31b046ad40e9a8a"


def jocassee(js, now, home):
    def cards(o):
        if isinstance(o, dict):
            if (o.get("visibility") or {}).get("access", "default") not in ("default", "public"):
                return
            if isinstance(o.get("markdown"), str):
                yield o["markdown"]
            for v in o.values():
                yield from cards(v)
        elif isinstance(o, list):
            for v in o:
                yield from cards(v)
    texts = [squeeze(re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(c)))) for c in cards(js["values"])]
    if not any("Jocassee" in t for t in texts):
        raise Changed("the page has no text")
    out = []
    for t in (t for t in texts if re.search(r"(?i)alerts? in effect", t)):
        for k, s in notice("", re.sub(r"^.*?ALERTS? IN EFFECT[\s_*\u200b]*|[^\x00-\u2fff]", "", t), now):
            why = next((x for x in sentences(t) if re.search(r"(?i)\bdue to\b", x) and _SHUT.search(x)), "")
            add(out, "South Carolina DNR", JOCASSEE_PAGE, now, dict(k, reason=f"{s} {why}" if why and why not in s else s), within=home)
    return out


# ---- North Carolina's state parks: the notices across the top of each park's page ----
NC_PARK = "https://www.ncparks.gov/state-parks/{}-state-park"
NC_PARKS = {                                            # the parks on our maps: (name, longitude, latitude); each is looked at within 6 miles
    "mount-mitchell": ("Mount Mitchell", -82.265, 35.765), "gorges": ("Gorges", -82.950, 35.090), "chimney-rock": ("Chimney Rock", -82.250, 35.440), "lake-james": ("Lake James", -81.890, 35.730),
    "south-mountains": ("South Mountains", -81.600, 35.600), "grandfather-mountain": ("Grandfather Mountain", -81.810, 36.100), "elk-knob": ("Elk Knob", -81.680, 36.330)}


def nc_park(text, slug, now):
    name, lon, lat = NC_PARKS[slug]
    b = [t for _, t in parse(text).blocks]
    a = next((i for i, t in enumerate(b) if t.startswith("Skip to main content")), None)
    z = next((i for i, t in enumerate(b) if a is not None and i > a and re.match(r"Previous Pause Play|An official website of the State", squeeze(t))), None)
    if a is None or z is None:
        raise Changed("the notices at the top of the page")
    out = []
    for t in b[a + 1:z]:
        for k, s in notice(None, t, now):
            if re.search(r"(?i)\bweather\b|\b(?:snow|ice|icy)\b", s) and k["end"] is None:
                continue                                # (closed for the day's weather)
            add(out, f"{name} State Park", NC_PARK.format(slug), now, dict(k, reason=s), near=(lon, lat, 6.0))
    return out


# ---- Winter travel zones round Jackson: the Teton Conservation District's reference map ----
# The district put the agencies' winter closures for wildlife on one map and calls it unofficial; the Bridger-Teton's are nowhere
# else we may read. Only the zones it calls Closed; the agency and what is still allowed on foot are told in the reason.
TCD_ZONES = "https://services8.arcgis.com/eCLS4f0h0nFFIPhM/arcgis/rest/services/InteragencyTravelZones_2025/FeatureServer/8/query"
TCD_PAGE = "https://www.arcgis.com/home/item.html?id=942a6e4b83ed4fdb9f272ade9e9203b2"      # (with the district's own warning: "unofficial reference")


def travel_zones(js, now):
    out = []
    for f in js["features"]:
        p = f["properties"]
        if "TravelStat" not in p:
            raise Changed("the zones have other fields")
        if squeeze(p["TravelStat"]).lower() != "closed" or not f.get("geometry") or re.search(r"(?i)grand teton|\bGTNP\b|\bGRTE\b", p.get("Admin") or ""):
            continue                                    # (the park's own layer has the park's)
        days = squeeze(p.get("DATES"))
        w = (None, None) if re.match(r"(?i)year.?round", days) else yearly(days, now)
        if w is None:
            continue
        out.append(dict(source="Teton Conservation District", url=TCD_PAGE, name=squeeze(p.get("NAME")), kind="Wildlife closure",
                        reason=f"{squeeze(p.get('Admin'))}: closed {days} for {squeeze(p.get('WhyBecuz')).lower().replace('+', ', ')}; on foot: {squeeze(p.get('NonMotor')).lower()} (the district's unofficial map of the agencies' closures)"[:300],
                        start=w[0], end=w[1], geometry=shape(f["geometry"])))
    one = {}                                            # one row a zone: the district draws some in a dozen pieces
    for z in out:
        one.setdefault((z["name"], z["reason"], z["start"]), []).append(z)
    return [dict(z[0], geometry=shapely.union_all([shapely.make_valid(x["geometry"]) for x in z])) for z in one.values()]


FAILED = set()           # the sources left out of the last rows(), by name
UNOFFICIAL = {"Teton Conservation District"}          # areas its own map calls unofficial, the forest's orders among them (closuretable.AREAS has those)


def _read(what, fn):
    """fn()'s rows; [] with a NOTE when the source can't be read or no longer looks as it did."""
    try:
        return fn()
    except (Changed, KeyError, TypeError, AttributeError, IndexError) as e:
        netfetch.note(f"{what}: the page has changed ({type(e).__name__}: {str(e)[:120]}); its closures are left out, which doesn't say its roads are open")
        FAILED.add(what)
    except Exception as e:                  # noqa: BLE001  not read, and no kept copy
        netfetch.note(f"{what}: not read and no saved copy ({type(e).__name__}: {str(e)[:120]}); left out")
        FAILED.add(what)
    return []


def rows(states, bbox, now):
    out, st = [], set(states)
    parks = homes("park", bbox)
    for code in (c for c in PARKS if c in parks):
        src, home = PARKS[code], parks[code][1]
        js = _read(f"{src}'s alerts", lambda: [data(ALERTS.format(code.lower()), src, list)])
        got = _read(f"{src}'s alerts", lambda: nps_alerts(js[0], code, now, home)) if js else []
        if code == "SEKI":
            tab, open_ = (_read(f"{src}'s road table", lambda: seki_roads(page(SEKI_ROADS, src), now, home)) or ([], set()))
            # the table is kept by the day: a road it calls open is open whatever an alert still says; one both close is told once,
            # with the alert's days
            got = _joined([r for r in got if not any(same_name(r["name"], o) for o in open_)], tab)
            got += _read(f"{src}'s trail closures", lambda: [r for a, why, t, g in _seki(data(SEKI_SHUT.format(1), src, "features", _GEO), now)
                                                           if (r := row(src, CONDITIONS.format("seki"), now, a, f"On the park's map of closed trails: {why}", "trail closure", t, None, line=g))])
        if code == "DEPO":
            # its own line in full; the alert's bare sentence would be a second row of the same road
            got = [r for r in got if r["name"] != "Reds Meadow Road"] + _read(f"{src}'s road", lambda: depo(page(CONDITIONS.format("depo"), src), js[0] if js else [], now, home))
        out += got
    county = homes("county", bbox)
    if "CA" in st and "06063" in county:
        out += _read("Plumas County", lambda: plumas(page(PLUMAS, "Plumas County"), now, county["06063"][1]))
    if "OR" in st:
        out += _read("Oregon DOT (TripCheck)", lambda: tripcheck(data(TRIPCHECK, "Oregon DOT (TripCheck)", "features"), now, bbox))
    if "OR" in st and "41005" in county:
        out += _read("Clackamas County", lambda: clackamas(page(CLACKAMAS, "Clackamas County"), now, county["41005"][1]))
    if "GA" in st and (wmas := homes("ga_wma", bbox)):
        out += _read("Georgia DNR", lambda: georgia(page(GEORGIA, "Georgia DNR"), now, wmas))
    if "PA" in st:
        for k, (_, g) in homes("pa_forest", bbox).items():
            if k in FORESTS:
                src = f"PA DCNR, {k} State Forest"
                out += _read(src, lambda: dcnr(page(ADVISORIES.format(FORESTS[k]), src), k, now, g))
    if "CT" in st:
        for park, at in CT_PARKS.items():
            url = CT_PARK.format(re.sub(r"[^a-z]+", "-", park.lower()))
            line = [] if at else _read(f"CT DEEP's line of {park}", lambda: [_ct_line(park)])
            out += _read(f"CT DEEP, {park}", lambda: ct_park(page(url, "CT DEEP"), park, url, now, line[0] if line else None, at))
    if "WV" in st and (cs := homes("wv_county", bbox)):
        for title, url in _read("West Virginia DOH", lambda: wv_links(page(WV511, "West Virginia DOH"))):
            out += _read(f"West Virginia DOH, {title}", lambda: wv511(_pdf(url, "West Virginia DOH", f"{WV511} {title}"), now, cs))
    if "WY" in st:
        out += _read("WYDOT", lambda: wydot(page(WYOROAD, "WYDOT"), now))
    if "DE" in st:
        out += _read("DelDOT", lambda: deldot(data(DELDOT, "DelDOT", "advisories"), now))
    if "MD" in st:
        out += _read("Maryland DOT", lambda: maryland(data(MD_ROADS, "Maryland DOT", "features", dict(where="ClosureEnd > CURRENT_TIMESTAMP", geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope", inSR=4326,
                     spatialRel="esriSpatialRelIntersects", returnGeometry="false", f="json", outFields="RoadName,ClosureTyp,Comments,ClosureSta,ClosureEnd,Weather,Accident,Trees,Water,Ice,Snow,Parade,Fire,Wire,Debris,Hazmat,Pub,TestRec,CrossSt1,CrossSt2,Lat,Long")), now))
    if "TN" in st:
        out += _read("Tennessee State Parks", lambda: tdec(data(TDEC, "Tennessee State Parks", "features", dict(where="TRSTAT LIKE '%Closed%'", geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope", inSR=4326,
                     spatialRel="esriSpatialRelIntersects", outFields="TR_NAME,SEGMNT_NAM,TRSTAT,EditDate", outSR=4326, f="geojson", geometryPrecision=6)), now))
    if "NC" in st:
        for slug, (n, x, y) in NC_PARKS.items():
            if bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3]:
                out += _read(f"{n} State Park", lambda: nc_park(page(NC_PARK.format(slug), f"{n} State Park"), slug, now))
    if "SC" in st and (pr := homes("sc_property", bbox)):
        out += _read("South Carolina DNR", lambda: jocassee(data(JOCASSEE, "South Carolina DNR", "values", dict(f="json")), now, pr["JOCASSEE"][1]))
    forest_paths(out, bbox)
    b = box(*bbox)
    where = lambda r: r["line"] if r["line"] is not None else r["within"] if r["within"] is not None else Point(r["near"][:2]).buffer(r["near"][2] / 60) if r["near"] is not None else None
    return [r for r in out if (g := where(r)) is None or g.intersects(b)]


_GEO = dict(where="IsVisible='Yes' AND IsPublic='Yes'", outFields="MapLabel,Notes,IsVisible,IsPublic,GDB_To_Date", outSR=4326, f="geojson", geometryPrecision=6)


def _ct_line(park):
    """The trail as DEEP's own trails layer draws it."""
    js = data(DEEP_TRAILS, "CT DEEP trails (geometry)", "features", dict(where="UPPER(TRAILNAME) LIKE '%AIR LINE%' OR UPPER(TRAILNAME) LIKE '%AIRLINE%'" if park.startswith("Air Line")
              else f"TRAILNAME='{park}'", outFields="TRAILNAME", outSR=4326, f="geojson", geometryPrecision=6))
    g = [shape(f["geometry"]) for f in js["features"] if f.get("geometry")]
    return shapely.union_all(g) if g else None


def areas(states, bbox, now):
    """[dict(source, url, name, kind, reason, start, end, geometry)] of the agency's closed areas on a map, the polygons its own."""
    out, parks = [], homes("park", bbox)
    if "WY" in states and _touches(bbox, (-111.0, 43.5, -110.3, 44.15)):
        out += _read("Grand Teton's wildlife closures", lambda: grte_areas(data(GRTE_WILD, "Grand Teton NP", "features", dict(where="1=1",
                     outFields="NAME,CLOSURE_DATE,STATUS,SPECIES,ACTIVITY", outSR=4326, f="geojson", geometryPrecision=6)), now))
        out += _read("the travel zones round Jackson", lambda: travel_zones(data(TCD_ZONES, "Teton Conservation District", "features", dict(where="TravelStat='Closed'", geometry=",".join(map(str, bbox)), geometryType="esriGeometryEnvelope",
                     inSR=4326, spatialRel="esriSpatialRelIntersects", outFields="NAME,DATES,TravelStat,NonMotor,Admin,WhyBecuz", outSR=4326, f="geojson", geometryPrecision=5, maxAllowableOffset=0.0001)), now))
    if "SEKI" in parks:
        out += _read("Sequoia and Kings Canyon's closed areas", lambda: [dict(source=PARKS["SEKI"], url=CONDITIONS.format("seki"), name=a, kind="Area closure", reason=f"On the park's map of closed areas: {why}"[:300], start=t, end=None, geometry=g)
                     for a, why, t, g in _seki(data(SEKI_SHUT.format(2), PARKS["SEKI"], "features", _GEO), now)])
    b = box(*bbox)
    return [a for a in out if a["geometry"].intersects(b)]


def _joined(alerts, table):
    """One row a road and stretch: the table's words and ends where it has a row of the road (it is kept by the day and
    says which stretch), with the alert's days; the alert's own where it says more of the place ("east of ...")."""
    out, used = [], set()
    for t in table:
        i = next((i for i, a in enumerate(alerts) if same_name(t["name"], a["name"]) or _loose(t["name"], a["name"])), None)
        if i is None:
            out.append(t)
            continue
        a = alerts[i]
        used |= {j for j, x in enumerate(alerts) if same_name(x["name"], a["name"])}
        r = dict(t, start=t["start"] or a["start"], end=a["end"] or t["end"])
        if a["side"] or a["frm"] and not t["frm"]:
            r.update({k: a[k] for k in ("frm", "to", "side", "at", "beyond", "within")})
        out.append(r)
    return [a for i, a in enumerate(alerts) if i not in used] + out


FS_ROADS = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/0/query"


def forest_paths(out, bbox):
    """The Forest Service's line of the roads a notice gives by its number, and of Reds Meadow Road, which the map's
    roads call otherwise: put on the rows as `path`. Without an answer the rows stay as they are."""
    want = {}
    for r in out:
        if r["line"] is None and r["severity"] != "trail closure":
            for n in [r["name"], *r["also"]]:
                if (x := number(n)) and x[0] == "fs":
                    want.setdefault(f"id='{x[1]}'", []).append(r)
            if r["source"] in PARKS.values() and r["near"] is not None and r["ends"] is None:
                want.setdefault("UPPER(name)='{}'".format(r["name"].upper().replace("'", "''")), []).append(r)
    if not want:
        return
    b = _read("the Forest Service's road lines", lambda: data(FS_ROADS, "Forest Service roads (geometry)", "features", dict(where=" OR ".join(sorted(want)),
              geometry=",".join(f"{v:.4f}" for v in bbox), geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects", outFields="id,name", outSR=4326, f="geojson", geometryPrecision=6))["features"])
    for w, rs in want.items():
        for r in rs:
            home = r["within"] if r["within"] is not None else Point(r["near"][:2]).buffer(r["near"][2] / 69.05 * 1.2)
            g = [shape(f["geometry"]) for f in b if f.get("geometry") and (w == f"id='{f['properties'].get('id')}'" or w == f"UPPER(name)='{str(f['properties'].get('name')).upper()}'")]
            g = [x for x in g if x.intersects(home)]
            if g and r["path"] is None:
                r["path"] = shapely.union_all(g)


def _touches(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _miles(p, q):
    return float(np.hypot((p[0] - q[0]) * np.cos(np.radians((p[1] + q[1]) / 2)), p[1] - q[1]) * 69.05)


# ---------------------------------------------------------------- a road by its name
_TAIL = re.compile(r"(?i)\s+(road|drive|highway|parkway|lane|avenue|street|boulevard|loop|motorway|trail|byway|grade|route|way)$")
_CHANGES = {"old", "new", "upper", "lower", "little", "big", "north", "south", "east", "west", "left", "right", "middle", "fork", "branch", "ridge", "spur", "extension", "school", "church", "campground", "access"}
_COMMON = {"creek", "lake", "river", "mountain", "valley", "hill", "run", "brook", "pond", "rock", "bear", "pine", "mill", "bridge", "main", "forest", "park", "national", "state", "summit", "point", "spring", "springs", "meadow",
           "camp", "flat", "gap", "hollow", "farm", "town", "high", "long", "deep", "sand", "cold", "river"} | _CHANGES


def words(name):
    """(the words of a road's name, its kind): "Left Branch Young Woman's Creek Rd" -> ((left, branch, young, womans, creek), road)."""
    t = re.sub(r"\([^)]*\)", " ", str(name or "")).lower().replace("‑", "-")
    t = re.sub(r"['’.]", "", t)
    t = " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())
    t = " ".join({"mt": "mount", "mtn": "mountain", "ft": "fort", "cr": "creek"}.get(w, w) for w in t.split())
    last = t.split()[-1] if t else ""
    if last in _TYPE and " " in t:
        t = t[:-len(last)] + _TYPE[last]
    m = _TAIL.search(t)
    return (tuple(t[:m.start()].split()), m[1].lower()) if m else (tuple(t.split()), "")


_STATES = "ca|or|wa|wy|id|vt|ny|nh|ct|ma|pa|nj|de|md|va|wv|nc|tn|sc|ga"


def number(name):
    """The number of a numbered road ("Highway 180", "FSR 18", "Road 995E") with what it is: ("fs" or "", "180")."""
    m = re.fullmatch(rf"(?i)(forest service road|forest road|fs road|fsr|fr|nfsr|road|state route|state highway|highway|hwy|route|rte|county road|cr|sr|us|ss|{_STATES})[\s#-]*(\d+\w*(?:/\d+)?)", squeeze(name).strip(" ."))
    if not m:
        return None
    k = m[1].lower()
    return ("fs" if k in ("forest service road", "forest road", "fs road", "fsr", "fr", "nfsr", "road") else "county" if k in ("county road", "cr", "ss") else "", m[2].upper().lstrip("0"))


def same_name(a, b):
    na, nb = number(a), number(b)
    if na or nb:
        return na == nb
    (wa, ka), (wb, kb) = words(a), words(b)
    return bool(wa) and wa == wb and (ka == kb or not ka or not kb or {ka, kb} & {"loop"} == set())


def _loose(a, b):
    """One name's words are the other's and more ("Moro Rock Loop", "Crescent Meadow Road and Moro Rock Loop")."""
    wa, wb = words(a)[0], words(b)[0]
    return len(wa) > 1 and len(wb) > 1 and (_inside(wa, wb) or _inside(wb, wa))


def _inside(a, b):
    return any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))


def _match(cand, name, small, ends=False):
    """The sets of road lines of `cand` to try for a name: that name; else, on the agency's own land (small), the one longer
    name that holds it ("Warner Valley Road": Chester-Warner Valley Road), never one a word like Old or Upper makes another
    road. A number: the lines that carry it, and with them the lines of those lines' names (the first of the two where the
    closure's ends cut it: OpenStreetMap's Kings Canyon Scenic Byway carries CA 180 for a part of its way only)."""
    num = number(name)
    if num:
        kind, n = num
        hit = np.zeros(len(cand), bool)
        if "ref" in cand:
            sys_ = re.match(rf"(?i)(us|{_STATES})[\s-]*\d", squeeze(name))       # (US 89 isn't WY 89; "Highway 180" may be either)
            sys_ = sys_[1].upper() if sys_ else "(?!CR|NF|FS|FR)[A-Z]+"
            pat = r"\bN?FS?R?\s*0*{}\b" if kind == "fs" else r"(?:^|;)\s*C[RO]\s*0*{}(?![\w/])" if kind == "county" else r"(?:^|;)\s*" + sys_ + r"[ -]?0*{}(?![\w])"
            hit |= cand["ref"].fillna("").astype(str).str.upper().str.contains(pat.format(re.escape(n))).to_numpy()
        if kind == "fs" and "fs_id" in cand:
            hit |= cand["fs_id"].fillna("").astype(str).str.upper().str.lstrip("0").eq(n).to_numpy()
        if kind != "county":
            hit |= np.array([number(x) == num for x in cand["name"].fillna("")], bool)
        if not hit.any():
            return []
        wide = hit | cand["name"].isin(set(cand["name"][hit].dropna())).to_numpy()
        sets = [cand[hit]] + ([cand[wide]] if wide.sum() > hit.sum() else [])
        return sets[::-1] if ends else sets
    w, k = words(name)
    if not w:
        return []
    have = {x: words(x) for x in cand["name"].dropna().unique()}
    one = {x for x, (a, b) in have.items() if a == w and (b == k or not b or not k)} or {x for x, (a, b) in have.items() if a == w}
    if not one and "reservoir" in w and len(w) > 2:      # (Little Grass Valley Reservoir Road is Little Grass Valley Road)
        one = {x for x, (a, b) in have.items() if a == tuple(y for y in w if y != "reservoir") and b == k}
    if not one and (small or len(w) > 1) and any(x not in _COMMON for x in w):
        more = {x for x, (a, b) in have.items() if _inside(w, a) and not (set(a) - set(w)) & _CHANGES and (small or b == k)}
        # an agency's "Lassen National Park Highway" is the map's "Lassen Peak Highway": its own word, and the same kind of road
        own = tuple(x for x in w if x not in _COMMON)
        more = more or {x for x, (a, b) in have.items() if small and own and len(own) < len(w) and k and b == k and _inside(own, a)}
        one = more if len({have[x] for x in more}) == 1 else set()
    return [cand[cand["name"].isin(one)]] if one else []


# ---------------------------------------------------------------- where it is
SNAP = 60.0                    # m: a cross road meets the road, or passes this near it
FAR = 1500.0                   # m: a place a notice names lies this near its road
PATHS = {"path", "footway", "cycleway", "bridleway", "steps"}


def place(row, roads, places=None, more=None):
    """The closed part of the row's road, in the roads' CRS, or None: not found, or its ends not. `roads`: name, highway,
    geometry in a metric CRS; its columns ref, fs_id and bridge are used where it has them. places: named points (name,
    geometry) in the same CRS, for ends that aren't roads ("Meadow Valley"). more: a second set of roads, tried where the
    first doesn't have the road: osm_roads.gpkg has every road by name and no number, 02e's access_roads.gpkg the numbers
    and only some of the roads. A closure at one point ("at the intersection with ...") comes back as a Point."""
    import geopandas as gpd
    crs = roads.crs
    project = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(crs).iloc[0]
    if row.get("line") is not None:
        return project(row["line"])
    if row.get("part"):
        return None
    home, small = None, False
    if row.get("within") is not None:
        home = project(row["within"])
        small = home.area < 5e9                 # (a park, a state forest or wildlife area; not a county)
        home = home.buffer(150)
    elif row.get("near") is not None:
        lon, lat, mi = row["near"]
        home, small = project(Point(lon, lat)).buffer(mi * 1609.344), True
    if home is None:
        return None
    cut = bool(row.get("frm") or row.get("ends"))
    trail = row.get("severity") == "trail closure"
    ask = [row["name"], *row.get("also", [])]
    sets = [r[r.intersects(home)] for r in (roads, more) if r is not None]
    cands = [n if trail else n[~n["highway"].isin(PATHS)] for n in sets]
    if len(cands) == 2 and cut:                 # a number's names, from the set that has the numbers
        ask += sorted({x for n in ask if number(n) for hit in _match(cands[1], n, small)[:1] for x in hit["name"].dropna()})
    cross = gpd.GeoDataFrame(pd.concat([x[["name", "highway", "geometry"]] for x in sets], ignore_index=True), crs=crs)
    # by its name, then by the other names the notice gives it, until one can be laid; from the set that has more of it
    def first(near, cand):
        for n in ask:
            for hit in _match(cand, n, small, cut):
                g = _lay(row, hit, near, cross, places, home, project)
                if g is not None and not g.is_empty:
                    return g
    got = [g for g in (first(near, cand) for near, cand in zip(sets, cands)) if g is not None]
    if not got and row.get("path") is not None:
        g = _lay(row, gpd.GeoDataFrame({"name": [row["name"]], "highway": ["unclassified"]}, geometry=[project(row["path"])], crs=crs), sets[0], cross, places, home, project)
        got = [g] if g is not None and not g.is_empty else []
    return max(got, key=lambda g: g.length, default=None)


def _lay(row, hit, near, cross, places, home, project):
    """The closed part of these road lines, by the row's ends."""
    if row.get("spot") == "bridge":
        b = hit[hit["bridge"].fillna("no").astype(str).ne("no")] if "bridge" in hit else hit.iloc[0:0]
        return b.geometry.iloc[0].centroid if len(b) == 1 else None
    lines_ = [p for g in hit.geometry for p in shapely.get_parts(g) if p.geom_type == "LineString"]
    road = shapely.union_all(lines_)
    if row.get("ends"):
        a, b = (project(Point(*p)) for p in (row["ends"][0], row["ends"][-1]))
        if len(row["ends"]) < 2 or a.distance(b) < 30:
            q = shapely.shortest_line(road, a).coords[0]
            return Point(q) if a.distance(road) < 300 else None
        return _between(lines_, road, a, b, near)
    frm, to = (_anchor(row.get(k), road, cross, set(hit["name"]) | {row["name"]}, places, home) for k in ("frm", "to"))
    if not row.get("frm") and not row.get("to"):
        return _lines(road.intersection(home))
    if row.get("at"):
        return frm
    if frm is not None and to is not None:
        return _between(lines_, road, frm, to, near)
    if row.get("whole"):
        return _lines(road.intersection(home))
    if frm is not None and (row.get("side") or row.get("beyond")):
        return _side(lines_, frm, row.get("side"), near, hit, home)
    if frm is not None and not row.get("to") and _ends_at(lines_, frm):
        return _lines(road.intersection(home))      # "closed beginning at the intersection of ...": the road starts there
    if frm is not None and re.search(r"(?i)\b(?:end of (?:the )?road|road'?s? end|county line|park boundary|forest boundary)\b", str(row.get("to") or "")):
        return _side(lines_, frm, None, near, hit, home)
    return None


def _ends_at(lines_, at):
    """Does the road start (or end) at this point, and not run on past it?"""
    G, _ = _graph(_with(lines_, at), None)
    k = min(G.nodes, key=lambda n: np.hypot(n[0] - at.x, n[1] - at.y), default=None)
    return k is not None and np.hypot(k[0] - at.x, k[1] - at.y) < SNAP and (G.degree[k] == 1 or
        any(G.degree[n] == 1 and np.hypot(n[0] - at.x, n[1] - at.y) < SNAP for n in G.nodes))


def _lines(g):
    p = [x for x in shapely.get_parts(shapely.get_parts(g)) if x.geom_type == "LineString" and x.length > 5]
    return shapely.line_merge(shapely.multilinestrings(p)) if p else None


def _anchor(name, road, cross, own, places, home):
    """The point of `road` where the named cross road meets it, or the nearest to a named place; None."""
    if not name:
        return None
    t = re.sub(r"(?i)\b(?:the|intersection|junction|of|with)\b", " ", str(name)) if re.match(r"(?i)(?:the )?(?:intersection|junction)", str(name)) else str(name)
    trail = re.search(r"(?i)\s+trail\s?head$", t)       # ("the Half Mile Trail trailhead": where that trail leaves the road)
    t = t[:trail.start()] if trail else t
    other = cross[~cross["name"].isin(own)]
    other = other[other["highway"].isin(PATHS | {"track"})] if trail else other
    for x in _match(other, squeeze(t), True) or (_match(other, squeeze(t) + " Trail", True) if trail else []):
        x = x[x.distance(road) <= SNAP]
        if len(x):
            pts = [Point(shapely.shortest_line(road, g).coords[0]) for g in x.geometry]
            # one crossing, or several beside each other (a dual carriageway): two far apart don't tell which
            if max(p.distance(pts[0]) for p in pts) < 400:
                return pts[0]
    if places is not None and len(places):
        w = [k for k in words(re.sub(r"(?i)\b(?:trailhead|lodge|village|campground|area|visitor center|t)$", "", squeeze(t)))[0]]
        if w:
            q = places[places.intersects(home.buffer(FAR))]
            q = q[[tuple(words(n)[0][:len(w)]) == tuple(w) for n in q["name"]]]
            q = q[q.distance(road) <= FAR]
            if len(q):
                pts = [Point(shapely.shortest_line(road, g).coords[0]) for g in q.geometry]
                return pts[0] if max(p.distance(pts[0]) for p in pts) < 1000 else None
    return None


def _with(lines_, *pts):
    """The lines, with a corner where each of the points falls on them (a straight mile has none of its own)."""
    out = list(lines_)
    for p in pts:
        i = int(np.argmin([shapely.distance(g, p) for g in out]))
        d = out[i].project(p)
        if 0.2 < d < out[i].length - 0.2:
            c = [(x, y) for x, y in shapely.get_coordinates(out[i])]
            at = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.array(c), axis=0).T))])
            k = int(np.searchsorted(at, d))
            q = out[i].interpolate(d)
            out[i] = LineString(c[:k] + [(q.x, q.y)] + c[k:])
    return out


def _graph(lines_, near, extra=8.0):
    """The road's pieces, and (dearer) the roads round it that bridge a gap in its name."""
    import networkx as nx
    G = nx.Graph()
    own = set()
    for w, gs in ((1.0, lines_), (extra, [p for g in near.geometry for p in shapely.get_parts(g) if p.geom_type == "LineString"] if near is not None else [])):
        for g in gs:
            c = [(round(x, 1), round(y, 1)) for x, y in shapely.get_coordinates(g)]
            for a, b in zip(c[:-1], c[1:]):
                if a != b and not (w > 1 and G.has_edge(a, b)):
                    d = float(np.hypot(a[0] - b[0], a[1] - b[1]))
                    G.add_edge(a, b, w=w * d, d=d)
                    if w == 1.0:
                        own.add(frozenset((a, b)))
    return G, own


def _between(lines_, road, a, b, near):
    """The road from a to b, along itself; None where it doesn't join them (a road round it is another road)."""
    import networkx as nx
    from scipy.spatial import cKDTree
    lines_ = _with(lines_, a, b)
    pts = np.array(sorted({(round(x, 1), round(y, 1)) for g in lines_ for x, y in shapely.get_coordinates(g)}))
    d, i = cKDTree(pts).query([a.coords[0], b.coords[0]])
    if max(shapely.distance(road, a), shapely.distance(road, b)) > 300 or i[0] == i[1]:
        return None
    G, own = _graph(lines_, near)
    try:
        p = nx.shortest_path(G, tuple(pts[i[0]]), tuple(pts[i[1]]), weight="w")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    e = [(x, y, G.edges[x, y]["d"]) for x, y in zip(p[:-1], p[1:])]
    mine = sum(z for x, y, z in e if frozenset((x, y)) in own)
    if mine < 0.8 * sum(z for *_, z in e):
        return None
    return _lines(shapely.multilinestrings([shapely.linestrings([x, y]) for x, y, _ in e if frozenset((x, y)) in own]))


def _side(lines_, at, side, near, hit, home):
    """The part of the road past `at`: the one that lies on that side of it ("east"), or, with no side said, the one
    that ends without meeting another road (a road beyond a gate goes nowhere else); None when that doesn't tell."""
    import networkx as nx
    cut = [p for g in lines_ for p in shapely.get_parts(shapely.get_parts(g.intersection(home))) if p.geom_type == "LineString"]
    if not cut:
        return None
    G, own = _graph(_with(cut, at), None)
    if not len(G):
        return None
    k = min(G.nodes, key=lambda n: np.hypot(n[0] - at.x, n[1] - at.y))
    H = G.copy()
    H.remove_node(k)
    parts = [G.edge_subgraph([e for n in c for e in G.edges(n)]) for c in nx.connected_components(H) if any(G.has_edge(n, k) for n in c)]
    if not parts:
        return None
    def far(p):
        return max(p.nodes, key=lambda n: np.hypot(n[0] - k[0], n[1] - k[1]))
    if side:
        ax, sg = {"east": (0, 1), "west": (0, -1), "north": (1, 1), "south": (1, -1)}[side.lower()]
        pick = [p for p in parts if sg * (far(p)[ax] - k[ax]) > 0.5 * abs(far(p)[1 - ax] - k[1 - ax])]
    else:
        big = near[~near.index.isin(hit.index) & ~near["highway"].isin(PATHS | {"track", "service"})]
        pick = [p for p in parts if not len(big) or big.distance(Point(far(p))).min() > SNAP]
    if len(pick) != 1 or len(parts) < 2 and not side:
        return None
    return _lines(shapely.multilinestrings([shapely.linestrings([a, b]) for a, b in pick[0].edges]))
