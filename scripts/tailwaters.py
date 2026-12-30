"""The rivers below deep reservoirs, worked out from the data (2026-12-02, the one-map rules audit's F9), and which of them run
cold (2026-12-30).

A reservoir deep enough to stratify can release cold water from below its warm surface layer, and a trout river below it
then runs colder than its air and elevation say (watertemp.py's estimate knows nothing of the dam). Two questions, two answers:

1. rivers(), find(): which reaches does a dam's release feed? scoring.py gives them a year-round flow class. Until 2026-12-02 a hand list
of six dams on three maps (LA, north Georgia, the Smokies); the rule below finds those and the others on every map:
  - the reservoir: a lake of LAKE_MIN_HA or more (05d_lakes.py's outlines) with a dam of DAM_MIN_FT or more within
    DAM_NEAR_M of it, from the National Inventory of Dams (USACE; 11_context.py downloads it to context/nid_dams.gpkg);
  - its rivers: every reach of RIVER_MIN_KM2 or more drainage that starts at the lake's shore (within OUTLET_M) and
    leaves it, followed downstream reach by reach, through smaller lakes and pools (Bull Sluice Lake below Lake Lanier)
    and stopping at the next reservoir of PASS_HA or more, or after WALK_KM. A lake can have several such rivers: Lake
    James's dam on the old Catawba channel and the powerhouse by its Linville dam, where the cold water comes out;
    The walk also stops where the river's drainage reaches MAX_GROWTH times its drainage at the lake: below there
    the dam's water is under half the river's. A lake of under MIN_HA_PER_KM2 ha per km2 of its river's drainage, or
    one behind a dam with a navigation lock, is a run-of-river pool and is passed over;
  - the evidence that the water below is trout water: trout records (found in the last 10 years, no later survey
    finding none) or a trout-water designation on EVIDENCE_SHARE or more of the river's first FIRST_MI miles. Claytor
    Lake's New River, Carters Lake's Coosawattee and LA's flood-control basins have none and are left out;
  - its extent: from the first reach with that evidence to the last, with the river's braids and side channels (below Lake
    James, the cold water comes in from the powerhouse 6.6 mi down the old Catawba channel, where the North Carolina trout
    water starts).

2. temper(): how warm is that water? Until 2026-12-30 every such reach counted as cold. Three things made warm rivers cold: no
thermometer was asked (Raystown Lake's dam lets 77 F water go), the dam's height stood for the lake's depth (Kettle Creek Lake lies 13 ft
deep behind a 165 ft flood dam and changes its water every 3 days), and nothing warmed on the way down, or stopped where another
river came in (the Winooski below the Little River). Now a record has to say so:
  - a thermometer below the dam (watertemp.RIVERS: a logger, or readings by hand in HAND_SUMMERS summers or more). It wins over
    everything else, cold or warm;
  - or, where none stands there, a reservoir that is deep (DEEP_FT on average, its normal storage over its area) and holds its water long
    (HELD_DAYS of the river's mean flow): below 21 of the 25 such dams with a thermometer the water leaves cold, RELEASE_C as a rule;
  - or the state's own class for the river below the dam (TAIL_CLASS: a tailwater fishery, wild trout water, special trout regulations).
From the dam down the water comes nearer to what the map's estimate gives the reach without a dam: by the side water that joins it, and
through its surface (EXCHANGE, more on a small river and across a lake than on a big one); the thermometers correct it on both
sides of them, each as far as it is sure and near (a Kalman smoother). With the readings of one place hidden, at 151 places below 34
dams, this misses them by 2.0 F where the map's estimate misses by 6.6; where it is the warmer of the two (38 places) by 1.5 against 2.5.
The reach is a cold tailwater while the water is COLD_C (68 F: up to there water temperature counts in full) or under; past that
it is scored on the water's own temperature, warmer than the estimate only by a thermometer's word, and marked as too warm for trout only
where the water is that warm less `sd`.
"""
import re
import numpy as np, pandas as pd, geopandas as gpd, shapely

DAM_MIN_FT = 100          # NID height: a lake behind a dam this high may be deep enough to stratify in summer
LAKE_MIN_HA = 40.0        # 100 acres: a pool big enough to hold cold water (LA's Big Tujunga, 89 acres, is not)
DAM_NEAR_M = 500          # the dam's NID point within this of the lake's outline
OUTLET_M = 200            # a river starting this close to the lake's shore leaves it
RIVER_MIN_KM2 = 20.0      # 8 sq mi: the rivers below dams, not a creek starting by the shore
PASS_HA = 500.0           # 1,240 acres: a lake this big below ends the walk (it is a reservoir of its own)
WALK_KM = 160.0           # 100 mi at the most
FIRST_MI = 10.0           # the evidence is looked for on the river's first 10 mi below the lake ...
EVIDENCE_SHARE = 0.25     # ... and must cover a quarter of them
MAX_GROWTH = 2.0          # the walk stops where the river's drainage has doubled: the dam's water is under half of it
MIN_HA_PER_KM2 = 0.1      # a lake this small for its river's drainage is a run-of-river pool (Bonneville on the
                          # Columbia: 0.014), which passes the river's own water through
MI = 1609.344
JOIN_M = 25.0             # a reach's end this near another's start runs into it (scoring.SIDE_JOIN_M)
BRAID_MAX = 5             # reaches followed down a braid before it meets the tailwater again

COLD_C = 20.0             # (68 F) scoring.WATER_FULL: a tailwater is cold up to here
DEEP_FT, HELD_DAYS = 40.0, 30.0       # a reservoir with a cold bottom to release: its mean depth, and how long the river's flow takes to fill it
RELEASE_C, RELEASE_SD = 12.0, 5.5     # (54 F) what such a reservoir releases in July and August, and how far one lies from that
EXCHANGE = 94.0           # W per m2 and C: how fast the water takes on the temperature it would have without the dam
WIDTH_M = 6.0             # a river's width: this x the root of its mean flow in m3/s
ESTIMATE_SD = 2.5         # C the map's estimate misses a river by
SITE_SD, SUMMER_SD, HAND_SD = 0.6, 0.8, 2.5       # C a place, one summer of a logger and one reading by hand lie off the river's usual summer
HAND_SUMMERS = 2          # readings by hand speak from this many summers on
SITE_M, SITE_SIZE = 150.0, 0.4        # a thermometer stands on a reach this near, of its drainage (natural log): watertemp.OWN_M, OWN_SIZE
TAIL_CLASS = re.compile(r"(?i)\btail ?(?:water|race)|\bwild trout (?:water|stream)|\bprimary trout stream|\bspecial regulation(?:s)? trout|"
                        r"\btrout stream, special regulations")


def rivers(s, evidence, lakes, dams, crs):
    """The rivers below the deep reservoirs, the highest lake's first: dicts of the reservoir (reservoir, dam, dam_ft, lake_acres,
    acre_ft), its `path` (rows of s from the dam down, those in lakes too), `share`, how much of its first miles has trout
    evidence, `tw`: the rows the dam's release keeps flowing ([]: no trout water), and `own`: those with its water in them, from the
    first with trout evidence to the walk's end. Arguments: find()'s."""
    out = []
    if dams is None or not len(dams) or lakes is None or not len(lakes) or not len(s):
        return out
    g = s.to_crs(crs).reset_index(drop=True)
    ev = np.asarray(evidence, bool)
    big = (pd.to_numeric(g["area_full_km2"], errors="coerce").fillna(g.area_km2) if "area_full_km2" in g else g.area_km2).to_numpy(float)
    inl = (pd.to_numeric(g["in_lake"], errors="coerce").fillna(0) > 0).to_numpy() if "in_lake" in g else np.zeros(len(g), bool)
    ln = pd.to_numeric(g["len_m"], errors="coerce").fillna(g.length).to_numpy()
    geo = g.geometry.values
    st, en = shapely.get_point(geo, 0), shapely.get_point(geo, -1)
    tree, down = shapely.STRtree(st), {}

    def below(i):
        if i not in down:
            c = [j for j in tree.query(en[i], predicate="dwithin", distance=JOIN_M) if j != i]
            down[i] = int(max(c, key=lambda j: big[j])) if c else None
        return down[i]
    lk = lakes.to_crs(crs).reset_index(drop=True)
    lk = lk[lk.geometry.notna() & ~lk.geometry.is_empty]
    lk = lk.assign(ha=lk.area / 1e4)
    stop = shapely.union_all(lk.geometry[lk.ha >= PASS_HA].values) if (lk.ha >= PASS_HA).any() else None
    d = dams.to_crs(crs)
    d = d[pd.to_numeric(d["NID_HEIGHT"], errors="coerce") >= DAM_MIN_FT]
    if "NUMBER_OF_LOCKS" in d:      # a dam with a navigation lock holds a run-of-river pool (Bonneville on the Columbia)
        d = d[~(pd.to_numeric(d["NUMBER_OF_LOCKS"], errors="coerce").fillna(0) > 0)]
    if not len(d):
        return out
    dtree = shapely.STRtree(d.geometry.values)
    elev = pd.to_numeric(lk["elev_m"], errors="coerce") if "elev_m" in lk else pd.Series(0.0, index=lk.index)
    for k in lk.index[lk.ha >= LAKE_MIN_HA][np.argsort(-elev[lk.ha >= LAKE_MIN_HA].fillna(0).to_numpy())]:
        L = lk.geometry.at[k]
        hit = dtree.query(L, predicate="dwithin", distance=DAM_NEAR_M)
        if not len(hit):
            continue
        dam = d.iloc[hit].sort_values("NID_HEIGHT", ascending=False).iloc[0]
        name = lk["name"].at[k] if "name" in lk and isinstance(lk["name"].at[k], str) else str(dam.get("NAME") or "a reservoir")
        sh = L.boundary
        starts = [int(j) for j in np.sort(tree.query(sh, predicate="dwithin", distance=OUTLET_M))
                  if not inl[j] and big[j] >= RIVER_MIN_KM2 and en[j].distance(sh) > st[j].distance(sh) and not en[j].within(L)]
        for i0 in starts:
            a0 = big[i0]
            if lk.ha.at[k] < MIN_HA_PER_KM2 * a0:
                continue
            path, seen, km, i = [], set(), 0.0, i0
            while i is not None and i not in seen and km < WALK_KM:
                if path and inl[i] and stop is not None and geo[i].intersects(stop) and not geo[i].intersects(L):
                    break
                if big[i] > MAX_GROWTH * a0:
                    break
                seen.add(i)
                path.append(i)
                km += 0 if inl[i] else ln[i] / 1000
                i = below(i)
            every = np.array(path)
            p = every[~inl[every]]
            cum = np.cumsum(ln[p]) / MI
            first = p[(cum - ln[p] / MI) < FIRST_MI]
            share = ln[first][ev[first]].sum() / max(ln[first].sum(), 1.0)
            hits = np.flatnonzero(ev[p])
            tw = p[hits[0]:hits[-1] + 1] if share >= EVIDENCE_SHARE and len(hits) else p[:0]
            # the river's braids: a reach that starts at a node of the tailwater (a tributary only ends at one) and
            # its next ones until they meet the tailwater again; and a side channel 05_score.py ties to it (side_sid). At the
            # tailwater's end these are the river's own next reaches, past the creek that doubles it too (the Winooski below the
            # Little River): the dam keeps them flowing, but they are not its water (`own`: down to the walk's end)
            tws, own = set(int(j) for j in tw), set(int(j) for j in (p[hits[0]:] if len(tw) else p[:0]))
            for into, always in ((tws, True), (own, False)):
                for j in list(into):
                    for b in tree.query(en[j], predicate="dwithin", distance=JOIN_M):
                        b, arm = int(b), []
                        while b is not None and b not in into and not inl[b] and len(arm) < BRAID_MAX:
                            arm.append(b)
                            b = below(b)
                        if always or b in into:
                            into.update(arm)
                if "side_sid" in g and len(into):
                    on = set(g.sid.iloc[list(into)])
                    into |= set(np.flatnonzero(g["side_sid"].isin(on).to_numpy() & ~inl).tolist())
            tw = [int(j) for j in tw] + sorted(tws - set(int(j) for j in tw))
            acre_ft = pd.to_numeric(pd.Series([dam.get("NORMAL_STORAGE")]), errors="coerce").iat[0]
            out.append(dict(reservoir=name, dam=dam.get("NAME"), dam_ft=dam.get("NID_HEIGHT"), lake_acres=round(lk.ha.at[k] * 2.47105), acre_ft=acre_ft,
                            river=next((n for n in g["name"].iloc[p] if isinstance(n, str)), ""), share=share, path=every, tw=tw, own=sorted(own)))
    return out


def find(s, evidence, lakes, dams, crs, found=None):
    """{sid: name of the reservoir} for every reach a deep reservoir's release feeds, and a table of the reservoirs' rivers (for the log).
    s: the reaches (sid, name, len_m, in_lake, area_full_km2 / area_km2, geometry); evidence: bool per reach of s;
    lakes: 05d's lakes (name, geometry); dams: NID dams (NID_HEIGHT, NAME, geometry); crs: a metric CRS; found: rivers()', where the
    caller has them."""
    out, rows = {}, []
    sid, ln = s.sid.to_numpy(), pd.to_numeric(s["len_m"], errors="coerce").fillna(0).to_numpy(float) if len(s) else np.array([])
    for r in rivers(s, evidence, lakes, dams, crs) if found is None else found:
        new = [j for j in r["tw"] if sid[j] not in out]
        out.update({sid[j]: r["reservoir"] for j in new})
        rows.append(dict({k: r[k] for k in ("reservoir", "dam", "dam_ft", "lake_acres", "river")}, first_mi_share=round(r["share"], 2),
                         tailwater_mi=round(ln[new].sum() / MI, 1) if new else 0.0))
    return out, pd.DataFrame(rows)


# ---- how warm the water below the dam is ----
def carry(est, area, flow, surface, start, start_sd, sites=()):
    """The water (C) along a river below a dam, reach by reach from the dam down, and how sure it is (sd, C). est: what the map
    gives each reach without the dam; area: its drainage; flow: m3/s; surface: m2 of water on it; start: what the dam releases;
    sites: (reach, C, sd) of the thermometers."""
    n = len(est)
    keep = np.exp(-EXCHANGE * surface / (4.18e6 * flow)) * np.r_[1.0, np.minimum(area[:-1] / area[1:], 1.0)]
    at = {}
    for k, c, sd in sites:
        at.setdefault(int(k), []).append((c, sd))
    T, P, guess, gvar, t, var = start, start_sd ** 2, *np.zeros((4, n))
    for k in range(n):
        T, P = est[k] + keep[k] * (T - est[k]), keep[k] ** 2 * P + (1 - keep[k] ** 2) * ESTIMATE_SD ** 2
        guess[k], gvar[k] = T, P
        for c, sd in at.get(k, ()):
            w = P / (P + sd ** 2)
            T, P = T + w * (c - T), P * (1 - w)
        t[k], var[k] = T, P
    for k in range(n - 2, -1, -1):          # (what a thermometer further down says of the water above it)
        w = var[k] * keep[k + 1] / gvar[k + 1]
        t[k], var[k] = t[k] + w * (t[k + 1] - guess[k + 1]), var[k] + w ** 2 * (var[k + 1] - gvar[k + 1])
    return t, np.sqrt(np.maximum(var, 0))


def _plain(name):
    """An agency's name the Portal keeps in capitals ("VIRGINIA DEPARTMENT OF ENVIRONMENTAL QUALITY"), as a card prints it."""
    return re.sub(r"\b(Of|And|The|For)\b", lambda m: m[0].lower(), name.title()) if name.isupper() and " " in name else name


def _sites_on(g, path, sites, crs):
    """The thermometers (watertemp.RIVERS) on the reaches `path` of g: [(place in path, the site's row)], each on the nearest reach
    of its drainage and name."""
    if sites is None or not len(sites):
        return []
    at = gpd.points_from_xy(sites.lon, sites.lat, crs=4326).to_crs(crs)
    line, area, name = g.geometry.values[path], g["_km2"].to_numpy()[path], g["name"].to_numpy()[path]
    out = []
    for q, k in zip(*shapely.STRtree(line).query(at, predicate="dwithin", distance=SITE_M)):
        r = sites.iloc[q]
        if abs(np.log(max(area[k], 0.1) / max(r.da_km2, 0.1))) < SITE_SIZE and (
                not isinstance(r.water, str) or not isinstance(name[k], str) or not name[k] or name[k] == r.water):
            out.append((q, line[k].distance(at[q]), k))
    best = {}
    for q, far, k in sorted(out):
        best.setdefault(q, k)
    return [(k, sites.iloc[q]) for q, k in best.items()]


def temper(s, found, est, flow, lakes, sites, crs):
    """The water below the deep reservoirs, one row a reach of s: `c`, its summer temperature (C; NaN where no record says what the dam
    releases, and where none of it is a thermometer's and the map's own estimate is cooler), `sd`, how sure (C), `cold`: is it a cold
    tailwater (COLD_C or under)?, `why`: the record that says so, in words, `reservoir`: whose. And a table of the rivers. found: rivers(); est: the map's estimate without the dam (C); flow:
    the mean flow of each reach (m3/s; NaN: by its drainage); sites: watertemp.RIVERS' table, or None."""
    n = len(s)
    out = pd.DataFrame(dict(c=np.full(n, np.nan), sd=np.full(n, np.nan), cold=np.zeros(n, bool), why=np.full(n, None, object), reservoir=""))
    rows, taken = [], np.full(n, np.inf)
    if not n or not any(len(r["tw"]) for r in found):
        return out.set_axis(s.index), pd.DataFrame(rows)
    g = s.to_crs(crs).reset_index(drop=True)
    g["_km2"] = (pd.to_numeric(g["area_full_km2"], errors="coerce").fillna(g.area_km2) if "area_full_km2" in g else g.area_km2).astype(float)
    inl = (pd.to_numeric(g["in_lake"], errors="coerce").fillna(0) > 0).to_numpy() if "in_lake" in g else np.zeros(n, bool)
    ln, est, flow = pd.to_numeric(g["len_m"], errors="coerce").fillna(0).to_numpy(float), np.asarray(est, float), np.asarray(flow, float)
    flow = np.maximum(np.where(np.isfinite(flow) & (flow > 0), flow, 0.012 * g["_km2"]), 0.05)
    text = [c for c in ("trout_water", "fishing_rule", "stock_prog") if c in g]
    own = g["trout_water_own"].astype(str).eq("True").to_numpy() if "trout_water_own" in g else np.ones(n, bool)
    lk = lakes.to_crs(crs)
    lk = lk[lk.geometry.notna() & ~lk.geometry.is_empty]
    ltree = shapely.STRtree(lk.geometry.values)
    for r in found:
        p = r["path"]
        if not len(r["own"]) or not np.isfinite(est[p]).any():
            continue
        e = pd.Series(est[p]).interpolate(limit_direction="both").to_numpy()
        surface, pool = np.where(inl[p], 0.0, ln[p] * WIDTH_M * np.sqrt(flow[p])), {}
        for k in np.flatnonzero(inl[p]):
            for j in ltree.query(g.geometry.iat[p[k]].interpolate(0.5, normalized=True), predicate="intersects")[:1]:
                pool.setdefault(int(j), []).append(k)
        for j, ks in pool.items():
            surface[ks] += lk.geometry.iloc[j].area / len(ks)
        depth = r["acre_ft"] / r["lake_acres"] if r["acre_ft"] > 0 else np.nan
        top = p[np.cumsum(np.where(inl[p], 0, ln[p])) - ln[p] < MI]           # (its first mile: a dam's second channel starts with little)
        held = r["acre_ft"] * 1233.48 / flow[top].max() / 86400 if r["acre_ft"] > 0 else np.nan
        deep = bool(depth >= DEEP_FT and held >= HELD_DAYS)
        seen = _sites_on(g, p, sites, crs)
        speaks = [(k, x) for k, x in seen if x.logger or x.summers >= HAND_SUMMERS]
        water = p[~inl[p]]
        first = water[np.cumsum(ln[water]) - ln[water] < FIRST_MI * MI]
        named = np.array([own[i] and any(isinstance(g[c].iat[i], str) and TAIL_CLASS.search(g[c].iat[i]) for c in text) for i in first], bool)
        classed = ln[first][named].sum() >= EVIDENCE_SHARE * ln[first].sum() if len(first) else False
        proof = "thermometer" if speaks else "deep" if deep else "class" if classed else ""
        row = dict(reservoir=r["reservoir"], dam=r["dam"], river=r["river"], proof=proof, thermometers=len(speaks), depth_ft=depth, held_days=held,
                   fed_mi=ln[r["own"]].sum() / MI, cold_mi=0.0, warming_mi=0.0)
        rows.append(row)
        if not proof:
            continue
        t, sd = carry(e, g["_km2"].to_numpy()[p], flow[p], surface, RELEASE_C if deep or classed else e[0], RELEASE_SD,
                      [(k, x.c, float(np.hypot(SITE_SD, SUMMER_SD / np.sqrt(x.summers) if x.logger else HAND_SD / np.sqrt(x.n)))) for k, x in seen])
        run = np.where(inl[p], 0, ln[p])
        far = (np.cumsum(run) - run / 2) / MI          # mi from the dam to each reach's middle
        row.update(first_f=t[0] * 1.8 + 32, last_f=t[-1] * 1.8 + 32)
        place = {int(i): k for k, i in enumerate(p)}
        fed = set(r["own"])
        for i in r["own"]:                    # (a braid or a side channel: the water of the river beside it)
            k = place.get(i)
            if k is None:
                k = int(np.argmin([g.geometry.iat[i].distance(q) for q in g.geometry.values[p]]))
            if far[k] >= taken[i]:             # (the nearest dam above speaks)
                continue
            taken[i] = far[k]
            cold = bool(t[k] <= COLD_C)
            if not (cold or speaks or t[k] < est[i]):
                out.iloc[i] = [np.nan, np.nan, False, None, ""]
                continue
            out.iloc[i] = [t[k], sd[k], cold, None, r["reservoir"]]
            if speaks:
                # the nearest one is quoted; a logger before a few readings by hand up to 2 mi nearer (Raystown: 555 days at 78 F, not 2 at 70)
                j, x = min(speaks, key=lambda v: abs(far[v[0]] - far[k]) + (0 if v[1].logger else 2))
                out.iloc[i, 3] = (f"{'a thermometer' if x.logger else 'readings by hand'} {max(far[j], 0.1):.1f} mi below the dam: {x.read * 1.8 + 32:.0f} °F, "
                                  + (f"{_plain(x.by)}, " if isinstance(x.by, str) else "") + f"{int(x.y0)}" + (f"–{int(x.y1)}" if x.y1 > x.y0 else ""))
            else:
                out.iloc[i, 3] = (f"no thermometer to go by; the reservoir is deep, {depth:.0f} ft on average" if deep else
                                  "no thermometer to go by; the state manages it as trout water of its own")
        ii = np.array(sorted(fed), int)
        row.update(cold_mi=ln[ii][out.cold.to_numpy()[ii]].sum() / MI, warming_mi=ln[ii][(out.c.notna() & ~out.cold).to_numpy()[ii]].sum() / MI)
    return out.set_axis(s.index), pd.DataFrame(rows)
