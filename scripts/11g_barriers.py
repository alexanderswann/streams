"""Fish passage barriers on the map's creeks (barriers.py: the agencies' inventories, part B of the data upgrade,
2026-12-10). The fish score reads nat_c, nat_found and n_norec since 2026-12-28 (scoring.barrier_factor; the options'
measure: audit/scripts/barrier_options.py), so a build stops when this step fails.
  - the barriers within 50 m (165 ft) of a drawn reach, placed on it: output/context/barriers.gpkg, the map's "Fish
    barriers" layer (06_map.py; off when the map opens)
  - per reach (output/<area>/<range>/barriers_streams.csv): bd, the popup's "Fish barrier downstream" line (the nearest
    barrier below the reach's middle, how far down, and how many crossings not assessed lie
    before it); bd_mi its distance (mi); nat_c, a complete natural barrier (a fall, a cascade, an agency's natural
    barrier) lies downstream; c_norec, the nearest complete barrier downstream has no trout record on any reach above
    it (a survey's or a record's trout, a designated trout water, stocking); n_norec, the same for the nearest
    complete natural barrier; nat_found, a trout native to the map's states was found above that barrier (a survey, a
    sighting, a DNA test, each at its own place; never a stocking list); nat_h and nh_norec, the same two with an unrated fall of 10 ft or more counted as
    complete (for the options' measure only)
A barrier removed or a passage restored (the inventories' removals, the Forest Service's completed passage work) and a
breached dam are on the layer and block nothing; a passable one is on the layer and blocks nothing.
"""
import os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
from config import REGIONS, CRS, SHARED, MAP_OUT, AREA, AREA_STATES, WORKED_OUT, out_dir
import barriers as B, troutspecies

MI = 1609.344
HIGH_FT = 10      # an unrated fall this high counts as complete in the options' measure (FH below), not on the map
SNAP_M = 50.0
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


def place(b, s, near=SNAP_M):
    """Each barrier's reach (index into s), from the drawn reaches within near: the nearest whose name is the barrier's
    creek; for a barrier with no creek name, the nearest (a culvert: the nearest draining under CULVERT_MAX_SQMI, big
    rivers get bridges); a tributary's barrier never on the creek it feeds. -2: the barrier names its creek and only
    other named creeks are near (its creek isn't drawn here: a road crossing of a small branch beside the river);
    -3: an unnamed culvert with only a big river near; -1: nothing near. A reach with no name takes any barrier."""
    tree = shapely.STRtree(s.geometry.values)
    bi, si = tree.query(b.geometry.values, predicate="dwithin", distance=near)
    dist = shapely.distance(b.geometry.values[bi], s.geometry.values[si])
    rcore = [core(n)[0] for n in s["name"].values]
    sqmi = s.area_km2.fillna(0).values / 2.58999
    out = np.full(len(b), -1)
    cand = {}
    for k, j, d in zip(bi, si, dist):
        cand.setdefault(int(k), []).append((float(d), int(j)))
    for k, cs in cand.items():
        cs.sort()
        own, trib_of = core(b.stream.iat[k])
        culvert = b.kind.iat[k] == "culvert"
        if own:
            hit = [j for d, j in cs if own == rcore[j]] + [j for d, j in cs if own != rcore[j] and same(own, rcore[j])]
            free = [j for d, j in cs if not rcore[j]]
            out[k] = hit[0] if hit else free[0] if free else -2
            continue
        ok = [j for d, j in cs if not (trib_of and same(trib_of, rcore[j]))]
        if culvert:
            small = [j for j in ok if sqmi[j] <= CULVERT_MAX_SQMI]
            out[k] = small[0] if small else (-3 if ok else -2)
        else:
            out[k] = ok[0] if ok else -2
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
        parts.append(gpd.read_file(p, columns=["sid", "area_km2", "name"]).to_crs(CRS))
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
          f"{int((b.reach == -3).sum()):,}")
    b = b[b.reach >= 0].copy()
    b = b[b.within(area_u.buffer(SNAP_M))]
    g = s.geometry.values[b.reach.values]
    b["t"] = shapely.line_locate_point(g, b.geometry.values, normalized=True)
    b["geometry"] = shapely.line_interpolate_point(g, b.t.values, normalized=True)    # on the drawn creek
    b["sid"] = s.sid.values[b.reach.values]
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

# F*: the first barrier of a kind at or below a reach's upper end -> (barrier, metres down, crossings not assessed
# before it), by dynamic programming downstream first
NONE = (-1, np.inf, 0)
FA, FC, FN, FH = [NONE] * len(s), [NONE] * len(s), [NONE] * len(s), [NONE] * len(s)
st, fam = (b.status.values, b.fam.values) if len(b) else (np.array([]), np.array([]))
# FH, for the options' measure only (audit/scripts/barrier_options.py): a complete natural barrier, or a fall no agency
# rated that is 10 ft high or more (most eastern falls carry a height and no rating; a trout jumps 2-3 ft)
hi_nat = (fam == "natural") & ((st == "complete") | ((st == "unknown") &
          (pd.to_numeric(b.height_ft, errors="coerce").fillna(0).values >= HIGH_FT))) if len(b) else np.array([], bool)
for i in order:
    below = (FA[down[i]], FC[down[i]], FN[down[i]], FH[down[i]]) if down[i] >= 0 else (NONE, NONE, NONE, NONE)
    L = length[i]
    fa, fc, fn_, fh = (list((j, dd + L, u)) for j, dd, u in below)
    unk = 0
    a_, c_, n_, h_ = None, None, None, None
    for t, k in on_reach.get(i, []):
        if a_ is None and st[k] in BLOCK:
            a_ = (k, t * L, unk)
        if st[k] == "unknown" and a_ is None:
            unk += 1
        if c_ is None and st[k] == "complete":
            c_ = (k, t * L, 0)
        if n_ is None and st[k] == "complete" and fam[k] == "natural":
            n_ = (k, t * L, 0)
        if h_ is None and hi_nat[k]:
            h_ = (k, t * L, 0)
    FA[i] = a_ or (fa[0], fa[1], fa[2] + unk)
    FC[i] = c_ or tuple(fc)
    FN[i] = n_ or tuple(fn_)
    FH[i] = h_ or tuple(fh)


def from_middle(i, F, count_unknown=False):
    """The first barrier below reach i's middle: on the reach's lower half, else F of the reach below."""
    L, unk = length[i], 0
    for t, k in on_reach.get(i, []):
        if t <= 0.5:
            continue
        if F is FA and st[k] == "unknown":
            unk += 1
            continue
        if (F is FA and st[k] in BLOCK) or (F is FC and st[k] == "complete") or \
           (F is FN and st[k] == "complete" and fam[k] == "natural") or (F is FH and hi_nat[k]):
            return k, (t - 0.5) * L, unk
    if down[i] < 0:
        return -1, np.inf, unk
    j, dd, u = F[down[i]]
    return j, dd + 0.5 * L, u + unk


STATUS = {"complete": "complete barrier", "partial": "partial barrier", "barrier": "barrier, how bad is not known", "breached": "breached", "unknown": "passage not assessed",
          "passable": "passable", "removed": "removed or passage restored", "planned": "passage work planned"}


def label(k):
    r = b.loc[k]
    what = str(r.kind).capitalize()
    h = f", {r.height_ft:.0f} ft" if pd.notna(r.height_ft) and r.height_ft >= 1 else ""
    nm = f" ({r['name']})" if isinstance(r["name"], str) and r["name"] else ""
    srcs = " · ".join(B.LABEL.get(x, x).split(" (")[0] for x in str(r.src).split(" · "))
    return f"{what}{h}, {STATUS.get(r.status, r.status)}{nm}; {srcs}"


rows = []
for i in range(len(s)):
    k, dd, unk = from_middle(i, FA)
    kc, dc, _ = from_middle(i, FC)
    kn, _, _ = from_middle(i, FN)
    kh, _, _ = from_middle(i, FH)
    bd = None
    if k >= 0:
        far = f"{dd / MI:.1f} mi" if dd >= 0.1 * MI else f"{max(10, round(dd * 3.28084, -1)):.0f} ft"
        bd = f"{label(k)}: {far} down" + (f" (past {unk} crossing{'s' if unk > 1 else ''} not assessed)" if unk else "")
    rows.append(dict(sid=s.sid[i], bd=bd, bd_mi=round(dd / MI, 2) if k >= 0 else None,
                     nat_c=int(kn >= 0), nat_found=int(kn >= 0 and native_above(kn)), c_norec=int(kc >= 0 and not rec_up[int(b.reach[kc])]),
                     n_norec=int(kn >= 0 and not rec_up[int(b.reach[kn])]),
                     nat_h=int(kh >= 0), nh_norec=int(kh >= 0 and not rec_up[int(b.reach[kh])])))
out = pd.DataFrame(rows)
region_of = s.sid.str.split(":").str[0]
for r in REGIONS:
    o = out[region_of.values == r]
    o.to_csv(f"{out_dir(r)}/barriers_streams.csv", index=False)
print(f"reaches with a barrier downstream: {out.bd.notna().sum():,} of {len(out):,}; above a complete natural barrier: "
      f"{int(out.nat_c.sum()):,}, with a native trout found above it {int(out.nat_found.sum()):,}; above a complete barrier with no trout record above it: {int(out.c_norec.sum()):,} (natural: {int(out.n_norec.sum()):,}); with unrated falls of {HIGH_FT} ft or more: above one "
      f"{int(out.nat_h.sum()):,}, with no trout record above it {int(out.nh_norec.sum()):,}")

# the layer (06_map.py): every barrier on the map's creeks
if len(b):
    b["trout_above"] = rec_up[b.reach.values]
    b.drop(columns=["reach"]).to_crs(4326).to_file(f"{CTX}/barriers.gpkg.tmp.gpkg", driver="GPKG")
    os.replace(f"{CTX}/barriers.gpkg.tmp.gpkg", f"{CTX}/barriers.gpkg")
elif os.path.exists(f"{CTX}/barriers.gpkg"):
    os.remove(f"{CTX}/barriers.gpkg")
