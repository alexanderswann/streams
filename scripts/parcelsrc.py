"""Which official parcel layer gives owners' names in a county, or why none does: scripts/parcel_sources.csv and
scripts/parcel_gaps.csv, read by 11d_parcels.py (the names), credits.py (the credits page) and the audit's
parcel_coverage.py (every county under every map has one or the other).

Counties are named as 11c_land.py names them ("Swain County, NC", "Covington city, VA", "Capitol Planning Region, CT").

parcel_sources.csv `counties`: the counties a layer is used for, ";"-separated. A statewide layer is written "*, NC":
every county of that state, as the map's land layer finds them at build time, so a new map, or a map that grows into
more counties, takes them with no new list (2026-12-03: hand lists of counties left W NC, all of TN, CA and OR and
most of north Georgia without names). A county parcel_gaps.csv names is left out of a statewide row: a county whose
own terms forbid reuse though its state passes the layer on.

parcel_gaps.csv: the counties with no usable layer and the reason, one of REASONS, with what was checked and when.
"""
import csv, datetime as dt, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
REASONS = {
    "terms forbid": "the official layer's terms restrict or forbid reuse (or need a signed agreement or a fee)",
    "none published": "no official layer publishes owners' names (the county's viewer only, or no layer at all)",
    "blocked": "the publisher's pages or layer could not be read (a login, a bot check or a dead server)",
    "download only": "owners' names are published openly only as a download, not as a layer the build can query",
}


def _read(name):
    p = os.path.join(HERE, name)
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


def state_of(county):
    """"Swain County, NC" -> "NC" """
    m = re.search(r",\s*([A-Z]{2})\s*$", county or "")
    return m.group(1) if m else ""


def norm(county):
    return " ".join((county or "").split()).lower()


def sources():
    return _read("parcel_sources.csv")


def gaps():
    """{county (normalised): row} from parcel_gaps.csv"""
    out = {}
    for r in _read("parcel_gaps.csv"):
        if r.get("reason", "").strip() not in REASONS:
            raise ValueError(f"parcel_gaps.csv: {r.get('county')}: reason {r.get('reason')!r} is not one of {sorted(REASONS)}")
        out[norm(r["county"])] = r
    return out


def tokens(src):
    return [c.strip() for c in (src.get("counties") or "").split(";") if c.strip()]


def covers(src, county, gap=None):
    """Whether the source row is used for this county: named in its list, or its state's "*, XX" with the county not
    in parcel_gaps.csv"""
    gap = gaps() if gap is None else gap
    n = norm(county)
    for t in tokens(src):
        if norm(t) == n:
            return True
        m = re.fullmatch(r"\*\s*,\s*([A-Z]{2})", t)
        if m and m.group(1) == state_of(county) and n not in gap:
            return True
    return False


def day_ask(src):
    """The `day` column read: (what, [fields], the county field or None), or None where the row says nothing"""
    d = (src.get("day") or "").strip()
    if not d:
        return None
    m = re.fullmatch(r"max (\w+)(?: by (\w+))?", d) or re.fullmatch(r"years (\w+);(\w+)", d)
    if not m:
        raise ValueError(f"parcel_sources.csv: {src.get('key')}: day {d!r} is not \"max FIELD\", \"max FIELD by FIELD\" or \"years A;B\"")
    return ("years", list(m.groups()), None) if d.startswith("years") else ("max", [m.group(1)], m.group(2))


def short(county):
    """"Swain County, NC" -> "Swain", as a state's own table names it"""
    return re.sub(r"\s+(county|parish|borough|city|planning region)?\s*,\s*[A-Z]{2}\s*$", "", county or "", flags=re.I).strip()


def day_says(ms, read, today):
    """The day a card gives for a record whose newest entry is of `ms` (milliseconds since 1970), of a copy read on the day
    `read`: that day; "copy <read>" where the publisher has changed its layer since our copy was read; "" for a day that can't
    be (a typing error's year 5004, a placeholder's 1900)"""
    if not isinstance(ms, (int, float)) or isinstance(ms, bool) or not ms or ms != ms:
        return ""
    try:
        d = dt.date(1970, 1, 1) + dt.timedelta(milliseconds=ms)
    except OverflowError:
        return ""
    if d.year < 2000 or d > today + dt.timedelta(days=1):
        return ""
    return f"copy {read.isoformat()}" if read and d > read else d.isoformat()


def years_say(rows, a, b, this):
    """"outlines of 2018 to 2026, owners of the 2025 list" from the years a layer gives its parcels (rows: {a: year, b: year})"""
    def span(k):
        v = sorted({int(r[k]) for r in rows if r.get(k) and 1990 <= int(r[k]) <= this + 1})
        return "" if not v else f"{v[0]}" if v[0] == v[-1] else f"{v[0]} to {v[-1]}"
    x, y = span(a), span(b)
    return ", ".join(([f"outlines of {x}"] if x else []) + ([f"owners of the {y} list"] if y else []))


def statewide(src):
    """the states a row covers whole ("*, XX")"""
    return [m.group(1) for t in tokens(src) for m in [re.fullmatch(r"\*\s*,\s*([A-Z]{2})", t)] if m]


def status(county, srcs=None, gap=None):
    """("source", [keys]) | ("gap", row) | ("missing", None)"""
    srcs = sources() if srcs is None else srcs
    gap = gaps() if gap is None else gap
    keys = [s["key"] for s in srcs if covers(s, county, gap)]
    if keys:
        return "source", keys
    if norm(county) in gap:
        return "gap", gap[norm(county)]
    return "missing", None


# ---- a name as a source publishes it, without the mailing parts some owner fields carry: 11d_parcels.py's parcels beside the water and the page's
# look-up away from it (map_owner.js, which gets these rules from page_table()) ----
# placeholders a source writes for an owner whose name the law withholds (besides the source's own, in the csv)
WITHHELD = re.compile(r"^(confidential|name withheld|withheld|protected|redacted|suppressed|not disclosed|exempt)$", re.I)
KEEP_UPPER = {"LLC", "LLP", "LP", "INC", "LTD", "PC", "PLLC", "II", "III", "IV", "USA", "US", "TR", "TRS", "DBA", "NA",
              "CT", "MA", "VT", "NY", "NC", "GA", "PA", "VA", "WY", "ID", "RI", "TN", "SC", "DE", "MD", "CA", "OR", "WA",
              "AK", "WV", "NJ"}


# the mailing parts some owner fields carry, cut off with all that follows them: a care-of or attention line, a P.O.
# box, a street address, a ZIP code (the popup links the county's record instead; never a mailing address)
MAILING = [re.compile(p, re.I) for p in (
    r"\s*[,;]?\s*\b(c/o|c / o|care of|attn:?|attention)\b.*$",
    r"\s*[,;]?\s*\bp\.?\s*o\.?\s*(box|bx|drawer)\b.*$",
    r"\s*[,;]?\s*\b\d{1,6}[a-z]?\s+(?:[nsew]\.?\s+)?(?:[a-z0-9'.-]+\s+){0,3}(st|street|rd|road|ave|avenue|ln|lane|dr|drive|"
    r"hwy|highway|blvd|boulevard|ct|court|way|pl|place|pike|tpke|turnpike|cir|circle|ter|terrace|pkwy|parkway|trl|trail|"
    r"route|rte|rt)\b\.?.*$",
    r"\s*[,;]?\s*\b\d{5}(-\d{4})?\s*$")]


def unmail(name):
    for rx in MAILING:
        name = rx.sub("", name)
    return name.strip(" ,;&-")


def pretty(name):
    """a name as a source spells it, in capitals or not; capitals are written as a name is (Smith John A & Mary B)"""
    n = " ".join(str(name).replace(" ", " ").split()).strip(" ,;")
    if not n or n.upper() != n or not re.search(r"[A-Z]", n):
        return n
    def word(w):
        core = re.sub(r"[^A-Za-z]", "", w)
        if core.upper() in KEEP_UPPER or (core and not re.search(r"[AEIOUY]", core.upper()) and len(core) > 1):
            return w
        w = w.lower().capitalize() if not w[:1].isdigit() else w.lower()
        w = re.sub(r"^(Mc)([a-z])", lambda m: m.group(1) + m.group(2).upper(), w)
        return re.sub(r"(['-])([a-z])", lambda m: m.group(1) + m.group(2).upper(), w)
    return " ".join(word(w) for w in n.split(" "))


def fill(tpl, props):
    """a template's {FIELD}s from a feature's properties, the field's case as the answer spells it (a layer's
    metadata may say Owner and its answers OWNER: Cherokee County, Georgia)"""
    low = {str(k).lower(): v for k, v in props.items()}
    def val(k):
        v = low.get(k.lower())
        return "" if v is None or v != v or not v else str(v).strip()   # v != v: a missing value read as NaN
    out = re.sub(r"\{([^}]+)\}", lambda m: val(m.group(1)), tpl or "")
    return " ".join(out.split())


def fields_of(*tpls):
    return sorted({m for t in tpls for m in re.findall(r"\{([^}]+)\}", t or "")})


def owner(o, co=""):
    """One name of the owner field and the co-owner's; "" where the field held only a mailing address."""
    o = re.sub(r"\s*(&|\band)\s*$", "", unmail(o), flags=re.I)  # an owner field that runs on into the next
    co = re.sub(r"^\s*(&|and\b)\s*", "", unmail(co), flags=re.I)
    return "" if not o else pretty(o) + (" & " + pretty(co) if co and co.lower() not in o.lower() else "")


def page_table(states):
    """What a map's page needs to ask a county's own public service who owns the land at one spot (map_owner.js; the user, 2026-12-30: owners' names away
    from the water too, "name only"): the layers of parcel_sources.csv used in these states, and the rules above. No names. A county of parcel_gaps.csv
    (its terms forbid it, or nothing is published) is in "no": its card keeps the link to the county's record."""
    s, c, every = [], {}, {}
    for r in sources():
        ts = [t for t in tokens(r) if (state_of(t) or t[-2:]) in states]
        if not ts or r["join"].endswith("~dash"):          # (a key spaced in one table and dashed in the other can't be asked for one at a time)
            continue
        for t in ts:
            (every if t.startswith("*") else c)[t[-2:] if t.startswith("*") else norm(t)] = len(s)
        s.append([r[k] for k in ("name", "publisher", "licence", "terms", "url", "where", "owner", "co_owner", "table", "join", "withheld")])
    return {"s": s, "c": c, "all": every, "no": sorted(n for n, g in gaps().items() if state_of(g["county"]) in every and n not in c),
            "mail": [rx.pattern for rx in MAILING], "held": WITHHELD.pattern, "up": sorted(KEEP_UPPER)} if s else {}
