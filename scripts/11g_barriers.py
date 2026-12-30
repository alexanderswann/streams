"""Fish passage barriers on the map's creeks (barriers.py: the agencies' inventories, part B of the data upgrade,
2026-12-10). The fish score reads nat_c, nat_found and n_norec since 2026-12-28 (scoring.barrier_factor; the options'
measure: audit/scripts/barrier_options.py), so a build stops when this step fails.
  - the barriers within 50 m (165 ft) of a drawn reach (by its creek's name and the drainage the inventory gives it, up to
    150 m: place()), placed on it: output/context/barriers.gpkg, the map's "Fish
    barriers" layer (06_map.py; off when the map opens)
  - per reach (output/<area>/<range>/barriers_streams.csv): bd, the popup's "Fish barrier downstream" line (the first
    barrier or dam below the reach's middle, a dam also when nobody assessed it, how far down, what lies before it that
    nobody assessed; where our creeks end first, that none was found so far: line()); bd_mi the first barrier's distance (mi),
    a dam nobody assessed left out; nat_c, a complete natural barrier (a fall, a cascade, an agency's natural
    barrier) lies downstream; c_norec, the nearest complete barrier downstream has no trout record on any reach above
    it (a survey's or a record's trout, a designated trout water, stocking); n_norec, the same for the nearest
    complete natural barrier; nat_found, a trout native to the map's states was found above that barrier (a survey, a
    sighting, a DNA test, each at its own place; never a stocking list); nat_h and nh_norec, the same two with an unrated fall of 10 ft or more counted as
    complete (for the options' measure only); du, the warning below a dam that people work, whose releases can raise the
    water here (damrelease.py; no score reads it)
A barrier removed or a passage restored (the inventories' removals, the Forest Service's completed passage work) and a
breached dam are on the layer and block nothing; a passable one is on the layer and blocks nothing.
"""
import os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
from config import REGIONS, CRS, SHARED, MAP_OUT, AREA, AREA_STATES, WORKED_OUT, out_dir
import areaclip, barriers as B, damrelease, troutspecies

MI = 1609.344
HIGH_FT = 10      # an unrated fall this high counts as complete in the options' measure (FH below), not on the map
SNAP_M = 50.0
# the National Bridge Inventory's point of a crossing: within 50 m over the same creek (past that, chance neighbours: five maps,
# 2026-12-29; it calls 94 % of the bridges surveyors saw a bridge and three in four of their culverts a culvert)
BRIDGE_M, BRIDGE_NEAR_M = 50.0, 30.0
EDGE_M = 2000.0   # a creek that ends this near the map's edge leaves it there (its last link past the edge isn't drawn)
CULVERT_MAX_SQMI = 50   # 99 % of the culverts whose creek name matches the reach's drain less (14 maps, 2026-12-10)
GENERIC = {"creek", "brook", "branch", "run", "river", "stream", "kill", "prong", "canyon", "fork", "of", "the", "r", "cr",
           "ck", "br", "crk", "riv", "trib", "tributary", "to"}
ABBR = {"ef": "east", "wf": "west", "nf": "north", "sf": "south", "mf": "middle", "e": "east", "w": "west", "n": "north",
        "s": "south", "mt": "mount", "st": "saint"}


def core(name):
    """A creek name's own words: "EF Lewis R" and "East Fork Lewis River" -> "east lewis". "" for none; tributaries
    ("Trib of X", "UNT X", "UT X") -> ("", "x"): no name of their own, and not X itself."""
    x = re.sub(r"[^a-z0-9 ]", " ", str(name or "").lower()).split()
    if not x or x[0] in ("unnamed", "nan", "none", "unknown", "unt"):
        return "", " ".join(w for w in x[1:] if w not in GENERIC and w not in ("trib", "tributary", "of", "to"))
    if x[0] in ("trib", "tributary", "ut", "tr") or "tributary" in x or "trib" in x:
        return "", " ".join(ABBR.get(w, w) for w in x if w not in GENERIC and w not in ("ut", "tr"))
    return " ".join(ABBR.get(w, w) for w in x if w not in GENERIC), ""


def same(a, b):
    """Two creek names' own words the same creek: equal, one inside the other, or a spelling slip (one letter off, or
    two swapped: "Mulger"/"Mugler")."""
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    import difflib
    return len(a) >= 5 and (sorted(a) == sorted(b) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.88)


# the drainage SARP gives a barrier (from the national creek lines) against the reach's own (14 maps, 2026-12-29): 85 % of the
# crossings and 66 % of the dams on a creek of their name are within x1.5; one draining less than a fifth of the reach lies on a
# side creek (half of these are culverts, against a quarter of those that fit)
WIDE_M = 150.0
FIT, CLOSE, OFF = 1.5, 1.25, 5.0


def place(b, s, near=SNAP_M):
    """Each barrier's reach (index into s), from the drawn reaches within near: the nearest whose name is the barrier's
    creek; for a barrier with no creek name, the nearest (a culvert: the nearest draining under CULVERT_MAX_SQMI, big
    rivers get bridges); a tributary's barrier never on the creek it feeds. A reach with no name takes any barrier.
    Where the inventory gives the barrier's drainage (da_km2), a reach that drains as much (within xFIT) comes first, up to
    WIDE_M away; one of another name only when it drains the same (within xCLOSE: a creek with two names, Salt Spring Run
    and Sand Spring Run); one that drains over xOFF more never (Wild Branch's culverts lie on a side creek), nor one that
    drains over xOFF less, unless the names agree.
    -2: the barrier names its creek and only other named creeks are near (its creek isn't drawn here: a road crossing
    of a small branch beside the river); -3: an unnamed culvert with only a big river near; -4: its drainage is another
    creek's; -1: nothing near."""
    da = pd.to_numeric(b.da_km2, errors="coerce").to_numpy(float) if "da_km2" in b else np.full(len(b), np.nan)
    water = b.water if "water" in b else b.stream
    tree = shapely.STRtree(s.geometry.values)
    bi, si = tree.query(b.geometry.values, predicate="dwithin", distance=max(near, WIDE_M) if np.isfinite(da).any() else near)
    dist = shapely.distance(b.geometry.values[bi], s.geometry.values[si])
    rcore = [core(n)[0] for n in s["name"].values]
    full = (s.area_full_km2 if "area_full_km2" in s else s.area_km2).fillna(0).to_numpy(float)
    sqmi = full / 2.58999
    out = np.full(len(b), -1)
    cand = {}
    for k, j, d in zip(bi, si, dist):
        cand.setdefault(int(k), []).append((float(d), int(j)))
    for k, cs in cand.items():
        cs.sort()
        own, trib_of = core(b.stream.iat[k])
        if not own and "water" in b:
            trib_of = core(water.iat[k])[1]
        # "Unnamed tributary to" and no more: on no named creek (unless it drains as much)
        side = "water" in b and not own and bool(B.TRIB.search(str(water.iat[k] or "")))
        ratio = {j: da[k] / full[j] if da[k] > 0 and full[j] > 0 else np.nan for _, j in cs}
        within = lambda j, x: 1 / x <= ratio[j] <= x         # (False where a drainage isn't known)
        close = [j for d, j in cs if d <= near]
        if own:
            hit = [j for j in close if own == rcore[j]] + [j for j in close if own != rcore[j] and same(own, rcore[j])]
            free = [j for j in close if not rcore[j]]
            order_ = ([j for j in hit if within(j, FIT)] + [j for _, j in cs if within(j, FIT) and same(own, rcore[j])]
                      + [j for j in hit if not ratio[j] < 1 / OFF]
                      + [j for _, j in cs if within(j, FIT) and not rcore[j]] + [j for j in close if within(j, CLOSE)]
                      + [j for j in free if not (ratio[j] < 1 / OFF or ratio[j] > OFF)])
            out[k] = order_[0] if order_ else -1 if not close else -4 if hit or free else -2
            continue
        ok = lambda j: not (trib_of and same(trib_of, rcore[j])) and not (side and not trib_of and rcore[j])
        fit = [j for _, j in cs if within(j, FIT) and (ok(j) or (side and not trib_of))]
        if fit:
            out[k] = fit[0]
            continue
        if not close:
            continue
        rest = [j for j in close if ok(j)]
        some = [j for j in rest if not (ratio[j] < 1 / OFF or ratio[j] > OFF)]
        if b.kind.iat[k] == "culvert":
            small = [j for j in some if sqmi[j] <= CULVERT_MAX_SQMI]
            out[k] = small[0] if small else (-3 if some else -4 if rest else -2)
        else:
            out[k] = some[0] if some else (-4 if rest else -2)
    return out


CTX = f"{MAP_OUT}/context"
os.makedirs(CTX, exist_ok=True)

boxes = gpd.GeoSeries([shapely.box(*R["bbox"]) for R in REGIONS.values()], crs=CRS)
area_u = boxes.union_all()
W, S, E, N = gpd.GeoSeries([area_u.envelope.segmentize(1000)], crs=CRS).to_crs(4326).total_bounds
states = set(AREA_STATES) | set(WORKED_OUT.get("gnis_states", AREA_STATES))

# ---- the reaches and how they connect ----
parts = []
for r in REGIONS:
    p = f"{out_dir(r)}/streams_scored.gpkg"
    if os.path.exists(p):
        g = gpd.read_file(p, columns=["sid", "area_km2", "name", "in_lake"]).to_crs(CRS)
        q = f"{out_dir(r)}/area_streams.csv"                  # the whole drainage, past the map's edge and over dams (05c)
        g["area_full_km2"] = (g.sid.map(pd.read_csv(q, usecols=["sid", "area_full_km2"]).drop_duplicates("sid").set_index("sid").area_full_km2)
                              if os.path.exists(q) else np.nan)
        g["area_full_km2"] = g.area_full_km2.fillna(g.area_km2)
        parts.append(g)
s = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS)
s = s[s.geometry.geom_type == "LineString"].reset_index(drop=True)
down, length, order = B.network(s)
print(f"{len(s):,} reaches; {int((down >= 0).sum()):,} flow into another, {int((down < 0).sum()):,} end the network here")

# trout records per reach (11_context.py's context_streams.csv): any survey or record finding trout, a designated
# trout water, stocking
REC_COLS = ("trout_found", "brook_found", "spp_found", "trout_water", "brook_water", "trout_ev", "stock_prog")
rec = set()
for r in REGIONS:
    p = f"{out_dir(r)}/context_streams.csv"
    if os.path.exists(p):
        c = pd.read_csv(p, usecols=lambda k: k == "sid" or k in REC_COLS, dtype=str)
        has = np.zeros(len(c), bool)
        for k in REC_COLS:
            if k in c:
                v = c[k].fillna("").str.strip()
                # a sample that caught none is no trout record ("...: no trout (20 other species)"; until 2026-12-28 it
                # counted as one, so no creek a survey found empty was ever "no record above it")
                has |= (v != "") & ~v.str.lower().isin(("0", "false", "nan", "none")) & ~(
                    v.str.contains("no trout", case=False) if k == "trout_ev" else False)
        rec |= set(c.sid[has])
own_rec = s.sid.isin(rec).to_numpy(copy=True)


# where a trout was found: the finds' own places, on the reach of their creek within FIND_M (place(): a named creek's find never on another
# named creek). nat_at: per reach, how far down it its highest find of a native trout lies (0-1). A trout kept for the species line alone
# (fish_evidence: a map of fish waters, a report's word) is a record of trout (own_rec), no find
FIND_M = 300.0
NATIVE = troutspecies.native(AREA_STATES)
TROUTS = {k for g, ks in troutspecies.GROUPS if g in ("Trout", "Char") for k in ks} - {"steelhead"}
NO_PLACE = r"(?i)stock|\(coarse\)|\(square\)|not exact|\(placed by"      # stocking lists, and records whose point is no place of a fish


def finds(name):
    """The wild finds of trout or char in an evidence file of 11_context.py: stream, native (True: a trout native here, found since
    troutspecies.RECORDS_SINCE), geometry."""
    p = f"{CTX}/{name}.gpkg"
    if not os.path.exists(p):
        return gpd.GeoDataFrame(dict(stream=[], native=[], kind=[]), geometry=[], crs=CRS)
    e = gpd.read_file(p).to_crs(CRS)
    e = e[e.geometry.notna() & ~e.geometry.is_empty & ~e.kind.astype(str).str.contains(NO_PLACE)]
    e = e[e.trout.fillna(False).astype(bool)] if "trout" in e else e
    e = e[~e.lake.fillna(False).astype(bool)] if "lake" in e else e
    words = (e.species if "species" in e else e.label).fillna("").astype(str)
    sp = [troutspecies.named(w, with_kinds=True) - {"steelhead"} for w in words]
    if name != "trout_evidence":                                  # these name salmon and every other fish too
        keep = np.array([bool(x & TROUTS) for x in sp], bool)
        e, words, sp = e[keep], words[keep], [x for x in sp if x & TROUTS]
    wild = e["wild_brook"].fillna(False).astype(bool).to_numpy() if "wild_brook" in e else np.zeros(len(e), bool)
    nat = [bool(x & NATIVE) or bool(w and "brook" in NATIVE) for x, w in zip(sp, wild)]
    since = (pd.to_numeric(e.year, errors="coerce") >= troutspecies.RECORDS_SINCE).to_numpy()
    fed = (words.str.contains(r"(?i)stocked|hatchery") & ~words.str.contains(r"(?i)\bwild\b")).to_numpy()
    return gpd.GeoDataFrame(dict(stream=e.water.fillna("").to_numpy(), native=np.array(nat, bool) & since & ~fed, kind="find"),
                            geometry=e.geometry.to_numpy(), crs=CRS).reset_index(drop=True)


nat_at = np.full(len(s), np.nan)
for ev in ("trout_evidence", "salmon_evidence", "fish_evidence"):
    f = finds(ev)
    if len(f):
        at = place(f, s, FIND_M)
        own_rec[at[at >= 0]] = True
        k = (at >= 0) & f.native.to_numpy(bool) & (ev != "fish_evidence")
        np.fmin.at(nat_at, at[k], shapely.line_locate_point(s.geometry.values[at[k]], f.geometry.values[k], normalized=True))
print(f"reaches with a find of trout native here ({', '.join(sorted(NATIVE))}) at its own place: {int(np.isfinite(nat_at).sum()):,}")

# ---- the barriers ----
d, n = B.read_all((W, S, E, N), states, SHARED)
print("barrier points by layer:", n)
b = B.merge(d, CRS)
print(f"{len(d):,} points -> {len(b):,} barriers")
if len(b):
    b = b.reset_index(drop=True)
    b["reach"] = place(b, s)
    print(f"placed on a creek: {int((b.reach >= 0).sum()):,}; left off, its named creek not drawn within {SNAP_M * 3.28084:.0f} ft "
          f"(another creek is): {int((b.reach == -2).sum()):,}; a culvert by a river over {CULVERT_MAX_SQMI} sq mi: "
          f"{int((b.reach == -3).sum()):,}; it drains another creek's land: {int((b.reach == -4).sum()):,}")
    b = b[b.reach >= 0].copy()
    b = b[b.within(area_u.buffer(SNAP_M))]
    g = s.geometry.values[b.reach.values]
    b["t"] = shapely.line_locate_point(g, b.geometry.values, normalized=True)
    b["geometry"] = shapely.line_interpolate_point(g, b.t.values, normalized=True)    # on the drawn creek
    b["sid"] = s.sid.values[b.reach.values]
    # a crossing nobody assessed: a bridge or a culvert, as the National Bridge Inventory has it (its point within
    # BRIDGE_M over the same creek, or within BRIDGE_NEAR_M)
    nb = B.bridges((W, S, E, N), SHARED, CRS)
    if len(nb):
        todo = b.index[b.kind.isin(["culvert", "crossing"]) & (b.status == "unknown")]
        tree = shapely.STRtree(nb.geometry.values)
        feat, told = [core(f)[0] for f in nb.feature], {}
        ai, bj = tree.query(b.geometry.loc[todo].values, predicate="dwithin", distance=BRIDGE_M)
        for i, j in zip(ai, bj):
            k = todo[i]
            dd, on = b.geometry[k].distance(nb.geometry.iat[j]), same(feat[j], core(s["name"].values[b.reach[k]])[0])
            if on or dd <= BRIDGE_NEAR_M:
                told[k] = min(told.get(k, (9, 9e9, 0)), (0 if on else 1, dd, j))
        for k, (_, _, j) in told.items():
            y = nb.year.iat[j]
            b.loc[k, "kind"] = nb.kind.iat[j]
            b.loc[k, "note"] = "; ".join(filter(None, [b.note[k], f"a {nb.kind.iat[j]} in the National Bridge Inventory" + (f", built {y:.0f}" if y > 1700 else "")]))
        print(f"crossings nobody assessed: {len(todo):,}; the National Bridge Inventory knows {len(told):,}: "
              f"{pd.Series([nb.kind.iat[v[2]] for v in told.values()]).value_counts().to_dict() if told else {}}")
b = b.reset_index(drop=True) if len(b) else gpd.GeoDataFrame(columns=["reach", "t", "status", "fam"], geometry=[], crs=CRS)
print(f"on the map's creeks (within {SNAP_M * 3.28084:.0f} ft of one): {len(b):,}; by status",
      b.status.value_counts().to_dict() if len(b) else {}, "by kind", b.kind.value_counts().to_dict() if len(b) else {})

# trout records above each barrier: on its reach or any reach above it
rec_up = own_rec.copy()
for i in reversed(order):                    # upstream first
    if down[i] >= 0 and rec_up[i]:
        rec_up[down[i]] = True
nat_up = np.isfinite(nat_at)                 # a native trout found on the reach or above it ...
nat_in = np.zeros(len(s), bool)              # ... above it
for i in reversed(order):
    if down[i] >= 0 and nat_up[i]:
        nat_up[down[i]] = nat_in[down[i]] = True


def native_above(k):
    """Whether a trout native here was found above barrier k: on a reach above its own, or higher on its own."""
    r = int(b.reach[k])
    return bool(nat_in[r] or nat_at[r] < b.t[k])

BLOCK = {"complete", "partial", "barrier"}
on_reach = {}
for k, r in b.iterrows():
    on_reach.setdefault(int(r.reach), []).append((float(r.t), k))
for v in on_reach.values():
    v.sort()

# what nobody assessed before a barrier, counted by kind
WHAT = (("crossing", ("culvert", "crossing", "ford", "buried stream", "tide gate")), ("pond", ("dam",)), ("waterfall", tuple(B.NATURAL)),
        ("diversion", ("diversion", "fishway", "weir")))
NO = (0,) * len(WHAT)
NONE = (-1, np.inf, NO)
st, fam = (b.status.values, b.fam.values) if len(b) else (np.array([]), np.array([]))
kind = b.kind.values if len(b) else np.array([])
# HIGH, for the options' measure only (audit/scripts/barrier_options.py): a complete natural barrier, or a fall no agency
# rated that is 10 ft high or more (most eastern falls carry a height and no rating; a trout jumps 2-3 ft)
hi_nat = (fam == "natural") & ((st == "complete") | ((st == "unknown") &
          (pd.to_numeric(b.height_ft, errors="coerce").fillna(0).values >= HIGH_FT))) if len(b) else np.array([], bool)
# SHOWN, the popup's line: a barrier, or a dam nobody assessed (a pond's outline alone is no dam: counted as a pond)
block = np.isin(st, list(BLOCK))
shown = block | ((st == "unknown") & (kind == "dam") & ~b.estimated.fillna(False).astype(bool).values) if len(b) else block
unk = [tuple(int(st[k] == "unknown" and not shown[k] and kind[k] in ks) for _, ks in WHAT) for k in range(len(st))]
plus = lambda a, b_: tuple(x + y for x, y in zip(a, b_))


def first_on(i, t0, of):
    """The first barrier of a kind on reach i below t0 (0-1): (barrier, metres below t0) or None, and the unassessed before it."""
    n = NO
    for t, k in on_reach.get(i, []):
        if t <= t0 and t0 > 0:
            continue
        if of[k]:
            return (k, (t - t0) * length[i]), n
        n = plus(n, unk[k])
    return None, n


class First:
    """The first barrier of a kind (of: which barriers) below any place on the creeks, by dynamic programming downstream first.
    down: the reach each one flows into; at: where on it (barriers.joins())."""
    def __init__(self, of, down, order, at=None):
        self.of, self.down, self.at = of, down, np.zeros(len(down)) if at is None else at
        self.F = [NONE] * len(down)
        for i in order:
            self.F[i] = self.below(i, 0.0)

    def below(self, i, t0):
        """-> (barrier or -1, metres down, what nobody assessed before it) from the place t0 (0-1) on reach i."""
        hit, n = first_on(i, t0, self.of)
        if hit:
            return (*hit, n)
        j, L = self.down[i], (1 - t0) * length[i]
        if j < 0:
            return NONE[0], NONE[1], n
        k, dd, m = self.below(j, self.at[i]) if self.at[i] > 0 else self.F[j]
        return k, dd + L, plus(n, m)


# the score's terms go by the creeks that flow into another one's start, as when they were measured (2026-12-28); the popup's
# line also by those that join one on its side
FC, FN, FH = (First(of, down, order) for of in (st == "complete", (st == "complete") & (fam == "natural"), hi_nat))
into, at = B.joins(s, down)
order2 = B.downstream_first(into)
FA, FD = (First(of, into, order2, at) for of in (block, shown))
print(f"creeks that join another on its side: {int(((into >= 0) & (down < 0)).sum()):,}")

# where a reach's water leaves our creeks: at the map's edge, or before it (the sea, a sink, a creek not drawn on)
last = shapely.get_point(s.geometry.values, -1)
kept = areaclip.outline(CRS)
at_edge = shapely.distance(last, (area_u if kept is None else area_u.intersection(kept)).boundary) <= EDGE_M
for i in order2:
    if into[i] >= 0:
        at_edge[i] = at_edge[into[i]]

STATUS = {"complete": "complete barrier", "partial": "partial barrier", "barrier": "barrier, how bad is not known", "unknown": "passage not assessed"}
KINDS = {"fall": "waterfall", "passage work": "barrier", "crossing": "road crossing"}


def far(m):
    return f"{m / MI:.1f} mi" if m >= 0.1 * MI else f"{max(10, round(m * 3.28084, -1)):.0f} ft"


def label(k):
    """A barrier in the popup's line: "15 ft dam (Rockdale), passage not assessed", "Holliday Lake Dam (48 ft), ..."."""
    r = b.loc[k]
    h = f"{r.height_ft:.0f} ft" if pd.notna(r.height_ft) and r.height_ft >= 1 else ""
    nm, what = r["name"] if isinstance(r["name"], str) else "", KINDS.get(r.kind, r.kind)
    how = STATUS[r.status]
    if "barrier" in what:                                    # "natural barrier, complete"
        how = how.replace("barrier, ", "").replace(" barrier", "")
    if nm and re.search(rf"(?i)\b({r.kind}|{what})s?\b", nm):                  # the name says what it is
        return f"{nm}{f' ({h})' if h else ''}, {how}"
    return f"{h} {what}{f' ({nm})' if nm else ''}, {how}".strip()


def line(i):
    """The popup's "Fish barrier downstream": the first barrier or dam, how far down, what nobody assessed before it; past a dam
    nobody assessed also the first barrier; none, where our creeks end before one."""
    k, dd, n = FD.below(i, 0.5)
    n = " and ".join(f"{c} {w}{'s' if c > 1 else ''}" for (w, _), c in zip(WHAT, n) if c)
    if k < 0:
        t = "none found before the edge of this map" if at_edge[i] else "none found downstream on this map"
        return t + (f" ({n} not assessed)" if n else "")
    t = label(k)
    t = f"{t[0].upper()}{t[1:]}, {far(dd)} down" + (f" (past {n} not assessed)" if n else "")
    ka, da_, _ = FA.below(i, 0.5)
    return t if ka in (k, -1) else f"{t}; {STATUS[st[ka]].split(',')[0]} {far(da_)} down"


# a dam upstream that people work (damrelease.py)
du = damrelease.lines(B.layer("nid_high", (W, S, E, N), SHARED).to_crs(CRS), s, into, at)
has = np.array([t is not None for t in du])
print(f"reaches below a dam whose releases can raise the water: {int(has.sum()):,} ({length[has].sum() / MI:,.0f} mi): "
      + ("; ".join(sorted({re.sub(r"^.*?\(|\).*$", "", t) for t in du if t})) or "none"))
rows = []
for i in range(len(s)):
    k, dd, _ = FA.below(i, 0.5)
    kc, kn, kh = (F.below(i, 0.5)[0] for F in (FC, FN, FH))
    rows.append(dict(sid=s.sid[i], bd=line(i), bd_mi=round(dd / MI, 2) if k >= 0 else None,
                     nat_c=int(kn >= 0), nat_found=int(kn >= 0 and native_above(kn)), c_norec=int(kc >= 0 and not rec_up[int(b.reach[kc])]),
                     n_norec=int(kn >= 0 and not rec_up[int(b.reach[kn])]),
                     nat_h=int(kh >= 0), nh_norec=int(kh >= 0 and not rec_up[int(b.reach[kh])]), du=du[i]))
out = pd.DataFrame(rows)
region_of = s.sid.str.split(":").str[0]
for r in REGIONS:
    o = out[region_of.values == r]
    o.to_csv(f"{out_dir(r)}/barriers_streams.csv", index=False)
_dam = out.bd.str.contains("passage not assessed")
print(f"reaches with a barrier downstream: {out.bd_mi.notna().sum():,} of {len(out):,}, with a dam nobody assessed first {int(_dam.sum()):,}, with "
      f"none before our creeks end {int(out.bd.str.startswith('none').sum()):,}; above a complete natural barrier: "
      f"{int(out.nat_c.sum()):,}, with a native trout found above it {int(out.nat_found.sum()):,}; above a complete barrier with no trout record above it: {int(out.c_norec.sum()):,} (natural: {int(out.n_norec.sum()):,}); with unrated falls of {HIGH_FT} ft or more: above one "
      f"{int(out.nat_h.sum()):,}, with no trout record above it {int(out.nh_norec.sum()):,}")

# the layer (06_map.py): every barrier on the map's creeks
if len(b):
    b["trout_above"] = rec_up[b.reach.values]
    b.drop(columns=["reach"]).to_crs(4326).to_file(f"{CTX}/barriers.gpkg.tmp.gpkg", driver="GPKG")
    os.replace(f"{CTX}/barriers.gpkg.tmp.gpkg", f"{CTX}/barriers.gpkg")
elif os.path.exists(f"{CTX}/barriers.gpkg"):
    os.remove(f"{CTX}/barriers.gpkg")
