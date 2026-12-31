"""How far a species record speaks along a river (the user, 2026-12-02: "we dont want to give a river credit for fish it
does not have but we also do not want to take away when fish actually do exist but the evidence is thin").

A record (a survey, a stocking, a sighting) names species at a point. It is "recorded
here" on the reach it lies on, and "reported nearby" on the connected water whose habitat stays like the record's own:
  - the reach network: the drawn reaches run downstream from their first point to their last, so a reach's water goes on
    into the reach that starts where it ends (network());
  - upstream, the record stops at a barrier (a dam, or a fall of FALL_M or more: barriers()) and where the drainage falls
    below 1/SIZE_BAND of the record's own: headwaters above a falls or many times smaller don't inherit it (brook trout
    excepted, which hold the headwaters: HEADWATER_SPP);
  - downstream, it stops where the drainage passes SIZE_BAND x the record's own, where the summer water temperature
    (scoring.py's water_aug) leaves the record's by more than TEMP_C, and at a dam;
  - both ways it stops at a lake and after MAX_KM along the water.
Nothing beyond that: a species no record names is never shown (the user's rule of 2026-11-25), and no record is no
evidence of absence. The limits were measured, not guessed: audit/scripts/spread_check.py holds out a share of the
agencies' survey sites, spreads from the rest, and counts the species claimed where the held-out survey found none
(precision) and the ones it found that the spread covered (recall).

Display only: the species filter and the popups. Nothing here changes a score."""
import re
import numpy as np, pandas as pd, geopandas as gpd, shapely
import finds
from collections import defaultdict, deque

# The limits, measured with audit/scripts/spread_check.py on 781 held-out survey sites (CT DEEP's electrofishing samples
# and TWRA's surveys on the NE CT, Smokies and western NC maps, 2026-12-02; precision = 1 - species claimed where the
# held-out survey looked and found none, recall = species it found that the rule gave the site):
#   the record's own reach only               precision 0.49, recall 0.26
#   the old rule (same-named creek, 5 km)      0.459, 0.559
#   these limits                               0.468, 0.576  (better on both; with HEADWATER_SPP 0.482, 0.617)
#   size band 3x / 8x (10 km)                  0.472, 0.550 / 0.463, 0.615;  25 km instead of 10: 0.460, 0.584
#   falls stopping at 1.5 / 3 / 6 / 10 m       0.468, 0.574 / 0.468, 0.574 / 0.468, 0.576 / 0.466, 0.579
#   a temperature margin of 1, 2, 3 C or none: the same to the third decimal within 10 km (a guard, not a lever)
# Precision stays near 0.5 under every rule, the record's own reach too: one electrofishing pass that misses a species
# is weak evidence it is gone, which is why no record is ever read as absence here.
SIZE_BAND = 5.0       # a record speaks for water from 1/SIZE_BAND to SIZE_BAND x its own drainage
TEMP_C = 2.0          # ... whose summer water temperature is within TEMP_C (3.6 F) of its own
FALL_M = 6.0          # a fall this high (20 ft) or higher stops it going up (a dam always)
MAX_KM = 10.0         # and never farther than this (6.2 mi) along the water
HEADWATER_SPP = {"brook"}   # species whose records go up into the headwaters with no size limit (dams, falls, lakes and
                            # MAX_KM still stop them): brook trout hold the small headwaters above the streams they are
                            # sampled in. Measured: brook trout with no upstream limit, precision 0.55 -> 0.57 and recall
                            # 0.51 -> 0.60 on the NE CT samples (0.61 -> 0.65, 0.55 -> 0.65 in the Smokies); brown and
                            # rainbow trout lost precision (0.50 -> 0.42, 0.60 -> 0.50), so they keep SIZE_BAND going up.
                            # All three together: precision 0.482, recall 0.617 (the old rule's 0.467, 0.550)
BARRIER_NEAR_M = 30   # a dam or fall within this of a reach is on it
NAMED_M = 1500        # a survey or stocking site farther than its kind's ANCHOR_M from the drawn lines: the nearest reach
                      # of the water it names within this
ANCHOR_M = {"iNaturalist": 150, "iNaturalist (GBIF)": 150, "GBIF record": 150,   # how near a record's point must lie
            "GBIF record (coarse)": 1200}             # to its reach (a point rounded to 0.01 degree, MARIS's: 0.75 mi)
NEAR_ONLY = {"GBIF record (coarse)"}    # records whose place says the water only roughly: reported nearby, never here
ON_CREEK = "agency survey, place on the creek not given"        # (troutdata.ON_CREEK) its points stand for the creek, no place of the survey's:
CREEK_M = 5000          # reported nearby on the creek's reaches this near one (troutdata.CATCH_NEAR_M), never here, never miles up or down
SQUARE = "GBIF record (square)"         # a record that stands for the 0.01-degree square around its point (gbiffish.CUT_OFF)
SQUARE_KM2 = 2.0        # (0.8 sq mi) a nameless line smaller than this is no creek of its own in a square
# Whose a square is (square_creek). Measured on the agencies' exactly placed stream surveys of ten maps, their coordinates cut
# off as MARIS's are (1,890 sites, 2026-12-29): one named creek in the square and no nameless line over SQUARE_KM2 is the
# creek the survey was on 92 % of the time (763 squares; the rest were on a trickle beside it, half of them under 0.5 sq mi);
# with such a line beside it 76 %, and with several names the biggest is a guess
ANCHOR_DEFAULT_M = 300


def network(reaches, snap=1.0):
    """{sid: [upstream sids]}, {sid: downstream sid or None} from the drawn lines (metric CRS): a reach's last point is the
    first point of the reach its water goes on into."""
    g = reaches[reaches.geometry.notna()]
    a = shapely.get_point(g.geometry.values, 0)
    b = shapely.get_point(g.geometry.values, -1)
    key = lambda p: [f"{x}_{y}" for x, y in zip(np.round(shapely.get_x(p) / snap).astype(np.int64),
                                                 np.round(shapely.get_y(p) / snap).astype(np.int64))]
    start = defaultdict(list)
    for sid, k in zip(g.sid, key(a)):
        start[k].append(sid)
    down, up = {}, defaultdict(list)
    for sid, k in zip(g.sid, key(b)):
        nxt = [x for x in start.get(k, []) if x != sid]
        down[sid] = nxt[0] if nxt else None
        if nxt:
            up[nxt[0]].append(sid)
    return dict(up), down


def barriers(reaches, dams=None, falls=None):
    """{sid: "dam" / "fall"}: the reaches a dam lies on, or a fall of FALL_M or more (falls: points with a height_m)."""
    out = {}
    for pts, what in ((dams, "dam"), (falls[falls.height_m >= FALL_M] if falls is not None and len(falls) else None, "fall")):
        if pts is None or not len(pts):
            continue
        j = gpd.sjoin_nearest(pts[["geometry"]], reaches[["sid", "geometry"]], max_distance=BARRIER_NEAR_M)
        for sid in j.sid:
            out.setdefault(sid, what)
    return out


def squares(points):
    """The 0.01-degree squares around points (a GeoSeries in a metric CRS), in its CRS."""
    p = points.to_crs(4326)
    x, y = p.x.to_numpy(), p.y.to_numpy()
    return gpd.GeoSeries(shapely.box(x - 0.005, y - 0.005, x + 0.005, y + 0.005), crs=4326).to_crs(points.crs).to_numpy()


def square_creek(c, water="", down=None):
    """Whose a square is: (the sids of the one creek the record is on, or [], the names in the square, for the words). c: the
    reaches crossing it, outside lakes (sid, name, _k, _a). The creek the record names, where it is there; else the one
    named creek where no nameless line over SQUARE_KM2 runs beside it; else, with no name in the square, the one
    nameless line over SQUARE_KM2 (one piece after another, down: {sid: the sid below}); else none."""
    if not len(c):
        return [], []
    named = c[c._k.ne("")]
    names = list(dict.fromkeys(named.sort_values("_a", ascending=False).name))
    big = c[c._k.eq("") & (c._a.fillna(0) >= SQUARE_KM2)]
    k = _key(water) if isinstance(water, str) else ""
    if k and named._k.eq(k).any():
        its = named[named._k.eq(k)]
        return list(its.sid), [its.name.iat[0]]
    if named._k.nunique() == 1 and not len(big):
        return list(named.sid), names[:1]
    if not len(named) and len(big):
        into = [d for d in ((down or {}).get(x) for x in big.sid) if d in set(big.sid)]
        if len(into) == len(big) - 1 and len(set(into)) == len(into):
            return list(big.sid), []
    return [], names + (["an unnamed creek"] if len(big) else [])


def lake_alone(points, reaches, lakes):
    """Per square (its middle), the one lake (its place in `lakes`) that is all the water in it: no reach outside lakes crosses
    it and one lake alone lies in it; else None. A state's survey there was the lake's."""
    sq = squares(points)
    out = reaches[~reaches["in_lake"].fillna(False).astype(bool)] if "in_lake" in reaches else reaches
    creek = set(out.sindex.query(sq, predicate="intersects")[0]) if len(out) else set()
    hit = {}
    for i, j in zip(*shapely.STRtree(np.array(lakes, object)).query(sq, predicate="intersects")) if len(lakes) else ():
        hit.setdefault(i, []).append(int(j))
    return [hit[i][0] if i not in creek and len(hit.get(i, [])) == 1 else None for i in range(len(sq))]


def _in_squares(records, reaches, down=None):
    """{the row of a SQUARE record: (its creek's sids or [], the names in the square, the biggest stream's sid)} for the
    squares some drawn reach outside a lake crosses."""
    at = np.flatnonzero(records.kind.eq(SQUARE).to_numpy())
    if not len(at):
        return {}
    r = reaches[["sid", "name", "geometry"]].assign(
        _k=reaches["name"].fillna("").map(_key), _a=reaches["area_full_km2"] if "area_full_km2" in reaches else 0.0).reset_index(drop=True)
    if "in_lake" in reaches:
        r = r[~reaches["in_lake"].fillna(False).astype(bool).to_numpy()].reset_index(drop=True)
    out = {}
    got = pd.DataFrame(r.sindex.query(squares(records.geometry.iloc[at]), predicate="intersects").T, columns=["q", "r"])
    for q, v in got.groupby("q").r:
        c = r.iloc[v]
        w = records["water"].iat[at[q]] if "water" in records else ""
        sids, names = square_creek(c, w, down)
        its = c[c.sid.isin(sids)] if sids else c
        out[int(at[q])] = (sids, names, its.sid.iat[int(np.argmax(its._a.fillna(0).values))])
    return out


def reach_of(records):
    """How near a drawn reach each record must lie to stand on it: its kind's ANCHOR_M, and no more than finds.SITE_M where the place is
    taken from its creek's own line (finds.somewhere; a stocking list's are its creek's as they were)."""
    m = records.kind.map(ANCHOR_M).fillna(ANCHOR_DEFAULT_M).to_numpy(float)
    some = finds.somewhere(records) & ~records.kind.astype(str).str.contains("stocking").to_numpy(bool)
    return np.where(some, np.minimum(m, finds.SITE_M), m)


def anchors(records, reaches, down=None, squares_=None):
    """Each record's own reach (sid), or None: the nearest reach within its kind's ANCHOR_M; a record that names its
    water and lies off the drawn lines, the nearest reach of that name within NAMED_M; a coarse one (NEAR_ONLY), the
    biggest stream within its ANCHOR_M (an agency's survey point rounded off lies on the main stream there far more
    often than on a side trickle), outside a lake where there is one: a reach inside a lake has no popup and passes
    nothing on (walk stops at lakes), so a record put on it showed nowhere (22 of N Georgia's 135, 32 of Jackson's 48,
    2026-12-25). A SQUARE one: the biggest piece of its creek in its square, else the biggest stream there."""
    out = []
    squares_ = _in_squares(records, reaches, down) if squares_ is None else squares_
    r = reaches[["sid", "name", "geometry"]].assign(
        _k=reaches["name"].fillna("").map(_key), _a=reaches["area_full_km2"] if "area_full_km2" in reaches else 0.0,
        _l=reaches["in_lake"].fillna(False).astype(bool) if "in_lake" in reaches else False)
    r = r.reset_index(drop=True)
    tree = r.sindex             # (the candidates within reach by the index: 24,000 range points and 30,000 reaches)
    reach_m = max(list(ANCHOR_M.values()) + [ANCHOR_DEFAULT_M, NAMED_M])
    rec_i, r_i = tree.query(records.geometry.values, predicate="dwithin", distance=reach_m)
    near_of = pd.Series(r_i).groupby(rec_i).agg(list).to_dict()
    m_ = reach_of(records)
    for i, e in enumerate(records.itertuples()):
        if e.kind == SQUARE:
            out.append(squares_[i][2] if i in squares_ else None)
            continue
        m = m_[i]
        k = _key(e.water) if isinstance(getattr(e, "water", None), str) else ""
        c = r.iloc[near_of.get(i, [])]
        d = c.distance(e.geometry) if len(c) else pd.Series(dtype=float)
        cand = c[d <= m]
        if e.kind in NEAR_ONLY:
            cand = cand[~cand._l] if len(cand) and not cand._l.all() else cand
            out.append(cand.sid.iat[int(np.argmax(cand._a.fillna(0).values))] if len(cand) else None)
            continue
        if not len(cand) and k and not e.kind.startswith("iNaturalist"):
            # a survey or stocking site off the drawn lines (a sample on a creek drawn a little aside, a stocking point
            # at a road): the nearest reach of the water it names, within NAMED_M (the old rule's same-named creek)
            cand = c[(c._k == k) & (d <= NAMED_M)]
        out.append(cand.sid.iat[int(np.argmin(cand.distance(e.geometry).values))] if len(cand) else None)
    return out


def _key(n):
    import re
    return re.sub(r"[^a-z ]", "", str(n).lower()).strip()


def walk(start, up, down, area, temp, lake, length, barrier, size_band=SIZE_BAND, temp_c=TEMP_C, max_km=MAX_KM,
         fall_stops=True, up_band=None):
    """The reaches a record on `start` speaks for: {sid: (km along the water, "upstream" / "downstream")}."""
    a0, t0 = area.get(start, np.nan), temp.get(start, np.nan)
    if not a0 > 0:
        return {}
    out = {}
    def ok(sid, way):
        if lake.get(sid):
            return False
        b = barrier.get(sid)
        if b == "dam" or (b == "fall" and way == "upstream" and fall_stops):
            return False
        a = area.get(sid, np.nan)
        lo = a0 / (up_band or size_band)
        if not (lo <= a <= a0 * size_band):
            return False
        t = temp.get(sid, np.nan)
        if pd.notna(t0) and pd.notna(t) and abs(t - t0) > temp_c:
            return False
        return True
    # upstream: every branch while it stays like the record's water
    q = deque([(start, 0.0)])
    while q:
        sid, km = q.popleft()
        if barrier.get(sid) and sid != start:
            continue
        for u in up.get(sid, []):
            k2 = km + length.get(sid, 0) / 2000 + length.get(u, 0) / 2000
            if u in out or k2 > max_km or not ok(u, "upstream"):
                continue
            out[u] = (k2, "upstream")
            q.append((u, k2))
    # downstream: the one way the water goes
    sid, km = start, 0.0
    while True:
        d = down.get(sid)
        if d is None or d in out or d == start:
            break
        km += length.get(sid, 0) / 2000 + length.get(d, 0) / 2000
        if km > max_km or not ok(d, "downstream"):
            break
        out[d] = (km, "downstream")
        sid = d
    out.pop(start, None)
    return out


SOURCE = {"iNaturalist": "iNaturalist sighting", "iNaturalist (GBIF)": "iNaturalist sighting", "GBIF record": "GBIF record"}
MI = 1609.344


def describe(e, square=None):
    """A record as the popup names its source: "CT DEEP survey 2019, Kahn Brook", "iNaturalist sighting 2024", "Fishes
    of Vermont 1998, Otter Creek", "USGS record 2004, within 0.75 mi"; a SQUARE one (square: _in_squares) with its creek,
    "MARIS (state agency surveys) 2004, Dead Run, within about half a mile", or those it may be on, "..., on Dead Run
    or Ott Fork, within about half a mile"."""
    lab = getattr(e, "label", None)
    if e.kind == ON_CREEK and isinstance(lab, str) and lab:         # "IDFG survey 2025, somewhere on this creek"
        return re.sub(r":.*$", "", lab) + ", somewhere on this creek"
    if str(e.kind).startswith("GBIF record") and isinstance(lab, str) and lab:     # its dataset and year
        lab = re.sub(r"^iNaturalist\D*?(\d{4})\b[^:]*", r"iNaturalist sighting \1", lab)
        water = f", {e.water}" if isinstance(getattr(e, "water", None), str) and e.water else ""
        if e.kind == SQUARE:
            sids, n = square[:2] if square else ([], [])
            n = n if len(n) <= 4 else n[:3] + [f"{len(n) - 3} more"]
            water = (f", {n[0]}" if sids else ", on " + (" or ".join([", ".join(n[:-1]), n[-1]]) if len(n) > 1 else n[0])) if n else water
            return re.sub(r":.*$", "", lab) + water + ", within about half a mile"
        return re.sub(r":.*$", "", lab) + water + (", within 0.75 mi" if e.kind in NEAR_ONLY else "")
    src = SOURCE.get(e.kind, e.kind)
    yr = f" {int(e.year)}" if pd.notna(getattr(e, "year", np.nan)) else ""
    water = f", {e.water}" if isinstance(getattr(e, "water", None), str) and e.water else ""
    place = getattr(e, "place", None)
    return f"{src}{yr}{water}" + (f" near {place}" if isinstance(place, str) and place else "")


def prepare(reaches, dams=None, falls=None):
    """The network and the reaches' facts the walks read (tiers): computed once per map."""
    up, down = network(reaches)
    return dict(up=up, down=down, bar=barriers(reaches, dams, falls), area=dict(zip(reaches.sid, reaches.area_full_km2)),
                temp=dict(zip(reaches.sid, reaches.water_aug)),
                lake=dict(zip(reaches.sid, reaches.in_lake.fillna(False).astype(bool))),
                length=dict(zip(reaches.sid, reaches.length)))


def tiers(reaches, records, dams=None, falls=None, net=None):
    """The two tiers per reach (reaches: sid, name, area_full_km2, water_aug, in_lake, geometry, metric CRS, the drawn
    lines as 05_score.py cut them; records: kind, water, year, place, spp (species keys), kinds (kind ids), geometry):
      here   "brook 2018, brown 2024, snc 2019": the species (and kinds) recorded on the reach, latest year each
      near   "N:12:d4,R:40:u2,N:7:n1": a species' code (troutspecies.CODE), the record it comes from (an index into the
             list returned), "u"/"d" (this reach lies upstream / downstream of the record, as walk() went from it: the
             pages say the record is the other way) and the miles along the water between them; the nearest record per
             species. "n": nearby, how far unsaid (a survey of the creek that gives no place on it: ON_CREEK). "o" for a
             species `here` too, whose only record there is on this creek within about half a mile
             (a SQUARE one whose square holds one creek): the words that go with it
    and the list of records' descriptions (describe)."""
    import troutspecies
    net = net or prepare(reaches, dams, falls)
    up, down, bar, area, temp, lake, length = (net[k] for k in ("up", "down", "bar", "area", "temp", "lake", "length"))
    rec = records.reset_index(drop=True)
    sq = _in_squares(rec, reaches, down)
    rec["anchor"] = anchors(rec, reaches, down, sq)
    here, near, desc, walks, on = {}, {}, [], {}, {}
    # a survey that names its creek and no place on it: last, where no record with a place tells of the species, the newest one's
    far = [(i, e) for i, e in enumerate(rec.itertuples()) if e.kind == ON_CREEK and pd.notna(e.anchor) and e.spp]
    name_ = reaches["name"].fillna("").map(_key).to_numpy() if far else None
    row = {sid: n for n, sid in enumerate(reaches.sid)} if far else {}
    for i, e in enumerate(rec.itertuples()):
        if e.anchor is None or not (e.spp or e.kinds) or e.kind == ON_CREEK:
            continue
        y = int(e.year) if pd.notna(e.year) else 0
        creek = sq[i][0] if i in sq else []
        for sid in creek:
            for x in list(e.spp) + list(e.kinds):
                if x not in on.setdefault(sid, {}) or y > on[sid][x][0]:
                    on[sid][x] = (y, len(desc))
        if e.kind not in NEAR_ONLY and e.kind != SQUARE:
            h = here.setdefault(e.anchor, {})
            for x in list(e.spp) + list(e.kinds):
                h[x] = max(h.get(x, 0), y)
        if not e.spp:
            continue
        desc.append(describe(e, sq.get(i)))
        j = len(desc) - 1
        if e.kind in NEAR_ONLY or e.kind == SQUARE and not creek:
            n = near.setdefault(e.anchor, {})
            for x in e.spp:
                if x not in n:
                    n[x] = (j, 0.0, "nearby")
        for hw in sorted({x in HEADWATER_SPP for x in e.spp}):
            if (e.anchor, hw) not in walks:
                walks[(e.anchor, hw)] = walk(e.anchor, up, down, area, temp, lake, length, bar,
                                             up_band=1e12 if hw else None)
            for sid, (km, way) in walks[(e.anchor, hw)].items():
                n = near.setdefault(sid, {})
                for x in e.spp:
                    if (x in HEADWATER_SPP) == hw and (x not in n or km < n[x][1]):
                        n[x] = (j, km, way)
    told = {}
    for i, e in sorted(far, key=lambda x: -(x[1].year if pd.notna(x[1].year) else 0)):
        its = {e.anchor}
        if name_[row[e.anchor]]:
            q = reaches.sindex.query(e.geometry, predicate="dwithin", distance=CREEK_M)
            its |= {reaches.sid.iat[n] for n in q if name_[n] == name_[row[e.anchor]]}
        w = describe(e)
        if w not in told:
            told[w] = len(desc)
            desc.append(w)
        for sid in its:
            n = near.setdefault(sid, {})
            for x in e.spp:
                n.setdefault(x, (told[w], 0.0, "nearby"))
    for k, v in on.items():             # on the creek, to about half a mile: here too, where no record names the reach itself
        for x, (y, j) in v.items():
            if x in here.get(k, {}):
                continue
            if x in troutspecies.SPECIES:
                near.setdefault(k, {})[x] = (j, 0.0, "on")
        here[k] = {**{x: y for x, (y, _) in v.items()}, **here.get(k, {})}
    out_here = {k: ", ".join(x + (f" {v[x]}" if v[x] else "") for x in troutspecies.ordered(v)) for k, v in here.items()}
    out_near = {}
    for k, v in near.items():
        sp = [x for x in troutspecies.SPECIES if x in v and (x not in here.get(k, {}) or v[x][2] == "on")]
        if sp:
            out_near[k] = ",".join(f"{troutspecies.CODE[x]}:{v[x][0]}:{v[x][2][0]}{max(1, round(v[x][1] * 1000 / MI))}"
                                   for x in sp)
    return out_here, out_near, desc
