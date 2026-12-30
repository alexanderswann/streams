"""A dam upstream whose releases can raise the water on a reach: the card's warning to a person standing in it (2026-12-30),
"Dam 5 mi upstream (Gathright Dam, 257 ft): the water can rise quickly". The National Inventory of Dams holds 92,632 dams; most
are farm ponds and flood-retarding dams that nobody opens. The line is for the few that people work, as far down as their water
is most of the creek's.

  the dam     high hazard class; 25 ft or higher, holding 1,000 acre-feet or more, draining 10 sq mi or more; with a powerhouse
              or gates the inventory names. Not the watershed dams of the Department of Agriculture, whose open pipes let out
              what the rain brings; nor a pumped-storage plant's upper pool or a pond on a side creek, whose water goes
              down a tunnel (the 10 sq mi)
  the reach   25 mi down the drawn creek at most, while the dam drains half or more of what the creek drains, and above the next
              long lake (half a mile of the creek's line in it): there the rise is gone. The nearest such dam is named

Tested on the gauges (three summers to 2026, 15-minute levels; a rise of 6 in or more within an hour on a day when nine of ten free
creeks around did not rise by 2.5): 10 of the 13 gauges the rule marks had one, 45 in all, and 7 of 16 on free creeks, 30 in all (20
of them at two); the 5 gauges further down or with less of the dam's water 5. How often depends on the year: below Philpott Dam
the Smith River rose so on 88 of 93 summer days of 2019, 1.6 ft in an hour as a rule, 7 mi down too, and on none of 2022 or 2026.
So the card says "can". A dam outside the map isn't seen, nor a small plant (Niagara, 425 acre-feet) or one of a lower class."""
import os, re
import numpy as np, pandas as pd, shapely

URL = "https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/NID_v1/FeatureServer/0"
FIELDS = "NIDID,NAME,NID_HEIGHT,MAX_STORAGE,DRAINAGE_AREA,PURPOSES,OUTLET_GATES,HAZARD_POTENTIAL,BUILT_UNDER_SEC_OF_AG_AUTH"
WHERE = "HAZARD_POTENTIAL = 'High' AND NID_HEIGHT >= 25"
MIN_FT, MIN_AF, MIN_SQMI = 25, 1000, 10
MAX_MI, SHARE, LAKE_M = 25.0, 0.5, 800.0
AT_M = 1000.0           # the inventory's point lies on the crest or beside the lake: the creek below is looked for this far around it,
FIT = 1.25              # and is the one that drains as much as the dam, within this
MI, SQMI = 1609.344, 2.58999
GATES = r"(?i)tainter|slide|lift|valve|bascule|roller|drum|needle|other controlled"


def worked(d):
    """Per dam of the inventory: do people let its water out, and is it enough to be felt?"""
    num = lambda c: pd.to_numeric(d[c], errors="coerce").fillna(0)
    out = d.OUTLET_GATES.fillna("").str.contains(GATES) | d.PURPOSES.fillna("").str.contains("(?i)hydroelectric")
    return (out & d.HAZARD_POTENTIAL.eq("High") & (num("NID_HEIGHT") >= MIN_FT) & (num("MAX_STORAGE") >= MIN_AF)
            & (num("DRAINAGE_AREA") >= MIN_SQMI) & ~d.BUILT_UNDER_SEC_OF_AG_AUTH.eq("Yes")).to_numpy(bool)


def reach_at(p, km2, geo, full, in_lake, tree):
    """The reach that takes the water of a dam at p draining km2: (reach, how far along it the dam stands), or (-1, 0)."""
    k = tree.query(p, predicate="dwithin", distance=AT_M)
    k = k[~in_lake[k] & (full[k] >= km2 / FIT) & (full[k] <= km2 * FIT)]
    if not len(k):
        return -1, 0.0
    i = int(k[np.argmin(shapely.distance(geo[k], p))])
    return i, float(shapely.line_locate_point(geo[i], p, normalized=True))


def below(points, km2, geo, full, in_lake, into, at):
    """Per reach (geo, metric; full: its whole drainage, km2; into, at: barriers.joins()) the nearest dam whose water reaches its
    middle: (the dam's row or -1, miles down from it)."""
    dam, far, length, tree = np.full(len(geo), -1), np.full(len(geo), np.inf), shapely.length(geo), shapely.STRtree(geo)
    for r, (p, a) in enumerate(zip(points, km2)):
        i, t = reach_at(p, a, geo, full, in_lake, tree)
        m, lake, seen = 0.0, 0.0, set()                       # m: metres from the dam to the place t on reach i
        while i >= 0 and i not in seen and m <= MAX_MI * MI:
            seen.add(i)
            lake = lake + (1 - t) * length[i] if in_lake[i] else 0.0
            if a < SHARE * full[i] or lake >= LAKE_M:
                break
            mid = m + (0.5 - t) * length[i]
            if t < 0.5 and not in_lake[i] and mid <= MAX_MI * MI and mid < far[i]:
                dam[i], far[i] = r, mid
            m += (1 - t) * length[i]
            i, t = int(into[i]), float(at[i])
    return dam, far / MI


def words(name, ft, mi):
    n = re.sub(r"\s+", " ", str(name or "")).strip()
    n = n.title() if n.isupper() else n
    where = "just upstream" if mi < 0.1 else f"{mi:.1f} mi upstream" if mi < 2 else f"{mi:.0f} mi upstream"
    return f"Dam {where} ({n + ', ' if n else ''}{ft:.0f} ft): the water can rise quickly"


def lines(d, s, into, at):
    """Per reach of s (area_full_km2, in_lake, geometry) its line, or None. d: the inventory's dams, in the CRS of s."""
    d = d[worked(d)].reset_index(drop=True) if len(d) else d
    out = [None] * len(s)
    if not len(d):
        return out
    lk = s.in_lake.fillna(False).astype(bool).to_numpy() if "in_lake" in s else np.zeros(len(s), bool)
    dam, mi = below(d.geometry.values, pd.to_numeric(d.DRAINAGE_AREA).to_numpy(float) * SQMI, s.geometry.values,
                    s.area_full_km2.fillna(0).to_numpy(float), lk, into, at)
    for i in np.flatnonzero(dam >= 0):
        out[i] = words(d.NAME.iat[dam[i]], float(d.NID_HEIGHT.iat[dam[i]]), mi[i])
    return out


def on_cards(dirs, sids):
    """The lines of 11g_barriers.py's tables (barriers_streams.csv, du) for these reaches; None where there is none, or the table is older."""
    of = {}
    for d in dirs:
        p = f"{d}/barriers_streams.csv"
        t = pd.read_csv(p, usecols=lambda c: c in ("sid", "du")) if os.path.exists(p) else ()
        if "du" in t:
            of.update((k, v) for k, v in zip(t.sid, t.du) if isinstance(v, str))
    return [of.get(k) for k in sids]
