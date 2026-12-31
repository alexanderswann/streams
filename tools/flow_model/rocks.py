"""The share of shale (with mudstone, slate and siltstone) under a creek and all that flows into it, from the state geological maps
the build already draws (output/<area>/bedrock.gpkg). Shale holds hardly any water: a small creek on it falls to little in late
summer, a bigger one is fed from deeper down. The national descriptions put shale and sandstone in one class, and the model had
the small ones too high. flowlearn.shale() says by how much; found and tested in steps/w19 to w22."""
import os
import re
import numpy as np

WORDS = [("carb", "limestone|dolo|marble|carbonate"), ("basalt", "basalt|greenstone|mafic|gabbro|diabase|amphibol|volcan"),
         ("shale", "shale|mudstone|claystone|slate|black"), ("shale", "siltstone"), ("sand", "sandstone|arenite|wacke|conglom"), ("quartzite", "quartzite|quartz"),
         ("granite", "granit|granod|tonalit|charnock|plut|diorit|monzon|syenit|pegmat|anorth"), ("gneiss", "gneiss|granul|mylon|catacl"),
         ("schist", "schist|phyll|mica"), ("loose", "sand,|gravel|alluv|clay|till|unconsol|terrace|colluv|loess")]
FIRST = (1, .5, .3)                                # what the first, second and third rock named of a unit count


def of_unit(rocks, unit):
    """(the shale among the rocks named of one unit, 1 where any is named)"""
    text = (rocks or unit or "").lower()
    all_, shale = 0.0, 0.0
    for k, part in enumerate([p.strip() for p in re.split("[,;]", text) if p.strip()][:3]):
        for what, pattern in WORDS:
            if re.search(pattern, part):
                all_ += FIRST[k]
                shale += FIRST[k] * (what == "shale")
                break
    return (shale / all_, 1.0) if all_ else (0.0, 0.0)


def shale(line, down, km2, file):
    """0 to 1 per stretch: by the length of the drawn creeks on each unit, its own and all that flow into it. line: geometries
    (degrees); down: the next stretch, -1 none; 0 everywhere without the map of the rocks"""
    n = len(km2)
    if not os.path.exists(file):
        print("NOTE: no map of the bedrock here: small creeks on shale go by the national descriptions alone")
        return np.zeros(n)
    import geopandas as gpd, shapely
    g = gpd.read_file(file)
    share = np.array([of_unit(r if isinstance(r, str) else "", u if isinstance(u, str) else "") for r, u in zip(g.rocks, g.unit)])
    tree, line, own = shapely.STRtree(g.geometry.values), np.asarray(list(line), object), np.zeros((n, 2))
    for f in (.1, .3, .5, .7, .9):
        a, b = tree.query(shapely.line_interpolate_point(line, f, normalized=True), predicate="within")
        u, i = np.unique(a, return_index=True)
        own[u] += share[b[i]] / 5
    top = own * shapely.length(line)[:, None]        # miles of shale, miles of any rock with a name
    for i in np.argsort(np.asarray(km2), kind="stable"):
        if down[i] >= 0:
            top[down[i]] += top[i]
    return top[:, 0] / np.maximum(top[:, 1], 1e-12)


def fed_by(line, down, km2, file, miles=1.0, least=0.0):
    """cfs per stretch: what the springs with a flow on record (file: lat, lon, cfs; the build's data/spring_flows.csv.gz) above it give in
    all. A spring's water comes in at the drawn creek nearest to it, within a mile, and runs down"""
    n = len(km2)
    out = np.zeros(n)
    if not (file and os.path.exists(file)):
        print("NOTE: no list of measured springs here")
        return out
    import pandas as pd, shapely
    t = pd.read_csv(file)
    line = np.asarray([shapely.transform(p, lambda c: c * [.72, 1]) for p in line], object)      # (degrees of one length near 44 north: the same everywhere, as tested)
    w, s, e, n_ = shapely.total_bounds(line)
    t = t[(t.lon * .72).between(w - .05, e + .05) & t.lat.between(s - .05, n_ + .05) & (t.cfs > least)]
    if len(t):
        a, b = shapely.STRtree(line).query_nearest(shapely.points(np.c_[t.lon * .72, t.lat]), max_distance=miles / 69, all_matches=False)
        np.add.at(out, b, t.cfs.to_numpy(float)[a])
        for i in np.argsort(np.asarray(km2), kind="stable"):
            if down[i] >= 0:
                out[down[i]] += out[i]
    return out
