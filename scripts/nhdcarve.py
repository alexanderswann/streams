"""NHD HR's channel cut into the DEM where the terrain routing takes a creek's water off it (03_hydrology.py, before
the fill; 03b_stitch.py's seam pieces take the same cuts).

The 10 m DEM holds a road or railway fill over a culvert as a wall across the creek, and it loses a channel a few
metres wide in a level floodplain. Filling the first raises the valley behind the wall to the lowest spill point,
wherever that is: Valley Creek at Exton (southeastern Pennsylvania) stood 13 m deep for 5 km behind the US 30 fill (34
m high at the creek) and spilled 3.6 km off its channel, so the maps drew a line 1.1 km from the creek and left 950 m
of it undrawn. In the second the routing follows the floodplain's own small slopes: Pond Brook (central Vermont) went
west into Indian Brook where NHD has it run on 1.9 mi to Malletts Bay. On the 12 maps of 2026-11-25 there were 2,764
places where 1 km2 or more left NHD's channel by 150 m or more (one per place the water comes back).

So the surface is conditioned, the water routed (D8, as 03b_stitch.py routes it), and every place where a creek's
water leaves NHD's network is found as `departures` finds it: from the first point of each NHD stream line that drains
A_MIN (A_NAMED on a line NHD names or maps perennial), the D8 path is walked; it is on the channel while a cell lies
within NEAR of the line, of a line NHD's network (NHDFlow) sends its water to within DOWN_KM, or in a river, lake or
reservoir area NHD maps on that network; a departure is OFF_MIN cells in a row that aren't. The line it belongs to is
the one whose own bed the water was last in, whichever line's walk finds it (BED2), and NHD's network is cut from that
cell of the bed, not from beside the departure: by then the water is up to NEAR off the line, and a cut that starts
there never gets it (half of 141 places looked at on 2026-12-25 had been cut so, and the cut undone as no use). It is
cut down to where the water comes back to it (within BACK_KM of network; STRETCH_M down the biggest way where it
doesn't), in three ways at once, on the raw DEM:
  - non-ascending: no cell higher than the lowest ground upstream of it on the stretch (less EPS a cell along a level
    run), however high the wall: the culvert under a road fill, a levee, a dam's crest. A cell already lower stays, so
    falls and cascades along the line keep their drop.
  - a shallow trench: TRENCH_D below the lowest ground beside the line, at most TRENCH_MAX below the line's own ground,
    for the channel the 10 m DEM loses in a floodplain; only where the line's ground falls less than TRENCH_SLOPE (a
    window test put it 10 m from Tiger Creek Falls' lip before this), and not in a river's own water;
  - held: on ground falling less than HOLD_SLOPE each cell of the line is made the steepest way down from the one
    above it, at most TRENCH_MAX below the line's own ground. D8 sends water to the steepest neighbour, and across a
    valley side or a fan that is often the ground beside the line: the first two ways lower nothing there, and the
    water left the cut at once. In 112 test windows (2026-12-25) this took the NHD channel that carries its own water
    from 3,630 to 3,738 km of 3,793.
Only where NHDPlus HR (NHD's own network with each line's total drainage, built on the 10 m DEM enforced to NHD's
lines: USGS, public domain) puts at least HR_SHARE of the departing water on the line: elsewhere the water the routing
carries there is another creek's, and NHD's line a small one beside it (of the 2,764 places on the 12 live maps HR put
the water on the line at 1,512, under half of it at 801: a 0.8 km2 line beside the Schuylkill's 710 km2 was one), and
never on a line HR marks a minor path of a split (divergence 2: a braided river's arm; 170 places). Where HR has no line (or can't be had)
the terrain's own tests stand in: the line's start must be its own water (no more than OWN_KM2_PER_KM per km of NHD line
above it).
The surface is then conditioned and routed again. A cut whose departure is still there (on the same line, within
STILL cells) is undone and not tried again, so only cuts that bring the water back stay. One that has brought the water
MOVED_M or more further down the line stays while there are rounds left, and the next cut starts where the water leaves
now (Judd Brook, northeastern Connecticut). Up to ROUNDS rounds cut, and one more checks the last.
Then no harm: a cut lets other water go another way as well (a creek's cut across a flat takes the river beside it; a
fan's creek was taken 5.6 km above the cut that took it, the Sheep Creek fan on the LA map; a braided valley floor's
river sent down another arm). Each NHD line HR gives a drainage is weighed, before any cut and after the last, in pieces
of HARM_PIECE samples (500 m): a piece carries its water where the routing puts HARM_SHARE of it on the piece (within
NEAR, as everywhere here) along HARM_SHARE of its length. Its water is HR's drainage, but no more than the most any piece
of its line carries in either routing (water from outside the box never reaches it; an HR line runs between
confluences). A piece that carried and no longer does is harmed, one that now does is helped (weight: its length times
its water). Both are charged to the cut that turned the water (whose): up the piece's water to the cell where the two
routings part, and from there down the routing with the cuts to the first cell a cut lowers. A cut charged with more harm
than help is undone and the box conditioned again; where that brought back no more than it took away, the cut goes back
in. (Until 2026-12-31 every cut within 2 km of a harmed piece answered for it, and one cell beside the line counted as
lost. The Meadow River, West Virginia, clipping two of its bends undid two cuts of its own and those of two creeks near
it; of the 26 cuts undone so in three boxes 25 had done no harm, and 11.4 mi of line lost their water again for 4.3 mi.)
What became of a departure, by nhd_cuts_events.csv (one without a row there was cut, and the cut kept, or was left for
one of the reasons at the end of this text, or for HR's figure):
  - "in a bed already", "leaves the box", "fill limit": no cut was made (in_bed, stretch);
  - "still leaves": cut, but the water left at the same place in the next round (round: which), so undone;
  - "taken by another stream": undone, a bigger stream ran into it (CAP_X);
  - "no harm": undone, it took more water off NHD's lines (harm) than it brought back (help);
  - "put back": laid again, as undoing it brought back no more (harm) than it took away (help);
  - "lost, no cut on its way": not a cut but a piece of line that lost its water though no cut lies on the water's way.
A line can lose its water to another line without a fault: HR gives both branches of a split the same water, and the
routing has one. In Teton Valley, Wyoming/Idaho, Dick Creek's 2.3 mi and Darby Creek's 3 mi are such a pair; of 18.9 mi
that ran dry on the WY map between two versions, 14.5 were (32 mi of the other branches got water).
Left as they are:
  - a line whose water the terrain sends down another arm of NHD's own split (a braided river, a side channel: the
    D8 path runs at least half its way along lines of a split NHD makes within SPLIT_KM upstream);
  - a line that ends or goes underground (a pipeline or conduit next): the surface path is where the water goes; but a pipe
    of at most PIPE_M that the same creek goes into and comes out of is the creek's way like any other line of it
    (through_pipes, 2026-12-29: Homer Gap Run's 784 ft under the rail yard at Altoona; the routing took its 5.4 sq mi
    0.8 mi along the tracks, without a name, and left the last 360 ft of its own bed dry);
  - lake, reservoir and estuary water NHD maps, dams and spillways, and the area's outer EDGE_M (as flatlines.py).
  - a creek NHD's line is off from (in_bed): the water runs in a bed the ground shows (BED_BANK of ground above it on
    both sides) along most of its way and NHD's stretch doesn't (BED_OWN). A bed along part of the way says little: on
    level ground the water the DEM took off NHD's creek finds a ditch or another creek's bed. Judged on 2 m lidar
    (2026-12-25, 14 maps, 175 cuts that a looser test had left out): this leaves out 109 of the 126 that would have
    taken the water off its own right way, and 18 of the 49 that would have put it right; in the 45 windows looked at
    only after the limits were set, 40 of 46 and 5 of 10.
Only cells are lowered, never raised. dem_filled.tif and fill_depth.tif are the filled cut DEM, so the drops and the
profiles see the creek under the road, not a wall; the raw dem_10m.tif stays as downloaded (gradients, hillshade). The
cuts of the box's own cells are saved (nhd_cuts.npz) for 03b_stitch.py, which conditions pieces of DEM again at
seams. A stretch that runs into another box's cells is left (the neighbour cuts its own, so a cut across the seam would
end there); one that runs off the map past every box is cut up to the outer EDGE_M."""
import os, re, functools
import numpy as np, pandas as pd, geopandas as gpd, shapely, shapely.ops, pyogrio, rasterio, rasterio.features
from numba import njit
from scipy import ndimage
from config import REGIONS, CRS, NATIONAL, SHARED, derived_dir

A_MIN = 1.0          # km2 that leave NHD's channel make a departure (05_score.py draws every channel from 1 km2) ...
A_NAMED = 0.25       # ... or this much on a line NHD names or maps perennial (and draws down to it)
NEAR = 6             # cells (60 m): a cell this near a line is on it
BED2 = 2             # cells squared: a cell the line runs through, or beside one, is in the line's own bed
OFF_MIN = 10         # cells (100 m) off the channel in a row make a departure
DOWN_KM = 3.0        # km of NHD's network below a line that its water may take while the walk checks it
BACK_KM = 40.0       # km of network within which the water's return is looked for
BACK_STEPS = 4000    # cells followed from a departure (40 km at most)
STRETCH_M = 5000.0   # m of the biggest way down cut when the water doesn't come back
SPLIT_KM = 3.0       # km upstream of a line within which a split of NHD's own network makes its arms one river's
ARM_SHARE = 0.5      # share of the D8 path along such arms that leaves a departure alone
OWN_KM2_PER_KM = 10.0   # km2 of water per km of NHD line upstream (itself included) a line can gather on its own:
                        # NHD HR maps 1-3 km of line per km2; a side line beside a creek starts with the creek's water
TRENCH_D = 0.1       # m below the lowest ground beside the line ...
TRENCH_MAX = 2.0     # ... and at most this far below the line's own ground
EPS = 1e-3           # m a cell along a level run of the cut (the DEM is float32: 5e-4 m apart at 4,000 m)
TRENCH_SLOPE = 0.02  # the trench only where the line's ground falls less than this (a floodplain, not a fall's lip)
HOLD_SLOPE = 0.10    # the line's next cell is made the steepest way down where the line's ground falls less than this (a
                     # cascade's or a fall's lip stays)
BED_BANK = 0.5       # m of bank on both sides, 20-50 m off, that make a bed on the 10 m ground
BED_OWN = (0.65, 0.35), (0.85, 0.25)   # the water stays where it runs when this share of its way lies in a bed, and
                     # this much more of it than of NHD's stretch
BED_MIN = 8          # points (every 20 m) either line needs to be judged so
ROUNDS = 2           # rounds that cut; one more checks the last cuts
STILL = 30           # cells: a departure on the same line this near is the one a cut was for ...
MOVED_M = 50.0       # ... unless the water now leaves the line's bed this far or more further down it: the cut has brought
                     # it on, and the next one takes it from there (at the last look both go if it still leaves)
EDGE_M = 2000.0      # m: no cuts this close to the area's outer edge (flatlines.EDGE_M)
HR_SHARE = 0.5       # NHDPlus HR puts at least this share of the routed water on a line its water leaves
RIM_M = 3.0          # m: a run of the cut deeper than this is a fill across the creek only while it is no longer than
RIM_BASE, RIM_PER_M = 100.0, 5.0   # ... this plus this per m of its greatest depth (a 34 m road fill: 270 m); a longer
                                   # one is NHD's line over high ground (a ridge, a quarry's rim), and the stretch is left
CAP_X, CAP_KM2 = 2.0, 1.0   # a cut gains no more water than this times NHDPlus HR's drainage of the line it lies on,
                            # plus this (where HR has no line: OWN_KM2_PER_KM per km of line above) ...
CAP_RUN = 10                # ... on this many of its cells (100 m), or another stream has taken it (a river beside a
                            # floodplain creek's trench) and the cut is undone
HARM_SHARE = 0.5            # a piece of line carries its water where the routing puts at least this share of NHDPlus
                            # HR's drainage on it (within NEAR) on at least this share of its length
HARM_PIECE = 50             # samples (500 m): the pieces lines are weighed in
BESIDE = [(r, c) for r in range(-NEAR, NEAR + 1) for c in range(-NEAR, NEAR + 1) if r * r + c * c <= NEAR * NEAR]   # on it
HR_URL = "https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/3/query"
HR_FIELDS = "OBJECTID,permanent_identifier,totdasqkm,divergence"
WALK_FT = (460, 558, 334)          # StreamRiver, ArtificialPath, Connector
NET_FT = WALK_FT + (336, 420, 428)  # CanalDitch, UnderGroundConduit, Pipeline: kept for the network only
UNDER_FT = (420, 428)
PIPE_M = 500.0       # m: a creek's pipe up to this long is walked and cut like its open channel (the length up to which the maps
                     # draw a creek's gap under a city, buried.KEEP_GAP_UNDER_M); a longer one is a creek led away
BUILT = re.compile(r"aqueduct|canal|ditch|diversion|conduit|penstock|flume|lateral|feeder", re.I)   # a pipe of these is no creek's
PIPE_SAME = 1.5      # a creek without a name is the same on both sides when what comes out drains at most this many times what goes in
AREA_FT = (460, 336, 431, 343, 455)        # NHDArea: river, canal, rapids, dam, spillway
RUN_FT = (460, 336, 431)                   # ... of these the running water: river, canal, rapids
BODY_FT = (390, 436, 493)                  # NHDWaterbody: lake or pond, reservoir, estuary (not swamp: 466)
PERENNIAL = 46006
CODES = (64, 128, 1, 2, 4, 8, 16, 32)
OFFS = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))
DR, DC = np.zeros(256, np.int64), np.zeros(256, np.int64)
for _code, (_dr, _dc) in zip(CODES, OFFS):
    DR[_code], DC[_code] = _dr, _dc


def _hu4():
    return tuple(sorted({h for v in REGIONS.values() for h in v["hu4"]}))


@functools.lru_cache(4)
def network(bounds):
    """NHD HR's lines (NET_FT) within bounds (this area's CRS), in their digitized (downstream) direction, with
    NHDFlow's network: (lines GeoDataFrame, successors, predecessors, length km, upstream km, water polygons, the
    water polygons each line runs in)."""
    W, S, E, N = gpd.GeoSeries([shapely.box(*bounds)], crs=CRS).to_crs(4269).total_bounds
    parts, flows, wparts = [], [], []
    for hu in _hu4():
        g = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
        d = pyogrio.read_dataframe(g, layer="NHDFlowline", bbox=(W, S, E, N),
                                   columns=["permanent_identifier", "gnis_name", "ftype", "fcode"])
        d.columns = [c.lower() if c != "geometry" else c for c in d.columns]
        parts.append(d[d.ftype.isin(NET_FT)].to_crs(CRS))
        f = pyogrio.read_dataframe(g, layer="NHDFlow", read_geometry=False)
        f.columns = [c.lower() for c in f.columns]
        flows.append(f[["from_permanent_identifier", "to_permanent_identifier"]])
        for lyr, ft in (("NHDArea", AREA_FT), ("NHDWaterbody", BODY_FT)):
            w = pyogrio.read_dataframe(g, layer=lyr, bbox=(W, S, E, N), columns=["permanent_identifier", "ftype"])
            w.columns = [c.lower() if c != "geometry" else c for c in w.columns]
            wparts.append(w[w.ftype.isin(ft)].to_crs(CRS).assign(body=lyr == "NHDWaterbody"))
    hr = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS).drop_duplicates("permanent_identifier")
    hr["geometry"] = [shapely.line_merge(shapely.force_2d(g)) for g in hr.geometry]
    hr = hr[hr.geometry.geom_type == "LineString"].reset_index(drop=True)
    fl = pd.concat(flows, ignore_index=True).drop_duplicates()
    idx = {p: i for i, p in enumerate(hr.permanent_identifier)}
    succ = [[] for _ in range(len(hr))]
    pred = [[] for _ in range(len(hr))]
    for a, b in zip(fl.from_permanent_identifier, fl.to_permanent_identifier):
        ia, ib = idx.get(a), idx.get(b)
        if ia is not None and ib is not None and ia != ib:
            succ[ia].append(ib); pred[ib].append(ia)
    length = hr.length.values / 1000
    indeg = np.array([len(p) for p in pred])
    up = length.copy()
    todo = [i for i in range(len(hr)) if indeg[i] == 0]
    while todo:
        i = todo.pop()
        for j in succ[i]:
            up[j] += up[i]
            indeg[j] -= 1
            if indeg[j] == 0:
                todo.append(j)
    wp = gpd.GeoDataFrame(pd.concat(wparts, ignore_index=True), crs=CRS).drop_duplicates("permanent_identifier")
    wp = wp.reset_index(drop=True)
    wp["geometry"] = wp.geometry.force_2d().make_valid()
    j = gpd.sjoin(hr[["geometry"]], wp[["geometry"]], predicate="intersects")
    line_polys = [[] for _ in range(len(hr))]
    for a, b in zip(j.index, j.index_right):
        line_polys[a].append(b)
    return hr, succ, pred, length, up, wp, line_polys


def _fetch_hr(path, names):
    """NHDPlus HR's network flowline attributes in the named boxes (USGS The National Map, public domain), attributes
    only, box by box, paged by OBJECTID; merged into what path already has, written whole or not at all."""
    import json, time, netfetch
    rows = []
    for k in names:
        w, s, e, n = gpd.GeoSeries([shapely.box(*REGIONS[k]["bbox"])], crs=CRS).to_crs(4326).total_bounds
        last = -1
        while True:
            r = netfetch.fetch("GET", HR_URL, params=dict(
                where=f"OBJECTID > {last}", geometry=f"{w},{s},{e},{n}", geometryType="esriGeometryEnvelope", inSR=4326,
                spatialRel="esriSpatialRelIntersects", outFields=HR_FIELDS, returnGeometry="false",
                orderByFields="OBJECTID", resultRecordCount=2000, f="json"),
                headers={"User-Agent": "stream-analysis/0.1"}, timeout=180)
            d = r.json()
            if "error" in d:
                raise RuntimeError(f"NHDPlus HR: {d['error']}")
            fs = [f["attributes"] for f in d.get("features", [])]
            rows += fs
            if len(fs) < 2000 and not d.get("exceededTransferLimit"):
                break
            last = max(f["OBJECTID"] for f in fs)
            time.sleep(0.5)
    cols = ["permanent_identifier", "totdasqkm", "divergence"]
    t = pd.DataFrame(rows, columns=None if rows else cols)[cols]
    if os.path.exists(path):
        t = pd.concat([pd.read_csv(path, dtype={"permanent_identifier": str}), t])
    t.drop_duplicates("permanent_identifier", keep="last").to_csv(path + ".tmp", index=False)
    os.replace(path + ".tmp", path)


@functools.lru_cache(1)
def hr_table():
    """NHDPlus HR's total drainage (km2) and divergence code by NHD permanent identifier: {} where it can't be had
    (then the cuts go by the terrain's own tests alone). Kept in SHARED/flow/nhdplus_hr.csv with the boxes it covers
    beside it (nhdplus_hr_boxes.json): a box the area gains or moves is fetched and merged in (NHDPlus HR is no longer
    produced, so what was fetched doesn't go stale); where that fetch fails the last copy serves."""
    import json
    path = f"{SHARED}/flow/nhdplus_hr.csv"
    meta = f"{SHARED}/flow/nhdplus_hr_boxes.json"
    have = json.load(open(meta)) if os.path.exists(meta) and os.path.exists(path) else {}
    want = {k: [float(x) for x in v["bbox"]] for k, v in REGIONS.items()}
    miss = [k for k in want if have.get(k) != want[k]]
    if miss:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            _fetch_hr(path, miss)
            have.update({k: want[k] for k in miss})
            with open(meta + ".tmp", "w") as fh:
                json.dump(have, fh)
            os.replace(meta + ".tmp", meta)
        except Exception as e:             # noqa: BLE001 (no network, a server that doesn't answer)
            print(f"NOTE: NHDPlus HR attributes not fetched for {len(miss)} boxes ({str(e)[:160]}); "
                  + ("the last copy serves" if os.path.exists(path) else "NHD's channel is cut by the terrain's own "
                                                                          "tests alone"))
            if not os.path.exists(path):
                return {}
    t = pd.read_csv(path, dtype={"permanent_identifier": str})
    return dict(zip(t.permanent_identifier, zip(t.totdasqkm.astype(float), t.divergence.fillna(0).astype(int))))


def year_round_water(bounds):
    """NHD's year-round stream lines within bounds (this area's CRS) and NHDPlus HR's drainage of each, km2 (NaN where HR
    has none, or marks the line a minor path of a split): (geometries, km2), for 05_score.py's size floor."""
    box = tuple(gpd.GeoSeries([shapely.box(*bounds)], crs=CRS).to_crs(4269).total_bounds)
    hr = {k: v[0] for k, v in hr_table().items() if v[1] != 2}
    G, V = [], []
    for hu in _hu4() if hr else []:
        d = pyogrio.read_dataframe(f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg", layer="NHDFlowline", bbox=box,
                                   columns=["permanent_identifier", "fcode"])
        d.columns = [c.lower() if c != "geometry" else c for c in d.columns]
        d = d[d.fcode.eq(PERENNIAL)].to_crs(CRS)
        G.append(shapely.force_2d(d.geometry.values)); V.append(d.permanent_identifier.map(hr).to_numpy(float))
    return (np.concatenate(G), np.concatenate(V)) if G else (np.array([], dtype=object), np.array([]))


def downstream(i, succ, length, km):
    out, fr, seen = [i], [(i, 0.0)], {i}
    while fr:
        k, d = fr.pop()
        for j in succ[k]:
            if j not in seen and d < km:
                seen.add(j); out.append(j); fr.append((j, d + length[j]))
    return out


def d8(P):
    """Flow directions of the inner cells of P (NaN where no ground), as 03b_stitch.d8 gives them: the first of the
    steepest neighbours in pysheds' order; 0 for flat, pit or no ground (the walk stops there)."""
    z = P[1:-1, 1:-1]
    best = np.full(z.shape, -np.inf)
    out = np.zeros(z.shape, np.uint8)
    dd = np.hypot(1.0, 1.0)
    for code, (dr, dc) in zip(CODES, OFFS):
        n = P[1 + dr:P.shape[0] - 1 + dr, 1 + dc:P.shape[1] - 1 + dc]
        with np.errstate(invalid="ignore"):
            s = (z - n) / (dd if dr and dc else 1.0)
            better = s > best
        out[better] = code
        best[better] = s[better]
    out[best <= 0] = 0
    out[np.isnan(z)] = 0
    return out


@njit(cache=True)
def _accumulate(fd, DR, DC):
    H, W = fd.shape
    indeg = np.zeros((H, W), np.uint8)
    for r in range(H):
        for c in range(W):
            k = fd[r, c]
            if k:
                r2, c2 = r + DR[k], c + DC[k]
                if 0 <= r2 < H and 0 <= c2 < W and fd[r2, c2]:
                    indeg[r2, c2] += 1
    acc = np.ones((H, W), np.int32)
    for r0 in range(H):
        for c0 in range(W):
            if indeg[r0, c0] != 0:
                continue
            r, c = r0, c0
            while True:
                indeg[r, c] = 255
                k = fd[r, c]
                if k == 0:
                    break
                r2, c2 = r + DR[k], c + DC[k]
                if not (0 <= r2 < H and 0 <= c2 < W) or fd[r2, c2] == 0:
                    break
                acc[r2, c2] += acc[r, c]
                indeg[r2, c2] -= 1
                if indeg[r2, c2] != 0:
                    break
                r, c = r2, c2
    return acc


@njit(cache=True)
def _on(near, poly, r, c, mark, pmark, stamp):
    n = near[r, c]
    if n >= 0 and mark[n] == stamp:
        return True
    p = poly[r, c]
    return p >= 0 and pmark[p] == stamp


@njit(cache=True)
def _walk(fd, near, bed, poly, r, c, maxsteps, mark, pmark, stamp, DR, DC, off_min):
    """-> (departed, last on-channel row, col, last row, col in a line's own bed). On the channel is within NEAR of a
    line; in its bed is in a cell the line runs through or beside one, or in the network's own mapped water."""
    H, W = fd.shape
    lr, lc, off = r, c, 0
    br, bc = r, c
    for _ in range(maxsteps):
        k = fd[r, c]
        if k == 0:
            return False, lr, lc, br, bc
        r2, c2 = r + DR[k], c + DC[k]
        if r2 < 0 or r2 >= H or c2 < 0 or c2 >= W or fd[r2, c2] == 0:
            return False, lr, lc, br, bc
        r, c = r2, c2
        if _on(near, poly, r, c, mark, pmark, stamp):
            off, lr, lc = 0, r, c
            n, p = near[r, c], poly[r, c]
            if n >= 0 and mark[n] == stamp and (bed[r, c] or (p >= 0 and pmark[p] == stamp)):
                br, bc = r, c
        else:
            off += 1
            if off >= off_min:
                return True, lr, lc, br, bc
    return False, lr, lc, br, bc


@njit(cache=True)
def _follow(fd, near, poly, armmark, r, c, maxsteps, mark, pmark, stamp, astamp, DR, DC):
    """From a departure: -> (back on the marked network, row, col, line there, cells walked, cells along arms)."""
    H, W = fd.shape
    on, n, arm = 0, 0, 0
    for _ in range(maxsteps):
        k = fd[r, c]
        if k == 0:
            return False, r, c, -1, n, arm
        r2, c2 = r + DR[k], c + DC[k]
        if r2 < 0 or r2 >= H or c2 < 0 or c2 >= W or fd[r2, c2] == 0:
            return False, r, c, -1, n, arm
        r, c = r2, c2
        n += 1
        q = near[r, c]
        if q >= 0 and armmark[q] == astamp:
            arm += 1
        if _on(near, poly, r, c, mark, pmark, stamp):
            on += 1
            if on >= 3:
                return True, r, c, near[r, c], n, arm
        else:
            on = 0
    return False, r, c, -1, n, arm


@njit(cache=True)
def _parting(fd, acc, other, r, c, maxsteps, DR, DC):
    """Up the water a cell has here and lacks in the other routing (at every step the inflow that lacks the most) to the
    last cell where most of it is still in both: row, col; or -1, -1."""
    H, W = fd.shape
    lack = acc[r, c] - other[r, c]
    for _ in range(maxsteps):
        a, b, less, u, v, most = -1, -1, 0, -1, -1, 0
        for k in (64, 128, 1, 2, 4, 8, 16, 32):
            r2, c2 = r - DR[k], c - DC[k]
            if not (0 <= r2 < H and 0 <= c2 < W) or fd[r2, c2] != k:
                continue
            if acc[r2, c2] - other[r2, c2] > less:
                a, b, less = r2, c2, acc[r2, c2] - other[r2, c2]
            if acc[r2, c2] > most:
                u, v, most = r2, c2, acc[r2, c2]
        if 2 * less < lack:
            return u, v
        r, c = a, b
    return -1, -1


@njit(cache=True)
def _first(fd, laid, r, c, maxsteps, DR, DC):
    """The first cell below this one, on the water's way, that a cut lowers (laid): row, col; or -1, -1."""
    H, W = fd.shape
    for _ in range(maxsteps):
        k = fd[r, c]
        if k == 0:
            break
        r, c = r + DR[k], c + DC[k]
        if not (0 <= r < H and 0 <= c < W):
            break
        if laid[r, c]:
            return r, c
    return -1, -1


def _trace(fd, r, c, er, ec, n):
    """The water's way from a cell to another, or n cells of it: rows, cols."""
    H, W = fd.shape
    rows, cols = [r], [c]
    for _ in range(n):
        k = fd[r, c]
        if k == 0 or (r == er and c == ec):
            break
        r, c = r + int(DR[k]), c + int(DC[k])
        if not (0 <= r < H and 0 <= c < W):
            break
        rows.append(r); cols.append(c)
    return np.array(rows), np.array(cols)


def bed_share(z, x, y):
    """How much of a line (x, y in cells) lies in a bed of the ground z: the share of its points, every 2 cells, with
    BED_BANK of ground above them on both sides, 2-5 cells off. -> (share, points)"""
    if len(x) < 2:
        return np.nan, 0
    g = shapely.simplify(shapely.LineString(np.c_[x, y]), 1.2)
    s = np.arange(0.0, g.length, 2.0)
    at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(g, np.clip(s + d, 0, g.length)))
    p, t = at(0.0), at(3.0) - at(-3.0)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    nx, ny = -t[:, 1], t[:, 0]
    H, W = z.shape

    def h(d):
        c, r = np.floor(p[:, 0] + nx * d).astype(np.int64), np.floor(p[:, 1] + ny * d).astype(np.int64)
        ok = (r >= 0) & (r < H) & (c >= 0) & (c < W)
        return np.where(ok, z[r.clip(0, H - 1), c.clip(0, W - 1)], np.nan)
    low = np.min([h(d) for d in (-1, 0, 1)], axis=0)
    bank = np.minimum(np.max([h(d) for d in (2, 3, 4, 5)], axis=0), np.max([h(-d) for d in (2, 3, 4, 5)], axis=0)) - low
    bank = bank[np.isfinite(bank)]
    return (float((bank > BED_BANK).mean()) if len(bank) else np.nan), len(bank)


def through_pipes(ftype, name, succ, pred, length, km2):
    """The pipe lines (UNDER_FT) a creek runs through: those of a run of pipes of PIPE_M or less in all, with an open channel of
    the creek (WALK_FT) at both ends: of the same name; or, without names, one line in and one line out, nothing else joining, and
    no more than PIPE_SAME times the water below (NHDPlus HR's drainage, where it has both lines). A name in the pipe that is
    another water's rules it out, and so does an aqueduct's or a canal's (BUILT). length: km. Returns their numbers."""
    word = lambda i: name[i] if isinstance(name[i], str) and name[i] else None
    walk = lambda ids: [q for q in ids if ftype[q] in WALK_FT]
    out = set()
    for p0 in range(len(ftype)):
        if ftype[p0] not in UNDER_FT or not walk(pred[p0]):
            continue
        todo = [[p0]]
        while todo:
            run = todo.pop()
            if sum(length[q] for q in run) * 1000 > PIPE_M:
                continue
            todo += [run + [q] for q in succ[run[-1]] if ftype[q] in UNDER_FT and q not in run]
            above, below = walk(pred[p0]), walk(succ[run[-1]])
            if not below:
                continue
            inside = {word(q) for q in run} - {None}
            same = {word(q) for q in above} & {word(q) for q in below} - {None}
            if any(BUILT.search(n) for n in inside | same):
                continue
            if same:
                ok = inside <= same
            else:
                named = {word(q) for q in above + below} - {None}
                ok = (not named and not inside and len(above) == len(pred[p0]) == len(below) == len(succ[run[-1]]) == 1
                      and len(pred[below[0]]) == 1 and all(len(pred[q]) == 1 for q in run[1:])
                      and not km2[below[0]] > PIPE_SAME * km2[above[0]])
            if ok:
                out.update(run)
    return sorted(out)


def _cells(geom, inv, H, W, step=2.5):
    p = shapely.line_interpolate_point(geom, np.arange(0.0, geom.length + step, step).clip(max=geom.length))
    cc, rr = inv * (shapely.get_x(p), shapely.get_y(p))
    rr, cc = np.floor(rr).astype(np.int64), np.floor(cc).astype(np.int64)
    ok = (rr >= 0) & (rr < H) & (cc >= 0) & (cc < W)
    rr, cc = rr[ok], cc[ok]
    keep = np.r_[True, (rr[1:] != rr[:-1]) | (cc[1:] != cc[:-1])] if len(rr) else np.zeros(0, bool)
    return rr[keep], cc[keep]


class Channels:
    """NHD's network rasterized on one grid (shape, transform): the nearest line within NEAR of each cell, the water
    polygons, and what the cuts may touch."""

    def __init__(self, shape, T, core=None):
        """core: the box's own rows and columns (slices) in this grid; a cut stays inside them (the neighbour box
        cuts its own, and 03b_stitch.py reads each box's saved cuts: a stretch running on past the box's edge would
        end at the seam, a dead end)."""
        H, W = shape
        self.H, self.W, self.T, self.inv = H, W, T, ~T
        x0, y1 = T.c, T.f
        x1, y0 = x0 + W * T.a, y1 + H * T.e
        self.box = shapely.box(x0, y0, x1, y1)
        self.hr, self.succ, self.pred, self.length, self.up, self.wp, self.line_polys = network(
            tuple(round(v, -3) for v in (x0 - 5000, y0 - 5000, x1 + 5000, y1 + 5000)))
        hr = self.hr
        self.ft = hr.ftype.values
        h = hr_table()
        att = [h.get(p) for p in hr.permanent_identifier.values]
        self.hr_km2 = np.array([a[0] if a else np.nan for a in att])      # NHDPlus HR's total drainage, NaN: no line
        self.hr_div = np.array([a[1] if a else 0 for a in att])             # 2: a minor path of a split
        self.pipes = through_pipes(self.ft, hr.gnis_name.values, self.succ, self.pred, self.length, self.hr_km2)
        if self.pipes:
            self.ft = np.array(self.ft)
            self.ft[self.pipes] = 558                                   # walked, cut and held as the creek's own line
        self.cap = np.where(np.isfinite(self.hr_km2), CAP_X * self.hr_km2 + CAP_KM2,
                            OWN_KM2_PER_KM * np.maximum(self.up, 0.5))      # km2 a cut on the line may gain
        self.sel = np.flatnonzero(hr.intersects(self.box).values)
        lid = np.full((H, W), -1, np.int32)
        for i in self.sel[np.argsort(self.up[self.sel])]:          # bigger lines last: they keep shared cells
            if self.ft[i] in UNDER_FT:
                continue
            rr, cc = _cells(hr.geometry.iat[i], self.inv, H, W)
            lid[rr, cc] = i
        ind = ndimage.distance_transform_edt(lid < 0, return_distances=False, return_indices=True)
        near = np.full((H, W), -1, np.int32)
        bed = np.zeros((H, W), bool)
        for r0 in range(0, H, 1024):                                # in bands, to keep the index arithmetic small
            ir, ic = ind[0][r0:r0 + 1024], ind[1][r0:r0 + 1024]
            rr = np.arange(r0, min(r0 + 1024, H))[:, None]
            cc = np.arange(W)[None, :]
            d2 = (rr - ir) ** 2 + (cc - ic) ** 2
            ok = d2 <= NEAR * NEAR
            near[r0:r0 + 1024][ok] = lid[ir[ok], ic[ok]]
            bed[r0:r0 + 1024] = ok & (d2 <= BED2)
        del ind, lid
        self.near, self.bed = near, bed
        ws = self.wp[self.wp.intersects(self.box)]
        self.poly = (rasterio.features.rasterize(((g, int(k)) for k, g in zip(ws.index, ws.geometry)),
                                                 out_shape=(H, W), transform=T, fill=-1, dtype="int32")
                     if len(ws) else np.full((H, W), -1, np.int32))
        # cells the cuts leave: lake, reservoir and estuary water NHD maps, dams, the outer edge. In a river's own
        # water (NHDArea) only what stands higher than the river above it is cut, without a trench: the 10 m DEM of a
        # river 20-30 m wide holds its banks and bridges as bumps along the line, and one of them left is a dam
        # (Browns River, Vermont: 154 km2 sent over a field beside its channel by a 1.3 ft bump)
        def cells_in(w):
            return (rasterio.features.rasterize(((g, 1) for g in w.geometry), out_shape=(H, W), transform=T, fill=0,
                                                dtype="uint8") > 0) if len(w) else np.zeros((H, W), bool)
        runs = ~ws.body.astype(bool).values & ws.ftype.isin(RUN_FT).values
        keep = cells_in(ws[~runs])
        self.river = cells_in(ws[runs]) & ~keep
        inner = shapely.union_all([shapely.box(*v["bbox"]) for v in REGIONS.values()]).buffer(-EDGE_M)
        edge = rasterio.features.rasterize([(inner, 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8") == 0
        self.nocut = keep | edge
        self.edge = edge
        self.events = []        # where a rule stopped or undid a cut (save() writes the box's own: nhd_cuts_events.csv)
        self.own = None
        if core is not None:
            # cells of another box (a stretch into them is the neighbour's); cells past every box are the map's outer
            # edge, never cut (nocut) and no one's: a stretch may run on into them
            own = np.zeros((H, W), bool)
            own[core] = True
            anyb = rasterio.features.rasterize([(shapely.box(*v["bbox"]), 1) for v in REGIONS.values()],
                                               out_shape=(H, W), transform=T, fill=0, dtype="uint8") > 0
            self.own = own | ~anyb
            del own, anyb
        self._samples = None

    def arms(self, i):
        """lines of the splits NHD's own network makes within SPLIT_KM upstream of line i (or at it)."""
        ups, fr, seen = [i], [(i, 0.0)], {i}
        while fr:
            k, d = fr.pop()
            for p in self.pred[k]:
                if p not in seen and d < SPLIT_KM:
                    seen.add(p); ups.append(p); fr.append((p, d + self.length[p]))
        out = set()
        for u in ups:
            if sum(1 for q in self.succ[u] if self.ft[q] in WALK_FT) >= 2:
                out.update(downstream(u, self.succ, self.length, 2 * SPLIT_KM))
        return out

    def departures(self, fd, acc):
        """[(line, departure row, col, km2, back, back row, col, back line, arm share, bed row, bed col)] on this grid;
        acc: drainage in cells (route()). The departure is the last cell within NEAR of NHD's network; the bed cell is
        the last one in a line's own bed, up to NEAR (or a long run beside the line) further up, and `line` is that
        line: the creek whose water it is. (Before 2026-12-25 the line was the first one whose walk came by, often a
        small creek joining just above: HR's drainage of the small creek then refused the river's own departure, and
        no other line was asked.)"""
        cell = abs(self.T.a * self.T.e) / 1e6
        hr, H, W, inv = self.hr, self.H, self.W, self.inv
        mark = np.zeros(len(hr), np.int64); pmark = np.zeros(max(len(self.wp), 1), np.int64)
        armmark = np.zeros(len(hr), np.int64)
        stamp, out, seen = 0, [], set()
        too_much = lambda i, km2: np.isnan(self.hr_km2[i]) and km2 > OWN_KM2_PER_KM * max(self.up[i], 0.5)
        fcode, named = hr.fcode.values, hr.gnis_name.notna().values

        def setm(ids, s_):
            mark[ids] = s_
            for k in ids:
                for q in self.line_polys[k]:
                    pmark[q] = s_
        for i in self.sel:
            if self.ft[i] not in WALK_FT:
                continue
            g = hr.geometry.iat[i]
            if g.length < 20:
                continue
            a_min = (A_NAMED if (named[i] or fcode[i] == PERENNIAL) else A_MIN) / cell
            p = shapely.line_interpolate_point(g, np.arange(0.0, g.length, 10.0))
            cc, rr = inv * (shapely.get_x(p), shapely.get_y(p))
            rr, cc = np.floor(rr).astype(np.int64), np.floor(cc).astype(np.int64)
            ok = np.flatnonzero((rr >= 1) & (rr < H - 1) & (cc >= 1) & (cc < W - 1))
            if not len(ok):
                continue
            st = None
            for k in ok:
                w = acc[rr[k] - 1:rr[k] + 2, cc[k] - 1:cc[k] + 2]
                m = np.unravel_index(np.argmax(w), w.shape)
                r0_, c0_ = rr[k] - 1 + m[0], cc[k] - 1 + m[1]
                # the water must be the line's own: the cell's nearest NHD line is this one (a line drawn beside a
                # bigger creek would otherwise take the creek's water and "leave" its own network with it)
                if w[m] >= a_min and self.near[r0_, c0_] == i:
                    st = (r0_, c0_, k)
                    break
            if st is not None and too_much(i, acc[st[0], st[1]] * cell):
                continue        # more water than NHD's channel above the line can gather: a side line beside a creek
            if self.hr_div[i] == 2:
                continue        # NHDPlus HR: a minor path of a split (a braided river's arm, a side channel)
            if st is None:
                continue
            stamp += 1
            setm(downstream(i, self.succ, self.length, DOWN_KM), stamp)
            gone, dr_, dc_, br_, bc_ = _walk(
                fd, self.near, self.bed, self.poly, st[0], st[1], int((g.length - st[2] * 10.0) / 10.0 * 1.5) + 200,
                mark, pmark, stamp, DR, DC, OFF_MIN)
            if not gone or (dr_, dc_) in seen:
                continue
            seen.add((dr_, dc_))
            j = int(self.near[br_, bc_])
            if j != i and j >= 0 and self.ft[j] in WALK_FT:        # the water had come into another line's bed
                i, g = j, hr.geometry.iat[j]
                if self.hr_div[i] == 2 or too_much(i, acc[dr_, dc_] * cell):
                    continue
            if np.isfinite(self.hr_km2[i]) and self.hr_km2[i] < HR_SHARE * acc[dr_, dc_] * cell:
                continue        # NHDPlus HR doesn't put this water on the line: it is another creek's
            if not any(self.ft[q] in WALK_FT for q in self.succ[i]) and g.project(
                    shapely.Point(*(self.T * (dc_ + 0.5, dr_ + 0.5)))) > g.length - 100:
                continue                                         # the line ends here (or goes underground)
            stamp += 1
            setm(downstream(i, self.succ, self.length, BACK_KM), stamp)
            arm = self.arms(i)
            if arm:
                armmark[list(arm)] = stamp
            back, er, ec, eline, n, na = _follow(fd, self.near, self.poly, armmark, dr_, dc_, BACK_STEPS, mark, pmark,
                                                 stamp, stamp, DR, DC)
            if back and n < 2 * OFF_MIN:
                continue        # back on NHD's network further down within 200 m (a junction NHD draws apart)
            out.append((int(i), int(dr_), int(dc_), float(acc[dr_, dc_]) * cell, bool(back), int(er), int(ec),
                        int(eline), na / max(n, 1), int(br_), int(bc_)))
        return out

    def _path(self, i, pi, j, pj):
        """NHD's network from position pi (m) on line i down to pj on line j (BFS), as one LineString, or None."""
        hr = self.hr
        if i == j:
            return shapely.ops.substring(hr.geometry.iat[i], pi, pj) if pj > pi + 1 else None
        par, fr = {i: None}, [i]
        while fr and j not in par:
            k = fr.pop(0)
            for s in self.succ[k]:
                if s not in par:
                    par[s] = k; fr.append(s)
        if j not in par:
            return None
        chain, k = [], j
        while k is not None:
            chain.append(k); k = par[k]
        chain = chain[::-1]
        parts = [shapely.ops.substring(hr.geometry.iat[i], pi, hr.geometry.iat[i].length)]
        parts += [hr.geometry.iat[k] for k in chain[1:-1]]
        parts.append(shapely.ops.substring(hr.geometry.iat[j], 0, pj))
        coords = []
        for g in parts:
            if g is not None and not g.is_empty and g.geom_type == "LineString":
                coords.extend(list(g.coords))
        return shapely.LineString(coords) if len(coords) > 1 else None

    def _down(self, i, pi):
        """STRETCH_M of NHD's network down the biggest way from position pi on line i."""
        hr = self.hr
        coords, cur, pos, left, seen = [], i, pi, STRETCH_M, set()
        while left > 1.0 and cur not in seen:
            seen.add(cur)
            g = hr.geometry.iat[cur]
            end = min(g.length, pos + left)
            if end > pos + 1.0:
                seg = shapely.ops.substring(g, pos, end)
                if seg is not None and not seg.is_empty and seg.geom_type == "LineString":
                    coords.extend(list(seg.coords)); left -= seg.length
            if end < g.length - 1e-6:
                break                                   # the stretch ends inside this line
            nx = [q for q in self.succ[cur] if self.ft[q] in WALK_FT]
            if not nx:
                break
            cur, pos = max(nx, key=lambda q: self.up[q]), 0.0
        return shapely.LineString(coords) if len(coords) > 1 else None

    def _line_samples(self):
        """(piece index, rows, cols, pieces' lines, weights) of every 10 m along the box's NHD stream lines HR gives a
        drainage (1 km2 or more), for carry()."""
        if self._samples is None:
            hr, H, W = self.hr, self.H, self.W
            L, R, C = [], [], []
            for i in self.sel:
                if self.ft[i] not in WALK_FT or not np.isfinite(self.hr_km2[i]) or self.hr_km2[i] < A_MIN \
                        or self.hr_div[i] == 2:
                    continue
                g = hr.geometry.iat[i]
                if g.length < 100:
                    continue
                p = shapely.line_interpolate_point(g, np.arange(0.0, g.length, 10.0))
                cc, rr = self.inv * (shapely.get_x(p), shapely.get_y(p))
                rr, cc = np.floor(rr).astype(np.int64), np.floor(cc).astype(np.int64)
                ok = (rr >= 1) & (rr < H - 1) & (cc >= 1) & (cc < W - 1)
                ok[ok] &= ~self.edge[rr[ok], cc[ok]]       # (lines through NHD's river and lake water count too)
                if ok.sum() < 10:
                    continue
                k = np.flatnonzero(ok)
                L.append(i * 100000 + k // HARM_PIECE); R.append(rr[ok]); C.append(cc[ok])
            if L:
                L, R, C = np.concatenate(L), np.concatenate(R), np.concatenate(C)
            else:
                L = R = C = np.zeros(0, np.int64)
            ids, inv_, n = np.unique(L, return_inverse=True, return_counts=True)
            ids = ids // 100000                                             # each piece's line
            self._samples = (inv_, R, C, ids, n * 0.01 * self.hr_km2[ids])         # km x km2
        return self._samples

    def carry(self, acc):
        """For each piece of _line_samples(): the drainage (km2) the routing puts on it along HARM_SHARE of its length
        (the median over its samples of the largest drainage within NEAR of each)."""
        inv_, R, C, ids, _ = self._line_samples()
        if not len(ids):
            return np.zeros(0)
        cell = abs(self.T.a * self.T.e) / 1e6
        m = np.zeros(len(R))
        for dr, dc in BESIDE:
            m = np.maximum(m, acc[np.clip(R + dr, 0, self.H - 1), np.clip(C + dc, 0, self.W - 1)])
        o = np.lexsort((m, inv_))
        start = np.r_[0, np.cumsum(np.bincount(inv_, None, len(ids)))[:-1]]
        n = np.bincount(inv_, None, len(ids)).astype(int)
        return m[o][start + ((1 - HARM_SHARE) * (n - 1)).astype(int)] * cell

    def carried(self, v0, v1):
        """Which pieces carry their water before (v0) and after (v1), and each piece's weight. A piece's water is
        HR's drainage, but no more than the most any piece of its line carries in either routing: water from outside
        the box never reaches it, and an HR line runs between two confluences, so its drainage hardly grows along it."""
        inv_, R, C, ids, wt = self._line_samples()
        top = np.zeros(len(self.hr_km2))
        np.maximum.at(top, ids, np.maximum(v0, v1))
        ref = np.minimum(self.hr_km2[ids], top[ids])
        ok = ref >= A_MIN
        return ok & (v0 >= HARM_SHARE * ref), ok & (v1 >= HARM_SHARE * ref), wt / self.hr_km2[ids] * ref

    def whose(self, sel, fd, acc, other, now, owner):
        """{cut: pieces of `sel`}: the cut that turned each piece's water, None for none. The piece has its water in the
        routing (fd, acc) and not in the other one: up that water is the cell where the two part, and the cut is the
        first one the water runs over from there on in the routing with the cuts (now)."""
        inv_, R, C, ids, _ = self._line_samples()
        laid, out = np.zeros(fd.shape, bool), {}
        laid[tuple(np.array(list(owner)).T)] = True
        order = np.argsort(inv_, kind="stable")
        start = np.r_[0, np.cumsum(np.bincount(inv_, None, len(ids)))]
        for p in np.flatnonzero(sel).tolist():
            q = order[(start[p] + start[p + 1]) // 2]                      # its middle, where most of the water is missing
            r, c = max(((min(max(R[q] + a, 0), self.H - 1), min(max(C[q] + b, 0), self.W - 1)) for a, b in BESIDE),
                       key=lambda t: acc[t] - other[t])
            r, c = _parting(fd, acc, other, r, c, BACK_STEPS, DR, DC)
            r, c = _first(now, laid, r, c, BACK_STEPS, DR, DC) if r >= 0 else (-1, -1)
            k = min(owner[(r, c)], key=owner[(r, c)].get) if r >= 0 else None       # the cut that lays the cell lowest
            out.setdefault(k, []).append(p)
        return out

    def _event(self, kind, i, r, c, **kw):
        x, y = self.T * (c + 0.5, r + 0.5)
        self.events.append(dict(kind=kind, line=self.hr.permanent_identifier.iat[i], name=self.hr.gnis_name.iat[i],
                                x=round(x, 1), y=round(y, 1), **kw))

    def in_bed(self, z0, fd, dep, path):
        """Is NHD's line the one that is off here? It is where the water already runs in a bed the ground shows along
        most of its way, and NHD's stretch doesn't (BED_OWN). Both are followed from where the water leaves the line's
        own bed: how it gets away from there (over a bank, or down a bed of its own) tells as much as where it runs on.
        z0: the ground as downloaded."""
        i, r, c, km2, back, er, ec, eline, arm, br, bc = dep
        n = BACK_STEPS if back else int(path.length / abs(self.T.a)) + NEAR
        rows, cols = _trace(fd, br, bc, er if back else -1, ec, n)
        ours, k = bed_share(z0, cols + 0.5, rows + 0.5)
        xy = shapely.get_coordinates(path)
        x, y = self.inv * (xy[:, 0], xy[:, 1])
        nhd, m = bed_share(z0, np.asarray(x), np.asarray(y))
        if min(k, m) < BED_MIN or not any(ours >= share and ours - nhd >= more for share, more in BED_OWN):
            return False
        self._event("in a bed already", i, r, c, dep_km2=round(km2, 2), bed_ours=round(ours, 2), bed_nhd=round(nhd, 2))
        return True

    def stretch(self, z, dep, owned, z0=None, fd=None):
        """The cells NHD's network is cut on from departure `dep` to the water's return and their new heights, on the
        current DEM z (float64, NaN where no ground); `owned`: cells other cuts have lowered. -> (rows, cols, z).
        The cut starts in the cell of the line's bed the water was last in, not beside the departure, which is up to
        NEAR from the line by then: a cut from there on lies beside the water and never gets it. With the ground as
        downloaded (z0) and the routing (fd): none where in_bed finds NHD's line to be the one that is off."""
        i, r, c, km2, back, er, ec, eline, arm, br, bc = dep
        T = self.T
        g = self.hr.geometry.iat[i]
        pi = g.project(shapely.Point(*(T * (bc + 0.5, br + 0.5))))
        path = None
        empty = (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0))
        if back and eline >= 0:
            pj = self.hr.geometry.iat[eline].project(shapely.Point(*(T * (ec + 0.5, er + 0.5))))
            path = self._path(i, pi, eline, pj)
        if path is None:
            path = self._down(i, pi)
        if path is None or path.length < 20:
            return empty
        rr, cc = _cells(path, self.inv, self.H, self.W)
        if len(rr) < 3 or (fd is not None and self.in_bed(z0, fd, dep, path)):
            return empty
        # from the water's own cell into the line's, one cell to the next
        off = np.maximum(np.abs(rr[:5] - br), np.abs(cc[:5] - bc))
        if (off <= 1).any():
            k = int(np.flatnonzero(off <= 1)[-1])
            rr, cc = (rr[k:], cc[k:]) if off[k] == 0 else (np.r_[br, rr[k:]], np.r_[bc, cc[k:]])
        elif off[0] == 2:
            rr, cc = np.r_[br, (br + rr[0]) // 2, rr], np.r_[bc, (bc + cc[0]) // 2, cc]
        if len(rr) < 3:
            return empty
        if self.own is not None and not self.own[rr, cc].all():
            self._event("leaves the box", i, r, c, dep_km2=round(km2, 2))      # (at the departure; logged by its box)
            return empty
        on = set(zip(rr.tolist(), cc.tolist()))
        z0 = z[rr, cc]
        # how steeply the line's own ground falls around each cell (over 5 cells each way): the trench is for level
        # floodplains, never for a cascade or a fall's lip
        k = np.arange(len(rr))
        lo, hi = np.clip(k - 5, 0, len(rr) - 1), np.clip(k + 5, 0, len(rr) - 1)
        dist = np.hypot(rr[hi] - rr[lo], cc[hi] - cc[lo]) * abs(T.a)
        with np.errstate(invalid="ignore", divide="ignore"):
            fall = np.abs(z0[lo] - z0[hi]) / np.maximum(dist, 1.0)
        out_r, out_c, out_z = [], [], []
        depth = np.zeros(len(rr))
        m, k_since, prev = np.inf, 0, None
        for q, (a, b) in enumerate(zip(rr.tolist(), cc.tolist())):
            v0 = z[a, b]
            v = v0
            if not np.isfinite(v):
                continue
            if self.nocut[a, b] or self.near[a, b] < 0:      # (no line above ground within NEAR: never cut)
                m, k_since, prev = min(m, v), 0, None
                continue
            if fall[q] < TRENCH_SLOPE and not self.river[a, b]:
                # the ground beside the line: cells off the stretch that no cut has lowered (two creeks cut side by
                # side would otherwise each be trenched below the other)
                nb = [z[a + da, b + db] for da in (-1, 0, 1) for db in (-1, 0, 1)
                      if (da or db) and 0 <= a + da < self.H and 0 <= b + db < self.W
                      and (a + da, b + db) not in on and (a + da, b + db) not in owned]
                nb = [x for x in nb if np.isfinite(x)]
                if nb:
                    v = min(v, max(min(nb) - TRENCH_D, v0 - TRENCH_MAX))
            if prev is not None and fall[q] < HOLD_SLOPE and not self.river[a, b]:
                # the cell above drains to its steepest neighbour: where that is ground beside the line, this cell is
                # lowered until the line is steeper, or left where that takes more than TRENCH_MAX
                pa, pb, pv = prev
                w = [(pv - z[pa + da, pb + db]) / np.hypot(da, db) for da in (-1, 0, 1) for db in (-1, 0, 1)
                     if (da or db) and 0 <= pa + da < self.H and 0 <= pb + db < self.W
                     and (pa + da, pb + db) not in on and (pa + da, pb + db) not in owned]
                w = max([x for x in w if np.isfinite(x)], default=0.0)
                need = pv - w * np.hypot(a - pa, b - pb) - EPS
                if 0 < w and need < v and need >= min(v0, pv) - TRENCH_MAX:
                    v = need
            if np.isfinite(m) and v > m - EPS * (k_since + 1):
                k_since += 1
                v = m - EPS * k_since
            else:
                m, k_since = v, 0
            prev = (a, b, v)
            if v < v0:
                out_r.append(a); out_c.append(b); out_z.append(v)
            depth[q] = v0 - v
        # a fill over a culvert is short for its height; a long deep run is NHD's line over high ground: no cut
        along = np.r_[0.0, np.cumsum(np.hypot(np.diff(rr), np.diff(cc)))] * abs(T.a)
        deep = depth > RIM_M
        if deep.any():
            edges = np.flatnonzero(np.diff(np.r_[0, deep.astype(np.int8), 0]))
            for a, b in zip(edges[::2], edges[1::2]):
                if along[b - 1] - along[a] + abs(T.a) > RIM_BASE + RIM_PER_M * depth[a:b].max():
                    k = a + int(np.argmax(depth[a:b]))
                    self._event("fill limit", i, rr[k], cc[k], dep_km2=round(km2, 2),
                                run_m=round(along[b - 1] - along[a] + abs(T.a)), depth_m=round(float(depth[a:b].max()), 1))
                    return empty
        return np.array(out_r, np.int64), np.array(out_c, np.int64), np.array(out_z)

    def run(self, z0, condition, log=print):
        """Rounds of route -> departures -> cut -> condition, from z0 (the raw DEM, NaN where no ground) and its first
        conditioning. condition(z) conditions a DEM and returns a tuple whose first item is the conditioned surface;
        condition(None) conditions z0 itself. A cut whose departure is still there after the water is routed again, or
        that another stream has taken (it gains more water than its line's cap on CAP_RUN cells), is undone and not
        tried again; the last round only undoes. -> (the cut DEM, its condition() result, cells cut)."""
        z = z0.copy()
        nodata = np.isnan(z0)
        res = condition(None)
        active, owner, tried, nid = {}, {}, [], 0
        cell = abs(self.T.a * self.T.e) / 1e6

        def at(d):                              # where on its line the water left the line's own bed, m from its start
            return self.hr.geometry.iat[d[0]].project(shapely.Point(*(self.T * (d[10] + 0.5, d[9] + 0.5))))

        def same(d, t, last=False):
            return d[0] == t[0] and abs(d[1] - t[1]) <= STILL and abs(d[2] - t[2]) <= STILL and \
                (last or at(d) - t[3] < MOVED_M)

        def lift(rid, rows, cols):              # the ground without this cut (other cuts' cells stay); how many cells
            n = 0
            for a, b in set(zip(rows.tolist(), cols.tolist())):
                o = owner.get((a, b))
                if o is None or rid not in o:
                    continue
                del o[rid]
                z[a, b] = min(o.values()) if o else z0[a, b]
                if not o:
                    del owner[(a, b)]
                n += 1
            return n

        def lay(rid, rows, cols, vals):
            for a, b, v in zip(rows.tolist(), cols.tolist(), vals.tolist()):
                owner.setdefault((a, b), {})[rid] = v
                if v < z[a, b]:
                    z[a, b] = v
        carry0, fresh = None, False
        for rnd in range(ROUNDS + 1):
            fd, acc = route(res[0], nodata)
            if carry0 is None:
                carry0, fd0 = self.carry(acc), fd
            fresh = True
            deps = self.departures(fd, acc)
            undone, taken = 0, 0
            for rid, (i, r, c, p0, rows, cols, before, _) in list(active.items()):
                lid = self.near[rows, cols]
                gain = (acc[rows, cols].astype(np.float64) - before) * cell
                over = (lid >= 0) & (gain > self.cap[np.maximum(lid, 0)])
                took = int(over.sum()) >= CAP_RUN
                taken += took
                if took:
                    k = int(np.argmax(np.where(over, gain, -1)))
                    self._event("taken by another stream", i, rows[k], cols[k], cells_over=int(over.sum()),
                                gain_km2=round(float(gain[k]), 1), cap_km2=round(float(self.cap[lid[k]]), 1),
                                cap_line=self.hr.gnis_name.iat[lid[k]])
                still = next((d for d in deps if same(d, (i, r, c, p0), rnd == ROUNDS)), None)
                if still is not None and not took:
                    self._event("still leaves", i, r, c, dep_km2=round(float(still[3]), 2), round=rnd)
                if took or still is not None:
                    del active[rid]
                    tried.append((i, r, c, p0))
                    undone += lift(rid, rows, cols)
            n_cut = 0
            if rnd < ROUNDS:
                for d in deps:
                    if d[8] >= ARM_SHARE or any(same(d, t) for t in tried) or \
                            any(same(d, t[:4]) for t in active.values()):
                        continue
                    rows, cols, vals = self.stretch(z, d, owner, z0, fd)
                    tried.append((d[0], d[1], d[2], at(d))) if not len(rows) else None
                    if not len(rows):
                        continue
                    nid += 1
                    active[nid] = (d[0], d[1], d[2], at(d), rows, cols, acc[rows, cols].astype(np.float64), vals)
                    lay(nid, rows, cols, vals)
                    n_cut += len(rows)
            log(f"round {rnd + 1}: {len(deps)} places where a creek's water leaves NHD's channel; "
                f"{undone:,} cells of cuts that didn't keep it undone ({taken} cuts another stream took), "
                f"{n_cut:,} cells cut")
            if not undone and not n_cut:
                break
            del fd, acc
            res = None                              # one conditioning's arrays at a time
            res = condition(z)
            fresh = False
        # no harm: a cut that takes more water off NHD's lines than it brings back to them is undone
        if active:
            if not fresh:
                fd, acc = route(res[0], nodata)
            carry1 = self.carry(acc)
            c0_, c1_, wt = self.carried(carry0, carry1)
            harm, help_ = c0_ & ~c1_, ~c0_ & c1_
            if not harm.any():
                log(f"no harm: no line lost its water ({int(help_.sum())} gained it)")
            else:
                acc0 = _accumulate(fd0, DR, DC)
                took = self.whose(harm, fd0, acc0, acc, fd, owner)
                gave = self.whose(help_, fd, acc, acc0, fd, owner)
                del acc0
                weigh = lambda pieces: float(wt[np.array(pieces, dtype=int)].sum())
                inv_, R, C, ids, _ = self._line_samples()
                for p in took.pop(None, []):               # its water runs over no cut: nothing to undo
                    q = np.flatnonzero(inv_ == p)[0]
                    self._event("lost, no cut on its way", ids[p], R[q], C[q], harm=round(float(wt[p]), 1))
                bad = {k: active.pop(k) for k in sorted(took) if weigh(took[k]) > weigh(gave.get(k, []))}
                for rid, (i, r, c, _, rows, cols, _, _) in bad.items():
                    self._event("no harm", i, r, c, harm=round(weigh(took[rid]), 1),
                                help=round(weigh(gave.get(rid, [])), 1))
                    lift(rid, rows, cols)
                log(f"no harm: {len(bad)} of {len(bad) + len(active)} cuts undone (they took more water off NHD's lines "
                    f"than they brought back; in all {int(harm.sum())} pieces of line lost theirs, {int(help_.sum())} "
                    f"gained it)")
                if bad:
                    del fd, acc
                    res = None
                    res = condition(z)
                    # and it goes back in where that didn't bring back more than it cost
                    acc = route(res[0], nodata)[1]
                    carry2 = self.carry(acc)
                    del acc
                    again, still = self.carried(carry0, carry2)[1], self.carried(carry1, carry2)[1]
                    back = 0
                    for rid, cut in bad.items():
                        won = weigh([p for p in took[rid] if again[p]])
                        lost = weigh([p for p in gave.get(rid, []) if not still[p]])
                        if won > lost:
                            continue
                        i, r, c, _, rows, cols, _, vals = active[rid] = cut
                        self._event("put back", i, r, c, harm=round(won, 1), help=round(lost, 1))
                        lay(rid, rows, cols, vals)
                        back += 1
                    log(f"no harm: {back} of those {len(bad)} cuts put back (without them the lines got back no more than "
                        f"they lost)")
                    if back:
                        res = None
                        res = condition(z)
        return z, res, len(owner)


def route(cond, nodata=None, band=1024):
    """D8 directions and drainage (cells, int32) of a conditioned surface (NaN, or True in `nodata`, where no ground),
    in bands of rows."""
    H, W = cond.shape
    fd = np.zeros((H, W), np.uint8)
    for r0 in range(0, H, band):
        r1 = min(r0 + band, H)
        P = np.full((r1 - r0 + 2, W + 2), np.nan)
        a, b = max(r0 - 1, 0), min(r1 + 1, H)
        P[a - r0 + 1:b - r0 + 1, 1:-1] = cond[a:b] if nodata is None else np.where(nodata[a:b], np.nan, cond[a:b])
        fd[r0:r1] = d8(P)
        del P
    return fd, _accumulate(fd, DR, DC)


def save(region, z0, z1, core, events=()):
    """The cuts of the box's own cells (rows and columns of its dem grid, new heights) for 03b_stitch.py, and where a
    rule stopped or undid a cut in the box (nhd_cuts_events.csv: the fill limit, a cut another stream took)."""
    x0, y0, x1, y1 = REGIONS[region]["bbox"]
    ev = pd.DataFrame([e for e in events if x0 <= e["x"] < x1 and y0 <= e["y"] < y1],
                      columns=["kind", "line", "name", "x", "y", "dep_km2", "run_m", "depth_m", "cells_over", "gain_km2",
                               "cap_km2", "cap_line", "harm", "help", "bed_ours", "bed_nhd", "round"])
    ev.to_csv(f"{derived_dir(region)}/nhd_cuts_events.csv", index=False)
    d = (np.asarray(z1)[core] < np.asarray(z0)[core] - 1e-6)
    rr, cc = np.nonzero(d)
    np.savez_compressed(f"{derived_dir(region)}/nhd_cuts.npz", rows=rr.astype(np.int32), cols=cc.astype(np.int32),
                        z=np.asarray(z1)[core][d].astype(np.float32))
    return len(rr)


@functools.lru_cache(None)
def cuts(region):
    """(rows, cols, heights) of a box's saved cuts, or None."""
    p = f"{derived_dir(region)}/nhd_cuts.npz"
    if not os.path.exists(p):
        return None
    f = np.load(p)
    return f["rows"], f["cols"], f["z"]
