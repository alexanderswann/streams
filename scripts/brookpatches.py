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
    out = []
    for c in COLUMNS[:2]:
        now, was = col(f"{c}_{EDITION}"), col(c)
        t = [n.replace(BEFORE, STAND_IN) if isinstance(n, str) else DROPPED if str(w).startswith(BEFORE) and f"{c}_{EDITION}" in s else w for n, w in zip(now, was)]
        out.append(pd.Series([f"{x}; {NO_RECORD}" if q and isinstance(x, str) and x.startswith((EXPECTED, DROPPED, STAND_IN)) else x
                              for x, q in zip(t, none)], index=s.index, dtype=object))
    return out
