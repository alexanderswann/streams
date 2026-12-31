"""Unmapped waterfalls, cascades and possible pools, looked for again on lidar (the user, 2026-12-02: "i feel like the
logic behind the waterfalls and pools finder can be improved"; falls-finder-v2 in the overview's notes).

05_score.py's drop candidates come from the 10 m DEM (04_knickpoints.py, 04b_bigcreek_steps.py). Measured on the 12
maps against the 2,549 falls they list (pub_3001eeb), that finder would have found 54% of them had nobody listed them,
showed 12,880 finds with no ranking, and gave each the drop over its whole steep run as its height (1.6 x a guide's
height; over 500 ft for 422 finds). Here every drawn creek of SCAN_KM2 or more is followed on the creek's own bed in
lidar (bedprofile.py: the lowest ground across the channel every metre, never rising downstream), and:
  1. the steps in that bed: each with its height, length, how much of it is near-vertical (a plunge) and what lies
     below (the creek going flat and wider: a pool's sign);
  2. each 10 m find is checked against them: a lidar step in its run confirms it and gives its height and kind; where
     lidar was read and shows no step there, the 10 m step was the DEM's (a seam, a road fill, a smoothed slope), not
     the creek's, and it is no longer shown;
  3. lidar steps no 10 m find and no listed fall stands for become finds of their own when they hold a plunge
     (LIDAR_ONLY_VERT of near-vertical drop) far steeper than their creek (KNICK_ONLY), and a 10 m "steep reach" lidar
     shows a plunge in becomes a find (PROMOTE_VERT, KNICK_PROMOTE); a lidar step's height is the most its bed falls
     over 20 m (73% within +-50% of north Georgia's 588 listed heights);
  4. where no lidar was read, the 10 m find stays, its height the most the DEM falls over 30 m of its path (h30: within
     +-50% of a guide's height for 75% of 307 listed falls, against 37% for the whole run's drop);
  5. finds on a dam or weir, where a road crosses the creek (a culvert's fill or a bridge), at a lake's outlet, above
     a pit (the line falls into a hole and climbs out: a quarry, a mine, a basin behind a dam), or
     (10 m only) on a lake's shore or a range box's seam, are set aside;
  6. each find gets a confidence (3 high, 2 medium, 1 low) and a plain "why", and a possible pool by the user's rule
     (6 ft, 1 sq mi, flows all summer: 2026-12-01) on its better height, with the lidar pool sign named.
Known falls: the lidar step at each listed fall gives the "≈ ft drop" 06_map shows where no source gives a height.

Lidar is read from the store only (lidarstore.py: 05e_trace_lines.py downloads the blocks along every drawn creek);
none is downloaded here. A reach's steps are kept by its line, the rules and its survey
(data/derived/<area>/_shared/bed_steps.csv.gz), so a rebuild reads only reaches whose line changed.

Writes output/<area>/falls_finds.gpkg (the unmapped finds 06_map.py draws), output/<area>/falls_known_lidar.csv (the
lidar step at each known fall) and output/<area>/falls_checked.csv (every 10 m candidate with what lidar said: the
moves). FALLS_PROCS (4) processes read at once.
"""
import os, sys, time, json, hashlib
import numpy as np, pandas as pd, geopandas as gpd, shapely, shapely.ops, pyogrio
from config import REGIONS, MAP_OUT, RAW_ROOT, DERIVED_ROOT, SHARED, SHARED_DERIVED, NATIONAL, EPSG, AREA
import lidarstore, lidarshare, bedprofile as BP, streamspecs

RULES = "05f v1 2026-12-02"           # change it to read every reach again
PROCS = int(os.environ.get("FALLS_PROCS", "4"))
FT = 3.28084
SCAN_KM2 = 1.0           # the 10 m finder's floor (04_knickpoints.py MIN_AREA)
CHUNK, OVER, EXT = 1000.0, 60.0, 40.0   # m of creek read at once, their overlap, and how far past a reach's ends
MIN_STEP = 1.0           # m: steps kept from the bed profile (bedprofile.steps)
CONFIRM_H = 1.5          # m (5 ft): a lidar step this high in a 10 m find's run (+-MATCH_M) confirms it
MATCH_M = 40.0           # m around a 10 m find's top-to-pool line
LIDAR_ONLY_VERT = 6.0    # m (20 ft) of near-vertical drop: a lidar step no 10 m find stands for, shown on its own. On
                         # the Smokies (2026-12-02) 22% of such steps were a listed fall, 0-2% of those with less
# A step against its own creek: its slope (its whole drop over its length) / the reach's gradient (05_score.py's
# gradient_pct, at least 2%). On LA, the Smokies and Lexington (2026-12-02) steps 10 x as steep as their creek were a
# listed fall 13% / 46% / 6% of the time, under 3 x 1-2% / 10-12% / 0-7%: LA's canyons are steep throughout, and a
# near-vertical 20 ft there is often a chute in a creek as steep, not a fall
KNICK_ONLY = 3.0         # a lidar step of its own: at least this
KNICK_PROMOTE = 2.0      # a 10 m "steep reach" made a find: at least this (10 ft+ plunges at 2-3 x: 17% / 13% / 2% listed)
KNICK_HIGH = 10.0
PROMOTE_VERT = 3.0       # m (10 ft): a 10 m "steep reach" with this much near-vertical drop on lidar is a find (11-35%
                         # listed falls; under it 4%, 401 steps); a 10 m "DEM artifact" needs LIDAR_ONLY_VERT
NO_STEP_KM2 = 10.0       # lidar's "no step here" sets a 10 m find aside only on creeks under this: on rivers lidar sees
                         # the water's flattened surface (Bluet Falls, 49 km2; Nantahala Cascades, 29 km2)
PIT_M = 3.0              # m: below a lidar step, ground this far above the creek's lowest point upstream of it (the
PIT_SHARE = 0.15         # bed never rises going down) along this share of the next 200 m: the line fell into a hole
                         # and climbs out of it, a quarry, a mine or a basin behind a dam, not a fall (Duncan Branch in
                         # the Smokies: a 100 ft "fall" into a quarry pit, 19 m; at real falls 0.1-0.3 m)
ROAD_TOP_M = 15.0        # m from a lidar step's top to a road crossing: its culvert or bridge (a fall beside a road stays)
ROAD_M = 25.0            # m from a step to a road crossing the creek (culvert fills, bridges)
DAM_M = 60.0             # m from a step to a mapped dam or weir
LAKE_M = 40.0            # m from a 10 m-only step to a lake's shore
SEAM_M = 60.0            # m from a 10 m-only step to the seam of two range boxes
KNOWN_M = 200.0          # m: a find this close to a listed fall is that fall (05_score.py's "matches mapped waterfall")
SWIM_H, SWIM_KM2 = 6 / FT, 1 / 0.386102      # the pool rule (the user, 2026-12-01: "Looser: 6 ft, 1 sq mi")
UNMAPPED = {"unmapped waterfall-like step", "unmapped cascade", "unmapped short fall (big creek)"}
t_start = time.time()
# a run that fails leaves no old finds behind (06_map.py then shows 05_score's 10 m finds, as before this step)
for _f in ("falls_finds.gpkg", "falls_known_lidar.csv", "falls_checked.csv"):
    if os.path.exists(f"{MAP_OUT}/{_f}"):
        os.remove(f"{MAP_OUT}/{_f}")

# ---- reaches: 05_score's lines, or 05e's traced ones (on the channel) ----
done = [r for r in REGIONS if os.path.exists(f"{MAP_OUT}/{r}/streams_scored.gpkg")]
sc = pd.concat([gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg", columns=["sid", "name", "area_km2", "in_lake", "gradient_pct"])
                for r in done], ignore_index=True)
sc = gpd.GeoDataFrame(sc, crs=4326).to_crs(EPSG)
sc = sc[sc.geom_type == "LineString"].drop_duplicates("sid").reset_index(drop=True)
_tp = f"{MAP_OUT}/streams_traced.gpkg"
n_traced = 0
if os.path.exists(_tp):
    tr = gpd.read_file(_tp)
    tr = tr[tr.kept == "traced"].to_crs(EPSG).set_index("sid").geometry
    m_ = sc.sid.isin(tr.index)
    sc.loc[m_, "geometry"] = tr.reindex(sc.sid[m_]).values
    n_traced = int(m_.sum())
side = {}
for r in done:
    for f_, cols in (("flow_streams.csv", ["sid", "comid", "water_class"]), ("bedrock_streams.csv", ["sid", "rock"]),
                     ("area_streams.csv", ["sid", "area_full_km2"])):
        p = f"{MAP_OUT}/{r}/{f_}"
        if os.path.exists(p):
            d = pd.read_csv(p, usecols=lambda c: c in cols)
            side.setdefault(f_, []).append(d)
for f_ in side:
    sc = sc.merge(pd.concat(side[f_], ignore_index=True).drop_duplicates("sid"), on="sid", how="left")
for c_ in ("comid", "water_class", "rock", "area_full_km2"):
    if c_ not in sc:
        sc[c_] = np.nan
sc["q_cfs"] = streamspecs.mean_flow(sc.comid.to_numpy(), sc.area_full_km2.fillna(sc.area_km2).to_numpy(float),
                                    streamspecs.nhdplus_flows(f"{SHARED}/flow"))
G = sc.geometry.values
A = sc.area_km2.fillna(0).to_numpy(float)
scan = np.flatnonzero((A >= SCAN_KM2) & ~sc.in_lake.fillna(False).astype(bool).to_numpy() & (shapely.length(G) >= 20))
print(f"{len(sc)} reaches, {n_traced} on 05e's traced line; {len(scan)} of {SCAN_KM2:g} km2 or more to read on lidar",
      flush=True)

r1 = lambda p: (round(p[0], 1), round(p[1], 1))
starts, ends = {}, {}
for i, g in enumerate(G):
    c = g.coords
    starts.setdefault(r1(c[0]), []).append(i)
    ends.setdefault(r1(c[-1]), []).append(i)


def extended(i):
    """The reach's line with EXT m of the biggest reach above and of the reach below (lines run downstream), and where
    the reach itself starts and ends along it."""
    g = G[i]
    co = list(g.coords)
    a0 = 0.0
    up = [j for j in ends.get(r1(co[0]), []) if j != i]
    if up:
        u = G[max(up, key=lambda j: A[j])]
        if u.length > 1:
            piece = shapely.ops.substring(u, max(0.0, u.length - EXT), u.length)
            pc = list(piece.coords)
            co = pc[:-1] + co
            a0 = piece.length
    dn = [j for j in starts.get(r1(g.coords[-1]), []) if j != i]
    if dn and G[dn[0]].length > 1:
        piece = shapely.ops.substring(G[dn[0]], 0.0, min(EXT, G[dn[0]].length))
        co = co + list(piece.coords)[1:]
    return shapely.LineString(co), a0, a0 + g.length


# ---- the lidar catalogue (as 05e reads it) ----
bb = gpd.GeoSeries([shapely.box(*REGIONS[r]["bbox"]) for r in done], crs=EPSG)
cat, note = None, []
try:
    cat, why_ = lidarstore.catalog(tuple(bb.buffer(3000).to_crs(4326).total_bounds), f"{SHARED}/cache")
    if why_:
        note.append(why_)
except Exception as ex:                       # noqa: BLE001  no catalogue: the 10 m finds alone, as before
    note.append(f"no lidar catalogue ({type(ex).__name__}: {str(ex)[:80]})")
store = lidarstore.store_ok() if cat is not None else None
if cat is not None and store is None:
    note.append(f"the lidar store {lidarstore.STORE} is not there (the external drive unplugged?)")

# ---- each reach's steps, kept by its line, the rules and its survey ----
KEEP = f"{SHARED_DERIVED}/bed_steps.csv.gz"
_scan = set(scan.tolist())
key = np.array([hashlib.sha1((RULES + "|").encode() + shapely.to_wkb(shapely.set_precision(extended(i)[0], 0.01)))
                .hexdigest()[:20] if i in _scan else "" for i in range(len(G))], dtype=object)
sv = np.array([""] * len(G), dtype=object)
if cat is not None:
    for i, (wk, _) in zip(scan, lidarstore.newest(cat, EPSG, [G[i].buffer(20).bounds for i in scan])):
        sv[i] = wk
old = pd.read_csv(KEEP, dtype={"key": str, "sv": str, "steps": str}, keep_default_na=False) if os.path.exists(KEEP) else pd.DataFrame(columns=["key", "sv", "steps", "lidar_m"])
old = old.drop_duplicates("key").set_index("key")
# (one read before with no ground under it at all is read again: 05e may have found ground further down the list of
# surveys since (lidarstore.Down, 2026-12-29), and the newest survey over it, by its outline, is the same as before)
_bare = set(old.index[pd.to_numeric(old.lidar_m, errors="coerce").fillna(0).to_numpy(float) == 0]) if len(old) else set()
todo = [i for i in scan if key[i] not in old.index or key[i] in _bare
        or (sv[i] and old.sv.get(key[i], "") != sv[i] and not lidarstore.STORE_ONLY)]
if store is None:
    todo = []
print(f"reaches read before with the same line and survey: {len(scan) - len(todo)}; to read: {len(todo)}", flush=True)

STEP_COLS = ["i0", "i1", "top", "base", "h", "length", "vert", "h20", "h4", "h10", "sharp", "pool", "pool_w", "above_w"]


def read_reach(li, i):
    """[step dicts with tx, ty, bx, by] of reach i and the metres of it read on lidar."""
    ln, a0, a1 = extended(i)
    L = ln.length
    n_ch = max(1, int(np.ceil((L - OVER) / (CHUNK - OVER))))
    cuts = np.linspace(0, L, n_ch + 1)
    out, got = [], 0.0
    for k in range(n_ch):
        lo, hi = max(0.0, cuts[k] - (OVER if k else 0)), min(L, cuts[k + 1] + (OVER if k < n_ch - 1 else 0))
        seg = shapely.ops.substring(ln, lo, hi)
        if seg.length < 10:
            continue
        geom = seg.buffer(BP.HALF + 2)
        arr, T, wu = li.read(geom.bounds, geom)
        if arr is None:
            continue
        pr = BP.bed_profile(seg, arr, T)
        if pr is None or pr["nan"] > 0.5:
            continue
        s, xy = pr["s"], pr["xy"]
        if not pr["down"]:
            s_ln = lo + (seg.length - s)       # stations back on the extended line's measure
        else:
            s_ln = lo + s
        core_lo, core_hi = max(a0, cuts[k]), min(a1, cuts[k + 1])
        got += max(0.0, core_hi - core_lo) * (1 - pr["nan"])
        for st in BP.steps(pr["bed"], s, pr["w3"], min_h=MIN_STEP):
            st_top = s_ln[st["i0"]]
            if not (core_lo <= st_top < core_hi):
                continue
            st.update(tx=float(xy[st["i0"], 0]), ty=float(xy[st["i0"], 1]), bx=float(xy[st["i1"], 0]),
                      by=float(xy[st["i1"], 1]), survey=wu)
            out.append(st)
    return out, got


def work(chunk):
    li = lidarstore.Lidar(cat, EPSG)
    res = []
    for i in chunk:
        try:
            st, got = read_reach(li, i)
            res.append((i, json.dumps([{k: (v if isinstance(v, str) else float(v)) for k, v in d.items()} for d in st]), got))
        except Exception as ex:               # noqa: BLE001  a reach that can't be read: no lidar steps on it
            print(f"  NOTE reach {sc.sid.iloc[i]}: {type(ex).__name__}: {str(ex)[:100]}", flush=True)
            res.append((i, json.dumps([]), -1.0))
    return res


new = {}
if todo:
    t0 = time.time()
    mid = shapely.line_interpolate_point(G[todo], 0.5, normalized=True)
    order = np.lexsort((shapely.get_x(mid) // 2500, shapely.get_y(mid) // 2500))
    ordered = [todo[k] for k in order]
    chunks = [ordered[k:k + 40] for k in range(0, len(ordered), 40)]
    if PROCS > 1 and len(chunks) > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(PROCS) as pool:
            for k, res in enumerate(pool.imap_unordered(work, chunks)):
                new.update({i: (s_, g_) for i, s_, g_ in res})
                if k % 50 == 0:
                    print(f"  {len(new)}/{len(todo)} reaches read ({time.time() - t0:.0f} s)", flush=True)
    else:
        for ch in chunks:
            new.update({i: (s_, g_) for i, s_, g_ in work(ch)})
    print(f"read {len(todo)} reaches on lidar in {time.time() - t0:.0f} s", flush=True)
steps_of, lidar_m = {}, np.zeros(len(G))
keep_rows = []
for i in scan:
    if i in new:
        s_, g_ = new[i]
        if g_ >= 0:
            keep_rows.append(dict(key=key[i], sv=sv[i], steps=s_, lidar_m=g_))
    elif key[i] in old.index:
        s_, g_ = old.steps[key[i]], float(old.lidar_m[key[i]])
    else:
        continue
    steps_of[i], lidar_m[i] = json.loads(s_), max(0.0, g_)
if keep_rows or len(old):
    kept_ = pd.concat([old.reset_index()[old.reset_index().key.isin(set(key[scan]))] if len(old) else None,
                       pd.DataFrame(keep_rows)], ignore_index=True).drop_duplicates("key", keep="last")
    os.makedirs(SHARED_DERIVED, exist_ok=True)
    kept_.to_csv(KEEP + ".tmp.gz", index=False)
    os.replace(KEEP + ".tmp.gz", KEEP)
with_lidar = lidar_m >= 0.5 * shapely.length(G)
print(f"lidar along {with_lidar[scan].sum()} of {len(scan)} scanned reaches "
      f"({lidar_m[scan].sum() / 1000:,.0f} of {shapely.length(G[scan]).sum() / 1000:,.0f} km)", flush=True)
# held against this map's previous build before anything is written (lidarshare.py: a machine whose lidar store lacks the
# map's tiles stops here instead of drawing the 10 m finds; 2026-12-03 five maps lost 47 listed falls so)
lidarshare.check("05f_falls", float(np.minimum(lidar_m[scan], shapely.length(G[scan])).sum()), float(shapely.length(G[scan]).sum()),
                 reach_m=None if not lidarstore.STORE_ONLY else
                 float(lidarstore.reach_m(cat, EPSG, G[scan]).sum()) if cat is not None and store else 0.0)

ls = pd.DataFrame([dict(reach=i, **st) for i, sts in steps_of.items() for st in sts])
if not len(ls):
    ls = pd.DataFrame(columns=["reach", "tx", "ty", "bx", "by", "survey"] + STEP_COLS)
ls["geometry"] = shapely.linestrings(np.stack([np.c_[ls.tx, ls.ty], np.c_[ls.bx, ls.by]], axis=1)) if len(ls) else []
ls = gpd.GeoDataFrame(ls, geometry="geometry", crs=EPSG)
_grad = sc.gradient_pct.to_numpy(float) / 100 if "gradient_pct" in sc else np.full(len(sc), np.nan)
ls["knick"] = (ls.h / ls["length"].clip(lower=2.0)) / np.fmax(np.nan_to_num(_grad[ls.reach.astype(int).values], nan=0.02), 0.02) \
    if len(ls) else []
if len(ls):          # every lidar step, for the scorecard (not drawn)
    ls.assign(sid=sc.sid.values[ls.reach.astype(int).values], grad=sc.get("gradient_pct", pd.Series(np.nan, index=sc.index)).values[ls.reach.astype(int).values]) \
        .drop(columns=["survey"], errors="ignore").to_file(f"{SHARED_DERIVED}/bed_steps_all.gpkg.tmp.gpkg", driver="GPKG")
    os.replace(f"{SHARED_DERIVED}/bed_steps_all.gpkg.tmp.gpkg", f"{SHARED_DERIVED}/bed_steps_all.gpkg")
print(f"lidar steps of {MIN_STEP:g} m or more: {len(ls)}; of 5 ft+: {int((ls.h >= 1.5).sum())}; "
      f"15 ft+: {int((ls.h >= 4.5).sum())}", flush=True)

# ---- what sets a find aside: dams, road crossings, lake shores, box seams ----
rngs_raw = [r for r in done if os.path.exists(f"{RAW_ROOT}/{r}/osm_roads.gpkg")]
roads = pd.concat([gpd.read_file(f"{RAW_ROOT}/{r}/osm_roads.gpkg", columns=["highway"]).to_crs(EPSG) for r in rngs_raw],
                  ignore_index=True) if rngs_raw else gpd.GeoDataFrame(geometry=[], crs=EPSG)
rtree = shapely.STRtree(roads.geometry.values)
cross_pts = []
for g in G:
    for j in rtree.query(g, predicate="intersects"):
        x = shapely.intersection(g, roads.geometry.values[j])
        cross_pts += [p for p in shapely.get_parts(shapely.force_2d(x)) if p.geom_type == "Point"]
cross_pts = np.array(cross_pts, dtype=object)
dams = []
for r in done:
    p = f"{RAW_ROOT}/{r}/nhd_points.gpkg"
    if os.path.exists(p):
        d = gpd.read_file(p)
        dams.append(d[d.ftype == 343].to_crs(EPSG).geometry)
    p = f"{RAW_ROOT}/{r}/osm_dams.gpkg"
    if os.path.exists(p):
        dams.append(gpd.read_file(p).to_crs(EPSG).geometry)
W_, S_, E_, N_ = bb.to_crs(4269).total_bounds
lakes = []
if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg"):
    lakes.append(gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(EPSG).geometry)
for hu in sorted({h for r in done for h in REGIONS[r]["hu4"]}):
    gp = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
    if not os.path.exists(gp):
        continue
    lyrs = {l.lower(): l for l in pyogrio.list_layers(gp)[:, 0]}
    if "nhdline" in lyrs:          # NHD's dam and weir lines (ftype 343)
        ln_ = gpd.read_file(gp, layer=lyrs["nhdline"], bbox=(W_, S_, E_, N_))
        ln_.columns = [c.lower() if c != "geometry" else c for c in ln_.columns]
        dams.append(ln_[ln_.ftype == 343].to_crs(EPSG).geometry.force_2d())
    if "nhdwaterbody" in lyrs:     # NHD's lakes, ponds and reservoirs
        wb = gpd.read_file(gp, layer=lyrs["nhdwaterbody"], bbox=(W_, S_, E_, N_))
        wb.columns = [c.lower() if c != "geometry" else c for c in wb.columns]
        lakes.append(wb[wb.ftype.isin([390, 436])].to_crs(EPSG).geometry.force_2d())
dams = np.array([g for g in pd.concat(dams, ignore_index=True) if g is not None and not g.is_empty] if dams else [],
                dtype=object)
lakes = np.array([g for g in pd.concat(lakes, ignore_index=True) if g is not None and not g.is_empty] if lakes else [],
                 dtype=object)
shores = shapely.boundary(shapely.make_valid(lakes)) if len(lakes) else lakes
_e = shapely.union_all([shapely.boundary(g) for g in bb.values])
seams = shapely.difference(_e, shapely.buffer(shapely.boundary(shapely.union_all(bb.values)), 5))


def near(geoms, other, dist):
    if other is None or len(other) == 0 or len(geoms) == 0:
        return np.zeros(len(geoms), bool)
    t = shapely.STRtree(other)
    a, _ = t.query(np.asarray(geoms, dtype=object), predicate="dwithin", distance=dist)
    out = np.zeros(len(geoms), bool)
    out[np.unique(a)] = True
    return out


# ---- the 10 m candidates, checked on lidar ----
kp = pd.concat([gpd.read_file(f"{MAP_OUT}/{r}/waterfall_candidates.gpkg").to_crs(EPSG) for r in done
                if os.path.exists(f"{MAP_OUT}/{r}/waterfall_candidates.gpkg")], ignore_index=True)
kp = gpd.GeoDataFrame(kp, crs=EPSG)
kstep = shapely.linestrings(np.stack([np.c_[kp.geometry.x, kp.geometry.y], np.c_[kp.pool_x, kp.pool_y]], axis=1)) \
    if len(kp) else np.array([], dtype=object)
# the 10 m candidate's reach (its top's nearest scanned line within 60 m) and whether lidar was read there
_rt = shapely.STRtree(G)
k_reach = np.full(len(kp), -1)
for j, p in enumerate(kp.geometry.values):
    nb = _rt.query(p, predicate="dwithin", distance=60)
    if len(nb):
        k_reach[j] = nb[np.argmin(shapely.distance(p, G[nb]))]
k_lidar = np.array([r_ >= 0 and with_lidar[r_] for r_ in k_reach])
# its height over its sharpest 30 m on the 10 m data: along its own line (top to pool) on the reach, from the DEM
import rasterio
def h30_10m(df):
    out = np.full(len(df), np.nan)
    for r in done:
        m = (df.did.str.split(":").str[0] == r).to_numpy()
        if not m.any() or not os.path.exists(f"{DERIVED_ROOT}/{r}/dem_filled.tif"):
            continue
        src = rasterio.open(f"{DERIVED_ROOT}/{r}/dem_filled.tif")
        zf = src.read(1).astype("float64")
        fd = rasterio.open(f"{DERIVED_ROOT}/{r}/flowdir.tif").read(1)
        from flowpath import CODES
        H_, W_ = zf.shape
        T = src.transform
        for j in np.flatnonzero(m):
            d = df.iloc[j]
            c0, r0 = ~T * (d.geometry.x, d.geometry.y)
            c1, r1_ = ~T * (d.pool_x, d.pool_y)
            rr, cc, tr_, tc_ = int(r0), int(c0), int(r1_), int(c1)
            zs, ss, s_ = [], [], 0.0
            for _ in range(3000):
                if not (0 <= rr < H_ and 0 <= cc < W_):
                    break
                zs.append(zf[rr, cc]); ss.append(s_)
                if (rr, cc) == (tr_, tc_) or fd[rr, cc] not in CODES:
                    break
                dr, dc = CODES[fd[rr, cc]]
                rr, cc = rr + dr, cc + dc
                s_ += 10 * np.hypot(dr, dc)
            zs, ss = np.array(zs), np.array(ss)
            best = 0.0
            for a in range(len(zs)):
                b = np.searchsorted(ss, ss[a] + 30, side="right") - 1
                if b > a:
                    best = max(best, zs[a] - zs[b])
            out[j] = best if len(zs) > 1 else df.drop_m.iloc[j]
    return out
kp["h30"] = h30_10m(kp) if len(kp) else []
# the lidar steps in each candidate's run
ltree = shapely.STRtree(ls.geometry.values) if len(ls) else None
k_best = np.full(len(kp), -1)
k_nst = np.zeros(len(kp), int)
if ltree is not None and len(kp):
    a, b = ltree.query(kstep, predicate="dwithin", distance=MATCH_M)
    for j in np.unique(a):
        cand = b[a == j]
        cand = cand[ls.h.values[cand] >= CONFIRM_H]
        k_nst[j] = len(cand)
        if len(cand):
            k_best[j] = cand[np.argmax(ls.h.values[cand] + 2 * ls.vert.values[cand])]
# the 10 m status without the known falls (as if none were listed): the finder's own verdict
blind = np.select([(kp.dam_m < 250) | kp.dam_lake.astype(bool), kp.road_crossing.astype(bool) | kp.artifact_risk.astype(bool),
                   kp.kind == "waterfall-like step", kp.kind == "cascade / knickpoint", kp.kind == "short fall / pool (big creek)"],
                  ["dam / weir", "likely DEM artifact", "unmapped waterfall-like step", "unmapped cascade",
                   "unmapped short fall (big creek)"], "steep reach") if len(kp) else np.array([])
kp["blind"] = blind

# ---- the finds: 10 m candidates lidar confirms or couldn't check, and lidar steps of their own ----
rows = []
used = set()
for j in range(len(kp)):
    d = kp.iloc[j]
    b_ = k_best[j]
    shown10 = d.blind in UNMAPPED
    if b_ >= 0:
        st = ls.iloc[b_]
        # a 10 m steep reach or DEM-artifact call that lidar shows to be a real plunge is a find too
        promote = (d.blind == "steep reach" and st.vert >= PROMOTE_VERT and st.knick >= KNICK_PROMOTE) or \
            (d.blind == "likely DEM artifact" and st.vert >= LIDAR_ONLY_VERT and st.knick >= KNICK_PROMOTE)
        if not shown10 and not promote:
            continue
        if b_ in used:            # one lidar step confirming two overlapping 10 m runs: one find
            continue
        used.add(b_)
        rows.append(dict(src="lidar+10m", did=d.did, reach=k_reach[j], step=b_, h10=d.drop_m, h30=d.h30, run10=d.run_m,
                         kind10=d.kind, blind=d.blind, n_lidar=k_nst[j]))
    elif shown10:
        no_step = k_lidar[j] and float(d.area_km2) < NO_STEP_KM2
        rows.append(dict(src="10m, not on lidar" if no_step else "10m", did=d.did, reach=k_reach[j], step=-1,
                         h10=d.drop_m, h30=d.h30, run10=d.run_m, kind10=d.kind, blind=d.blind, n_lidar=0))
# lidar steps of their own
if len(ls):
    big = np.flatnonzero(((ls.vert >= LIDAR_ONLY_VERT) & (ls.knick >= KNICK_ONLY)).to_numpy())
    # one find per creek stretch: steps within 60 m of a 10 m candidate (any status) or of a bigger lidar step go
    near_k = near(ls.geometry.values[big], kstep, 60) if len(kp) else np.zeros(len(big), bool)
    big = big[~near_k]
    big = np.array([b_ for b_ in big[np.argsort(-ls.h.values[big])] if b_ not in used], int)
    # the biggest first; any step within 60 m of one taken goes with it
    if len(big):
        bt = shapely.STRtree(ls.geometry.values[big])
        a_, b2 = bt.query(ls.geometry.values[big], predicate="dwithin", distance=60)
        gone = np.zeros(len(big), bool)
        for k_ in range(len(big)):
            if gone[k_]:
                continue
            gone[b2[(a_ == k_) & (b2 > k_)]] = True
            b_ = big[k_]
            rows.append(dict(src="lidar", did=None, reach=int(ls.reach.values[b_]), step=int(b_), h10=np.nan, h30=np.nan,
                             run10=np.nan, kind10=None, blind=None, n_lidar=1))
F = pd.DataFrame(rows, columns=None if rows else ["src", "did", "reach", "step", "h10", "h30", "run10", "kind10", "blind", "n_lidar"])
print("finds before the filters:", F.src.value_counts().to_dict(), flush=True)

# geometry of each find: the lidar step's top and base where it has one, else the 10 m step's
kp_i = {d: i for i, d in enumerate(kp.did)} if len(kp) else {}
tx, ty, bx_, by_ = [], [], [], []
for r in F.itertuples():
    if r.step >= 0:
        st = ls.iloc[int(r.step)]
        tx.append(st.tx); ty.append(st.ty); bx_.append(st.bx); by_.append(st.by)
    else:
        d = kp.iloc[kp_i[r.did]]
        tx.append(d.geometry.x); ty.append(d.geometry.y); bx_.append(d.pool_x); by_.append(d.pool_y)
F["tx"], F["ty"], F["bx"], F["by"] = tx, ty, bx_, by_


def pit_check(rows_, local=False):
    """For (i, reach, tx, ty, bx, by): True where the creek's lidar line falls into a hole below the step. local: instead
    (has lidar there, the biggest step's height there), for a 10 m find on a reach read on lidar that showed no step in
    its run: whether lidar covers the find's own stretch (a reach can be half read: a survey's edge, a gap)."""
    li = lidarstore.Lidar(cat, EPSG)
    out_ = []
    for i, reach, tx_, ty_, bx2, by2 in rows_:
        try:
            g = G[reach]
            co = list(g.coords)
            dn = [j for j in starts.get(r1(co[-1]), []) if j != reach]
            if dn:
                co = co + list(G[dn[0]].coords)[1:]
            ln = shapely.LineString(co)
            s0, s1 = ln.project(shapely.Point(tx_, ty_)), ln.project(shapely.Point(bx2, by2))
            seg = shapely.ops.substring(ln, max(0.0, min(s0, s1) - 60), min(ln.length, max(s0, s1) + 200))
            if seg.length < 30:
                out_.append((i, (False, 0.0) if local else False)); continue
            arr, T, _ = li.read(seg.buffer(BP.HALF + 2).bounds, seg.buffer(BP.HALF + 2))
            pr = BP.bed_profile(seg, arr, T) if arr is not None else None
            if pr is None or (local and pr["nan"] > 0.2):
                out_.append((i, (False, 0.0) if local else False)); continue
            if local:
                hs_ = [q["h"] for q in BP.steps(pr["bed"], pr["s"], pr["w3"], min_h=MIN_STEP)]
                out_.append((i, (True, max(hs_) if hs_ else 0.0))); continue
            gap = pr["raw"] - pr["bed"]
            sb = (seg.length - (max(s0, s1) - max(0.0, min(s0, s1) - 60))) if not pr["down"] else (max(s0, s1) - max(0.0, min(s0, s1) - 60))
            below = gap[pr["s"] >= sb]
            below = below[np.isfinite(below)]
            out_.append((i, bool(len(below) and np.nanmax(below) >= PIT_M and np.mean(below > 1.0) >= PIT_SHARE)))
        except Exception:                     # noqa: BLE001
            out_.append((i, (False, 0.0) if local else False))
    return out_


def pit_local(rows_):
    return pit_check(rows_, local=True)


F["f_pit"] = False
if len(F) and cat is not None and store is not None:
    _todo = [(i, int(r.reach), r.tx, r.ty, r.bx, r.by) for i, r in enumerate(F.itertuples())
             if r.src.startswith("lidar") and r.reach is not None and r.reach >= 0]
    _ch = [_todo[k:k + 50] for k in range(0, len(_todo), 50)]
    _res = []
    if PROCS > 1 and len(_ch) > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(PROCS) as pool:
            for r_ in pool.imap_unordered(pit_check, _ch):
                _res += r_
    else:
        for c_ in _ch:
            _res += pit_check(c_)
    for i, v in _res:
        F.loc[F.index[i], "f_pit"] = v
    print(f"lidar finds checked for a pit below: {len(_todo)}; in a pit: {int(F.f_pit.sum())}", flush=True)
    # a 10 m find lidar "shows no step" at: only where lidar covers its own stretch and shows no step of CONFIRM_H there
    _ns = [(i, int(r.reach), r.tx, r.ty, r.bx, r.by) for i, r in enumerate(F.itertuples())
           if r.src == "10m, not on lidar" and r.reach is not None and r.reach >= 0]
    _res = []
    for k_ in range(0, len(_ns), 50):
        _res += pit_local(_ns[k_:k_ + 50])
    n_back = 0
    for i, (cov, hmax) in _res:
        if not cov or hmax >= CONFIRM_H:
            F.loc[F.index[i], "src"] = "10m"
            n_back += 1
    print(f"10 m finds lidar showed no step at: {len(_ns)}; kept, lidar not covering their stretch or a step there: "
          f"{n_back}", flush=True)
seg = shapely.linestrings(np.stack([np.c_[F.tx, F.ty], np.c_[F.bx, F.by]], axis=1)) if len(F) else np.array([], dtype=object)
on_lidar = F.src.str.startswith("lidar").to_numpy() if len(F) else np.array([], bool)
F["f_dam"] = near(seg, dams, DAM_M)
# a road crossing the creek at the drop's lip: within ROAD_M of a 10 m step's top, ROAD_TOP_M of a lidar step's (the
# culvert's fill or the bridge makes the lip; a fall beside or below a road crossing stays: Steep Creek and Railcar
# falls, Oregon, were lost when the test took the 10 m step's whole run)
_tops = shapely.points(np.c_[F.tx, F.ty]) if len(F) else np.array([], dtype=object)
F["f_road"] = np.where(on_lidar, near(_tops, cross_pts, ROAD_TOP_M), near(_tops, cross_pts, ROAD_M)) if len(F) else []
F["f_lake"] = near(seg, shores, LAKE_M) & ~on_lidar
# a step leaving a lake (its top on the shore, its base farther from the lake): a lake's outlet drop is its dam or
# weir far more often than a fall (measured on the listed falls: falls-finder-v2 report), lidar or not
_lt = shapely.STRtree(lakes) if len(lakes) else None
f_out = np.zeros(len(F), bool)
if _lt is not None and len(F):
    _tp_ = shapely.points(np.c_[F.tx, F.ty])
    _bp_ = shapely.points(np.c_[F.bx, F.by])
    a_, b_ = _lt.query(_tp_, predicate="dwithin", distance=LAKE_M)
    for i_, k_ in zip(a_, b_):
        if shapely.distance(_bp_[i_], lakes[k_]) >= shapely.distance(_tp_[i_], lakes[k_]) + 10:
            f_out[i_] = True
F["f_outlet"] = f_out
F["f_seam"] = (shapely.distance(seg, seams) < SEAM_M) & ~on_lidar if len(F) and not seams.is_empty else False
F["f_nolidar"] = F.src.eq("10m, not on lidar") if len(F) else []
F["drop_reason"] = np.select([F.f_dam, F.f_road, F.f_outlet, F.f_pit, F.f_nolidar, F.f_lake, F.f_seam],
                             ["a dam or weir", "a road crosses the creek here", "a lake's outlet (likely its dam)",
                              "a pit below it (a quarry, a mine or a basin): not a fall",
                              "lidar shows no step here",
                              "on a lake's shore (10 m data only)", "on the seam of two map boxes (10 m data only)"], "") \
    if len(F) else []

# ---- height, kind, pool, confidence and why ----
_named = np.flatnonzero(sc.name.notna().to_numpy() & (sc.name.astype(str) != ""))
_ntree = shapely.STRtree(G[_named]) if len(_named) else None


def stream_of(r, reach):
    """The creek's name for the card: its reach's, else the 10 m candidate's (05_score.py: its reach's or the nearest NHD
    line's within 80 m), else the nearest named drawn creek within 80 m."""
    if reach >= 0 and isinstance(sc.name.iloc[reach], str) and sc.name.iloc[reach]:
        return sc.name.iloc[reach]
    if r.did is not None and r.did in kp_i and isinstance(kp.stream.iloc[kp_i[r.did]], str) and kp.stream.iloc[kp_i[r.did]]:
        return kp.stream.iloc[kp_i[r.did]]
    if _ntree is not None:
        p_ = shapely.Point(r.tx, r.ty)
        nb = _ntree.query(p_, predicate="dwithin", distance=80)
        if len(nb):
            return sc.name.iloc[_named[nb[np.argmin(shapely.distance(p_, G[_named[nb]]))]]]
    return None


def ftxt(m):
    return f"{int(round(m * FT / 5) * 5) if m * FT >= 20 else int(round(m * FT))} ft"


out = []
for r in F.itertuples():
    reach = int(r.reach) if r.reach is not None and r.reach >= 0 else -1
    akm = float(A[reach]) if reach >= 0 else np.nan
    if r.did is not None and r.did in kp_i:
        akm = float(kp.area_km2.iloc[kp_i[r.did]])
    wc = sc.water_class.iloc[reach] if reach >= 0 else None
    q = sc.q_cfs.iloc[reach] if reach >= 0 else np.nan
    rock = sc.rock.iloc[reach] if reach >= 0 else None
    yr = isinstance(wc, str) and wc.startswith("year-round")
    why = []
    if r.step >= 0:
        st = ls.iloc[int(r.step)]
        # its height: the most the bed falls over 20 m of it (at north Georgia's 588 listed falls with a height,
        # within +-50% of the guide's for 73%, median error 7 ft; the whole step's drop 58%), and never less than its
        # near-vertical part; the whole step (a long cascade) in its why
        htot, length, vert = float(st.h), float(st.length), float(st.vert)
        h, hs = max(float(st.h20), vert), "d"
        kind = "fall" if vert >= 1.5 and vert >= 0.4 * h else ("cascade" if length >= 2.5 * htot else "steep drop")
        pool_sign = bool(st.pool >= 5 and st.pool_w >= 1.3 * max(st.above_w, 1.0)) if np.isfinite(st.pool_w) else False
        whole = f" ({ftxt(htot)} over {ftxt(length)} in all)" if htot - h >= 1.5 else ""
        if kind == "fall":
            why.append(f"lidar shows the creek falling {ftxt(vert)} almost straight down" +
                       (f", {ftxt(h)} over its steepest 65 ft" if h - vert >= 1.0 else "") + whole)
        elif kind == "cascade":
            why.append(f"lidar shows a cascade dropping {ftxt(h)} over its steepest 65 ft{whole}")
        else:
            why.append(f"lidar shows the creek dropping {ftxt(h)} in {ftxt(max(min(length, 20), 2))}{whole}")
        if np.isfinite(st.knick) and st.knick >= KNICK_HIGH:
            why.append(f"{int(min(st.knick, 99))} times as steep as the creek around it")
        if r.src == "lidar+10m":
            why.append("the 10 m elevation data shows a step here too")
        else:
            why.append("the 10 m elevation data missed it")
        sharp = float(st.h4) / 4.0
    else:
        h, hs, length, vert = float(r.h30), "t", float(r.run10), np.nan
        htot = float(r.h10)
        kind = {"waterfall-like step": "fall", "short fall / pool (big creek)": "short fall"}.get(r.kind10, "cascade")
        pool_sign, sharp = False, np.nan
        knick = np.nan
        why.append(f"only the 10 m elevation data: about {ftxt(h)} of drop over its steepest 100 ft "
                   f"({ftxt(r.h10)} over {ftxt(r.run10)} in all); " +
                   ("lidar here sees only the river's flattened water surface" if r.src == "10m, not on lidar"
                    else "no lidar was read here"))
    # confidence, as the scorecard measured how often each kind of find is a listed fall (falls-finder-v2 report)
    # (listed-fall shares on the Smokies, where lidar covers 99%: near-vertical 20 ft+ 35-64%, 10-20 ft 11-25%, 10 m
    # cascades lidar confirms 9-13%; without lidar, on the best-listed maps: 10 m waterfall-like steps of 80 ft+ 75%,
    # cascades 80 ft+ 54%, 40-80 ft 41%, smaller 15-25%)
    if hs == "d":
        knick = float(st.knick)
        if (vert >= 6.0 and knick >= 5.0) or (vert >= 3.0 and knick >= KNICK_HIGH):
            conf = 3
        elif vert >= 3.0 or (r.src == "lidar+10m" and (r.kind10 in ("waterfall-like step", "short fall / pool (big creek)")
                                                         or htot >= 15.0)):
            conf = 2
        else:
            conf = 1
    else:
        conf = 3 if (r.kind10 == "waterfall-like step" and r.h10 >= 24) else 2 if r.h10 >= 24 else 1
    if isinstance(rock, str) and rock == "unc":
        conf = max(1, conf - 1)
        why.append("on loose, unconsolidated ground (falls are rare there)")
    elif isinstance(rock, str) and rock in ("xtl", "vol"):
        why.append({"xtl": "on hard crystalline rock, where falls hold", "vol": "on volcanic rock, where falls hold"}[rock])
    # the user's pool rule (6 ft, 1 sq mi, flows all summer) on the drop that makes a plunge pool: on lidar its
    # near-vertical part, or a drop of 6 ft with the pool's sign below (flat and wider); a cascade's long slope makes none
    drop_ = (vert if vert >= SWIM_H or not pool_sign else h) if hs == "d" else h
    pool = bool(drop_ >= SWIM_H and akm >= SWIM_KM2 and yr)
    if pool and pool_sign:          # (the card says the pool rule itself; the why names only what lidar adds)
        why.append("a pool's sign below it: the creek goes flat and wider just below the drop on lidar")
    out.append(dict(knick=round(knick, 1) if np.isfinite(knick) else np.nan, h_m=round(h, 1), hs=hs, htot_m=round(htot, 1) if hs == "d" else np.nan, len_m=round(length, 0) if np.isfinite(length) else np.nan,
                    vert_m=round(vert, 1) if np.isfinite(vert) else np.nan, kind=kind, conf=conf, pool=pool,
                    pool_sign=pool_sign, sharp=round(sharp, 2) if np.isfinite(sharp) else np.nan,
                    area_km2=round(akm, 2) if np.isfinite(akm) else np.nan, water_class=wc,
                    q_cfs=round(float(q), 1) if np.isfinite(q) else np.nan, rock=rock,
                    sid=sc.sid.iloc[reach] if reach >= 0 else None, stream=stream_of(r, reach),
                    why=(why[0][:1].upper() + why[0][1:] + "".join("; " + w for w in why[1:]) + ".")))
F = pd.concat([F.reset_index(drop=True), pd.DataFrame(out)], axis=1) if len(F) else F

# known falls: the lidar step at each (its height for "≈ ft drop"), and finds that are a listed fall
kf_p = f"{SHARED}/known_falls.gpkg"
kf = gpd.read_file(kf_p).to_crs(EPSG) if os.path.exists(kf_p) else gpd.GeoDataFrame(geometry=[], crs=EPSG)
kf = kf[kf.intersects(shapely.union_all(bb.buffer(500).values))].reset_index(drop=True)
F["known_m"] = shapely.distance(seg, shapely.union_all(kf.geometry.values)) if len(kf) and len(F) else np.inf
kfl = []
if len(kf) and len(ls):
    a, b = ltree.query(kf.geometry.values, predicate="dwithin", distance=60)
    for i in range(len(kf)):
        c = b[a == i]
        c = c[ls.h.values[c] >= CONFIRM_H]
        if len(c):
            k = c[np.argmax(ls.h.values[c])]
            # its height as a find's: the most the bed falls over 20 m of the step, never less than its vertical part
            kfl.append(dict(name=kf.name.iloc[i], src=kf.src.iloc[i], x=kf.geometry.x.iloc[i], y=kf.geometry.y.iloc[i],
                            h_m=round(max(float(ls.h20.values[k]), float(ls.vert.values[k])), 1),
                            vert_m=round(float(ls.vert.values[k]), 1), htot_m=round(float(ls.h.values[k]), 1),
                            len_m=round(float(ls["length"].values[k]), 0)))
kfl = pd.DataFrame(kfl, columns=["name", "src", "x", "y", "h_m", "vert_m", "htot_m", "len_m"])
if len(kfl):
    ll = gpd.GeoSeries(gpd.points_from_xy(kfl.x, kfl.y), crs=EPSG).to_crs(4326)
    kfl["lon"], kfl["lat"] = ll.x.round(6).values, ll.y.round(6).values
kfl.drop(columns=["x", "y"]).to_csv(f"{MAP_OUT}/falls_known_lidar.csv", index=False)

# ---- write ----
shown = (F.drop_reason == "") & (F.known_m > KNOWN_M) if len(F) else np.array([], bool)
F["status"] = np.where(F.drop_reason != "", "set aside: " + F.drop_reason,
                       np.where(F.known_m <= KNOWN_M, "a listed fall", "shown")) if len(F) else []
top = gpd.GeoSeries(gpd.points_from_xy(F.tx, F.ty), crs=EPSG).to_crs(4326)
base = gpd.GeoSeries(gpd.points_from_xy(F.bx, F.by), crs=EPSG).to_crs(4326)
F["lat"], F["lon"] = top.y.round(6).values, top.x.round(6).values
F["pool_lat"], F["pool_lon"] = base.y.round(6).values, base.x.round(6).values
F.insert(0, "find_id", [f"{AREA}:f{i}" for i in range(len(F))])
cols = ["find_id", "did", "src", "status", "kind", "conf", "h_m", "hs", "htot_m", "knick", "len_m", "vert_m", "h10", "h30", "run10", "blind",
        "pool", "pool_sign", "sharp", "area_km2", "water_class", "q_cfs", "rock", "sid", "stream", "why", "f_dam", "f_road",
        "f_lake", "f_outlet", "f_pit", "f_seam", "f_nolidar", "known_m", "lat", "lon", "pool_lat", "pool_lon"]
F["did"] = F.did.astype(object)
gpd.GeoDataFrame(F[cols], geometry=top.values, crs=4326).to_file(f"{MAP_OUT}/falls_finds.gpkg.tmp.gpkg", driver="GPKG")
os.replace(f"{MAP_OUT}/falls_finds.gpkg.tmp.gpkg", f"{MAP_OUT}/falls_finds.gpkg")
# every 10 m candidate and what became of it (the moves)
ck = pd.DataFrame(dict(did=kp.did, status=kp.status, blind=kp.blind, drop_m=kp.drop_m, h30=kp.h30,
                       reach_on_lidar=k_lidar, lidar_steps=k_nst,
                       lidar_h=[ls.h.values[b_] if b_ >= 0 else np.nan for b_ in k_best]))
fs = F.dropna(subset=["did"]).set_index("did")
ck["now"] = ck.did.map(fs.status).fillna("not a find")
ck["conf"] = ck.did.map(fs.conf)
ck.to_csv(f"{MAP_OUT}/falls_checked.csv", index=False)
S = F[F.status == "shown"]
print(f"finds shown: {len(S)} ({S.src.value_counts().to_dict()}); by confidence {S.conf.value_counts().sort_index().to_dict()}; "
      f"possible pools {int(S.pool.sum())}; set aside: {F.drop_reason[F.drop_reason != ''].value_counts().to_dict()}; "
      f"a listed fall: {int((F.status == 'a listed fall').sum())}")
print(f"known falls with a lidar step: {len(kfl)} of {len(kf)}")
if note:
    print(f"NOTE {AREA}: " + "; ".join(note))
print(f"05f done in {time.time() - t_start:.0f} s")
