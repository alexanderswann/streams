"""every stretch of a finished map, as the flow model sees it: what is known of the stretch, the next one down, and the
national descriptions of its own basin, worked out the same way as at the gauges (describe.py)"""
import glob
import numpy as np, pandas as pd, pyogrio, shapely
import describe

FOUR = ["elev_m", "gradient_pct", "strahler", "canopy_pct"]


def network(first, last, km2):
    """the number of the next stretch down for each, -1 where none: the one that begins where this one ends (the largest of
    them), that drains no less than nine tenths of it"""
    key = lambda p: list(map(tuple, np.round(p, 6)))
    at = {}
    for i, p in enumerate(key(first)):
        at.setdefault(p, []).append(i)
    down = np.full(len(km2), -1)
    for i, p in enumerate(key(last)):
        q = [j for j in at.get(p, []) if j != i and km2[j] >= .9 * km2[i]]
        if q:
            down[i] = max(q, key=lambda j: km2[j])
    return down


def rivers(down, km2, at, number):
    """which gauged river a stretch lies on, 0: none. at: the gauges' stretches, number: their rivers' (from 1). From each
    gauge up its largest inflow to the source, and down until the water joins a bigger one"""
    n, big = len(km2), np.full(len(km2), -1)
    for i in np.argsort(km2):
        if down[i] >= 0:
            big[down[i]] = i                   # the largest inflow, last written
    out = np.zeros(n, int)
    for a, r in sorted(zip(at, number), key=lambda q: km2[q[0]]):      # a bigger gauge's word stands last
        path, i = [a], a
        while down[i] >= 0 and big[down[i]] == i and len(path) < n:
            i = down[i]
            path.append(i)
        i = a
        while big[i] >= 0 and len(path) < n:
            i = big[i]
            path.append(i)
        out[path] = r
    return out


def standing(s, line, lat, lon, km2, was):
    """the stretch each gauge or measured place stands on, by where it is and what it drains: a newer build of a map numbers
    its stretches anew. s: table(); line: its lines; was: the number it had. "" where no stretch nearby drains alike"""
    tree, at, out = shapely.STRtree(line), pd.Series(np.arange(len(s)), index=s.sid), []
    a = s.km2.values
    for y, x, k, w in zip(lat, lon, km2, was):
        fits = lambda i: abs(np.log(a[i] / k)) <= np.log(1.35 if k > 13 else 1.6)
        p = shapely.Point(x, y)
        i = tree.query(p.buffer(.007))
        d = shapely.distance(p, np.asarray(line, object)[i]) * 111000 * .87 if len(i) else np.zeros(0)
        ok = np.array([fits(j) for j in i], bool)
        j = i[ok][np.argmin(d[ok] / 150 + 3 * abs(np.log(a[i[ok]] / k)))] if ok.any() else -1
        old = at.get(w, -1)                    # the number it had, where that stretch still fits and is as near
        if old >= 0 and fits(old) and shapely.distance(p, line[old]) < .012 and (j < 0 or shapely.distance(p, line[old]) <= shapely.distance(p, line[j]) + .0003):
            j = old
        out.append(s.sid.values[j] if j >= 0 else "")
    return np.array(out, dtype=object)


def table(built):
    """built: the map's finished folder (output/<area>). One row a drawn stretch, in the ranked table's order"""
    s = pd.read_csv(f"{built}/stream_reaches_ranked.csv", low_memory=False).drop_duplicates("sid").set_index("sid")
    g = pyogrio.read_dataframe(f"{built}/streams_drawn.gpkg", columns=["sid"]).drop_duplicates("sid").set_index("sid")
    s = s[s.index.isin(g.index)]
    c = pd.concat([pd.read_csv(f, usecols=["sid", "comid"]) for f in sorted(glob.glob(f"{built}/*/flow_streams.csv"))])
    s["comid"] = c.drop_duplicates("sid").set_index("sid").comid.reindex(s.index)
    line = g.geometry.reindex(s.index).values
    line = [p if p.geom_type == "LineString" else max(p.geoms, key=lambda q: q.length) for p in line]
    km2 = np.where(s.area_full_km2 > 0, s.area_full_km2, s.area_km2).astype(float)
    s["km2"] = np.maximum(km2, .03)
    ends = lambda n: np.array([p.coords[n][:2] for p in line])
    s["down"] = network(ends(0), ends(-1), s.km2.values)
    s = s.reset_index()
    s["line"] = line
    return s


def described(s, land, area):
    """(descriptions, four, how) of the stretches of table(): how 0: its segment's whole basin, 1: a small creek, the
    segment's own land, 2: neither fits. land: StreamCat rows by comid; area: catchment and basin areas by comid.
    A creek without a segment of its own takes the one it flows into, found by walking down the map's own network"""
    n, down, km = len(s), s.down.values, s.km2.values
    c = s.comid.values.astype(float)
    at, j = c.copy(), np.arange(n)
    for _ in range(500):
        need = ~np.isfinite(at) & (j >= 0)
        if not need.any():
            break
        j[need] = down[j[need]]
        ok = need & (j >= 0)
        at[ok] = c[j[ok]]
    left = ~np.isfinite(at)
    if left.any():
        from scipy.spatial import cKDTree
        h = np.flatnonzero(np.isfinite(c))
        p = np.c_[s.lon * .72, s.lat]
        at[left] = c[h[cKDTree(p[h]).query(p[left])[1]]]
    x, how = describe.basins(km, at, land, area)
    return describe.table(km, s.lat, s.lon, x), s[FOUR].astype(float).values, how
