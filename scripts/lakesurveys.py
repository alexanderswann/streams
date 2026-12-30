"""What the fish records of a lake come to, for the lake cards (maplakes.py): the newest evidence writes the headline, the
colour, the tooltip and what the species filter finds, so that the four agree (2026-12-29: 107 cards said "Trout stocked or
recorded here" over a newest survey that caught none).

A record that found trout says trout were there that year. A survey that found none says so only where it could have caught
one: with nets, electrofishing or hook and line (CAUGHT, read in the record's own words). One that only looked, as a frog
survey does, or that doesn't say how, leaves the headline to the last record of trout. No record at all is never "no trout".
A record good only to 0.75 mi (05d_lakes.py's "near") may be another water's: it stands on the card and decides nothing.

CDFW's surveys of its high mountain lakes (ds102: 12,308 of 9,015 waters, 1995 on; data/ca_high_lakes.csv, made by
tools/ca_high_lakes.py) come with the number, area and point of the water surveyed and with the method. Its crews surveyed
every pool, so a big lake's shore holds the surveys of the ponds beside it: taken by position alone, 750 of those waters lent
their "no fish" (and their fish) to the lake next to them, and 8,509 of the 9,353 surveys that found none had only looked from the
shore (French Lake, 352 acres: one survey, 24 rainbow trout netted in 2013; the "no fish caught" of 2002, 2005 and 2018 on its
card were those of three ponds)."""
import csv, datetime, os, re
import numpy as np, geopandas as gpd

THIS_YEAR = datetime.date.today().year
OLD = 2000                 # a last record before this year is said with its year in the tooltip too
CAUGHT = re.compile(r"(?i)electro-?fish|\bnets?\b|\bnetting\b|\bseine|hook and line|\bangling\b")
LOOKED = re.compile(r"(?i)\bby eye\b|\bvisual|part of the lake")
HOW = {"g": "gill nets", "h": "hook and line", "e": "electrofishing"}
EYE = "by eye, no net set"
CDFW = "CDFW lake survey"
TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "ca_high_lakes.csv")
FROGS = ("CDFW took or is taking the trout out of this lake for mountain yellow-legged frogs (on its list of June 2025, "
         "which says most of its lakes have no fish now)")


# ---- CDFW's high mountain lakes ----
def high_lakes(crs, bounds):
    """The table's waters inside bounds (crs) as points in crs: id, name, ha, surveys ({year: (how, found)}), frogs."""
    if not os.path.exists(TABLE):
        return None
    w, s, e, n = gpd.GeoSeries.from_xy([bounds[0], bounds[2], bounds[0], bounds[2]], [bounds[1], bounds[3], bounds[3], bounds[1]],
                                       crs=crs).to_crs(4326).total_bounds
    with open(TABLE, newline="", encoding="utf-8") as f:
        t = [r for r in csv.DictReader(f) if w <= float(r["lon"]) <= e and s <= float(r["lat"]) <= n]
    if not t:
        return None
    g = gpd.GeoDataFrame(dict(id=[int(r["id"]) for r in t], name=[r["name"] or None for r in t], ha=[float(r["ha"]) for r in t],
                              surveys=[{int(x[:4]): (x[4:-1], x[-1]) for x in r["surveys"].split()} for r in t],
                              frogs=[r["frogs"] == "1" for r in t]),
                         geometry=gpd.points_from_xy([float(r["lon"]) for r in t], [float(r["lat"]) for r in t]), crs=4326)
    return g.to_crs(crs)


def is_lake(d, ha, lake_ha, same_name):
    """Whether a water of ha hectares whose point lies d metres outside the drawn lake (0: in it) is that lake by its size: in it,
    unless it is a pool (under 0.15 of its size: drawn() then looks for a better one first); beside it only where it shares the name, or is of that size and as near as
    the water is wide (a point 30 m off a 34-acre lake's outline is the lake's, one 60 m off a quarter-acre pond's another
    pond's; an outline drawn at low water is smaller than CDFW's, never much bigger). Over 150 m off, name and size both
    (Rubicon Reservoir's point lies 1,030 ft from its water)."""
    r = ha / lake_ha if lake_ha > 0 else 0
    if d <= 0:
        return r >= 0.15
    if same_name:
        return r >= 0.3 if d <= 150 else 0.5 <= r <= 2
    return 0.5 <= r <= 4 and d <= 0.5 * (max(ha, lake_ha) * 1e4) ** 0.5


def drawn(hl, lk, same, within=2000):
    """For each of the table's waters the position in lk of the drawn lake it is, or -1. same(name, i): whether it has lake i's name.
    A pool within an outline is a part of that lake where no other drawn lake is of its size (trout in a part are trout in the lake; a
    survey of a part that found none decides nothing: verdict). Of 12 such pools on the California maps (2026-12-29) none had a better
    lake, and three with golden trout lie in wet meadows that NHD draws as lakes."""
    out = np.full(len(hl), -1)
    i, j = lk.sindex.query(hl.geometry.values, predicate="dwithin", distance=within)
    for k in set(i.tolist()):
        at = [(lk.geometry.iat[q].distance(hl.geometry.iat[k]), q) for q in j[i == k]]
        ok = [(d, q) for d, q in at if is_lake(d, hl.ha.iat[k], lk.ha.iat[q], same(hl["name"].iat[k], q))]
        ok = ok or [(d, q) for d, q in at if d <= 0]
        if ok:
            out[k] = min(ok)[1]
    return out


def words(label, how, found, part=False):
    """(the record's line, whether it found trout): a survey that found none says how it looked, and where only a part of the
    lake was surveyed (part: one basin of a lake drawn as one); one that found trout of no named species (hybrids, or "trout"
    alone) is no survey without trout, as its line had it."""
    some = ", in part of the lake" if part else ""
    if found in "xu":
        return re.sub(r":.*", ": " + ("trout hybrids" if found == "x" else "trout, the kind not told"), label) + some, True
    if found == "t":
        return label + some, True
    by = (EYE if how == "v" else " and ".join(HOW[h] for h in how)) + some
    if how == "v":
        label = label.replace(" caught", " seen")
    return (label[:-1] + f"; {by})" if label.endswith(")") else f"{label} ({by})"), False


# ---- the verdict ----
def could_catch(label):
    """Whether a survey that found no trout could have caught one: its own words name nets, electrofishing or a line."""
    return bool(CAUGHT.search(label)) and not LOOKED.search(label)


def _kind(labels):
    """What the records name, for the headline: "Trout", or the salmon, whitefish or cisco where that is all they name."""
    import troutspecies
    if any(re.search(r"(?i)trout|\bchar\b|dolly varden|steelhead|\b(?:BKT|BNT|BRT|RBT|LAT)\b", x) for x in labels):
        return "Trout"
    n = [troutspecies.NAMES[s] for s in troutspecies.SPECIES if any(s in troutspecies.named(x, "kokanee") for x in labels)]
    return " and ".join(n[:2]).capitalize().replace("chinook", "Chinook").replace("atlantic", "Atlantic") if n else "Trout"


def verdict(events):
    """events: (year or 0, line, found trout, a stocking, near) per record. -> dict(cls, head, short, since, show):
      cls    fish  the newest evidence is of trout; none  the newest survey that could have caught one caught none; unknown  neither
      head   the headline, short the tooltip's words
      since  records of trout older than this year count no longer for the species filter (0: all count)
      show   the lines the headline rests on, which the card must not cut off"""
    own = [e for e in events if not e[4]]
    pos = [e for e in own if e[2]]
    net = max((e for e in own if not e[2] and e[0] and could_catch(e[1])), default=None, key=lambda e: e[0])
    if pos:
        top = max(pos, key=lambda e: (e[0], e[3]))
        y = top[0]
        kind = _kind([e[1] for e in pos])
        if net and net[0] > y:
            did = "stocked" if top[3] else "found"
            head = f"{kind} {did} until {y}, none caught in {net[0]}" if y else f"{kind} once {did} (year not known), none caught in {net[0]}"
            return dict(cls="none", head=head, short=f"no trout caught in {net[0]}", since=net[0], show=[top[1], net[1]])
        if top[3] and y >= THIS_YEAR - 1:
            return dict(cls="fish", head=f"{kind} stocked here", short=f"{kind.lower()} stocked", since=net[0] if net else 0, show=[top[1]])
        did = "stocked" if top[3] else "recorded"
        when = f"last in {y}" if y else "year not known"
        return dict(cls="fish", head=f"{kind} {did} here, {when}", short=f"{kind.lower()} {did}" + (f", {when}" if 0 < y < OLD else ""),
                    since=net[0] if net else 0, show=[top[1]])
    if net:
        return dict(cls="none", head=f"No trout caught in the survey of {net[0]}", short=f"no trout caught in {net[0]}", since=net[0], show=[net[1]])
    seen = max((e for e in own if e[0] and LOOKED.search(e[1])), default=None, key=lambda e: e[0])
    if seen and "part of the lake" in seen[1]:
        return dict(cls="unknown", head=f"No {'fish' if 'no fish' in seen[1] else 'trout'} found in {seen[0]}, but only part of the lake was looked at",
                    short="no trout record", since=0, show=[seen[1]])
    if seen:
        return dict(cls="unknown", head=f"No fish seen in {seen[0]}, but nobody fished for them" if "no fish" in seen[1] else
                    f"No trout seen in {seen[0]}, but nobody fished for them", short="no trout record", since=0, show=[seen[1]])
    if own:
        return dict(cls="unknown", head="No trout in the agency's records here", short="no trout record", since=0, show=[])
    if events:
        return dict(cls="unknown", head="No record for this lake itself, only one near it", short="no trout record", since=0, show=[])
    return dict(cls="unknown", head="No fisheries agency record", short="no trout record", since=0, show=[])


def lines(events, show, n=5):
    """Every record's line once, newest first, those the headline rests on (show) among the first n: the card shows n."""
    out = list(dict.fromkeys(e[1] for e in sorted(events, key=lambda e: -e[0])))
    must = [x for x in show if x in out[n:]]
    top = out[:n - len(must)] + must
    return top + [x for x in out if x not in top]
