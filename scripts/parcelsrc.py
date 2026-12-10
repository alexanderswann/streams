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
import csv, os, re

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
