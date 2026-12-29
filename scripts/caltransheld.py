"""Caltrans' long closures that its Lane Closure System stops listing while the road stays shut (07_road_closures.py).

2026-12-28: Angeles Crest Highway from Newcomb's Ranch to Islip Saddle, shut since 24 December 2025 with no end date,
left the feed between 24 and 28 December 2026, while Caltrans' own road conditions (roads.dot.ca.gov) still said "Is
closed from 3.3 mi east of Newcomb's Ranch to Islip Saddle". LA's new build opened the road and scored 39 reaches beside
it as reached by car (19 of them 10 to 23 points lower). So a full closure without an end date is held once seen, and
when the feed drops it, it stays until the road conditions no longer name it:

  held(copies)            the feed's kept copies -> the long closures in them
  segments(page)          a road conditions page -> the stretches it calls closed, or None when it isn't such a page
  still(rec, segs)        whether one of them is this closure: the same places at both ends (the two services word them
                          differently: "1.8 miles North of Crystal Lake Rd" / "2 mi north of Crystal Lake Rd")
"""
import html as _html
import re

PAGE = "https://roads.dot.ca.gov/roadscell.php?roadnumber={}"
# words that name no place: distances, directions, road types, the page's own
_COMMON = set("""a an and at by east eastbound from in junction jct just mi mile miles near north northbound of on or point
south southbound the to turnoff west westbound rd road st street dr drive ave avenue hwy highway blvd ln lane way pkwy
parkway freeway fwy co county ca sr us i route rte state line""".split())


def places(text):
    """The words of a place name that tell it from another: "Angeles Crest Highway, Route 2" -> angeles, crest, r2."""
    t = _html.unescape(str(text or "")).lower().replace("\u2019", "'").replace("'s", "")
    t = re.sub(r"\b(?:state route|route|rte|sr|us|i|hwy|highway)[\s-]*(\d+)\b", r" r\1 ", t)
    return {w for w in re.findall(r"[a-z][a-z0-9]*", t) if w not in _COMMON and len(w) > 1}


def number(road):
    """ "SR-2" -> "2" """
    m = re.search(r"\d+", str(road or ""))
    return m.group(0) if m else None


def segments(page):
    """[(from, to)] of a road conditions page's closed stretches; [] when it reports none; None when the text isn't a
    road conditions page (an error page is no news of a reopening)."""
    t = re.sub(r"<[^>]*>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", str(page or "")))
    t = re.sub(r"\s+", " ", _html.unescape(t))
    if "latest reported as of" not in t:
        return None
    t = t.split("latest reported as of", 1)[1]
    if not re.search(r"\[IN THE|No traffic restrictions|\bis closed\b", t, re.I):
        return None
    # to the county in brackets, or the dash before the reason
    return [(a.strip(), b.strip()) for a, b in re.findall(r"\bis closed from (.{3,160}?) to (.{3,200}?)\s*(?:\(|- |$)", t, re.I)]


def still(rec, segs):
    """Whether the road conditions' closed stretches (segments()) hold this feed record's closure: a place in common at
    each end, in either direction. An end the feed doesn't name is judged by the other alone."""
    a, b = (places(x) for x in ends(rec))
    for p, q in segs or []:
        for s, e in ((places(p), places(q)), (places(q), places(p))):
            if (a or b) and (not a or a & s) and (not b or b & e):
                return True
    return False


def ends(rec):
    loc = rec["location"]
    return loc["begin"].get("beginLocationName"), loc["end"].get("endLocationName")


def key(rec):
    c = rec["closure"]
    return f"{c['closureID']}/{c['logNumber']}"


def is_long(rec):
    """A full closure of the highway with no end date."""
    c = rec["closure"]
    return c.get("typeOfClosure") == "Full" and c["closureTimestamp"].get("isClosureEndIndefinite") == "true"


def held(copies):
    """{key: record} of the long closures in lists of feed records, the later list's record kept."""
    return {key(r["lcs"]): r["lcs"] for recs in copies for r in recs or [] if is_long(r["lcs"])}


def gone(was, now):
    """The held closures the feed no longer lists, by their number or as another closure of the same stretch."""
    ids = {key(r) for r in now}
    same = {(r["location"]["begin"].get("beginRoute"),) + ends(r) for r in now if r["closure"].get("typeOfClosure") == "Full"}
    return {k: r for k, r in was.items() if k not in ids and (r["location"]["begin"].get("beginRoute"),) + ends(r) not in same}
