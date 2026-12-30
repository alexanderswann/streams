"""The Eastern Brook Trout Joint Venture's wild brook trout patches: areas where the states' biologists expect wild brook trout,
Maine to Georgia. A patch is an area, never a fish record of one creek: its catchments with a survey, and those upstream of one,
which take its answer over to the next dam, survey or stream end (EBTJV, "Eastern Salmonid Range Assessment: data sources,
methods, and 2024 dataset summary"). The cards say so (words()).

Two editions are read (troutdata._tu):
  before 2024  Trout Unlimited's portfolio of the patches; its layer gives no year
  2024         EBTJV's own layer, with surveys through 2023; a "P" beside a code marks catchments whose data were more than 10
               years old when the edition was made (from before about 2014), as Patch_Comp counts them ("1.2 = 10; 1.2P = 3").
               The layer has no year of its own a patch, and the method says some P's may be missing

11_context.py reads each reach against both: trout_water, brook_water and trout_water_own with the edition before 2024,
those names with _2024 with the 2024 edition in its place. The score reads one of them (scoring.BROOK_PATCHES), the cards
always the 2024 edition's words."""
import re
import numpy as np, pandas as pd
import troutspecies

EDITION, SURVEYS_TO, OLD_BEFORE = 2024, 2023, 2014
EXPECTED = f"Brook trout expected in this area (EBTJV assessment {EDITION})"
BEFORE = "Wild brook trout patch (EBTJV / Trout Unlimited)"         # the older edition's designation (troutdata._tu)
DROPPED = f"Brook trout expected in this area by an older assessment (EBTJV / Trout Unlimited), not by the {EDITION} one"
STAND_IN = f"Brook trout expected in this area (EBTJV / Trout Unlimited, an assessment before {EDITION})"      # where the 2024 one could not be read
NO_RECORD = "no brook trout record from this creek"
WITH = {"1.1": "brook trout only", "1.2": "with brown trout", "1.3": "with rainbow trout", "1.4": "with brown and rainbow trout"}
COLUMNS = ("trout_water", "brook_water", "trout_water_own")          # what a reach reads, once an edition


def old_share(comp):
    """The share of a patch's catchments whose data were more than 10 years old (P), from Patch_Comp; NaN where it says nothing."""
    n = [(int(k), p) for p, k in re.findall(r"\d(?:\.\d)?(P?)\s*=\s*(\d+)", str(comp))]
    return sum(k for k, p in n if p) / sum(k for k, _ in n) if sum(k for k, _ in n) else np.nan


def says(code, comp):
    """A 2024 patch in words: the trout in it, and how old its data are."""
    s = old_share(comp)
    age = "" if not s > 0 else f"{'' if s == 1 else 'mostly ' if s >= 0.5 else 'partly '}on surveys from before {OLD_BEFORE}"
    return "; ".join(x for x in (WITH.get(str(code)[:3], ""), age) if x)


def is_patch(label):
    """Whether a designation's label is a patch's, of either edition (not a state's own list of wild brook trout water)."""
    return isinstance(label, str) and label.startswith((EXPECTED, BEFORE))


def editions(t):
    """The designated waters t (rows with `edition`, troutdata.waters) as a reach reads them once an edition: the ending of the
    columns they go to, and t without the other edition's patches."""
    return [("", t[t.edition.ne(str(EDITION))]), (f"_{EDITION}", t[t.edition.ne("before")])]


# ---- which lists say that a creek is wild brook trout water (scoring.py sizes it for brook trout) ----
# A list says so where it is a list OF brook trout. One that names other trout beside them says it of small creeks alone: Wyoming's "blue
# ribbon: brook trout, brown trout, lake trout, mountain whitefish, snake river cutthroat" had sized the Snake River (2,707 sq mi) for brook
# trout (the user, 2026-12-29). Measured by the surveys that counted the wild trout, a creek one vote (2026-12-30; central_pa, central_vt,
# jackson, lexington_va, ne_ct, smokies, w_nc): brook trout were half of them or more (troutdata.BROOK_SHARE) on this many of a hundred creeks
# whose lists name other trout too, with the patches of the edition before 2024 (creeks), and with 2024's:
#   draining, sq mi     under 2       2-5      5-10     10-25     25-50  over 50
#   the East's north    95 (714)  89 (309)  76 (183)  54 (125)   34 (51)  10 (24)    2024: 96 91 79 57 43 23
#   GA NC SC TN         61 (137)   49 (58)   11 (25)   12 (12)     0 (1)             2024: 68 48  5 24
#   Jackson's             62 (8)   87 (15)   72 (18)   59 (27)   38 (13)  10 (17)
# At 10-25 it was a toss: in one half of the river basins under half, in the other over. In the four southern states rainbow trout have most
# of the water over 5 sq mi. Lists of brook trout alone, in the north: 98 of 100 under 5 sq mi (806 creeks), 92 at 5-10 (101), 80 at 10-15 (22),
# 73 at 15-20 (11), 60 at 20-25 (5), then too few to tell; Jackson's on 6 creeks of 6 under 15 sq mi, though brook trout are not native there
SHARED_KM2, SHARED_SOUTH_KM2 = 25.9, 12.95       # (10 and 5 sq mi)
SOUTH = frozenset({"GA", "NC", "SC", "TN"})
OTHER_TROUT = frozenset({"rainbow", "cutthroat", "brown", "golden", "gila", "apache", "mexgolden", "lake", "bull", "dolly", "arcticchar"})
_BROOK_AND = re.compile(r"(?i)\bmixed\b|\bwith other trout\b")          # others with them, not named: "Mixed wild trout water", "brook trout with other trout"


def names_trout(label, wild_brook=False):
    """(whether a designation says which trout live there, whether it names brook trout, whether it names or means another trout too).
    wild_brook: its source lists it for wild brook trout, whatever its words are."""
    spp = troutspecies.named(label)
    brook, other = bool(wild_brook) or "brook" in spp, bool(spp & OTHER_TROUT)
    return brook or other, brook, other or brook and bool(_BROOK_AND.search(str(label)))


def brook_lists(t, keys, km2, shared_km2=SHARED_KM2):
    """(brook_water, brook_among) of the reaches `keys` (a Series, named as t's column of them): the designation by which a reach is wild
    brook trout water, and else the one that names brook trout there all the same. t: the designations each reads (label, broad,
    wild_brook), the first to show first; km2: the size of the stream each reach is a piece of (11_context.py's stream_size);
    shared_km2: up to what size a list that names other trout too says it there (SHARED_SOUTH_KM2 in the SOUTH).
    What the creek's own lists say of its trout goes before an area's (a patch, a catchment): brown trout water of Class A in a brook trout
    patch is no brook trout water. Where they, all together, name brook trout alone it is, and under shared_km2 where they name others too."""
    key, none = keys.name, pd.Series(None, index=keys.index, dtype=object)
    if not len(t):
        return none, none.copy()
    says = {k: names_trout(*k) for k in set(zip(t.label, t.wild_brook.astype(bool)))}
    say = np.array([says[k] for k in zip(t.label, t.wild_brook.astype(bool))], bool)
    q = pd.DataFrame(dict(key=t[key].to_numpy(), label=t.label.to_numpy(object), area=t.broad.astype(bool).to_numpy(), brook=say[:, 1], other=say[:, 2]))[say[:, 0]]
    q = q[q.area == q.key.map(q.groupby("key").area.min())]             # its own lists, or the areas' where it has none
    who = q.groupby("key")[["brook", "other"]].any()
    small = pd.Series(np.broadcast_to(np.asarray(km2, float) < np.asarray(shared_km2, float), len(keys)), index=keys.to_numpy()).reindex(who.index)
    ours = who.index[who.brook & (~who.other | small)]
    water = keys.map(q[q.brook & q.key.isin(ours)].groupby("key").label.first())
    return water, keys.map(t[t.wild_brook.astype(bool)].groupby(key).label.first()).where(water.isna(), None)


def for_score(s, edition):
    """s (reaches or drops with 11_context.py's columns) as the score reads it: as it is with the edition "before 2024", with
    the _2024 columns in place of today's with "2024". A patch the 2024 edition dropped then lifts nothing any more, and lowers
    nothing: its reaches read as any creek nobody has looked at. Where trout were found and no later survey found none, the
    dropped patch still counts as trout water: a proven trout creek keeps its bonus. A table without the columns (written before
    both editions were read) stays as it is."""
    if edition != str(EDITION) or f"trout_water_{EDITION}" not in s:
        return s
    was, now = s["trout_water"], s[f"trout_water_{EDITION}"]
    found, none = (pd.to_numeric(s[c], errors="coerce") if c in s else pd.Series(np.nan, index=s.index) for c in ("trout_found", "trout_absent"))
    keep = was.map(is_patch).astype(bool) & now.isna() & found.notna() & (none.isna() | (found >= none))
    new = {c: s[f"{c}_{EDITION}"] for c in COLUMNS if f"{c}_{EDITION}" in s}
    for c in set(new) - {"brook_water"}:
        new[c] = new[c].where(~keep, s[c])
    return s.assign(**new)


def words(s, records=True):
    """(trout_water, brook_water) as the cards say them, for a table of reaches or drops with 11_context.py's columns: the 2024
    edition's patches; a reach only the older edition covers says that, where the score still reads that edition; and a
    patch on a creek with no brook trout on record, nor on a state's own list, says so (records: the table holds the creek's
    records). A table written before both editions were read keeps its words."""
    def col(c):
        return s[c] if c in s else pd.Series(None, index=s.index, dtype=object)
    none = records & ~(col("spp_found").fillna("").astype(str).str.contains(r"\bbrook\b") | col("brook_found").notna() | col("brook_list").notna())
    # (the brook trout's: the list that makes the reach brook trout water, else the one that only names them there)
    said = lambda c: col(c) if c != "brook_water" else col(c).where(col(c).notna(), col("brook_among"))
    said_2024 = lambda c: col(f"{c}_{EDITION}") if c != "brook_water" else col(f"{c}_{EDITION}").where(col(f"{c}_{EDITION}").notna(), col(f"brook_among_{EDITION}"))
    out = []
    for c in COLUMNS[:2]:
        now, was = said_2024(c), said(c)
        t = [n.replace(BEFORE, STAND_IN) if isinstance(n, str) else DROPPED if str(w).startswith(BEFORE) and f"{c}_{EDITION}" in s else w for n, w in zip(now, was)]
        out.append(pd.Series([f"{x}; {NO_RECORD}" if q and isinstance(x, str) and x.startswith((EXPECTED, DROPPED, STAND_IN)) else x
                              for x, q in zip(t, none)], index=s.index, dtype=object))
    return out
