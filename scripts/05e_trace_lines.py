"""Creek lines traced on lidar: each reach's drawn line moved onto the lowest ground in 2 m 3DEP lidar where that is
clearly the channel (tracelines.py's rules). Only the line the maps draw changes: every reach keeps its two ends, its id
and every value, and every step before 06_map.py works on 05_score.py's lines as before.

The user chose it on 2026-12-01 ("Build it"), after the lidar-lines prototype (north Georgia, LA, the Smokies: the line's
median height above the channel floor 0.4-0.85 m today, 0.1-0.2 m traced; report lidar-lines-two-maps-report.md in
the overview's notes). Today's line is kept:
- within 25 m of every road crossing (culverts and fills: lidar shows the road, not the pipe);
- in lakes and ponds: the lakes the map draws (lakes.gpkg) and NHD's lakes, ponds and reservoirs of any size
  (debris basins and settling ponds among them: Lytle Creek's basin, LA, was traced through), and on
  hydro-flattened water (wide rivers);
- wherever the trace isn't at least 0.3 m lower than today's line and at the bottom of its own cross-section (the
  lowest ground on a +-10 m line square to the trace: the +-40 m corridor's minimum was a deeper unmapped ravine
  in the steep Smokies);
- where two traced lines would cross (the smaller creek keeps today's);
- for a reach with no lidar in the store: offline (NET_FAIL, no network, the external drive unplugged), on a full
  disk, or with no survey there. A dated NOTE says how many.

Lidar: lidarstore.py, one file per lidar tile on the external drive (LIDAR_STORE), only the blocks the creeks need,
each downloaded once (~1.5 MB per km of creek on a first build). The newest survey first, whatever its source; where it
and the next have no ground, the ones after them, one by one, until the ground is there (lidarstore.Down, 2026-12-29).
Where no DEM has ground at all, a 2 m ground grid is made from a public point cloud's ground points (USGS's
usgs-lidar-public surveys, with PDAL from the conda env fishing-pdal, PDAL_BIN; the user's "Yes, download + PDAL",
2026-12-01): the Smokies park survey of 2011 for the Tennessee side's 249 reaches. The traced lines are kept by each reach's inputs
(its line, the lines, roads, lakes and basins in its corridor, the rules), so a rebuild traces only reaches whose
inputs changed: data/derived/<area>/_shared/traced_lines.gpkg.

Writes output/<area>/streams_traced.gpkg (sid, src: the hash of 05_score's line it was traced from, kept, geometry in
the area's CRS), which 06_map.py draws in place of a reach's line (or a piece's stretch of it) at 4 m simplification.
TRACE_PROCS (4) processes trace at once.
"""
import os, sys, time, json, hashlib, datetime
if sys.platform.startswith("linux") and "MALLOC_ARENA_MAX" not in os.environ:
    # glibc gives each thread (downloads, header reads) its own heap, and 1 MB blocks left there are never handed back:
    # the step grew to 20 GB on a laptop (WSL2, feather_yuba). Two heaps, set before the interpreter starts (glibc reads
    # it then), so the step starts itself again with it.
    os.environ.update(MALLOC_ARENA_MAX="2", MALLOC_TRIM_THRESHOLD_="134217728")
    os.execv(sys.executable, [sys.executable] + sys.argv)
import numpy as np, pandas as pd, geopandas as gpd, shapely, pyogrio
from shapely.geometry import box
from config import REGIONS, MAP_OUT, RAW_ROOT, SHARED, SHARED_DERIVED, NATIONAL, EPSG, CRS, AREA
import lakelidar, lidarshare, lidarstore, tracelines, tracework, netfetch, hydropylock

RULES = "tracelines v2 2026-12-01 (across-line floor, NHD basins)"   # change it to trace every reach again
# (a newer survey over a reach traces it again by itself: the catalogue's newest survey is kept with each trace)
OUT = f"{MAP_OUT}/streams_traced.gpkg"
KEEP = f"{SHARED_DERIVED}/traced_lines.gpkg"
# lidar's whole path per reach key, as traced (2026-12-03: so a drawing change never needs a re-trace)
RAW = f"{SHARED_DERIVED}/traced_raw.gpkg"
PROCS = int(os.environ.get("TRACE_PROCS", "4"))
STALL = int(os.environ.get("TRACE_STALL_S", "1800"))     # no chunk back from the workers this long: traced here
ROAD_TYPES = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary",
              "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "service", "track"}
P = dict(tracelines.P)
t_start = time.time()

# ---- 05_score.py's reaches, all ranges ----
done = [r for r in REGIONS if os.path.exists(f"{MAP_OUT}/{r}/streams_scored.gpkg")]
sc = pd.concat([gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg",
                              columns=["sid", "name", "area_km2", "in_lake", "len_drawn_m"]) for r in done],
               ignore_index=True)
sc = gpd.GeoDataFrame(sc, crs=4326).to_crs(EPSG)
sc = sc[sc.geom_type == "LineString"].drop_duplicates("sid").reset_index(drop=True)
L = sc.geometry.values
r2 = lambda g: shapely.set_precision(g, 0.01)
src = np.array([hashlib.sha1(shapely.to_wkb(r2(g))).hexdigest()[:16] for g in L])
in_lake = (sc.in_lake.fillna(False).astype(bool) & sc.len_drawn_m.fillna(1.0).le(0)).values

# ---- what keeps today's line: roads, lakes the map draws, NHD's lakes, ponds and reservoirs of any size ----
roads = [gpd.read_file(f"{RAW_ROOT}/{r}/osm_roads.gpkg", columns=["highway"]).to_crs(EPSG)
         for r in done if os.path.exists(f"{RAW_ROOT}/{r}/osm_roads.gpkg")]
roads = gpd.GeoDataFrame(pd.concat(roads, ignore_index=True), crs=EPSG) if roads else \
    gpd.GeoDataFrame(dict(highway=[]), geometry=[], crs=EPSG)
roads = roads[roads.highway.isin(ROAD_TYPES)].reset_index(drop=True)
water = []
if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg"):
    water.append(gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(EPSG).geometry)
bb = gpd.GeoSeries([box(*v["bbox"]) for v in REGIONS.values()], crs=CRS)
W_, S_, E_, N_ = bb.to_crs(4269).total_bounds
n_basin = 0
for hu in sorted({h for v in REGIONS.values() for h in v["hu4"]}):
    g = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
    if not os.path.exists(g):
        continue
    lyr = next(l for l in pyogrio.list_layers(g)[:, 0] if l.lower() == "nhdwaterbody")
    wb = gpd.read_file(g, layer=lyr, bbox=(W_, S_, E_, N_))
    wb.columns = [c.lower() if c != "geometry" else c for c in wb.columns]
    wb = wb[wb.ftype.isin([390, 436])]
    n_basin += len(wb)
    water.append(wb.to_crs(EPSG).geometry.force_2d())
water = gpd.GeoSeries(pd.concat(water, ignore_index=True) if water else [], crs=EPSG)
water = water[water.notna() & ~water.is_empty]
water = gpd.GeoSeries(shapely.make_valid(water.values), crs=EPSG)
print(f"{len(sc)} reaches ({int(in_lake.sum())} lying in a drawn lake keep their line); {len(roads)} road lines; "
      f"{len(water)} lakes and NHD waterbodies ({n_basin} from NHD: lakes, ponds, reservoirs, basins)")

# ---- each reach's inputs -> its key: a reach is traced again only when one changed ----
tree = shapely.STRtree(L)
rtree = shapely.STRtree(roads.geometry.values)
wtree = shapely.STRtree(water.values)
rd_h = np.array([hashlib.sha1(shapely.to_wkb(r2(g))).hexdigest()[:12] for g in roads.geometry.values])
wa_h = np.array([hashlib.sha1(shapely.to_wkb(shapely.set_precision(g, 0.1))).hexdigest()[:12] for g in water.values])
corr = shapely.buffer(L, P["W"] + 2)
key = []
for i in range(len(L)):
    oth = sorted(src[j] for j in tree.query(corr[i]) if j != i)
    rh = sorted(rd_h[rtree.query(corr[i])])
    wh = sorted(wa_h[wtree.query(corr[i])])
    key.append(hashlib.sha1("|".join([RULES, src[i], ",".join(oth), ",".join(rh), ",".join(wh)]).encode())
               .hexdigest()[:20])
key = np.array(key)
kept_old, sv_old, read_old = {}, {}, {}
if os.path.exists(KEEP):
    k_ = gpd.read_file(KEEP)
    kept_old = {k: (kp, g) for k, kp, g in zip(k_.key, k_.kept, k_.geometry.values)}
    if "sv" in k_.columns:
        sv_old = dict(zip(k_.key, k_.sv.fillna("")))
    if "sv_read" in k_.columns:                      # the survey each kept trace was actually read from (sv is the pick)
        read_old = dict(zip(k_.key, k_.sv_read.fillna("")))

# ---- lidar catalogue: each reach's newest survey (a reach is traced again when a newer survey covers it) ----
store = lidarstore.store_ok()
offline = os.environ.get("NET_FAIL", "") == "1"
note = []
cat = None
sv = np.array([""] * len(L), dtype=object)
sv_src = np.array([""] * len(L), dtype=object)
need_lidar = [i for i in range(len(L)) if not in_lake[i] and L[i].length >= 30]
if need_lidar:
    try:
        cat, why_ = lidarstore.catalog(tuple(bb.buffer(3000).to_crs(4326).total_bounds), f"{SHARED}/cache")
        if why_:
            note.append(why_)
            print(f"NOTE: {why_}", flush=True)     # at once: the step can run for hours on what is left
        top = lidarstore.newest(cat, EPSG, [corr[i].bounds for i in need_lidar],
                                list(shapely.line_interpolate_point(L[need_lidar], 0.5, normalized=True)))
        for i, (wk, sr) in zip(need_lidar, top):
            sv[i], sv_src[i] = wk, sr
    except Exception as ex:                       # noqa: BLE001  no catalogue at all: every reach keeps its line
        note.append(f"no lidar catalogue ({type(ex).__name__}: {str(ex)[:80]})")
        cat = None


unit_year = lidarstore.unit_years(cat) if cat is not None else {}
listed = set(cat.units["workunit"].astype(str)) if cat is not None else set()


def unlisted(i):
    """Whether reach i keeps the line of a survey that is no longer in the lists (lidarstore.unlisted_newer)."""
    old = sv_old.get(key[i], "") if key[i] in kept_old else ""
    return (cat is not None and bool(old) and not old.startswith("PC:") and old != sv[i]
            and lidarstore.unlisted_newer(old, sv[i], unit_year, listed))


def stale(i):
    """Traced before from an older survey than the newest one now over it (before 2026-12-01's OPR and NOAA sources a
    reach's survey wasn't kept: it was the 1 m product's)."""
    if cat is None or key[i] not in kept_old:
        return False
    if key[i] in sv_old:
        old = sv_old[key[i]]
        if old.startswith("PC:") and "@" in old:        # read from a newer point cloud: stale only when a DEM survey as
            return unit_year.get(sv[i], 0) >= int(old.rsplit("@", 1)[1])      # new as it has since arrived
        return old != sv[i] and not unlisted(i)
    return sv_src[i] not in ("1m", "")


todo = [i for i in need_lidar if key[i] not in kept_old
        or (stale(i) and not (offline or lidarstore.STORE_ONLY))]     # (offline or store-only: the old trace)
if os.environ.get("TRACE_ONLY"):            # a test: only the reaches whose sid matches (e.g. a range's "tellico:")
    import re
    todo = [i for i in todo if re.match(os.environ["TRACE_ONLY"], sc.sid.values[i])]
# reaches whose newer point cloud could not be read last build (its tiles failed or had not all arrived: the DEM's trace
# was kept), tried again now although their trace is kept (2026-12-21: lexington_va's s2892/s2899/s4042 stayed on
# VA_West_Chesapeake_B1_2017 under VA_Central_D24's 2025 point cloud, whose tiles reached the store after the choice)
PENDING = f"{SHARED_DERIVED}/pc_pending.json"
if os.path.exists(PENDING):
    pending = set(json.load(open(PENDING)))
else:           # a map built before this list existed: once, every kept trace from a DEM survey is looked at (the pass below
    # keeps those a newer point cloud or survey now covers, and writes the list of those it could not read)
    pending = {key[i] for i in need_lidar if key[i] in kept_old and unit_year.get(sv_old.get(key[i], ""), 0) > 0}
    if pending:
        print(f"newer point clouds: no {os.path.basename(PENDING)} yet; the {len(pending)} reaches kept from a DEM survey "
              f"are looked at once", flush=True)
# one traced from an older point cloud because a newer one's index could not be read (no DEM has ground there): traced
# again from the start
again = []
if not (offline or lidarstore.STORE_ONLY or os.environ.get("TRACE_ONLY")):
    _td = set(todo)
    again = [i for i in need_lidar if i not in _td and key[i] in pending and read_old.get(key[i], "").startswith("PC:")
             and not sv_old.get(key[i], "").startswith("PC:")]
    todo += again
_td = set(todo)
repick = [i for i in need_lidar if i not in _td and key[i] in pending and key[i] in kept_old
          and not sv_old.get(key[i], "PC:").startswith("PC:") and not (offline or lidarstore.STORE_ONLY)
          and not os.environ.get("TRACE_ONLY")]
n_stale = sum(stale(i) for i in todo)
gone = pd.Series([sv_old[key[i]] for i in need_lidar if unlisted(i)], dtype=object)
if len(gone):
    note.append(f"{len(gone)} reaches keep the line of a survey that has gone from the lists (cut short?): "
                + ", ".join(f"{k} {v}" for k, v in gone.value_counts().head(5).items()))
    print(f"NOTE: {note[-1]}", flush=True)
print(f"traced before with the same inputs: {sum(key[i] in kept_old for i in range(len(L)))} ({n_stale} of them "
      f"under a newer survey now); to trace: {len(todo)}; newest survey by source: "
      + ", ".join(f"{k or 'none'} {v}" for k, v in pd.Series(sv_src[need_lidar]).value_counts().items()))

# ---- lidar: the blocks the reaches to trace need, downloaded once into the store ----
if todo and cat is None:
    store = None
if todo and store is None and cat is not None:
    note.append(f"the lidar store {lidarstore.STORE} is not there (the external drive unplugged?): nothing was "
                f"downloaded or written elsewhere")
elif (todo or repick) and cat is not None and store is not None:
    def pieces(i):
        """(window, corridor) of each stretch tracelines.trace reads of reach i."""
        g = L[i]
        n_ch = max(1, int(np.ceil((g.length - P["OVERLAP"]) / (P["CHUNK"] - P["OVERLAP"]))))
        s_ = np.linspace(0, g.length, n_ch + 1)
        for k in range(n_ch):
            a = max(0.0, s_[k] - (P["OVERLAP"] / 2 if k else 0))
            b = min(g.length, s_[k + 1] + (P["OVERLAP"] / 2 if k < n_ch - 1 else 0))
            corr_ = shapely.ops.substring(g, a, b).buffer(P["W"] + 2)
            c = corr_.bounds
            yield (np.floor(c[0]), np.floor(c[1]), np.ceil(c[2]), np.ceil(c[3])), corr_
    def windows(i):
        return [w for w, _ in pieces(i)]
    def download(idx):
        t0 = time.time()
        need = lidarstore.plan(cat, EPSG, [w for i in idx for w in windows(i)]) if not offline else {}
        miss = {u: b - lidarstore.held(u) for u, b in need.items()}
        miss = {u: b for u, b in miss.items() if b}
        nb = sum(len(b) for b in miss.values())
        print(f"lidar: {len(need)} tiles, {sum(len(b) for b in need.values())} "
              f"blocks of 1 km needed; {nb} to download into {len(miss)} tile files ({time.time() - t0:.0f} s to plan)",
              flush=True)
        if not offline and not lidarstore.STORE_ONLY and miss:
            fetch_all(miss, t0)

    def fetch_all(miss, t0):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        fails, got, stop, lock, bad = [], [0], [None], threading.Lock(), []
        n_all, done_ = sum(len(b) for b in miss.values()), [0]
        def tick():                                   # a line every 500 blocks: a long download is seen to move
            with lock:
                done_[0] += 1
                if done_[0] % 500 == 0:
                    print(f"  lidar: {done_[0]}/{n_all} blocks downloaded ({time.time() - t0:.0f} s)", flush=True)
        def one(u):
            if stop[0]:
                return
            if lidarstore.free_gb() < lidarstore.MIN_FREE_GB:
                stop[0] = f"under {lidarstore.MIN_FREE_GB} GB free on the store's drive or the main disk"
                return
            if netfetch._forced(u):
                stop[0] = "NET_FAIL"
                return
            try:
                n_ = lidarstore.fetch(u, miss[u], tick)
                with lock:
                    got[0] += n_
            except Exception as ex:               # noqa: BLE001  a tile not downloaded: its reaches keep their line
                fails.append(f"{os.path.basename(u)}: {str(ex)[:80]}")
                bad.append(u)
                if len(fails) >= 8 and got[0] == 0:
                    stop[0] = "no tile could be downloaded (network down?)"
        with ThreadPoolExecutor(6) as ex_:
            list(ex_.map(one, sorted(miss)))
        if fails and not stop[0]:                 # a tile that failed is tried once more after the rest (a hung reader, an S3 blip)
            again = sorted(bad)
            fails.clear()
            bad.clear()
            with ThreadPoolExecutor(6) as ex_:
                list(ex_.map(one, again))
        print(f"lidar downloaded: {got[0]} blocks in {time.time() - t0:.0f} s; {len(fails)} tiles failed"
              + (f" ({'; '.join(fails[:3])})" if fails else ""), flush=True)
        if stop[0]:
            note.append(f"lidar downloads stopped: {stop[0]}")
        if fails:
            note.append(f"{len(fails)} lidar tiles not downloaded")
    def further_down(idx):
        """The surveys further down the list, one a window at a time, until each of the reaches' windows is full of
        ground or the list ends (lidarstore.Down). The reaches whose windows are all full now."""
        t0 = time.time()
        who, wins, shapes_ = [], [], []
        for i in idx:
            for w, c in pieces(i):
                who.append(i); wins.append(w); shapes_.append(c)
        down = lidarstore.Down(cat, EPSG, wins, shapes_)
        rnd = 0
        while True:
            miss = down.next()
            if not miss:
                break
            rnd += 1
            print(f"further down the list, round {rnd}: {sum(len(b) for b in miss.values())} blocks to download into "
                  f"{len(miss)} tile files for the {len(wins) - len(down.filled)} of {len(wins)} windows still without "
                  f"ground ({time.time() - t0:.0f} s)", flush=True)
            fetch_all(miss, time.time())
            if any(n_.startswith("lidar downloads stopped") for n_ in note):
                break                                 # (the disk or the network: no use going on)
        short = {who[k] for k in range(len(wins)) if k not in down.filled}
        return [i for i in idx if i not in short]

    if offline:
        note.append("offline (NET_FAIL=1): no lidar downloaded")
    if todo:
        download(todo)

# ---- trace (reading only the store) ----
res, raws = {}, {}      # raws: each traced reach's whole lidar path (WKB), kept in RAW
reads = {}              # the survey each reach traced now was read from (the one that read most of it)
pc_unread = set()       # keys of reaches over which a newer point cloud's index could not be read (an older one's taken)
pc_failed = False       # a point cloud was not read in the gaps' rounds: no index at all, no PDAL, or a tile that failed
if (todo or repick) and store is not None:
    roads_u = roads.geometry.values
    water_u = water.values

    def task(chunk):
        # everything a worker needs for its reaches (tracework.py: spawned workers share nothing with this process)
        out = []
        for i in chunk:
            c = corr[i]
            out.append((i, L[i], [L[j] for j in tree.query(c) if j != i], roads_u[rtree.query(c)],
                        water_u[wtree.query(c)]))
        return out

    def run(idx):
        # the trace holds ~10 GB: it alone takes the hydrology lock (hydropylock.py), not the downloads between traces
        # (2026-12-21: the whole step held it, about 10 h on or_cascades, and every other map's 03 and 03b waited)
        with hydropylock.exclusive("05e_trace_lines"):
            _run(idx)

    def _run(idx):
        # neighbours together (they read the same tile blocks): sorted along a 2.5 km grid, dealt in runs of 50
        mid = shapely.line_interpolate_point(L[idx], 0.5, normalized=True)
        order = np.lexsort((shapely.get_x(mid) // 2500, shapely.get_y(mid) // 2500))
        ordered = [idx[k] for k in order]
        chunks = [ordered[k:k + 50] for k in range(0, len(ordered), 50)]
        t0, n0 = time.time(), len(res)
        left = set(range(len(chunks)))
        if PROCS > 1 and len(chunks) > 1:
            # spawned, not forked: a forked worker waited forever in rasterio.open on a lock GDAL held in this
            # process when it forked (ne_ct on Linux, 2026-12-02). And a guard: no chunk back for STALL s, the pool
            # is stopped and the chunks still out are traced here, one after another
            import multiprocessing as mp
            with tracework.pool(PROCS, cat.tiles, cat.units, EPSG, P) as pool:
                it = pool.imap_unordered(tracework.work, ((c, task(ch)) for c, ch in enumerate(chunks)))
                k = 0
                while left:
                    try:
                        cid, out = it.next(timeout=STALL)
                    except StopIteration:
                        break
                    except mp.TimeoutError:
                        note.append(f"trace workers stalled (no chunk back in {STALL} s): {len(left)} chunks of 50 "
                                    f"reaches traced in the main process instead")
                        print(f"NOTE: {note[-1]}", flush=True)
                        break
                    left.discard(cid)
                    res.update({i: (kp, shapely.from_wkb(w)) for i, kp, w, _, _ in out})
                    raws.update({i: rw for i, _, _, rw, _ in out if rw is not None})
                    reads.update({i: rd for i, _, _, _, rd in out})
                    if k % 50 == 0:
                        print(f"  {len(res) - n0}/{len(idx)} traced ({time.time() - t0:.0f} s)", flush=True)
                    k += 1
        if left:
            tracework.init(cat.tiles, cat.units, EPSG, P)
            for c in sorted(left):
                out = tracework.work((c, task(chunks[c])))[1]
                res.update({i: (kp, shapely.from_wkb(w)) for i, kp, w, _, _ in out})
                raws.update({i: rw for i, _, _, rw, _ in out if rw is not None})
                reads.update({i: rd for i, _, _, _, rd in out})
        print(f"traced {len(idx)} reaches in {time.time() - t0:.0f} s", flush=True)
    if todo:
        run(todo)
    # no ground in the surveys planned first (the newest over the reach by its outline, and one spare): the next ones down
    # the list, whatever their source, until one has ground there; then those reaches once more
    gaps = [i for i in todo if res.get(i, ("",))[0] == "no_lidar"]
    if gaps and cat is not None and not offline and not lidarstore.STORE_ONLY:
        full = further_down(gaps)
        if full:
            run(full)
        print(f"further down the list: {sum(res[i][0] != 'no_lidar' for i in full)} of {len(gaps)} reaches without ground "
              f"in the surveys planned first traced from an older one", flush=True)
    # still no ground (no DEM there at all): a 2 m ground grid made from a public point cloud's ground points (PDAL)
    gaps = [i for i in todo if res.get(i, ("",))[0] == "no_lidar"]
    if gaps and cat is not None and not offline:
        if not lidarstore.pdal_ok():
            note.append(f"PDAL not found ({lidarstore.PDAL}): no ground grids made from point clouds")
            pc_failed = True
        else:
            n_gaps = len(gaps)
            for rnd in range(4):                  # a survey whose box holds no ground there: the next one, next round
                t0 = time.time()
                try:
                    gw = [(i, w) for i in gaps for w in windows(i)]
                    cat, need = lidarstore.add_point_clouds(cat, EPSG, [w for _, w in gw], f"{SHARED}/cache")
                    pc_unread |= {key[gw[k][0]] for k in cat.pc_unread}
                except Exception as ex:           # noqa: BLE001  no point-cloud index: those reaches keep their line
                    note.append(f"point-cloud index not read ({type(ex).__name__}: {str(ex)[:60]})")
                    pc_failed = True
                    break
                miss = {u: b - lidarstore.held(u) for u, b in need.items()}
                miss = {u: b for u, b in miss.items() if b}
                print(f"point clouds, round {rnd + 1}: {len(need)} tiles over {len(gaps)} reaches; "
                      f"{sum(len(b) for b in miss.values())} blocks of 128 m to grid into {len(miss)} tile files "
                      f"({time.time() - t0:.0f} s to plan)", flush=True)
                if not need or (not miss and rnd):
                    break                         # (round 1 with all held from an earlier build: traced on them)
                if miss:
                    fetch_all(miss, t0)
                    pc_failed |= any(b - lidarstore.held(u) for u, b in miss.items())
                run(gaps)
                gaps = [i for i in gaps if res[i][0] == "no_lidar"]
                if not gaps:
                    break
            print(f"point clouds: {n_gaps - len(gaps)} of {n_gaps} reaches with no DEM traced on a ground grid made "
                  f"from a point cloud", flush=True)

for i in again:                    # no trace from the newer one: the one it had stays, waiting on if not all was read
    if i in res and res[i][0] == "no_lidar":
        for d_ in (res, raws, reads):
            d_.pop(i, None)
        if pc_failed:
            pc_unread.add(key[i])

# ---- a point cloud newer than the DEM a reach was read from (2026-12-10): gridded and the reach traced again ----
pc_sv = {}
pc_left = set()                    # keys of reaches under a newer point cloud that could not be read this build
if (todo or repick) and store is not None and cat is not None and not offline and lidarstore.pdal_ok():
    cand_y = {i: unit_year.get(sv[i], 0) for i in todo if res.get(i, ("",))[0] in ("traced", "same")}
    cand_y.update({i: unit_year.get(sv_old.get(key[i], ""), 0) for i in repick})
    cand = [i for i, y in cand_y.items() if y > 0]
    if cand:
        wins, who = [], []
        for i in cand:
            for w in windows(i):
                wins.append(w); who.append(i)
        try:
            t0 = time.time()
            cat, need = lidarstore.add_point_clouds(cat, EPSG, wins, f"{SHARED}/cache", newer_than=[cand_y[i] for i in who])
            pc_unread |= {key[who[k]] for k in cat.pc_unread}
            redo = sorted({who[k] for k in cat.pc_unit_of})
            miss = {u: b - lidarstore.held(u) for u, b in need.items()}
            miss = {u: b for u, b in miss.items() if b}
            print(f"newer point clouds: {len(redo)} reaches under a point cloud {lidarstore.PC_NEWER_BY}+ years newer than their DEM"
                  f" ({len([i for i in redo if i in repick])} of them kept from before, tried again); "
                  f"{sum(len(b) for b in miss.values())} blocks to grid ({time.time() - t0:.0f} s to plan)", flush=True)
            if redo:
                if miss:
                    fetch_all(miss, t0)
                before = {i: res.get(i) for i in redo}
                before_raw = {i: raws.get(i) for i in redo}
                before_read = {i: reads.get(i) for i in redo}
                run(redo)
                for i in redo:
                    if res.get(i, ("",))[0] not in ("traced", "same"):
                        pc_left.add(key[i])
                        if before[i] is None:
                            res.pop(i, None)               # (a kept one: its earlier trace stays)
                        else:
                            res[i] = before[i]             # no ground in the point cloud there: the DEM's trace stays
                        reads.pop(i, None)
                        if before_read[i] is not None:
                            reads[i] = before_read[i]
                        raws.pop(i, None)                  # (and its raw path: the rejected attempt's is not kept)
                        if before_raw[i] is not None:
                            raws[i] = before_raw[i]
                    else:
                        pc_sv[i] = cat.pc_unit_of[next(k for k in cat.pc_unit_of if who[k] == i)]
                if pc_left:
                    msg = (f"{len(pc_left)} of {len(redo)} reaches under a newer point cloud kept their DEM trace "
                           f"(its tiles missing or without ground there); tried again next build")
                    print(f"NOTE: {msg}", flush=True)
                    note.append(msg)
        except Exception as ex:                           # noqa: BLE001  the DEM's traces stay
            note.append(f"newer point clouds not read ({type(ex).__name__}: {str(ex)[:80]})")
            pc_left = set(pending)                        # (and those waiting stay waiting)
    if pc_unread:
        note.append(f"{len(pc_unread)} reaches under a point cloud that could not be read; tried again next build")
    _seen = {key[i] for i in list(todo) + list(repick)}
    pc_left |= pc_unread | {key[i] for i in need_lidar if key[i] in pending and key[i] not in _seen}
    #                      (waiting and not looked at now, e.g. a store-only build: they stay waiting)
    try:
        os.makedirs(SHARED_DERIVED, exist_ok=True)
        json.dump(sorted(pc_left), open(PENDING + ".tmp", "w"))
        os.replace(PENDING + ".tmp", PENDING)
    except OSError:
        pass
for i_, nm_ in pc_sv.items():
    sv[i_] = nm_

# ---- every reach's line: traced now, traced before with the same inputs, or today's ----
kept = np.array(["today"] * len(L), dtype=object)
geom = L.copy()
for i in range(len(L)):
    if in_lake[i]:
        kept[i] = "in_lake"
    elif i in res:
        kept[i], geom[i] = res[i]
    elif key[i] in kept_old:                       # (a stale one not traced again now: its earlier trace)
        kept[i], geom[i] = kept_old[key[i]]
    elif L[i].length < 30:
        kept[i] = "short"
    else:
        kept[i] = "no_lidar"
# held against this map's previous build before anything is written (lidarshare.py): the length of the creeks to trace
# that had lidar (traced now or before) over the length of all of them
_len = np.array([L[i].length for i in need_lidar], float)
lidarshare.check("05e_trace_lines", float(_len[np.array([kept[i] != "no_lidar" for i in need_lidar], bool)].sum())
                 if need_lidar else 0.0, float(_len.sum()),
                 untraced=None if not lidarstore.STORE_ONLY else
                 (sum(kept[i] == "no_lidar" for i in need_lidar), sum(L[i].length for i in need_lidar if kept[i] == "no_lidar")),
                 reach_m=None if not lidarstore.STORE_ONLY else float(
                     lidarstore.reach_m(cat, EPSG, [L[i] for i in need_lidar]).sum()) if cat is not None and store else 0.0)
# a reach is remembered only when its lidar was all there (a gap or an outage is tried again next build), with its own
# result, before the crossing rule (which depends on the neighbours')
remember = np.flatnonzero(np.isin(kept, ["traced", "same", "short", "chunks_disagree", "no_path"]))
# with the survey it was traced from (the newest over it then); one kept from before keeps its recorded survey
sv_keep = np.array([sv[i] if i in res or (cat is not None and key[i] in kept_old and not stale(i) and not unlisted(i))
                    else sv_old.get(key[i], "") for i in range(len(L))], dtype=object)
# and the survey it was actually read from (a newest survey with no ground there leaves the older one's: sv_read != sv)
svr_keep = np.array([(reads.get(i) or "") if i in res else read_old.get(key[i], "") for i in range(len(L))], dtype=object)
kp = gpd.GeoDataFrame(dict(key=key[remember], kept=kept[remember], sv=sv_keep[remember], sv_read=svr_keep[remember]),
                      geometry=list(geom[remember]),
                      crs=EPSG)

# ---- crossings: where two lines would cross away from a shared end (5 m), the smaller creek keeps today's ----
area = sc.area_km2.fillna(0).values
changed = np.array([kept[i] == "traced" and not shapely.equals_exact(geom[i], L[i], 0) for i in range(len(L))])
n_cross = 0
for _ in range(5):
    t_ = shapely.STRtree(geom)
    a, b = t_.query(geom, predicate="crosses")
    bad = set()
    for i, j in zip(a, b):
        if i >= j or not (changed[i] or changed[j]):
            continue
        ends = shapely.union_all([shapely.points(np.asarray(geom[k].coords)[[0, -1], :2]) for k in (i, j)]).buffer(5)
        if geom[i].intersection(geom[j]).difference(ends).is_empty:
            continue
        k = i if (area[i] < area[j] and changed[i]) or not changed[j] else j
        bad.add(k)
    if not bad:
        break
    for k in bad:
        geom[k], kept[k], changed[k] = L[k], "crossing_kept_today", False
        n_cross += 1

# sv: the survey each reach was traced from ("" for none), for the age check (lidarstore.years_behind; the audit's
# lidar_currency.py reads it too)
out = gpd.GeoDataFrame(dict(sid=sc.sid.values, src=src, kept=kept,
                            sv=np.where(np.isin(kept, ["traced", "same", "chunks_disagree", "no_path"]), sv_keep, ""),
                            sv_read=np.where(np.isin(kept, ["traced", "same", "chunks_disagree", "no_path"]), svr_keep, "")),
                       geometry=list(geom), crs=EPSG)
tmp = OUT + ".tmp.gpkg"
out.to_file(tmp, driver="GPKG")
os.replace(tmp, OUT)
os.makedirs(SHARED_DERIVED, exist_ok=True)
kp.to_file(KEEP + ".tmp.gpkg", driver="GPKG")
os.replace(KEEP + ".tmp.gpkg", KEEP)
# the raw lidar paths: those traced now, and those kept from before whose reach is unchanged (its key still in use)
now_keys = set(key.tolist())
rk = {key[i]: shapely.from_wkb(w) for i, w in raws.items()}
if os.path.exists(RAW):
    raw_old = gpd.read_file(RAW)
    for k_, g_ in zip(raw_old.key, raw_old.geometry.values):
        if k_ in now_keys and k_ not in rk:
            rk[k_] = g_
if rk:
    gpd.GeoDataFrame(dict(key=list(rk)), geometry=list(rk.values()), crs=EPSG).to_file(RAW + ".tmp.gpkg", driver="GPKG")
    os.replace(RAW + ".tmp.gpkg", RAW)

km = lambda m: f"{out.geometry[m].length.sum() / 1000:,.0f} km"
vc = pd.Series(kept).value_counts()
moved = changed & (kept == "traced")
print(f"creek lines: {int(moved.sum())} reaches drawn on the traced line ({km(moved)}); kept as today: "
      + ", ".join(f"{k} {v}" for k, v in vc.items() if k != "traced") + f"; {n_cross} kept for a crossing")
if note or (vc.get("no_lidar", 0) and todo):
    msg = (f"NOTE {AREA}: {int(vc.get('no_lidar', 0))} reaches keep today's line for want of lidar "
           f"({datetime.date.today():%b %d}): " + "; ".join(note or ["no survey or gaps there"]))
    print(msg)
# the age check (2026-12-10): miles traced from a survey 5 or more years older than the newest over the reach; any
# is a NOTE (the newest is read first, so these are reaches its gaps sent to an older one, or not traced again)
if cat is not None:
    try:
        yb = lidarstore.years_behind(cat, EPSG, L, out.sv.values)
        old5 = yb >= 5
        if old5.any():
            print(f"NOTE {AREA}: {out.geometry[old5].length.sum() / 1609.344:,.0f} mi ({int(old5.sum())} reaches) traced "
                  f"from a survey 5 or more years older than the newest over them")
        else:
            print("age check: no reach traced from a survey 5 or more years older than the newest over it")
    except Exception as ex:                       # noqa: BLE001  the check only
        print(f"NOTE {AREA}: the survey age check did not run ({type(ex).__name__}: {str(ex)[:80]})")
print(f"05e done in {time.time() - t_start:.0f} s")
