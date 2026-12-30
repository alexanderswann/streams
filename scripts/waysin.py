"""What the way in from the car goes along (06_map.py): the roads on it that are closed to cars, by name and by whose word, the gates it
passes, and the closed areas it crosses.

The approach times ride and walk roads closed to cars (08_hike.py; the user: fire roads are bikeable), and the access line said only "on closed
roads, fire roads or bike trails". read() follows each route (approach_routes.py's segments) over the lines that hold the closure:
  in force   a closure of today's lists the times count (07_road_closures.py: Angeles Crest Highway since December 2025)
  agency     a road or a gate an agency keeps closed to public vehicles (closuretable.GATES)
  Forest Service, OpenStreetMap   02e_access.py's class "bike" (closed to cars, open to bikes) and OSM's own tags
A road its Motor Vehicle Use Map opens to cars is open, whatever OSM's tag says (02e_access.py's class). Nothing is said of a road nobody calls closed.
"""
import os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
import approach_routes as ar

STEP_M, ON_M = 15.0, 12.0     # a route is asked every STEP_M; a line within ON_M is the road it is on (approach_routes.SNAP_M draws it there)
SAY_M = 160.0                 # 0.1 mile: a closed road shorter than this on the way isn't named
GATE_M = 40.0                 # a gate this near the way in stands on it
OSM_SHUT = {"no", "private"}


def _name(v):
    return v.strip() if isinstance(v, str) and v.strip() else None


def lines(shared, raw_dirs, closures, crs):
    """The lines closed to cars: a GeoDataFrame (name, who, why, rank: the lower the better the source, gate: a gate's own point), in crs."""
    out = []
    ar_p = f"{shared}/access_roads.gpkg"
    open_ = None
    if os.path.exists(ar_p):
        a = gpd.read_file(ar_p).to_crs(crs)
        b = a[a.cls.eq("bike") & ~a.highway.eq("cycleway")]
        fs = b.fs_id.notna().to_numpy()
        out.append(gpd.GeoDataFrame({"name": b["name"].map(_name).to_numpy(), "who": np.where(fs, "Forest Service", "OpenStreetMap"), "rank": np.where(fs, 2, 3)}, geometry=b.geometry.values, crs=crs))
        open_ = a[a.cls.isin(["paved", "graded", "high_clearance"]) & a.open_dates.notna()]     # the Forest Service's map opens it to cars
    for d in raw_dirs:
        p = f"{d}/osm_roads.gpkg"
        if not os.path.exists(p):
            continue
        r = gpd.read_file(p).to_crs(crs)
        r = r[r.motor_vehicle.isin(OSM_SHUT) | (r.access.isin(OSM_SHUT) & ~r.motor_vehicle.isin(["yes", "permissive", "designated"]))]
        out.append(gpd.GeoDataFrame({"name": r["name"].map(_name).to_numpy(), "who": np.where(r.access.eq("private"), "private", "OpenStreetMap"), "rank": 4}, geometry=r.geometry.values, crs=crs))
    if closures is not None and len(closures):
        c = closures[closures.severity.eq("full closure") & closures.placed.astype(bool) & closures.in_season.astype(bool)].to_crs(crs)
        ag = c.gate.fillna("").ne("").to_numpy() if "gate" in c else np.zeros(len(c), bool)
        out.append(gpd.GeoDataFrame({"name": c.road.map(_name).to_numpy(), "who": c.source.to_numpy(), "rank": np.where(ag, 1, 0), "why": c.reason.to_numpy()}, geometry=c.geometry.values, crs=crs))
    out = [x for x in out if len(x)]
    if not out:
        return gpd.GeoDataFrame({"name": [], "who": [], "rank": [], "why": []}, geometry=[], crs=crs)
    g = pd.concat(out, ignore_index=True)
    if "why" not in g:
        g["why"] = None
    g = gpd.GeoDataFrame(g, crs=crs)
    if open_ is not None and len(open_):          # OSM's tag against the Forest Service's own map
        i, j = shapely.STRtree(open_.geometry.values).query(g.geometry.values, predicate="dwithin", distance=3)
        ov = {}
        O = open_.geometry.values
        for a_, b_ in zip(i, j):
            if g["rank"].iat[a_] >= 3 and a_ not in ov and shapely.length(shapely.intersection(g.geometry.iat[a_], shapely.buffer(O[b_], 3))) > 0.8 * shapely.length(g.geometry.iat[a_]):
                ov[a_] = True
        g = g[~np.isin(np.arange(len(g)), list(ov))].reset_index(drop=True)
    return g


def _follow(g, L):
    """For each of the routes' segments (g: LineStrings from the start toward the trailhead): [(line of L, metres on it)], from the trailhead's end."""
    geoms = g.geometry.to_numpy()
    n = np.maximum(np.ceil(shapely.length(geoms) / STEP_M).astype(int), 1)
    seg = np.repeat(np.arange(len(geoms)), n)
    k = np.concatenate([np.arange(x) for x in n]) if len(n) else np.zeros(0, int)
    step = shapely.length(geoms)[seg] / n[seg]
    pts = shapely.line_interpolate_point(geoms[seg], (k + 0.5) * step)
    i, j = shapely.STRtree(L.geometry.to_numpy()).query(pts, predicate="dwithin", distance=ON_M)
    out = [[] for _ in range(len(geoms))]
    if not len(i):
        return out
    d = np.round(shapely.distance(pts[i], L.geometry.to_numpy()[j]), 1)
    o = np.lexsort((d, L["rank"].to_numpy()[j], L["name"].isna().to_numpy()[j] & (L["rank"].to_numpy()[j] > 1), i))
    i, j = i[o], j[o]
    first = np.r_[True, i[1:] != i[:-1]]
    i, j = i[first], j[first]
    for p, q in zip(i[::-1].tolist(), j[::-1].tolist()):       # (the far end first: from the trailhead)
        s, m = int(seg[p]), float(step[p])
        if out[s] and out[s][-1][0] == q:
            out[s][-1][1] += m
        else:
            out[s].append([q, m])
    return out


def read(map_out, ranges, L, gates=None):
    """{(what, id): dict(roads=[(name, who, why, rank, metres)] from the start of the way in, gates=[(row of `gates`, metres from the start)])} for
    the routes that run SAY_M or more along a line of L, or pass a gate. what: 'stream', 'drop', 'lake' (hike_route_starts.csv)."""
    out = {}
    names, who, why, rank = (L[c].to_numpy() for c in ("name", "who", "why", "rank")) if len(L) else (None,) * 4
    for r in ranges:
        p, c = f"{map_out}/{r}/hike_routes.gpkg", f"{map_out}/{r}/hike_route_starts.csv"
        if not (os.path.exists(p) and os.path.exists(c)):
            continue
        g = gpd.read_file(p).sort_values("seg").reset_index(drop=True)
        st = pd.read_csv(c, usecols=["what", "id", "seg"])
        on = _follow(g, L) if len(L) else [[] for _ in range(len(g))]
        ln, par = g.length.to_numpy(), g.parent.to_numpy()
        at = np.zeros(len(g))                       # metres from the trailhead to each segment's near end
        for s in range(len(g)):                     # (numbered parents first)
            if par[s] >= 0:
                at[s] = at[par[s]] + ln[par[s]]
        gate = [[] for _ in range(len(g))]
        if gates is not None and len(gates):
            for a, b in zip(*shapely.STRtree(g.geometry.to_numpy()).query(gates, predicate="dwithin", distance=GATE_M)):
                gate[b].append((int(a), float(at[b] + ln[b] - shapely.line_locate_point(g.geometry.iat[b], shapely.centroid(gates[a])))))
        memo = {}

        def to(s):
            """What the way to segment s's far end goes along: ({(name, who): [metres, L's row, first metre]}, {gate: metre})."""
            chain = []
            while s >= 0 and s not in memo:
                chain.append(s)
                s = int(par[s])
            got = memo.get(s, ({}, {}))
            for s in reversed(chain):
                if on[s] or gate[s]:
                    a, b = {k: list(v) for k, v in got[0].items()}, dict(got[1])
                    for j, m in on[s]:
                        k = (names[j], "private" if who[j] == "private" else "")
                        if k in a:
                            a[k][0] += m
                            if rank[j] < rank[a[k][1]]:
                                a[k][1] = j
                        else:
                            a[k] = [m, j, at[s]]
                    for x, m in gate[s]:
                        b[x] = min(m, b.get(x, np.inf))
                    got = (a, b)
                memo[s] = got
            return got
        for w, i, s in zip(st.what, st.id.astype(str), st.seg):
            if s < 0:
                continue
            a, b = to(int(s))
            roads = [(k[0], who[v[1]], why[v[1]] if isinstance(why[v[1]], str) else None, int(rank[v[1]]), v[0]) for k, v in sorted(a.items(), key=lambda x: x[1][2])]
            if sum(x[4] for x in roads) >= SAY_M or b:
                out[(w, i)] = dict(roads=roads, gates=sorted(b.items(), key=lambda x: x[1]), m=float(at[int(s)] + ln[int(s)]))
    return out
