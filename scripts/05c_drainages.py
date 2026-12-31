"""Drainage basins for the map. Every DEM cell is traced down the D8 flow directions to where it leaves the study area
(or ends in a sink such as a dam), so each stream reach gets the drainage it belongs to. Drainages big enough get a
name and are split into their major forks; the rest are grouped as minor front-range drainages. Creeks that flow in
from a neighbouring box bring their drainage area with them (crossbox.py), so the trunk and forks are picked as if
the boxes were one map; 06_map.py then joins the basins an edge cuts to the drainage they continue into.

A pond's or small reservoir's basin too small for a name of its own joins the drainage its outflow runs into
(crossbox.dam_links), so ponds don't leave holes in the drainages around them.

Writes output/<region>/drainages.gpkg (fork polygons with drainage + fork names, plus the unnamed basins that drain
off an edge, for 06_map.py to join; in the area's own CRS, so two boxes' outlines meet exactly on the edge they
share) and output/<region>/stream_drainage.csv (sid -> drainage, fork). Run after 05_score.py, with REGION set."""
import os, re, numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from rasterio import features
from config import *
from crossbox import graph, jump, exit_points, inflows, dam_links, shared_edges, owns, D8
import areaclip, drainnames

MAJOR_KM2 = 25   # outlet basins at least this big are named drainages
FORK_KM2 = 35    # a tributary this big joining a drainage's trunk becomes its own fork...
SPLIT_KM2 = 120  # ...in drainages at least this big
# A tributary of PROMOTE_KM2 that flows straight into a big river is a drainage of its own, with its own colour and
# forks, and the big river keeps what is left: the Hoback, Gros Ventre and Greys beside the Snake (which would
# otherwise be one 7,000 km2 drainage, everything in Jackson Hole a shade of it), Sespe Creek beside the Santa
# Clara, the Mad and Dog rivers beside the Winooski, the Maury beside the James. "Big" is the river's whole size,
# PROMOTE_INTO_KM2 where it leaves the map (followed down the NHDPlus network past this box). A tributary that is
# itself that big sheds its own tributaries the same way; below that size its forks stay forks (Granite Creek in
# the Hoback, 1,450 km2). Areas count what comes in from other boxes, from outside them and over dams.
PROMOTE_KM2 = 100
PROMOTE_INTO_KM2 = 2000
# Sea-level water ends a creek's drainage: ground at or below SEA_M is the sea or a tidal river (05_score.py drops
# links on it by the same test). The DEM stores that water as flat 0 m, and the D8 directions run on across it, so a
# path that reached it went on to wherever the flat drains. On a coast that is the box edge just offshore, one place
# per creek. On the tidal Delaware it was one cell on the box edge for every creek between Philadelphia and Chester,
# and Ridley Creek and the lower Crum came out as forks of Darby Creek. A path now ends at the creek's mouth, the
# last cell above the tide; the sea cells belong to no drainage. Inland boxes have none.
# On the Malibu coast the same flats had joined neighbouring canyons ("Topanga Creek" was 186 km2 with Santa Monica
# Creek as its fork; Topanga's own basin is 51). A creek that reaches the sea is a whole basin, not the cut-off end of
# a bigger one, so it is a named drainage from SEA_MAJOR_KM2 (Zuma, Solstice, Latigo canyons; Stoney Creek on the
# Delaware) instead of MAJOR_KM2.
SEA_M = 0.5
SEA_MAJOR_KM2 = 5
# canals and flood-control channels catch DEM flow on the valley floor; never name a drainage after them
ARTIFICIAL = re.compile(r"aqueduct|canal|ditch|diversion|drain\b|conduit|spreading|feeder", re.I)
# Errata of NHD names, each keyed by the ground it lies on, never a map or box name (2026-12-03): a lon/lat box (west,
# south, east, north) around where it was found; a box of any map that overlaps it takes it (the user kept them as
# errata, 2026-12-02: "Keep as errata"). Until 2026-12-03 they were keyed by the box they were found in.
# drainages whose lower reaches have no NHD name, so the trunk rule lands on a tributary
NAME_FIX = {((-118.95, 34.0, -118.45, 34.17), "Garapito Creek"): "Topanga Creek",
            # the basin above Pyramid Lake: Gorman Creek comes in beside the dam and took the vote from Piru Creek
            ((-118.9, 34.39, -118.47, 34.86), "Gorman Creek"): "Piru Creek",
            # the Santa Clara River valley stretch of the Piru box; a short wash near the outlet won the name vote
            ((-118.9, 34.39, -118.47, 34.86), "Real Wash"): "Santa Clara River",
            # Cuddy Creek runs into Castac Lake at Lebec, which spills to Grapevine Creek: one drainage, as before
            # the boxes were routed together (then the box edge cut Cuddy Creek off above the lake)
            ((-118.9, 34.39, -118.47, 34.86), "Cuddy Creek"): "Grapevine Creek",
            # the Toccoa is the Ocoee once it is over the Tennessee line, where NHD's name won the vote in the box
            # that holds its last few kilometres; it is the Toccoa to anyone fishing it in Georgia
            ((-84.98, 34.41, -84.34, 35.02), "Ocoee River"): "Toccoa River",
            # the Little Tennessee's arm of Fontana Lake in the Smokies' le_conte box: the lake's centreline carries no
            # river name there, so the one named creek in the basin, Fishtrap Branch, won the vote, and 06_map.py
            # passed the name up the Little Tennessee, Alarka, Burningtown and Tellico creeks across the box edges
            ((-83.64, 35.41, -83.22, 35.87), "Fishtrap Branch"): "Little Tennessee River",
            # the box reaches the desert floor, where the creek is mapped as a wash
            ((-118.47, 34.13, -117.54, 34.52), "Big Rock Wash"): "Big Rock Creek",
            # Bouquet Canyon's stretch through the box's north-west corner, on its way from the Sierra Pelona to the
            # Santa Clara; its channel has no NHD name, so the tributary Texas Canyon won the vote
            ((-118.47, 34.13, -117.54, 34.52), "Texas Canyon"): "Bouquet Canyon"}
# forks NHD names oddly: the East Fork is just "San Gabriel River"; the Mojave trunk here is Deep Creek's canyon
FORK_FIX = {
            # (the East Fork San Gabriel was a fork named after Iron Fork and then Prairie Fork, and renamed here; since the
            # trunk follows NHDPlus's main path, 2026-11-20, the East Fork is the San Gabriel's trunk, as NHD names it)
            # lower Bouquet Canyon (with Haskell Canyon), from where it enters the Piru box to the Santa Clara at
            # Saugus; its channel has no NHD name. Joins the stretch upstream in the San Gabriel box (NAME_FIX)
            ((-118.9, 34.39, -118.47, 34.86), "Santa Clara River", "Santa Clara River, unnamed fork"): "Bouquet Canyon",
            ((-117.54, 34.05, -116.65, 34.37), "Mojave River", "Mojave River"): "Deep Creek",
            # the Little Tennessee's own stretch through Fontana Lake in the le_conte box (NAME_FIX above)
            ((-83.64, 35.41, -83.22, 35.87), "Little Tennessee River", "Fishtrap Branch"): "Little Tennessee River",
            ((-117.54, 34.05, -116.65, 34.37), "Mojave River", "Deep Creek"): "Upper Deep Creek"}
def _here():
    """This box (REGION) in lon/lat, for the errata above."""
    import shapely, geopandas as gpd
    return gpd.GeoSeries([shapely.box(*REGIONS[REGION]["bbox"])], crs=CRS).to_crs(4326).iloc[0]


_HERE = None


def fixed(table, *key):
    """The erratum of `table` (NAME_FIX or FORK_FIX) for key (a name, or a drainage and a fork) whose ground overlaps
    this box, else the key's last part."""
    global _HERE
    import shapely
    if _HERE is None:
        _HERE = _here()
    for k, v in table.items():
        w, s, e, n_ = k[0]          # a box shrunk by about a mile, so a neighbouring box that only shares its edge
        if k[1:] == key and _HERE.intersection(shapely.box(w + .02, s + .02, e - .02, n_ - .02)).area > 0:   # doesn't take it
            return v
    return key[-1]


def tidy(n):
    """'San Antonio Creek Channel' -> 'San Antonio Creek', 'Lytle Creek Wash' -> 'Lytle Creek'."""
    return re.sub(r"((?:Creek|River)) (?:Channel|Wash)$", r"\1", n) if n else n

with rasterio.open(f"{DERIVED}/flowdir.tif") as src:
    fdir, T = src.read(1), src.transform
with rasterio.open(f"{DERIVED}/area_km2.tif") as src:
    a = src.read(1).ravel()
H, W = fdir.shape
N = H * W
# Since 2026-11-22 a lake taken to NHD's outlet passes its water on there (03b_stitch.py, step d): area_km2.tif counts the
# water behind it, and held_km2.tif says how much of each cell's area came through such an outlet (band 1) and through
# one of a pond NHDPlus has no line for (band 2). The drainages still end at those outlets, as they did when each was
# a pit: here the outlets are pits again (lake_outlets.json, "wet") and `a` is the area without the water behind them;
# a lake basin with no name of its own joins the drainage below by the cell its water goes on from (below, `links`).
held_all = held_pond = np.zeros(N, np.float32)
if os.path.exists(f"{DERIVED}/held_km2.tif"):
    with rasterio.open(f"{DERIVED}/held_km2.tif") as src:
        held_all, held_pond = src.read(1).ravel(), src.read(2).ravel()
a = a - held_all
lake_tops = {}                                  # outlet cell -> the first cell of its way out (flat indices)
lake_ponds = set()                              # ... of them the ponds NHDPlus has no line for
_lo = f"{SHARED_DERIVED}/lake_outlets.json"
if os.path.exists(_lo):
    import json as _json
    _j = _json.load(open(_lo))
    _open = {(int(q[0]), int(q[1])) for q in _j.get("wet", {}).get(REGION, [])}
    _pond = {(int(q[0]), int(q[1])) for q in _j.get("wet", {}).get(REGION, []) if len(q) > 2 and q[2]}
    for pr_, pc_, tr_, tc_ in _j.get("tops", {}).get(REGION, []):
        if (int(pr_), int(pc_)) in _open:
            lake_tops[int(pr_) * W + int(pc_)] = int(tr_) * W + int(tc_)
            if (int(pr_), int(pc_)) in _pond:
                lake_ponds.add(int(pr_) * W + int(pc_))
    if lake_tops:
        fdir = fdir.copy()
        fdir.flat[np.fromiter(lake_tops.keys(), np.int64, len(lake_tops))] = 254
idx = np.arange(N, dtype=np.int32)
nxt, outlet = graph(fdir)   # downstream neighbour and outlet of every cell (flat index)
with rasterio.open(f"{RAW}/dem_10m.tif") as src:
    z_ = src.read(1)
    sea = ((z_ <= SEA_M) & (z_ > -1000)).ravel()          # (-9999 is nodata)
del z_
# A lake whose water leaves the map through its own surface (03b_stitch.py writes them: Lake Champlain off central
# Vermont's west edge, Tellico Lake off the Smokies' north edge) is the water the creeks that reach it run into, as the
# sea is: their paths end at their mouths, and its water belongs to no drainage (it had been painted in strips of the
# creeks around it, each creek's path running on across it to the map's edge).
p_off = f"{DERIVED}/lakes_off_map.gpkg"
if os.path.exists(p_off):
    off_ = gpd.read_file(p_off).to_crs(CRS)
    lake_ = features.rasterize(((g, 1) for g in off_.geometry), out_shape=(H, W), transform=T, fill=0,
                               dtype="uint8").ravel() > 0
    print(f"lakes whose water leaves the map, read like the sea: {', '.join(off_.gnis_name.fillna('unnamed'))} "
          f"({lake_.sum() * RES * RES / 1e6:.1f} km2 of water in this box)")
    sea |= lake_
    del lake_
mouth = np.zeros(N, bool)
if sea.any():                                             # SEA_M above: paths end at the creek's mouth
    mouth = ~sea & sea[nxt]
    nxt = np.where(sea | mouth, idx, nxt).astype(np.int32)
    outlet = jump(nxt)
    print(f"sea-level water: {sea.sum() * RES * RES / 1e6:.1f} km2; {int(mouth.sum())} cells run into it, where their paths now end")
# each basin's size: its cells in this box, or what the area raster has at its outlet where that is more (boxes
# routed together by 03b_stitch.py: the raster counts the cells upstream in the other boxes too)
basin_km2 = pd.Series(np.bincount(outlet, minlength=N)[np.unique(outlet)] * RES * RES / 1e6, index=np.unique(outlet))
basin_km2 = np.maximum(basin_km2, a[basin_km2.index.values].astype(float))

def along(entries, through=None):
    """Drainage area that reaches each cell from elsewhere: every entry's area, added all the way down its D8 path;
    on past the outlets in `through` (lakes that pass their water on, which are pits here for the drainages)."""
    ex = np.zeros(N, np.float32)
    through = through or {}
    for row, col, km2, *_ in entries:
        i = row * W + col
        for _ in range(N):
            ex[i] += km2
            if nxt[i] == i:
                if i in through:
                    i = through[i]
                    continue
                break
            i = nxt[i]
    return ex

# Water from neighbouring boxes: this box's hydrology starts a creek that crosses in from the next box with no area,
# so add the area it brings all the way down its path. Without it the Santa Clara River entered the Piru & Castaic
# box with none, Piru Creek won the trunk and the river's own valley was labelled as a fork. Drainages still end at
# dams, so this leaves out water that came over one.
inflow = inflows(REGION)
extra_edge = along(inflow)
for row, col, km2, *_ in inflow:
    basin_km2.loc[int(outlet[row * W + col])] += km2
a += extra_edge
# The same plus the area above any reservoir upstream, carried past its dam: the routing ends every path in a big
# flat lake, so the creek below a dam started again near nothing. For the reaches' areas (area_streams.csv) only.
extra_full = along(inflows(REGION, through_dams=True), lake_tops)
# The forks, the promoted tributaries and the drainage names are picked on the area carried past dams but not past the
# ponds NHDPlus has no flowline for (crossbox carries those since 2026-11-20, for the reaches' areas): with them, near-equal
# arms tipped the other way and the trunk left the named river (the Soquee, 414 km2, over the upper Chattahoochee,
# 402, which came out as a fork named "Chickamauga Creek"). Which arm a drainage's trunk follows is decided by names
# another day; until then the drainages and forks stay as they were.
extra_lab = along(inflows(REGION, through_dams=True, ponds=False), {o_: t_ for o_, t_ in lake_tops.items() if o_ not in lake_ponds})
if inflow:
    print(f"inflow from neighbouring boxes: {len(inflow)} creeks, {sum(e[2] for e in inflow):.0f} km2")
basin_km2 = basin_km2[~sea[basin_km2.index.values]]       # a sea cell is no basin (the area raster runs on across it)
major = basin_km2[(basin_km2 >= MAJOR_KM2) | (mouth[basin_km2.index.values] & (basin_km2 >= SEA_MAJOR_KM2))]

# ---- forks ----
# A branch ends where it is the smaller arm at a confluence (the downstream cell gets more area from elsewhere).
# Branch mouths with >= FORK_KM2, inside drainages >= SPLIT_KM2, are fork candidates; a cell's fork is the outermost
# candidate on its way down (the one that joins the trunk), so nested forks stay with their parent fork.
# The arms are compared on the full drainage, with the water from above dams: below a dam the river's own count
# starts again (drainages end at dams), and on that count the Chattahoochee below Buford Dam was the smaller arm at
# its first side creek.
a_full = a - extra_edge + extra_lab + (held_all - held_pond)    # (the water through lakes' outlets, not ponds')
ends = (a_full[nxt] - a_full) > a_full
big_basins = major.index[major >= SPLIT_KM2].values
cand = np.flatnonzero(ends & (a_full >= FORK_KM2) & np.isin(outlet, big_basins))


def main_path_trunk(cand):
    """The fork candidates with the trunk following NHDPlus's main path. At a confluence the bigger arm continued the
    trunk; NHDPlus V2 records which arm the river below continues (its level path, set from the names and the size),
    and where the smaller arm is the one the river's path follows, that arm continues and the bigger one is the fork.
    By drainage the Soquee (414 km2) is the Chattahoochee's bigger arm where they meet (402), so with the drainage
    carried past ponds (2026-11-20) the upper Chattahoochee came out as a fork named after a creek in it; the same
    rule had named the upper Conasauga "Jigger Creek", the upper Chestatee "Dicks Creek" and upper Piru Creek "Mutau
    Creek". Each arm, and the river below, is matched to NHDPlus 300 m from the confluence (along its biggest arm
    upstream, down the river below), by distance and drainage. A confluence keeps the bigger arm where any of the
    three doesn't match; where the arms' lines don't both run into the line below within a few lines, or NHDPlus's
    own junction of the two branches isn't between the points; or where the detailed NHD lines name the river's arm
    something else (NHDPlus runs the Moosup River up a 50 km2 arm the detailed lines call Quanduck Brook). Measured
    2026-11-20: 33 confluences on 11 maps; reaches whose label is their own name 484 -> 1,122."""
    from flowlib import FLOW as FLOW_, match_points as match_, level_paths
    if not len(cand):
        return cand
    paths_ = level_paths().drop_duplicates("comid").set_index("comid")
    if not len(paths_):
        return cand
    lp = paths_.levelpathi
    v2_ = gpd.read_file(f"{FLOW_}/nhdplus_v2.gpkg").to_crs(CRS)        # all columns: match_points leaves out side arms
    gnis = v2_.drop_duplicates("comid").set_index("comid").gnis_name
    # the reaches' own names (05_score.py, from the detailed NHD lines) on their line cells: a vertex is the top-left
    # corner of its cell, every vertex but the last (the confluence cell) on its reach
    st_ = gpd.read_file(f"{OUT}/streams_scored.gpkg")[["name", "geometry"]].to_crs(CRS)
    lc_, li_ = [], []
    for i_, g_ in enumerate(st_.geometry.values):
        xy_ = np.asarray(g_.coords if g_.geom_type == "LineString" else max(g_.geoms, key=lambda q: q.length).coords)[:, :2]
        cc_, rr_ = ~T * (xy_[:, 0], xy_[:, 1])
        k_ = np.clip(np.rint(rr_).astype(int), 0, H - 1) * W + np.clip(np.rint(cc_).astype(int), 0, W - 1)
        lc_.append(k_[:-1])
        li_.append(np.full(len(k_) - 1, i_))
    lc_, li_ = np.concatenate(lc_)[::-1], np.concatenate(li_)[::-1]
    ucell_, first__ = np.unique(lc_, return_index=True)
    uname_ = st_.name.values[li_[first__]]

    def reach_name(cell):
        k_ = np.searchsorted(ucell_, cell)
        return uname_[k_] if k_ < len(ucell_) and ucell_[k_] == cell and isinstance(uname_[k_], str) else None

    def ups(cell):
        r0, c0 = divmod(int(cell), W)
        return [(r0 + dr) * W + c0 + dc for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                if (dr or dc) and 0 <= r0 + dr < H and 0 <= c0 + dc < W and nxt[(r0 + dr) * W + c0 + dc] == cell]

    def up(cell, k=30):
        for _ in range(k):
            u = ups(cell)
            if not u:
                break
            cell = max(u, key=lambda q: a_full[q])
        return cell

    def down(cell, k=30):
        for _ in range(k):
            if nxt[cell] == cell:
                break
            cell = int(nxt[cell])
        return cell

    trip, up_s = [], {}
    for s_ in cand:
        c_ = int(nxt[s_])
        arms = [q for q in ups(c_) if q != s_]
        if not arms:
            continue
        b_ = max(arms, key=lambda q: a_full[q])
        trip.append((int(s_), b_, up(int(s_)), up(b_), down(c_)))
        up_s[int(s_)] = trip[-1][2]
    if not trip:
        return cand
    cells_ = np.array([t[k] for t in trip for k in (2, 3, 4)])
    xs, ys = T * (cells_ % W + 0.5, cells_ // W + 0.5)
    com = match_(gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=CRS), a_full[cells_], v2_, max_dist=150, lo=0.5, hi=2.0).values
    lev = np.array([lp.get(int(c), np.nan) if np.isfinite(c) else np.nan for c in com]).reshape(-1, 3)
    com = com.reshape(-1, 3)
    # the arms' lines must be NHDPlus's arms of this confluence: each runs into the line matched below it within a few
    # lines on NHDPlus's own network, and the two arms are different lines (a point up one arm can match the other
    # arm's line where they run close: at the San Gorgonio and Smith Creek a Smith Creek point took the river's line)
    seq = paths_
    by_seq = seq.reset_index().set_index("hydroseq")

    def flows_into(c_from, c_to, k=8):
        if c_from not in seq.index or c_to not in seq.index:
            return False
        h, target = seq.hydroseq[c_from], seq.hydroseq[c_to]
        for _ in range(k):
            if h == target:
                return True
            if h not in by_seq.index:
                return False
            h = by_seq.dnhydroseq[h]
        return h == target
    def join_point(c_from, lp_to, k=40):
        """hydroseq of the first line on level path lp_to down from line c_from, or None."""
        if c_from not in seq.index:
            return None
        h = seq.hydroseq[c_from]
        for _ in range(k):
            if h not in by_seq.index:
                return None
            row = by_seq.loc[h]
            if row.levelpathi == lp_to:
                return h
            h = row.dnhydroseq
        return None

    swap, swaps = {}, []
    for (s_, b_, *_), (l_s, l_b, l_c), (c_s, c_b, c_c) in zip(trip, lev, com):
        if not np.isfinite([l_s, l_b, l_c, c_s, c_b, c_c]).all() or c_s == c_b:
            continue
        if not (flows_into(int(c_s), int(c_c)) and flows_into(int(c_b), int(c_c))):
            continue
        # and NHDPlus's own junction of the two branches lies where ours does: between the point up the river's arm and
        # the point below (hydroseq falls downstream). On a big river every tributary within a few lines flows into
        # the line below; one joining above the river arm's point isn't this confluence's other arm (the Moosup
        # River above Quanduck Brook took Roaring Brook's place that way)
        j_ = join_point(int(c_b), l_c)
        if j_ is None or not (seq.hydroseq[int(c_c)] <= j_ < seq.hydroseq[int(c_s)]):
            continue
        # and the detailed NHD agrees: the reach up the river's arm carries NHDPlus's name for that arm. Where the two
        # disagree on which arm is the river (the Moosup River: NHDPlus follows a 50 km2 arm, the detailed lines name
        # the bigger arm Moosup), the bigger arm stays the trunk
        nm_, gn_ = reach_name(int(up_s[s_])), gnis.get(int(c_s))
        if isinstance(nm_, str) and nm_ != gn_:          # the detailed lines name this arm something else
            continue
        if l_s == l_c and l_b != l_c:
            swap[s_] = b_
            swaps.append((round(float(a_full[s_]), 1), round(float(a_full[b_]), 1)))
    if swaps:
        print(f"trunk follows NHDPlus's main path where the bigger arm is a tributary: {len(swaps)} confluences "
              f"(river arm / bigger arm km2: {', '.join(f'{a}/{b}' for a, b in swaps[:10])})")
    return np.unique(np.array([swap.get(int(s_), int(s_)) for s_ in cand], dtype=cand.dtype))


cand = main_path_trunk(cand)
stop = np.zeros(N, bool)
stop[cand] = True
stop |= nxt == idx
first = jump(np.where(stop, idx, nxt).astype(np.int32))      # first candidate (or outlet) downstream of each cell
chain = {}                                                     # candidate -> the candidates below it, down to the outlet
for s in cand:
    m, ch = int(s), [int(s)]
    while True:
        p = int(first[nxt[m]])
        if p == outlet[m]:
            break
        ch.append(p)
        m = p
    chain[int(s)] = ch
# each basin's river where it leaves the map: its own total here, or more if NHDPlus has it growing downstream
from flowlib import FLOW, match_points
river = {}
if len(cand):
    v2 = gpd.read_file(f"{FLOW}/nhdplus_v2.gpkg", columns=["comid", "hydroseq", "dnhydroseq", "totdasqkm", "ftype"]).to_crs(CRS)
    by_seq = v2.drop_duplicates("hydroseq").set_index("hydroseq")
    outs = [int(o) for o in np.unique(outlet[cand]) if a_full[o] >= 300]
    xs, ys = T * (np.array(outs) % W + 0.5, np.array(outs) // W + 0.5)
    com = match_points(gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=CRS), [a_full[o] for o in outs], v2, max_dist=300, lo=0.5, hi=2.0)
    by_com = v2.drop_duplicates("comid").set_index("comid")
    for o, c_ in zip(outs, com.values):
        tot = float(a_full[o])
        if pd.notna(c_):
            row = by_com.loc[int(c_)]
            for _ in range(5000):                               # down its own course: stop where it joins a bigger
                tot = max(tot, float(row.totdasqkm))            # river (the drainage more than doubles), which is
                if row.dnhydroseq not in by_seq.index:          # that river's size, not this one's
                    break
                below = by_seq.loc[row.dnhydroseq]
                if float(below.totdasqkm) > 2 * max(float(row.totdasqkm), 1.0):
                    break
                row = below
        river[o] = tot
promoted = set()
for s in sorted(chain, key=lambda v: len(chain[v])):            # outer tributaries first, so a parent is settled
    ch = chain[s]
    if len(ch) > 1 and ch[1] not in promoted:                   # inside a fork: it joins that fork, not a river
        continue
    whole = a_full[ch[1]] if len(ch) > 1 else river.get(int(outlet[s]), float(a_full[outlet[s]]))
    if a_full[s] >= PROMOTE_KM2 and whole >= PROMOTE_INTO_KM2:
        promoted.add(s)


def assign(promoted):
    """(unit, root) per cell: root = the drainage it belongs to (the first promoted tributary mouth on its way down,
    else its outlet); unit = its fork (the outermost fork mouth below it that is still inside that drainage), or
    the root itself on the drainage's trunk."""
    lut_unit, lut_root = idx.copy(), idx.copy()
    for s_, ch in chain.items():
        j = next((k_ for k_, c_ in enumerate(ch) if c_ in promoted), None)
        if j is None:
            lut_unit[s_], lut_root[s_] = ch[-1], outlet[s_]
        else:
            lut_unit[s_], lut_root[s_] = (ch[j - 1] if j > 0 else ch[0]), ch[j]
    return lut_unit[first], lut_root[first]


unit, root = assign(promoted)
del stop

# ---- stream reaches -> unit, by the biggest-area cell within 2 cells of each reach's middle vertex ----
streams = gpd.read_file(f"{OUT}/streams_scored.gpkg").to_crs(CRS)
A2 = a.reshape(H, W)
def reach_cell(g):
    xy = np.asarray(g.coords if g.geom_type == "LineString" else max(g.geoms, key=lambda p: p.length).coords)
    c, r = ~T * tuple(xy[len(xy) // 2])
    r, c = int(np.clip(r, 0, H - 1)), int(np.clip(c, 0, W - 1))
    r0, c0 = max(r - 2, 0), max(c - 2, 0)
    win = A2[r0:r + 3, c0:c + 3]
    i, j = np.unravel_index(np.argmax(win), win.shape)
    return (r0 + i) * W + c0 + j
cells = np.array([reach_cell(g) for g in streams.geometry])
streams["outlet"], streams["unit"], streams["root"] = outlet[cells], unit[cells], root[cells]

# each reach's own channel cell, where 05_score.py measured its area: the link's second-to-last vertex, a cell corner (snapped back to
# the 10 m grid after the lat/lon trip)
if {"own_x", "own_y"} <= set(streams.columns):     # 05_score.py's own point (a piece cut at a shore may end off the grid)
    end = streams[["own_x", "own_y"]].to_numpy(float)
else:
    end = np.array([g.coords[-2] if len(g.coords) >= 2 else g.coords[0] for g in streams.geometry])
cc, rr = ~T * tuple(np.round(end / RES).T * RES)
own = np.clip(np.rint(rr).astype(int), 0, H - 1) * W + np.clip(np.rint(cc).astype(int), 0, W - 1)
streams["own_full"] = a_full[own]
streams["own_card"] = np.maximum(a_full, a + extra_full + held_all)[own]    # (with what comes over dams: the drainage the cards give)

def candidates(sub, share=0.5):
    """Names for a drainage/fork, best first: natural named reaches near its bottom (>= share of the biggest named
    area), most channel length first; then every other name by its biggest area. Length-weighting at the bottom
    avoids a side creek whose last reach straddles the confluence and so carries the trunk's area."""
    named = sub[sub["name"].notna() & ~sub["name"].fillna("").str.contains(ARTIFICIAL)]
    if "low_channel" in named:          # not a line 03b laid lower along NHD's lines: the names read as without them
        named = named[pd.to_numeric(named.low_channel, errors="coerce").fillna(0) == 0]
    if not len(named):
        return []
    low = named[named.area_km2 >= share * named.area_km2.max()]
    first = list(low.groupby("name").len_m.sum().sort_values(ascending=False).index)
    rest = [n for n in named.groupby("name").area_km2.max().sort_values(ascending=False).index if n not in first]
    return first + rest

def natural(sub):
    """The reaches' names a drainage may take, None for the others: no built channel's, nor a line's 03b laid lower along NHD's lines."""
    ok = sub["name"].notna() & ~sub["name"].fillna("").str.contains(ARTIFICIAL)
    if "low_channel" in sub:
        ok &= pd.to_numeric(sub.low_channel, errors="coerce").fillna(0) == 0
    return [tidy(n) if o_ else None for n, o_ in zip(sub["name"], ok)]


def at_outlets(roots):
    """{root: the name of NHDPlus's line where the drainage ends} (drainnames.nhdplus_names), without built channels."""
    if not len(roots):
        return {}
    v2_ = gpd.read_file(f"{FLOW}/nhdplus_v2.gpkg").to_crs(CRS)
    xs_, ys_ = T * (np.array(roots) % W + 0.5, np.array(roots) // W + 0.5)
    names_ = drainnames.nhdplus_names(gpd.GeoSeries(gpd.points_from_xy(xs_, ys_), crs=CRS), [float(a_full[r_]) for r_ in roots], v2_)
    return {int(r_): tidy(n) for r_, n in zip(roots, names_) if n and not ARTIFICIAL.search(n)}


outlet_name = at_outlets([int(o) for o in major.index] + sorted(int(s_) for s_ in promoted))
renamed = {}                                    # the drainages the outlet's line names otherwise than their biggest feeder would


def name_roots():
    """{root: name} for the outlets of major basins and the promoted tributaries: the creek it drains, read on the line at its
    outlet (drainnames.py), else the name of its biggest feeder. A promoted tributary needs a name of its own, different from
    the river it joins (unless it is that river's own upper course); one without (-> None) goes back to being a fork."""
    dn = {}
    below = {s_: next((c_ for c_ in chain[s_][1:] if c_ in promoted), int(outlet[s_])) for s_ in promoted}     # what each one joins
    def named(r_, taken=(), parent=None):
        sub = streams[streams.root == r_]
        old = [fixed(NAME_FIX, tidy(n)) for n in candidates(sub, 0.8)]
        old = next((n for n in old if n and n not in taken), None)
        q = sub[sub.unit == r_]
        if "low_channel" in q:
            q = q[pd.to_numeric(q.low_channel, errors="coerce").fillna(0) == 0]
        by_name = sub.assign(n_=natural(sub), m_=sub.length).dropna(subset=["n_"]).groupby("n_").agg(km2=("own_card", "max"), m=("m_", "sum"))
        rows = drainnames.stem(q.geometry.values, natural(q), q.own_full.values, by_name.m.to_dict())
        feeder = (old, *by_name.loc[old]) if old in by_name.index else None
        whole = float(a_full[r_])
        # (a basin of which the map draws no reach near the outlet and no named creek at all stays unnamed, as before)
        own_ = whole - sum(float(a_full[s_]) for s_, b_ in below.items() if b_ == int(r_))
        n = drainnames.pick(rows, whole, outlet_name.get(int(r_)), taken, parent, feeder, own_) if old or rows and rows[0][2] >= drainnames.WHOLE * whole else None
        n = fixed(NAME_FIX, n) if n else old
        if n != old:
            renamed[int(r_)] = (old, n)
        return n
    for o in major.index:
        dn[int(o)] = named(int(o))
    for s_ in sorted(promoted, key=lambda v: -a_full[v]):           # bigger rivers pick first
        parent = below[s_]
        taken = {dn.get(parent)} | {dn.get(q) for q in promoted if q != s_ and q in dn}
        dn[s_] = named(s_, taken - {None}, dn.get(parent))
    return dn


dname = name_roots()
nameless = {s_ for s_ in promoted if not dname.get(s_)}
if nameless:                                                    # back to forks of the river they join
    promoted -= nameless
    unit, root = assign(promoted)
    streams["unit"], streams["root"] = unit[cells], root[cells]
    renamed.clear()
    dname = name_roots()
del first
if renamed:
    print("drainages named by the line at their outlet, not by a feeder (or a name they had none of):",
          "; ".join(f"{b_} (was {a_}, {a_full[r_]:.0f} km2)" for r_, (a_, b_) in sorted(renamed.items(), key=lambda q: -a_full[q[0]])))
if promoted:
    print(f"tributaries of {PROMOTE_KM2}+ km2 of a river of {PROMOTE_INTO_KM2}+ km2, drainages of their own:",
          ", ".join(f"{dname[s_]} {a_full[s_]:.0f}" for s_ in sorted(promoted, key=lambda v: -a_full[v])))
# basins split by a dam / sink share a name; unnamed ones fall in with the minor drainages
streams["drainage"] = [dname.get(int(o)) or MINOR for o in streams.root]
uname = {}
for o, sub in streams[streams.drainage != MINOR].groupby("root"):
    used = {dname[int(o)]}
    uname[int(o)] = dname[int(o)]
    forks = sub[sub.unit != o]
    for u in forks.groupby("unit").size().sort_values(ascending=False).index:   # bigger forks pick first
        nm = next((tidy(n) for n in candidates(forks[forks.unit == u]) if tidy(n) not in used), None)
        nm = nm or f"{dname[int(o)]}, unnamed fork"
        used.add(nm)
        uname[int(u)] = nm
uname = {u: fixed(FORK_FIX, dname[int(root[u])], n) for u, n in uname.items()}
# ---- ponds and small reservoirs ----
# Flow paths end in every lake that holds level water (03_hydrology.py), so the basin above a pond is cut off from
# the creek below its dam. One big enough keeps a name of its own (above); the rest were left unnamed, which drew
# as white holes in the drainage around them and left their creeks grey: 19 % of north-east Connecticut's reaches.
# Such a basin joins the drainage and fork its outflow runs into, at the cell below the dam (crossbox.dam_links,
# from the NHDPlus flowline leaving the lake); pond below pond is followed down. Where the outflow runs into an
# unnamed basin that leaves the box, it joins that one, for 06_map.py to carry into the next box. Lakes with no
# outflow stay as they were. Done after the forks are named, so no fork's name changes.
links = {o_: r_ * W + c_ for o_, (r_, c_) in dam_links(REGION).items()}
links.update(lake_tops)
named_root = {o_ for o_, n in dname.items() if n}

def pond_links(have):
    """{dead end: cell below the dam} for the nameless lake basins crossbox has no link for: NHDPlus (1:100,000)
    doesn't have the brooks most small ponds sit on. The detailed NHD flowlines of this box do: a stream line that
    starts in the lake and ends outside it is its outflow (they are drawn downstream), followed up to 3 km to the
    first cell whose D8 path doesn't lead back into the lake, as crossbox does. A lake no stream leaves stays
    closed. Pipelines, tunnels, canals and ditches don't count. For the drainage names only: the areas and flows
    still take crossbox's links."""
    from flowlib import still_water
    uo_ = basin_km2.index.values.astype(np.int64)
    orow, ocol = np.divmod(uo_, W)
    sink = ((orow > 0) & (orow < H - 1) & (ocol > 0) & (ocol < W - 1) & ~np.isin(fdir[orow, ocol], list(D8))
            & ~np.isin(uo_, list(have)) & ~np.isin(uo_, list(named_root)))
    lakes = still_water(HU4, (XMIN, YMIN, XMAX, YMAX))
    if not sink.any() or not len(lakes):
        return {}
    xs, ys = T * (ocol[sink] + 0.5, orow[sink] + 0.5)
    hit = gpd.sjoin_nearest(gpd.GeoDataFrame({"o": uo_[sink]}, geometry=gpd.points_from_xy(xs, ys), crs=CRS),
                            gpd.GeoDataFrame({"km2": lakes.area}, geometry=lakes.geometry, crs=CRS),
                            max_distance=400, distance_col="dist")
    hit = hit.sort_values(["dist", "km2"], ascending=[True, False]).drop_duplicates("o")
    fl = gpd.read_file(f"{RAW}/nhd_flowlines.gpkg").to_crs(CRS)
    fl = fl[fl.ftype.isin([460, 558, 334]) & fl.geometry.notna()]
    lines = []
    for g in shapely.line_merge(fl.geometry.force_2d().values):
        lines += [q for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and q.length > 1]
    tree_l = shapely.STRtree(lines)
    begins = {}
    for i, g in enumerate(lines):
        begins.setdefault((round(g.coords[0][0]), round(g.coords[0][1])), []).append(i)
    out = {}
    for li, grp in hit.groupby("index_right"):
        lake = lakes.geometry.iloc[li].buffer(30)
        dead = {int(v) for v in grp.o}
        entry = None
        for i in tree_l.query(lake, predicate="intersects"):
            g = lines[i]
            if not lake.contains(shapely.Point(g.coords[0])) or lake.contains(shapely.Point(g.coords[-1])):
                continue
            length, seen = 0.0, set()
            while g is not None and length < 3000 and entry is None:
                for d in np.arange(0, g.length, 25.0):
                    pt = g.interpolate(d)
                    if lake.contains(pt):
                        continue
                    c_, r_ = ~T * (pt.x, pt.y)
                    r_, c_ = int(np.floor(r_)), int(np.floor(c_))
                    if not (0 <= r_ < H and 0 <= c_ < W):
                        length = 1e9                                # the brook leaves the box first: leave it closed
                        break
                    if int(outlet[r_ * W + c_]) not in dead:
                        entry = r_ * W + c_
                        break
                length += g.length
                nx = [j for j in begins.get((round(g.coords[-1][0]), round(g.coords[-1][1])), []) if j not in seen]
                g = lines[nx[0]] if nx else None
                seen.update(nx[:1])
            if entry is not None:
                break
        if entry is not None:
            out.update({o_: entry for o_ in dead})
    return out

more = pond_links(set(links))
links.update(more)
def joined(o_, seen=()):
    """(root, unit, outlet) of where the water of the nameless lake basin with dead end o_ goes on, or None."""
    e = links.get(o_)
    if e is None or o_ in seen:
        return None
    r_, o2 = int(root[e]), int(outlet[e])
    if r_ in named_root:
        return r_, int(unit[e]), o2
    return joined(o2, (*seen, o_)) or ((o2, o2, o2) if o2 not in seen and o2 != o_ else None)
join = {o_: j for o_ in links if o_ not in named_root for j in [joined(o_)] if j}
eff = outlet                                    # the outlet each cell's water finally leaves the box by
if join:
    src = np.array(sorted(join), dtype=outlet.dtype)
    jr, ju, jo = (np.array([join[int(o_)][k_] for o_ in src], dtype=outlet.dtype) for k_ in range(3))
    pos = np.minimum(np.searchsorted(src, outlet), len(src) - 1)
    hit = src[pos] == outlet
    root, unit, eff = np.where(hit, jr[pos], root), np.where(hit, ju[pos], unit), np.where(hit, jo[pos], outlet)
    del pos, hit
    was_minor = (streams.drainage == MINOR).sum()
    streams["unit"], streams["root"] = unit[cells], root[cells]
    streams["drainage"] = [dname.get(int(o_)) or MINOR for o_ in streams.root]
    print(f"lake basins joined to the drainage below their dam: {len(join)}, {sum(o_ in more for o_ in join)} of them "
          f"by the detailed stream lines ({was_minor - (streams.drainage == MINOR).sum()} reaches named by it)")
streams["fork"] = [uname.get(int(u), d) for u, d in zip(streams.unit, streams.drainage)]
streams.loc[streams.drainage == MINOR, "fork"] = MINOR
# Where each reach's basin leaves the study area: the centre of the first cell outside the box, if it drains off an
# edge (sinks such as dams and lakes have none). 06_map.py uses it to join basins cut by a box edge to the
# drainage they continue into in the neighbouring range.
o = streams.outlet.values.astype(np.int64)
o_eff = eff[cells].astype(np.int64)
streams["out_x"], streams["out_y"] = exit_points(fdir, T, o_eff)
# a promoted tributary joins its river inside the box: it doesn't leave the box as a basin of its own, so 06_map.py
# must not rename it with the river's basin when that is joined to the next range
inside = streams.root.values != o_eff
streams.loc[inside, ["out_x", "out_y"]] = np.nan
streams["basin_km2"] = basin_km2.reindex(o).values.round(2)

# Each reach's drainage area with the water that reaches it from neighbouring boxes (edge: 05b_flow.py scales the
# modelled flow with it) and also over dams (full: the fish score's creek size), added where 05_score.py measured
# area_km2 (`own`, above).
same = np.isclose((a - extra_edge)[own], streams.area_km2, atol=0.02).mean()
streams["area_edge_km2"] = (streams.area_km2 + extra_edge[own]).round(2)
# (full: also the water behind lakes' outlets, which 05_score.py's area_km2 leaves out as it always did)
streams["area_full_km2"] = (streams.area_km2 + extra_full[own] + held_all[own]).round(2)
# The same for the reaches 05_score.py left out as buried (buried_reaches.gpkg; buried_areas.csv by their row there):
# 05b_flow.py reads them back for the way down and the segment each matches, and the bare-channel test joins creeks
# through them (06_map.py), with the drainage they had while drawn.
_bp = f"{OUT}/buried_reaches.gpkg"
if os.path.exists(_bp):
    _b = gpd.read_file(_bp).to_crs(CRS)
    _e = (_b[["own_x", "own_y"]].to_numpy(float) if {"own_x", "own_y"} <= set(_b.columns)
          else np.array([g_.coords[-2] if len(g_.coords) >= 2 else g_.coords[0] for g_ in _b.geometry]))
    _c, _r = ~T * tuple(np.round(_e / RES).T * RES)
    _o = np.clip(np.rint(_r).astype(int), 0, H - 1) * W + np.clip(np.rint(_c).astype(int), 0, W - 1)
    pd.DataFrame({"row": _b["row"].to_numpy(int), "area_edge_km2": (_b.area_km2 + extra_edge[_o]).round(2),
                  "area_full_km2": (_b.area_km2 + extra_full[_o] + held_all[_o]).round(2)}).to_csv(
        f"{OUT}/buried_areas.csv", index=False)
elif os.path.exists(f"{OUT}/buried_areas.csv"):
    os.remove(f"{OUT}/buried_areas.csv")
# Stream order where water comes in that the routing doesn't see (a river from outside the map, a lake whose water
# crossbox.py still carries past its dam): the order counted on the routing starts again at 1 there, and the river drew
# as a thread until its side creeks built it back up, and dropped off the map of all areas (order 4 and up): the Maury
# from Rockbridge Baths to Lexington. Where that water is over half a reach's drainage (and over 5 km2), its order is
# at least the usual one in this box for its full drainage: the orders' median areas come from the reaches that get no
# such water, and the steps between orders sit halfway. Since 2026-11-22 lakes pass their water on at their outlets
# (03b_stitch.py) and the order runs on through them; this was done in 06_map.py before, for dams too (5,970 reaches of
# the 12 maps then, 3,214 for water from outside).
# Each reach's own order is read on its own channel cell, where its area is (`own`): read on the cell with the most water
# within 20 m of its middle, as until 2026-11-23, a creek's last piece at a river and a side channel took the river's
# order (in the Adirondacks south-east 11 pieces of about 1.5 sq mi beside the Hudson were order 6, and then the medians
# below made every river of 100 sq mi or more order 7: 520 lines; audit finding 14).
with rasterio.open(f"{DERIVED}/strahler.tif") as src:
    streams["strahler"] = src.read(1).ravel()[own]
# ... but a creek's reach that runs on through a junction only a lake's second outlet makes (05_score.py) keeps the
# order it has above it: the second outlet's line, laid as a stream by 03b_stitch.py, carries no water of its own
if "order_cap" in streams:
    _cap, _st = pd.to_numeric(streams.order_cap, errors="coerce").to_numpy(float), streams.strahler.to_numpy(float)
    streams["strahler"] = np.where(np.isfinite(_cap), np.minimum(_st, _cap), _st).astype(int)
routed = streams.area_km2.to_numpy(float) + held_all[own]          # what the routing itself counts here
full_ = streams.area_full_km2.to_numpy(float)
carried = (full_ > 2 * routed) & (full_ - routed > 5)
strahler0 = streams.strahler.to_numpy(int).clip(1, 7)
# (the orders' sizes from the network they are counted on: not the creeks 03b_stitch.py starts lower along NHD's named
# and year-round lines, order 1 under its channel start)
_low = streams.low_channel.fillna(0).to_numpy(bool) if "low_channel" in streams else np.zeros(len(streams), bool)
_ref = ~carried & ~_low
med = pd.DataFrame({"o": strahler0[_ref], "f": full_[_ref]}).groupby("o").f.agg(["median", "size"])
med = med[med["size"] >= 5]["median"]
# an order whose median lies below an order beneath it (a few odd reaches) says nothing of its size: the fit fills it
med = med[med.values >= np.maximum.accumulate(med.values)]
if len(med) >= 3:
    ks = np.arange(1, 8)
    fit = np.polyfit(med.index.values, np.log(med.values.clip(0.01)), 1)       # about 4.5 times per order
    logm = np.array([np.log(max(med[k_], 0.01)) if k_ in med.index else np.polyval(fit, k_) for k_ in ks])
    logm = np.maximum.accumulate(logm)
    steps = (logm[:-1] + logm[1:]) / 2
    est = 1 + np.searchsorted(steps, np.log(full_.clip(0.01)))
    # ... and where the count started again though the routing didn't: a path out of water that carries no stream line
    # (a lake read like the sea), three orders or more under the usual one for what the routing has there (La Chute
    # between Lake George and Lake Champlain, 677 km2, read order 1)
    broken = strahler0 <= np.searchsorted(steps, np.log(np.maximum(routed, 0.01))) - 2
    new_o = np.where(carried | broken, np.maximum(strahler0, est), strahler0).clip(1, 7)
    print(f"stream order raised for {(new_o > strahler0).sum()} reaches that get water the routing doesn't see "
          f"({int((broken & ~carried & (new_o > strahler0)).sum())} where the count started again below water read like the sea) "
          f"(median km2 by order: {', '.join(f'{k_}: {np.exp(v_):.3g}' for k_, v_ in zip(ks, logm))})")
    streams["strahler"] = new_o.astype(int)
streams[["sid", "drainage", "fork", "strahler", "out_x", "out_y", "basin_km2"]].to_csv(f"{OUT}/stream_drainage.csv",
                                                                                     index=False)

streams[["sid", "area_edge_km2", "area_full_km2"]].to_csv(f"{OUT}/area_streams.csv", index=False)
print(f"reach areas: {same:.1%} sampled on 05_score's cell; {(streams.area_edge_km2 > streams.area_km2).sum()} reaches get "
      f"water from other boxes, {(streams.area_full_km2 > streams.area_km2).sum()} counting dams too")

# ---- polygons per fork / trunk (50 m cells) for named drainages, plus the unnamed basins that drain off a box
# edge: 06_map.py joins those to the drainage they continue into in the neighbouring box (upper San Francisquito
# Canyon -> Santa Clara River) and drops the rest ----
k = 5
small = unit.reshape(H, W)[::k, ::k].astype(np.int32)
uo = basin_km2.index.values
ex_x, ex_y = exit_points(fdir, T, uo)
exit_of = {int(o): (x, y) for o, x, y in zip(uo, ex_x, ex_y)}
# Unnamed basins that leave the box: off an edge shared with another box, every one, however small (below 0.5 km2
# they used to be dropped, and each left a notch or a pocket along the line where two boxes meet); off the outer
# boundary only those of 0.5 km2, as before.
seam = shapely.union_all([g for (a_, b_), g in shared_edges(list(REGIONS)).items() if a_ == REGION])
with np.errstate(invalid="ignore"):
    on_seam = np.zeros(len(uo), bool) if seam.is_empty else \
        shapely.distance(shapely.points(np.nan_to_num(ex_x, nan=-1e9), np.nan_to_num(ex_y, nan=-1e9)), seam) <= 60
edge_minor = uo[~np.isnan(ex_x) & ((basin_km2.values >= 0.5) | on_seam) & ~np.isin(uo, list(named_root))]
keep = np.isin(root.reshape(H, W)[::k, ::k], list(named_root) + edge_minor.tolist())
# Where a later box overlaps this one, that box draws the drainages there (crossbox.owns): each box drew its own over
# the San Gabriel and Santa Monica boxes' overlap until 2026-11-25
_jj, _ii = np.meshgrid((np.arange(keep.shape[1]) + 0.5) * k, (np.arange(keep.shape[0]) + 0.5) * k)
keep &= owns(REGION, *(T * (_jj, _ii)))
del _jj, _ii
rows = []
for g, v in features.shapes(small, mask=keep, transform=T * rasterio.Affine.scale(k)):
    rows.append(dict(unit=int(v), geometry=shapely.geometry.shape(g)))
poly = gpd.GeoDataFrame(rows, crs=CRS).dissolve("unit").reset_index()
poly["outlet"] = outlet[poly.unit.values]
poly["root"] = root[poly.unit.values]
poly["drainage"] = [dname.get(int(o)) or MINOR for o in poly.root]
poly["fork"] = [uname.get(int(u), d) for u, d in zip(poly.unit, poly.drainage)]
# dam-split basins of one river merge; an unnamed basin keeps its own outline, keyed by where it leaves the box
poly["out_x"] = [exit_of[int(o)][0] if d == MINOR else np.nan for o, d in zip(poly.outlet, poly.drainage)]
poly["out_y"] = [exit_of[int(o)][1] if d == MINOR else np.nan for o, d in zip(poly.outlet, poly.drainage)]
poly["exit"] = ["" if np.isnan(x) else f"{x:.0f},{y:.0f}" for x, y in zip(poly.out_x, poly.out_y)]
# does it leave over an edge shared with another box? By where its outlet leaves, not by how near the outline comes:
# a creek that only clips this box drains a thin finger of it, and at 50 m cells the finger's outline can stop short
# of the edge it leaves by
seam_out = set(uo[on_seam].tolist())
poly["over_seam"] = [int(o) in seam_out for o in poly.outlet]
poly = poly.dissolve(["drainage", "fork", "exit"], aggfunc={"over_seam": "max", "out_x": "first", "out_y": "first"}).reset_index()
poly["region"] = LABEL
poly["area_km2"] = (poly.area / 1e6).round(1)
# slivers go, except along an edge shared with another box, where 06_map.py joins them to what is across it
at_seam = np.zeros(len(poly), bool) if seam.is_empty else shapely.distance(poly.geometry.values, seam) <= 60
poly = poly[(poly.area_km2 >= np.where(poly.drainage == MINOR, 0.5, 2)) | at_seam | poly.over_seam.astype(bool)].reset_index(drop=True)
# Simplify the fork polygons together as one coverage, so neighbours keep exactly shared edges (simplifying each on
# its own left gaps and overlaps between forks, which the maps drew as little triangles along the divides). The
# polygons are first rebuilt from their noded boundaries: built cell by cell, one polygon's edge can run straight
# past a point where its neighbours have a vertex (where three forks meet), which the coverage tools reject.
# 60 m also smooths most of the 50 m raster stair-steps.
geoms = shapely.make_valid(poly.geometry.values)
faces = np.asarray(shapely.get_parts(shapely.polygonize(shapely.get_parts(
    shapely.node(shapely.union_all(shapely.boundary(geoms)))))))
inp, owner = shapely.STRtree(geoms).query(shapely.point_on_surface(faces), predicate="within")
faces, owner = faces[inp], owner
simp = gpd.GeoDataFrame({"i": owner}, geometry=shapely.coverage_simplify(faces, 60), crs=CRS).dissolve("i")
poly.loc[simp.index, "geometry"] = simp.geometry.values
# an area that stops at a state line: drainages end at it (areaclip.py; central Vermont's at the New York line)
poly = areaclip.cut(poly).reset_index(drop=True)
poly[["region", "drainage", "fork", "area_km2", "out_x", "out_y", "geometry"]].to_file(f"{OUT}/drainages.gpkg")

print(f"{len(basin_km2)} outlets, {len(major)} >= {MAJOR_KM2} km2; {(poly.drainage == MINOR).sum()} unnamed basins "
      f"drain off an edge ({poly[poly.drainage == MINOR].area_km2.sum():.0f} km2)")
print(poly[poly.drainage != MINOR].groupby(["drainage", "fork"]).area_km2.sum().to_string())
print(streams.groupby("drainage").size().sort_values().to_string())
