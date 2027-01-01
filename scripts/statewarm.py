"""The streams a state's own rules call warm water, against the reaches of a map.

The user, 2026-12-31 ("Halve it"): where a state lists a stream as warm-water habitat and we hold no trout record on it, the fish score is
halved, as where the summer water is estimated at 74 F or more (scoring.warm_factor), and never twice. Before that 61 of the 147 miles of such
streams without a record scored 60 or more on Vermont's map (Lemon Fair River, Otter Creek, East Creek).

The list is a legal class, not a measurement, so any record of trout outweighs it: a find of any year, a list of trout waters, a stocking.
A creek nobody surveyed is marked down only because the state itself says it is warm.

LISTS: state -> (its name, the list in data/). One state so far; another one's list is another question for the user.
Vermont: Appendix A of its Water Quality Standards (Environmental Protection Rule Chapter 29A), written out by hand from the rule as EPA posts
it (read 2026-12-30; inventory row VT-642a83bb): data/vt_warm_waters.csv, streams only. A limit in the text (a dam, an outfall, a road) is a
line of longitude or latitude there, good to about half a mile.
"""
import os
import numpy as np, pandas as pd

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LISTS = {"VT": ("Vermont", "vt_warm_waters.csv")}
# any of these says trout are, were or are put there: the list doesn't lower that reach
RECORDS = ("trout_found", "trout_water", "trout_stocked", "trout_survey", "brook_found", "stock_prog", "stock_until")
# ... and so does a record the card tells in trout_ev whose place on the creek isn't known (an angler's catch known by its town, a survey known by
# its creek alone, a biologist's account): no score reads those, but where one stands the card can't say "we have no record of trout here"
# (2026-12-31: 35 of the 135 miles halved on Vermont's map, on Otter Creek and the Winooski and Lamoille Rivers)
TOLD = "trout_ev"


def told(text):
    """Does the card's trout line (11_context.py's summary: records parted by " · ") name a find, beside surveys that found none?"""
    return any(p.strip() and "no trout" not in p.lower() for p in text.split(" · ")) if isinstance(text, str) else False


def listed(names, lon, lat, table):
    """Per reach the row of the list it falls under (-1: none): its name, inside the row's limits. A row of season "none" is none."""
    out = np.full(len(names), -1)
    names, lon, lat = np.asarray(names, object), np.asarray(lon, float), np.asarray(lat, float)
    for i, r in enumerate(table.itertuples()):
        if r.season == "none":
            continue
        k = names == r.name
        for v, lim, up in ((lon, r.west, True), (lat, r.south, True), (lon, r.east, False), (lat, r.north, False)):
            if np.isfinite(lim):
                k &= (v >= lim) if up else (v <= lim)
        out[k] = i
    return out


def states_at(points):
    """The state each of these points (a GeoSeries) lies in."""
    import troutkinds
    return np.asarray(troutkinds.state_at(points), object)


def mark(s, state_at=states_at):
    """Per reach of s (a GeoDataFrame with name) the name of the state that lists its water as warm, None elsewhere. The state's
    list speaks for its own creeks only: New York's and Pennsylvania's Otter Creeks are none of Vermont's."""
    out = np.full(len(s), None, object)
    pts = s.geometry.representative_point()
    ll = pts.to_crs(4326)
    for code, (state, path) in LISTS.items():
        k = np.flatnonzero(listed(s["name"], ll.x, ll.y, pd.read_csv(os.path.join(DATA, path))) >= 0)
        if len(k):
            k = k[np.asarray(state_at(pts.iloc[k]), object) == code]
            out[k] = state
    return pd.Series(out, index=s.index, dtype=object)


def lowers(s):
    """Per reach of s with mark()'s column warm_list: is it marked down for the list (listed, and no record of trout)?"""
    if "warm_list" not in s:
        return np.zeros(len(s), bool)
    known = np.zeros(len(s), bool)
    for c in RECORDS:
        known |= s[c].notna().to_numpy() if c in s else False
    if TOLD in s:
        known |= s[TOLD].map(told).to_numpy(bool)
    return s["warm_list"].notna().to_numpy() & ~known
