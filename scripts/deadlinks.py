"""No card offers a link known to be dead (2026-12-30): data/links_dead.csv says which, and this is the one place that takes them off the cards.
06_map.py hands it all its layers just before it writes them (creeks, falls, lakes, access sites, trails, closures), tiles.py the land layer's tables.

    links_dead.csv   kind         address: that address alone; pattern: every address that differs from it only by its numbers (pattern()); host: all of a
                                  site whose name is gone
                     link, saw    the address, and what we got ("404", "no such host") and of how many asked
                     day          when it was seen dead
                     replacement  the same thing's address today, where one was looked up and opened; else empty
                     note         what it is

A link with a replacement leads there. Any other is left out: a source's name stays as plain words ("Agency page ↗", "Source page ↗" and the like name
nobody, so they go whole), and a field that holds only an address becomes empty, which every card reads as no link. An address row goes before a
pattern's, a pattern's before its host's. audit/scripts/link_check.py asks the cards' links once a month and proposes rows; nothing adds or takes out a row
by itself. A link that refused us, or didn't answer, is no dead link: it may open for a person."""
import collections, csv, html, os, re
from urllib.parse import urlsplit

TABLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "links_dead.csv")
COLS = ["kind", "link", "saw", "day", "replacement", "note"]
GENERIC = re.compile(r"(?i)^(?:agency|source|iNaturalist|inventory|depth)?\s*(?:page|record|source|link|website)\s*$")
_A = re.compile(r"""(?P<sep>(?:<br>|\s*·\s*)*)<a\b(?P<head>[^>]*?\bhref=)(?P<q>['"])(?P<url>https?://.*?)(?P=q)(?P<tail>[^>]*)>(?P<text>.*?)</a>""", re.S)
_WHOLE = re.compile(r"https?://[^\s<>\"']+$")


def pattern(u):
    """Links that differ only by a number are one: a lake's id, a date, a place on a county's map, an id of letters and digits."""
    s = urlsplit(u)
    tail = re.sub(r"\b(?=[0-9a-f-]*\d)[0-9a-f]{8}(?:-?[0-9a-f]{4,}){1,}\b", "#", f"{s.path}?{s.query}#{s.fragment}", flags=re.I)
    return s.netloc.lower() + re.sub(r"-?\d+(?:[.,]\d+)*", "#", tail)


def _same(u):
    """An address without what makes no difference: http or https, the case of the host, a slash at the end."""
    s = urlsplit(u.strip())
    return s.netloc.lower() + s.path.rstrip("/") + (f"?{s.query}" if s.query else "") + (f"#{s.fragment}" if re.match(r"[/!]", s.fragment) else "")


def table(path=None):
    """{kind: {key: replacement or ""}}"""
    out = {"address": {}, "pattern": {}, "host": {}}
    p = path or TABLE
    if os.path.exists(p):
        with open(p, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                key = {"address": _same, "pattern": pattern, "host": lambda u: urlsplit(u).netloc.lower()}[r["kind"]](r["link"])
                out[r["kind"]][key] = (r["replacement"] or "").strip()
    return out


def today(u, dead):
    """The address a card may offer for u: u itself, its replacement, or "" for a dead one with none."""
    for kind, key in (("address", _same(u)), ("pattern", pattern(u)), ("host", urlsplit(u).netloc.lower())):
        if key in dead[kind]:
            return dead[kind][key]
    return u


def words(s, dead, n):
    """A card's html with its dead links replaced or left out."""
    def one(m):
        was = html.unescape(m["url"])
        now = today(was, dead)
        if now == was:
            return m[0]
        n["replaced" if now else "left out"] += 1
        if now:
            return f"{m['sep']}<a{m['head']}{m['q']}{html.escape(now)}{m['q']}{m['tail']}>{m['text']}</a>"
        name = re.sub(r"\s*↗\s*$", "", m["text"])
        return "" if GENERIC.match(html.unescape(re.sub(r"<[^>]+>", "", name))) else m["sep"] + name
    return _A.sub(one, s)


def clean(x, dead=None, n=None):
    """The links of a table of the map (nested dicts and lists), put right in place. n: a Counter of what was done. Returns x."""
    dead, n = table() if dead is None else dead, collections.Counter() if n is None else n
    if not any(dead.values()):
        return x
    items = x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()
    for k, v in list(items):
        if isinstance(v, str):
            if "http" not in v:
                continue
            if _WHOLE.match(v):
                now = today(v, dead)
                if now != v:
                    n["replaced" if now else "left out"] += 1
                    x[k] = now
            elif "<a" in v:
                x[k] = words(v, dead, n)
        elif isinstance(v, (dict, list)) and k not in ("geometry", "coordinates"):
            clean(v, dead, n)
        elif isinstance(v, tuple) and "http" in repr(v):
            x[k] = clean(list(v), dead, n)
    return x


def say(n):
    return f"links known to be dead (data/links_dead.csv): {n['left out']:,} left out, {n['replaced']:,} led to their present address"
