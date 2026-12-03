"""Which creeks get a long profile, and where: the rule 12_profiles.py draws them by, shared with 06_map.py, whose drop and
known-falls popups link to a creek's profile only where that profile passes (2026-11-23).

A profile is drawn for each named creek in the USGS hydrography: the creek's NHD flowlines (stream / river lines and
the artificial paths through ponds) are merged by name in each range, split into connected pieces, and the longest path
through each piece of MIN_KM or more is its main stem. In an area that stops at a state line (config clip_state) a main
stem past the line gets none, as the map draws no creek there (areaclip.inside: by its middle point, or the water of
the river that is the line, so the Delaware's profile stays): New Jersey's creeks inside southeastern Pennsylvania's
boxes (66 profiles, 2026-11-24) and New York's inside central Vermont's (22) had been listed on the profiles page.
profiles.html opens a creek's profile from a map link by the creek's name and a point (#q=name&lat=&lon=): the profile
of that name passing closest to the point.
Since 2026-11-25 a creek's main stems come from the whole map, not range by range: each range's NHD download reaches
past its box, so a creek near a box edge was profiled once per range, the copies sampling the edge cells of their own
box past it (Little River in northeastern Connecticut read 87 and 111 km2 for one line; Naaman Creek was cut in two at
the claymont box). The lines of all ranges are taken once each and the stems are cut to the map's boxes.
A creek is also the name the map gives its reaches where NHD has none (fill_names, 2026-11-25): the map names a reach
from OpenStreetMap where NHD's line is unnamed (05_score.py), and those creeks had no profile (1,661 reaches, 829 mi
on the 12 maps: Death Canyon Creek, Devils Canyon, Topanga Creek). NHD's unnamed line along such reaches takes their
name, and a short unnamed line between two lines of one name (a culvert, a pond's path, a stretch NHD left unnamed)
takes the creek's; NHD's named Connectors count as the creek's own lines. Creeks NHD names in pieces under MIN_KM
each had no profile either (1,752 reaches, 790 mi: Shook Branch is 5.3 km in three pieces).
Since 2026-11-30 a creek has one spelling whatever its case (NHD's first), a creek no source names gets a profile too
(unnamed_stems, "Unnamed tributary of <river>"), and a braided river's arms, which carry little drainage of their own,
link its profile by the river's size near them (reach_links: RIVER_M, CHAIN_M, on rivers of BRAID_KM2 or more). The
map's links are measured on the profiles as profiles.html opens and shows them (picked, shown), and a reach no source
names links its creek's profile only where it lies along it (ProfileLines.unnamed_at). Since 2026-12-01 the map's
stems end at tidewater as the profiles do (above_tide: the channel bottom at or below SEA_M, none from a head there).
"""
import functools, os
import areaclip
import rasterio
import networkx as nx
import numpy as np
import pandas as pd
import shapely
import shapely.ops
from shapely.geometry import LineString
from shapely.ops import linemerge, nearest_points, unary_union
import geopandas as gpd
from rasterio.windows import Window
from scipy.ndimage import minimum_filter
from config import REGIONS, CRS, MAP_OUT, RES, derived_dir

MIN_KM = 2.0          # skip shorter creeks
FORKS = True          # each fork of a creek MIN_KM or longer gets a profile of its own, not only its longest path
IN_MAP_KM = 0.5       # ... and the piece of a creek the map's boxes cut that is shorter than this
SEA_M = 0.5           # m: tidewater, where a profile ends (05c_drainages.SEA_M ends a drainage there; 05_score.py
                      # draws no reach on it)
BOTTOM_M = 20         # m: a profile's elevation is its channel bottom, the lowest filled-DEM cell within this of its
                      # line (absorbs the small offsets between NHD lines and the 10 m DEM: 12_profiles.py), and
                      # tidewater is read on it (above_tide)
SNAP_FALL = 150       # a known fall within this of a profile is drawn on it (m)
SNAP_DROP = 80        # a drop within this of one of a profile's points is drawn on it (m; 12_profiles.py)
# the drops (05_score.py's statuses) a profile draws or names (12_profiles.py; profiles.html: a mapped waterfall's as its
# star, an artifact where a road crosses, the rest as a step of their colour), and the only ones a drop's popup links to
# its creek's profile (06_map.py)
PROFILE_DROPS = frozenset({"unmapped waterfall-like step", "unmapped cascade", "unmapped short fall (big creek)",
                           "matches mapped waterfall", "likely DEM artifact"})
BRAID_KM2 = 100.0     # a reach's link to its creek's profile reaches SNAP_FALL x (drainage / this) ** 0.25 on a river
FLOWLINE_FTYPES = {460, 558, 334}   # StreamRiver, ArtificialPath (through ponds / reservoirs), Connector
STREAM_FTYPES = (460, 558, 334)
GAP_FTYPES = (460, 558, 334, 336, 420, 428)   # ... and CanalDitch, UnderGroundConduit, Pipeline: a culvert
NAME_M, NAME_SHARE = 30.0, 0.6   # an unnamed NHD line takes the name of the map's reaches within this of it, along this
                                 # share of it ...
NAME_NHD_M = 60.0                # ... where no NHD line of that name runs this near its middle (NHD maps the creek
                                 # there already: a ditch beside it stays unnamed)
GAP_M = 1000.0        # an unnamed line (or a run of them, or the creek's own ditch or pipe piece) this short between two
                      # lines of one name is the creek's (1, 2 and 3 km named the same 88 lines in central Vermont)
# Creeks no source names (2026-11-30, the user: "Creek-profile follow-ups: unnamed creeks"): NHD's unnamed stream lines,
# joined in flow direction, give each a stem (unnamed_stems) where the map's unnamed reaches along it drain
# UNNAMED_KM2 and score UNNAMED_FS somewhere: 2,093 creeks on the 8 maps, 8,591 km of profile, 2.6 MB more on the site
# (2026-12-01; all 5,958 of 2 km+ would be 20,924 km, fish 50+ alone 2,948 and 10,638 km, 5 km2 and fish 50+ 681 and
# 4,063 km)
UNNAMED_KM2, UNNAMED_FS = 2.0, 50.0
UNNAMED_READ_M = 30.0     # ... read from the unnamed reaches within this of its line, every 50 m
# A braided river's arms carry little drainage of their own (the routing sends the river down one arm): a reach's link
# distance grows with the river's size near it, the largest drainage of the reaches of its name within RIVER_M, on a
# river of BRAID_KM2 or more (reach_links)
RIVER_M = 500.0
CHAIN_M = 3000.0          # (reach_links) past link_m of its own size, up to twice the river's, a reach links where
                          # reaches of its name, each touching the next, lead within this to one that links the same profile
STEP_M = 40.0             # a profile's points lie this far apart along its stem (12_profiles.py samples it so; shown)


def stations(length):
    """Where a stem of this length (m) has its profile's points: every STEP_M from its start, and its end (12_profiles.py,
    shown, above_tide). An end within 1 cm past the last of them is that point: a stem above_tide cuts at one of them
    comes back that much longer in floating point, and gave its profile a second point at its end."""
    d = np.arange(0, length, STEP_M)
    return np.r_[d[:-1] if len(d) > 1 and length - d[-1] < 0.01 else d, length]


def main_stems(lines):
    """Longest path through each connected piece of a creek's merged NHD lines, and with FORKS each fork of it MIN_KM or
    longer: the longest path from where the fork leaves the stems already taken to its head (a piece of the rest that
    meets them at one point only; one that meets them at two is an arm of a split, left out), longest first."""
    u = unary_union(list(lines))
    merged = u if u.geom_type == "LineString" else linemerge(u)
    parts = list(merged.geoms) if merged.geom_type == "MultiLineString" else [merged]
    G = nx.Graph()
    key = lambda c: (round(c[0], 1), round(c[1], 1))
    for i, ln in enumerate(parts):
        a, b = key(ln.coords[0]), key(ln.coords[-1])
        G.add_edge(a, b, w=ln.length, i=i) if a != b else None

    def line(sub, nodes):
        coords = []
        for u, v in zip(nodes[:-1], nodes[1:]):
            seg = list(parts[sub[u][v]["i"]].coords)
            if key(seg[0]) != u:
                seg = seg[::-1]
            coords += seg if not coords else seg[1:]
        return LineString(coords) if len(coords) >= 2 else None
    out = []
    for comp in nx.connected_components(G):
        sub = G.subgraph(comp)
        # tree diameter by two weighted sweeps (good enough for creek networks)
        start = next(iter(comp))
        d1 = nx.single_source_dijkstra_path_length(sub, start, weight="w")
        far = max(d1, key=d1.get)
        d2, paths = nx.single_source_dijkstra(sub, far, weight="w")
        end = max(d2, key=d2.get)
        nodes = paths[end]
        ln = line(sub, nodes)
        if ln is not None:
            out.append(ln)
        if not FORKS:
            continue
        used_n, used_e = set(nodes), {frozenset(e) for e in zip(nodes[:-1], nodes[1:])}
        while True:
            rest = sub.edge_subgraph([e for e in sub.edges if frozenset(e) not in used_e])
            best = None
            for c in nx.connected_components(rest):
                at = [n for n in c if n in used_n]
                if len(at) != 1:
                    continue
                dd, pp = nx.single_source_dijkstra(rest.subgraph(c), at[0], weight="w")
                f = max(dd, key=dd.get)
                if dd[f] >= MIN_KM * 1000 and (best is None or dd[f] > best[0]):
                    best = (dd[f], pp[f])
            if best is None:
                break
            fork = best[1][::-1]                        # head -> where it joins
            ln = line(sub, fork)
            if ln is not None:
                out.append(ln)
            used_n |= set(fork)
            used_e |= {frozenset(e) for e in zip(fork[:-1], fork[1:])}
    return out


def link_m(km2):
    """How far a reach's own line may lie from its creek's profile and still link it (06_map.py): SNAP_FALL, and more
    on a river, growing as the fourth root of its drainage past BRAID_KM2: a braided river's channels lie hundreds of
    metres from NHD's line (the Snake in Jackson Hole 170-380 m, 418 m allowed at 6,000 km2)."""
    return SNAP_FALL * max(1.0, (km2 / BRAID_KM2) ** 0.25) if km2 and km2 > 0 else SNAP_FALL


def shown(stem):
    """A profile as profiles.html has it: its stem's points (stations: every STEP_M from the stem's start, and its end), as
    12_profiles.py samples them: (the line through them in config.CRS, their latitudes, their longitudes; to 5 places, as
    the profile files give them (profilefiles.py; profiles_data.js until 2026-12-01), the line through those). The map's
    links are measured on this line, the one the profile shows, not on NHD's own, which bends between the points."""
    p = shapely.line_interpolate_point(stem, stations(stem.length))
    ll = gpd.GeoSeries(p, crs=CRS).to_crs(4326)
    la, lo = np.round(ll.y.to_numpy(), 5), np.round(ll.x.to_numpy(), 5)
    xy = gpd.GeoSeries(gpd.points_from_xy(lo, la), crs=4326).to_crs(CRS)
    return LineString(np.c_[xy.x.to_numpy(), xy.y.to_numpy()]), la, lo


def picked(cands, lat, lon):
    """Which of `cands` (shown() of the profiles of one name or title) profiles.html opens for a link at lat, lon: the
    one with the point nearest it, the longitudes weighted 0.83, as that page measures."""
    return int(np.argmin([np.min((la - lat) ** 2 + ((lo - lon) * 0.83) ** 2) for _, la, lo in cands]))


@functools.lru_cache(1)
def boxes():
    """The map's boxes, as one polygon (config.CRS)."""
    b = shapely.union_all([shapely.box(*v["bbox"]) for v in REGIONS.values()])
    shapely.prepare(b)
    return b


def all_lines(nhd):
    """All a map's ranges' flowlines, each line once (a range's download reaches past its box, so the same line comes
    in two or three downloads), single lines only."""
    nhd = nhd[nhd.geometry.notna() & ~nhd.geometry.is_empty].copy()
    nhd["geometry"] = [shapely.line_merge(shapely.force_2d(g)) if g.geom_type == "MultiLineString" else shapely.force_2d(g)
                       for g in nhd.geometry]
    nhd = nhd[nhd.geometry.geom_type == "LineString"]
    wkb = shapely.to_wkb(shapely.normalize(np.asarray(nhd.geometry.values, dtype=object)))
    return nhd[~pd.Series(wkb).duplicated().values].reset_index(drop=True)


def reach_lines(names):
    """The map's reaches (each range's streams_scored.gpkg, in config.CRS) named as `names` (by sid: the map's final
    names) has them, side channels (named after the river beside them) left out."""
    parts = []
    for r in REGIONS:
        p = f"{MAP_OUT}/{r}/streams_scored.gpkg"
        if os.path.exists(p):
            parts.append(gpd.read_file(p, columns=["sid", "side_of", "side_lake"]).to_crs(CRS))
    if not parts:
        return gpd.GeoDataFrame(columns=["name", "geometry"], geometry=[], crs=CRS)
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS)
    g["name"] = g.sid.map(names)
    side = g.side_of.notna() | g.side_lake.notna() if "side_lake" in g else g.side_of.notna()
    g = g[g.name.notna() & (g.name != "") & ~side]
    return g[["name", "geometry"]].reset_index(drop=True)


def fill_names(nhd, reaches=None):
    """nhd (all_lines) with names where NHD has none: an unnamed stream line along the map's reaches of one name (NAME_M,
    NAME_SHARE; not where an NHD line of that name runs within NAME_NHD_M of its middle), then a short run of unnamed
    lines (GAP_M, GAP_FTYPES) from the end of a line of one name, where no line of that name goes on, to the start of
    another of the same name (not a side arm of a braided river, which leaves beside the named line). Column "gap":
    named by the second rule."""
    nhd = nhd.copy()
    nhd["gap"] = False
    name = nhd.gnis_name.to_numpy(object).copy()
    geoms = nhd.geometry.values
    ft = nhd.ftype.to_numpy()
    if reaches is not None and len(reaches):
        rsi = reaches.sindex
        named = nhd[nhd.gnis_name.notna()]
        nsi = named.sindex
        for i in np.flatnonzero(pd.isna(name) & np.isin(ft, STREAM_FTYPES)):
            g = geoms[i]
            p = shapely.line_interpolate_point(g, np.r_[np.arange(10.0, g.length, 20.0), g.length / 2])
            ip, ir = rsi.nearest(p, max_distance=NAME_M, return_all=False)
            if not len(ir):
                continue
            nm = pd.Series(reaches.name.values[ir]).value_counts()
            if nm.iloc[0] < NAME_SHARE * len(p):
                continue
            x = nm.index[0]
            mid = shapely.line_interpolate_point(g, 0.5, normalized=True)
            cand = named.iloc[nsi.query(mid.buffer(NAME_NHD_M))]
            same = cand.gnis_name.str.lower() == x.lower()
            if same.any() and float(cand[same].distance(mid).min()) <= NAME_NHD_M:
                continue
            name[i] = x
    # one spelling per creek, NHD's own first: the map's names and NHD's can differ in case ("MIne Run" for NHD's Mine
    # Run; OpenStreetMap's "North fork San Gabriel River" made a second creek beside NHD's North Fork San Gabriel River),
    # and profiles.html matches a link's name whatever its case (2026-11-30: 3 reaches lay on a profile of their name
    # and linked none)
    canon = {}
    for v in list(nhd.gnis_name.dropna()) + [v for v in name if isinstance(v, str)]:
        canon.setdefault(v.lower(), v)
    name = np.array([canon[v.lower()] if isinstance(v, str) else v for v in name], dtype=object)
    # short unnamed runs between two lines of one name
    key = lambda c: (round(c[0], 1), round(c[1], 1))
    starts = {}
    for i, g in enumerate(geoms):
        starts.setdefault(key(g.coords[0]), []).append(i)
    gap = np.zeros(len(nhd), bool)
    stream = np.isin(ft, STREAM_FTYPES)
    for i in np.flatnonzero(pd.notna(name) & stream):
        x = name[i]
        if any(name[j] == x and stream[j] for j in starts.get(key(geoms[i].coords[-1]), [])):
            continue        # the creek's lines go on here: an unnamed line leaving beside it is a side arm, not a gap
        # a line the run may cross: unnamed, or the creek's own ditch, conduit or pipe piece (Horno Creek's named
        # CanalDitch stretches cut its stream lines in eight pieces, none under its lake's outlet of 2 km)
        walk = lambda k: ft[k] in GAP_FTYPES and (pd.isna(name[k]) or (name[k] == x and not stream[k]))
        stack = [(j, geoms[j].length, (j,)) for j in starts.get(key(geoms[i].coords[-1]), [])
                 if walk(j) and geoms[j].length <= GAP_M]
        while stack:
            j, d, path = stack.pop()
            for k in starts.get(key(geoms[j].coords[-1]), []):
                if name[k] == x and stream[k]:
                    gap[list(path)] = True
                elif walk(k) and d + geoms[k].length <= GAP_M and k not in path:
                    stack.append((k, d + geoms[k].length, path + (k,)))
        for q in np.flatnonzero(gap & pd.isna(name)):
            name[q] = x
    nhd["gnis_name"] = name
    nhd["gap"] = gap
    return nhd


def unique_lines(nhd, reaches=None, filled=None):
    """The creeks' lines of all a map's ranges (all_lines, named by fill_names): NHD's named stream lines, the ones
    named after the map's reaches, and the short runs between two lines of one name. `filled`: fill_names' result, if
    already made."""
    nhd = fill_names(all_lines(nhd), reaches) if filled is None else filled
    return nhd[nhd.gnis_name.notna() & (nhd.ftype.isin(FLOWLINE_FTYPES) | nhd.gap)]


@functools.lru_cache(None)
def _tide_bits(r):
    """Range r's cells at tidewater as a profile reads it (12_profiles.py: the channel bottom, the lowest dem_filled.tif
    cell within BOTTOM_M, NaN read as high ground, at or below SEA_M), one bit a cell, with the raster's inverse transform
    and shape; None where the range has none (inland: its lowest cell is above SEA_M) or no DEM."""
    p = f"{derived_dir(r)}/dem_filled.tif"
    if not os.path.exists(p):
        return None
    with rasterio.open(p) as ds:
        zf = np.nan_to_num(ds.read(1).astype("float32"), nan=1e5)
        inv, shape = ~ds.transform, (ds.height, ds.width)
    if float(zf.min()) > SEA_M:
        return None
    return inv, shape, np.packbits(minimum_filter(zf, size=2 * int(BOTTOM_M / RES) + 1).ravel() <= SEA_M)


def _cells(inv, shape, xs, ys):
    """The raster cells (rows, columns) of points, clipped to the raster, as 12_profiles.py reads them."""
    c, r = inv * (xs, ys)
    return np.clip(r.astype(int), 0, shape[0] - 1), np.clip(c.astype(int), 0, shape[1] - 1)


def _bottom_at(r, xs, ys):
    """The channel bottom at points of range r, as 12_profiles.py reads it (the filter over the whole raster): read from a
    window around them with room for the filter, so each point's cells are the whole raster's."""
    k = int(BOTTOM_M / RES)
    with rasterio.open(f"{derived_dir(r)}/dem_filled.tif") as ds:
        rr, cc = _cells(~ds.transform, (ds.height, ds.width), xs, ys)
        r0, c0 = max(int(rr.min()) - k - 1, 0), max(int(cc.min()) - k - 1, 0)
        r1, c1 = min(int(rr.max()) + k + 2, ds.height), min(int(cc.max()) + k + 2, ds.width)
        w = np.nan_to_num(ds.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype("float32"), nan=1e5)
    return minimum_filter(w, size=2 * k + 1)[rr - r0, cc - c0]


def above_tide(stem):
    """The stem down to tidewater, read as 12_profiles.py reads a profile; None where its head is at tidewater itself (a
    tidal river: the tidal Delaware below Trenton had two profiles of 0 m, reading the flats' own trickle for the river's
    21,000 km2). Its points every STEP_M from its start, each in the range whose box holds it, are at tidewater where
    their channel bottom (_bottom_at) is at or below SEA_M; from its head, the end whose channel bottom is higher, it ends
    at the point before the first such one. One rule for the profiles and the map's links since 2026-12-01: reading the
    ground at its line, 06_map.py had kept the tidal Christina River's lower 13.5 km, which 12_profiles.py gives no
    profile (its head reads 0.25 m), and its 15 reaches there linked the river's profile 10-13 km upstream."""
    d = stations(stem.length)
    p = shapely.line_interpolate_point(stem, d)
    x, y = shapely.get_x(p), shapely.get_y(p)
    rs = list(REGIONS)
    bb = np.array([REGIONS[r]["bbox"] for r in rs], float)
    inb = (x[:, None] >= bb[:, 0]) & (x[:, None] < bb[:, 2]) & (y[:, None] >= bb[:, 1]) & (y[:, None] < bb[:, 3])
    reg = np.where(inb.any(axis=1), inb.argmax(axis=1), -1)
    hit = False
    for i in np.unique(reg[reg >= 0]):            # a quick look first: most stems have no cell at tidewater
        t = _tide_bits(rs[i])
        if t is not None:
            rr, cc = _cells(t[0], t[1], x[reg == i], y[reg == i])
            f = rr * t[1][1] + cc
            hit = hit or bool(((t[2][f >> 3] >> (7 - (f & 7))) & 1).any())
    if not hit:
        return stem
    z = np.full(len(d), 1e5)
    for i in np.unique(reg[reg >= 0]):
        z[reg == i] = _bottom_at(rs[i], x[reg == i], y[reg == i])
    ok = z < 1e4
    if not ok.any():
        return stem
    z = np.interp(d, d[ok], z[ok])
    o = np.arange(len(d))[::-1] if z[0] < z[-1] else np.arange(len(d))     # head -> mouth, as 12_profiles.py turns it
    sea = np.flatnonzero(z[o] <= SEA_M)
    if not len(sea):
        return stem
    k = o[:sea[0]]
    if not len(k) or d[k.max()] - d[k.min()] < 1:
        return None
    return shapely.ops.substring(stem, float(d[k.min()]), float(d[k.max()]))


def in_map(stems):
    """Stems of MIN_KM or more cut to the map's boxes and at tidewater (a piece of IN_MAP_KM or more), inside the
    area's state line where it has one."""
    st = []
    for s in stems:
        if s.length < MIN_KM * 1000:
            continue
        cut = s.intersection(boxes())
        for g in getattr(cut, "geoms", [cut]):
            if g.geom_type == "LineString" and g.length >= IN_MAP_KM * 1000:
                g = above_tide(g)
                if g is not None and g.length >= IN_MAP_KM * 1000:
                    st.append(g)
    return [s for s, k in zip(st, areaclip.inside(st)) if k] if st else []


def profile_stems(lines):
    """The main stems of one creek's lines in the map (in the area's CRS, each line once) that get a profile: those of
    MIN_KM or more, cut to the map's boxes and at tidewater (in_map)."""
    return in_map(main_stems(lines))


def unnamed_reaches(attrs):
    """The map's reaches no source names, side channels left out, as lines in config.CRS with their fish score and
    drainage (`attrs`: by sid, the map's final "name", "fish_score" and "km2": the full drainage where known)."""
    parts = []
    for r in REGIONS:
        p = f"{MAP_OUT}/{r}/streams_scored.gpkg"
        if os.path.exists(p):
            parts.append(gpd.read_file(p, columns=["sid", "side_of", "side_lake"]).to_crs(CRS))
    if not parts:
        return gpd.GeoDataFrame(columns=["fish_score", "km2", "geometry"], geometry=[], crs=CRS)
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS).drop_duplicates("sid")
    a = attrs[~attrs.index.duplicated()].reindex(g.sid.values)
    side = (g.side_of.notna() | g.side_lake.notna() if "side_lake" in g else g.side_of.notna()).to_numpy()
    keep = (a["name"].isna() | (a["name"] == "")).to_numpy() & ~side
    return gpd.GeoDataFrame({"fish_score": a["fish_score"].to_numpy(float)[keep], "km2": a["km2"].to_numpy(float)[keep]},
                            geometry=g.geometry.values[keep], crs=CRS).reset_index(drop=True)


def unnamed_stems(filled, drawn):
    """The creeks no source names that get a profile, as [(title, stem)]: NHD's stream lines left unnamed by fill_names
    (`filled`, each line once), joined in flow direction (NHD draws each line downstream, so a line's start meets the
    end of the one above). From each outlet (where no unnamed line leads on) the longest path up to a head is a creek's
    stem; a fork of it gets none. Cut as profile_stems cuts (in_map), a piece is kept where the map's unnamed reaches
    along it (`drawn`: unnamed_reaches, within UNNAMED_READ_M of it every 50 m) drain UNNAMED_KM2 and score UNNAMED_FS
    somewhere. Its title: "Unnamed tributary of <the named line at its outlet>", or "Unnamed creek" where none is
    (a lake's unnamed shore, a desert sink, the map's edge)."""
    ft = filled.ftype.to_numpy()
    stream = np.isin(ft, STREAM_FTYPES)
    un = filled[stream & filled.gnis_name.isna()].reset_index(drop=True)
    key = lambda c: (round(c[0], 1), round(c[1], 1))
    at_named = {}
    for g, n in zip(filled.geometry.values[stream & filled.gnis_name.notna().to_numpy()],
                    filled.gnis_name.to_numpy(object)[stream & filled.gnis_name.notna().to_numpy()]):
        for c in g.coords:
            at_named.setdefault(key(c), n)
    G = nx.DiGraph()
    for i, g in enumerate(un.geometry.values):
        a, b = key(g.coords[0]), key(g.coords[-1])
        if a != b and not G.has_edge(a, b):
            G.add_edge(a, b, w=g.length, i=i)
    raw = []
    for comp in nx.weakly_connected_components(G):
        sub = G.subgraph(comp)
        if not nx.is_directed_acyclic_graph(sub):
            continue
        far, back = {}, {}                  # the longest path from any head down to each node
        for v in nx.topological_sort(sub):
            best = (0.0, None)
            for u in sub.predecessors(v):
                c = far[u] + sub[u][v]["w"]
                if c > best[0]:
                    best = (c, u)
            far[v], back[v] = best
        for o in (v for v in comp if sub.out_degree(v) == 0):
            if far[o] < MIN_KM * 1000:
                continue
            path, v = [o], o
            while back[v] is not None:
                v = back[v]
                path.append(v)
            coords = []
            for u, v in zip(path[::-1][:-1], path[::-1][1:]):
                seg = list(un.geometry.values[sub[u][v]["i"]].coords)
                coords += seg if not coords else seg[1:]
            river = at_named.get(o)
            raw.append((f"Unnamed tributary of {river}" if river else "Unnamed creek", LineString(coords)))
    if not raw or drawn is None or not len(drawn):
        return []
    tree = shapely.STRtree(drawn.geometry.values)
    fs, km2 = drawn.fish_score.to_numpy(float), drawn.km2.to_numpy(float)
    out = []
    for title, s in raw:
        for g in in_map([s]):
            p = shapely.line_interpolate_point(g, np.r_[np.arange(0, g.length, 50.0), g.length])
            _, ir = tree.query(p, predicate="dwithin", distance=UNNAMED_READ_M)
            if len(ir) and np.nanmax(km2[ir], initial=0) >= UNNAMED_KM2 and np.nanmax(fs[ir], initial=0) >= UNNAMED_FS:
                out.append((title, g))
    return out


class ProfileLines:
    """The profiles' main stems in a map, by creek name: built from all the ranges' NHD flowlines, each line once, named
    by fill_names from the map's reaches (reach_lines) as 12_profiles.py builds them, only for the names asked about.
    `nhd` holds the flowlines in the area's CRS (config.CRS: the state line is tested there)."""

    def __init__(self, nhd, reaches=None, unnamed=None):
        filled = fill_names(all_lines(nhd), reaches)
        lines = unique_lines(None, filled=filled)
        # by name whatever its case, as profiles.html matches a link's (fill_names gives each creek one spelling)
        self._by_name = {n.lower(): g for n, g in lines.groupby("gnis_name")}
        self._stems, self._shown, self._joined, self._pts = {}, {}, {}, {}
        # the creeks no source names (unnamed_stems), when the map's unnamed reaches are given, as their profiles show
        self.unnamed = unnamed_stems(filled, unnamed) if unnamed is not None else []
        self._u_shown = [shown(s) for _, s in self.unnamed]
        self._u_lines = np.array([s[0] for s in self._u_shown], dtype=object)
        self._u_tree = shapely.STRtree(self._u_lines) if len(self._u_lines) else None
        self._u_by = {}
        for i, (t, _) in enumerate(self.unnamed):
            self._u_by.setdefault(t.lower(), []).append(i)

    def stems(self, name):
        name = name.lower()
        if name not in self._stems:
            g = self._by_name.get(name)
            self._stems[name] = [] if g is None else profile_stems(g.geometry)
        return self._stems[name]

    def shown(self, name):
        """The creek `name`'s profiles as profiles.html has them (shown), in the order of stems(name)."""
        name = name.lower()
        if name not in self._shown:
            self._shown[name] = [shown(s) for s in self.stems(name)]
        return self._shown[name]

    def opens(self, name, line, lat, lon):
        """The profile a link to the creek `name` at lat, lon opens (picked: its index among stems(name)) and its
        distance from the reach's own `line` (metres, to the line the profile shows); (None, inf) where it has none."""
        c = self.shown(name) if name else []
        if not c:
            return None, np.inf
        k = picked(c, lat, lon)
        return k, float(shapely.distance(line, c[k][0]))

    def unnamed_at(self, line, pt, lat, lon, km2=0.0):
        """The title of the unnamed creek's profile a reach no source names links, or None. The title is that of the
        unnamed profile passing closest to the reach's popup point `pt` (lat, lon as the link gives it); the profile of
        that title the link opens (picked) must pass within link_m(km2) of that point, or of both ends of the reach's
        `line`: a reach along the creek, not a creek of its own that meets it at one end. (By the reach's line alone,
        as a named reach links, 15,584 reaches on the 8 maps linked one, 2026-12-01; 3,066 of them side creeks that meet
        the profiled creek at one end or pass near it, which link none now.)"""
        if self._u_tree is None:
            return None
        t = self.unnamed[int(self._u_tree.nearest(pt))][0]
        ii = self._u_by[t.lower()]
        g, lm = self._u_lines[ii[picked([self._u_shown[i] for i in ii], lat, lon)]], link_m(km2)
        if float(shapely.distance(pt, g)) <= lm:
            return t
        ends = shapely.points(shapely.get_coordinates(line)[[0, -1]])
        return t if bool((shapely.distance(ends, g) <= lm).all()) else None

    def passes(self, name, pt, within=SNAP_FALL):
        """True where a profile of the creek `name` passes within `within` metres of the point `pt` (same CRS)."""
        st = self.stems(name) if isinstance(name, str) and name else []
        return bool(st) and float(np.min(shapely.distance(pt, np.asarray(st, dtype=object)))) <= within

    def marks(self, q, pt, lat, lon, within):
        """True where the profile a link to `q` (a creek's name, or the title of an unnamed creek's profile) at lat, lon
        opens (picked) has one of its points within `within` metres of `pt` (config.CRS): 12_profiles.py draws a drop
        (SNAP_DROP) or a known fall (SNAP_FALL) that near one of a profile's points on it, so a drop's or fall's popup
        links only a profile that shows it, at it (the user, 2026-12-02: "when i click on a possible drop give me the
        option to go to the drop on the river profile"). Measured as 12_profiles.py snaps them: to its stem's points
        (stations) before the profile files round them (a cascade 80 m from the White River's rounded points is drawn
        on it, 2026-12-02)."""
        if not isinstance(q, str) or not q:
            return False
        c, st = self.shown(q), self.stems(q)
        if not c:
            ii = self._u_by.get(q.lower(), [])
            c, st = [self._u_shown[i] for i in ii], [self.unnamed[i][1] for i in ii]
        if not c:
            return False
        k = picked(c, lat, lon)
        if (q.lower(), k) not in self._pts:
            self._pts[q.lower(), k] = shapely.get_coordinates(shapely.line_interpolate_point(st[k], stations(st[k].length)))
        xy = self._pts[q.lower(), k]
        return float(np.min(np.hypot(xy[:, 0] - pt.x, xy[:, 1] - pt.y))) < within

    def down_to(self, name, pt, on=30.0, within=SNAP_FALL):
        """Where a creek `name` that starts at `pt` (a lake's outlet) reaches a profile of its own name below: the
        profile's point nearest `pt`, where the creek's NHD lines through `pt` (the piece of them joined end to end, as
        main_stems joins them, with a line within `on` metres of `pt`) come within `within` metres of that profile;
        else None. NHD can leave the first stretch below a lake unjoined to the rest of its creek, a piece under MIN_KM
        with no profile of its own: Tooley Pond Outlet's first 1.8 km end 4 m short of the creek's profile, Cook Pond
        Outlet's 0.5 km 44 m short (2026-11-24). A creek of the same name elsewhere is never reached this way."""
        st = self.stems(name) if isinstance(name, str) and name else []
        g = self._by_name.get(name.lower()) if isinstance(name, str) else None
        if not st or g is None:
            return None
        if name not in self._joined:
            u = unary_union(list(g.geometry))
            merged = u if u.geom_type == "LineString" else linemerge(u)
            parts = list(merged.geoms) if merged.geom_type == "MultiLineString" else [merged]
            key = lambda c: (round(c[0], 1), round(c[1], 1))
            G = nx.Graph()
            for i, ln in enumerate(parts):
                G.add_edge(("p", i), key(ln.coords[0]))
                G.add_edge(("p", i), key(ln.coords[-1]))
            self._joined[name] = parts, G
        parts, G = self._joined[name]
        d = shapely.distance(pt, np.asarray(parts, dtype=object))
        if float(d.min()) > on:
            return None
        piece = unary_union([parts[n[1]] for n in nx.node_connected_component(G, ("p", int(np.argmin(d))))
                             if n[0] == "p"])
        ds = shapely.distance(piece, np.asarray(st, dtype=object))
        k = int(np.argmin(ds))
        return nearest_points(st[k], pt)[0] if float(ds[k]) <= within else None


def reach_links(P, names, lines, pts, lat, lon, km2):
    """The creek-profile links of a map's drawn reaches (06_map.py's stream popups: profiles.html#q=name&lat=&lon=, lat
    and lon the reach's popup point to 5 places), measured on the profiles as profiles.html opens and shows them. `P`: the
    map's ProfileLines; per reach, `names` its creek's name (None or "" where no source names it), `lines` and `pts` its
    line and popup point in config.CRS, `lat`, `lon` that point and `km2` its full drainage.
    A named reach links where the profile its link opens passes within link_m of its own drainage of its line. Past that,
    on a river of BRAID_KM2 or more (the largest drainage of the reaches of its name within RIVER_M), up to twice link_m
    of the river's size, where reaches of its name, each touching the next, lead within CHAIN_M to one that links the
    same profile: an arm of that river. (The Snake's braids in Jackson Hole lie 170-387 m off its profile and read 6.8 km2
    of their own for the river's 3,907. On a creek a reach that far off is a side fork of its name, Dutton Brook's 300 m
    off: of the 120 reaches the rule linked on the 8 maps without the BRAID_KM2 floor, 97 were on creeks under it,
    2026-12-01.) A reach no source names links its unnamed creek's profile (ProfileLines.unnamed_at).
    Returns (linked: per reach, a named reach whose link is given; pu: per reach, an unnamed one's profile title or None;
    n_braid: the named reaches linked as a river's arm)."""
    km2 = np.asarray(km2, float)
    ln = np.array([n.lower() if isinstance(n, str) and n else "" for n in names], dtype=object)
    op = [P.opens(n, l, la, lo) if n else (None, np.inf) for n, l, la, lo in zip(ln, lines, lat, lon)]
    base = np.array([n != "" and d <= link_m(k) for n, (_, d), k in zip(ln, op, km2)], dtype=bool)
    linked, n_braid = base.copy(), 0
    tree = shapely.STRtree(lines)
    for i in np.flatnonzero((ln != "") & ~base & np.isfinite([d for _, d in op])):
        near = tree.query(lines[i], predicate="dwithin", distance=RIVER_M)
        river = float(np.nanmax(km2[near[ln[near] == ln[i]]], initial=float(np.nan_to_num(km2[i]))))
        if river < BRAID_KM2 or op[i][1] > 2 * link_m(river):
            continue
        seen, front, walked = {i}, [i], 0.0
        while front and walked <= CHAIN_M and not linked[i]:
            nxt = []
            for j in front:
                for m in tree.query(lines[j], predicate="dwithin", distance=1.0):
                    if m in seen or ln[m] != ln[i]:
                        continue
                    seen.add(m)
                    if base[m] and op[m][0] == op[i][0]:
                        linked[i] = True
                        n_braid += 1
                        break
                    nxt.append(m)
                if linked[i]:
                    break
            walked += float(np.mean([lines[j].length for j in front]))
            front = nxt
    pu = [None if n else P.unnamed_at(l, p, la, lo, k) for n, l, p, la, lo, k in zip(ln, lines, pts, lat, lon, km2)]
    return linked, pu, n_braid
