"""Fish samples a source places by the number of an NHDPlus V2 line (its COMID) and no coordinates (2026-12-29: 1,090 of
the southern Appalachian brook trout samples, all of Georgia DNR's and the North Carolina Wildlife Commission's, were
dropped for want of a latitude). Such a sample was taken somewhere on that line, between two confluences: it stands for
the line, not for a point, and counts for the reaches that lie on it and no further.

  lines()          the map's NHDPlus V2 lines by COMID (02b_download_flow.py's nhdplus_v2.gpkg), None where a map has none
  place(...)       which samples go on their line, and the line's middle: only where the stream's name agrees with the
                   line's, or one of them has none
  reaches_on(...)  the reaches that lie on a line: the drawn channels are not NHDPlus's lines, so a reach is on the line
                   whose drainage and place fit its own (flowlib.match_points, as the flow model's lines are matched)
"""
import functools
import os
import re
import geopandas as gpd
import numpy as np
import pandas as pd
from config import CRS, SHARED
from waternames import KIND_WORDS, same_water

NEAR_M = 150.0            # a line's middle this near a reach of the right size: that reach is on it (flowlib.match_points' own)
RATIO = (0.3, 1.6)        # ... the reach's drainage against the line's


@functools.lru_cache(maxsize=1)
def lines():
    p = f"{SHARED}/flow/nhdplus_v2.gpkg"
    if not os.path.exists(p):
        return None
    return gpd.read_file(p).to_crs(CRS).drop_duplicates("comid").reset_index(drop=True)


def names_agree(a, b):
    """Two names that are one stream's (waternames.same_water), also with a note in brackets that is part of the name
    ("Pigeon River (West Fork)") or the words run together ("Salt Rock Branch", "Saltrock Branch"). True where either
    has no name: the line's number is then all there is, and enough."""
    a, b = ("" if pd.isna(x) else re.sub(r"[()\[\]]", " ", str(x)).strip() for x in (a, b))
    if not a or not b:
        return True
    one = lambda n: "".join(w for w in re.sub(r"[^a-z ]", " ", n.lower()).split() if w not in KIND_WORDS)
    return same_water(a, b) or (one(a) == one(b) != "")


def place(comid, water):
    """For each sample (its COMID, its stream's name): the middle of its line, None where the map has no such line or the
    line is another stream's; a GeoSeries in the samples' index."""
    comid = pd.to_numeric(pd.Series(comid), errors="coerce")
    v2 = lines()
    out = gpd.GeoSeries([None] * len(comid), index=comid.index, crs=CRS)
    if v2 is None or not len(comid):
        return out
    by = v2.set_index("comid")
    for i, (c, w) in zip(comid.index, zip(comid, water)):
        if pd.notna(c) and c in by.index and names_agree(w, by.gnis_name[c]):
            g = by.geometry[c]
            g = max(g.geoms, key=lambda x: x.length) if g.geom_type.startswith("Multi") else g
            out[i] = g.interpolate(0.5, normalized=True)
    return out


def reaches_on(reaches, area, comids, water):
    """{(comid, water): which reaches (a boolean array) lie on that line}, for samples' lines and streams' names; a
    reach named as another stream never. reaches: lines in the map's CRS with a name; area: their whole drainage, km2."""
    from flowlib import match_points
    v2 = lines()
    want = sorted({(int(c), "" if pd.isna(w) else str(w)) for c, w in zip(comids, water)})
    if v2 is None or not len(reaches):
        return {k: np.zeros(len(reaches), bool) for k in want}
    reaches, area = reaches.reset_index(drop=True), np.asarray(area, float)
    on = match_points(reaches.geometry.interpolate(0.5, normalized=True), area, v2).to_numpy()
    by = v2.set_index("comid")
    out = {}
    for c, w in want:
        ours = np.array([names_agree(n, w) or (isinstance(by.gnis_name.get(c), str) and names_agree(n, by.gnis_name[c])) for n in reaches["name"]])
        sel = (on == c) & ours
        if not sel.any() and c in by.index:       # a reach longer than the line has its middle on a neighbour: the line's middle, then
            g = by.geometry[c]
            g = max(g.geoms, key=lambda x: x.length) if g.geom_type.startswith("Multi") else g
            d = reaches.distance(g.interpolate(0.5, normalized=True)).to_numpy()
            r = area / (by.totdasqkm[c] or np.nan)
            ok = ours & (d <= NEAR_M) & (np.isnan(r) | (r >= RATIO[0]) & (r <= RATIO[1]))
            if ok.any():
                sel = np.zeros(len(reaches), bool)
                sel[np.flatnonzero(ok)[np.argmin(d[ok])]] = True
        out[(c, w)] = sel
    return out
