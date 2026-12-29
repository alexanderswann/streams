"""Cold tailwaters below deep reservoirs, worked out from the data (2026-12-02, the one-map rules audit's F9).

A reservoir deep enough to stratify releases cold water from below its warm surface layer, and a trout river below it
runs colder than its air and elevation say (watertemp.py's estimate knows nothing of the dam). scoring.py gives such a
tailwater the water-temperature part of the thermal term in full, a year-round flow class (its dam's releases) and no
warm-water gate. Until 2026-12-02 the tailwaters were a hand list of six dams on three maps (LA, north Georgia, the
Smokies); the rule below finds those and the others on every map:
  - the reservoir: a lake of LAKE_MIN_HA or more (05d_lakes.py's outlines) with a dam of DAM_MIN_FT or more within
    DAM_NEAR_M of it, from the National Inventory of Dams (USACE; 11_context.py downloads it to
    context/nid_dams.gpkg). The height says the lake is deep enough to hold cold water under a warm surface layer;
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
  - its extent: from the first reach with that evidence to the last, with the river's braids and side channels (below Lake James, the cold water comes in from
    the powerhouse 6.6 mi down the old Catawba channel, where the North Carolina trout water starts).
Where the river has been measured in summer, its own water counts in place of "cold" (temperature(), 2026-12-28): not every
river below a deep dam is cold, and a cold one warms on its way.
"""
import numpy as np, pandas as pd, geopandas as gpd, shapely

DAM_MIN_FT = 100          # NID height: a lake behind a dam this high is deep enough to stratify in summer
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


MIN_READS = 3             # July-August readings a measured spot needs (measured.py)
SAME = 1.02               # spots whose drainages are this near are one place on the river


def temperature(names, area, reach, w, n):
    """The river's own summer water (C) on each tailwater reach, from the spots measured on it (the user's yes, 2026-12-28), NaN
    where that isn't known: there the reach stays cold water, as a deep dam's river is on the whole. names: the reservoir per
    reach ("" on none); area: drainage (km2); reach, w, n: each spot's reach (position), summer median (C) and readings.
    Between two spots it follows the drainage, so the step comes where the warm tributary does: the Jackson below Lake
    Moomaw reads 60-64 F down to Covington and 71-72 F below Dunlap Creek there. Below the last spot it stays that spot's;
    above the first one that spot's too, unless the river has grown by a tenth from the dam to there (then unknown).
    Each of 28 spots on nine rivers guessed from the river's others is off by 2.1 F, the estimate from the air by 6.0."""
    names, area = np.asarray(names, object), np.asarray(area, float)
    reach, w, n = np.asarray(reach, int), np.asarray(w, float), np.asarray(n, float)
    out = np.full(len(names), np.nan)
    use = (reach >= 0) & (n >= MIN_READS) & ~np.isnan(w)
    for dam in {names[r] for r in reach[use] if names[r]}:
        k = np.flatnonzero(use & (names[np.maximum(reach, 0)] == dam))
        k = k[np.argsort(area[reach[k]], kind="stable")]
        A, W, N = [], [], []
        for q in k:
            a = area[reach[q]]
            if A and a <= SAME * A[-1]:
                c = min(n[q], 30.0)
                W[-1], N[-1] = (W[-1] * N[-1] + w[q] * c) / (N[-1] + c), N[-1] + c
            else:
                A.append(a); W.append(w[q]); N.append(min(n[q], 30.0))
        on = np.flatnonzero(names == dam)
        at = area[on]
        main = at[at >= 0.5 * A[0]]                 # (a side channel's own drainage is no measure of where it lies)
        t = np.interp(at, A, W)
        if len(main) and A[0] > 1.1 * main.min():
            t[at < A[0] / SAME] = np.nan
        out[on] = t
    return out


def find(s, evidence, lakes, dams, crs):
    """{sid: name of the reservoir} for every tailwater reach, and a table of the reservoirs' rivers (for the log).
    s: the reaches (sid, name, len_m, in_lake, area_full_km2 / area_km2, geometry); evidence: bool per reach of s;
    lakes: 05d's lakes (name, geometry); dams: NID dams (NID_HEIGHT, NAME, geometry); crs: a metric CRS."""
    out, rows = {}, []
    if dams is None or not len(dams) or lakes is None or not len(lakes) or not len(s):
        return out, pd.DataFrame(rows)
    g = s.to_crs(crs).reset_index(drop=True)
    ev = np.asarray(evidence, bool)
    big = pd.to_numeric(g["area_full_km2"], errors="coerce").fillna(g.area_km2) if "area_full_km2" in g else g.area_km2
    inl = (pd.to_numeric(g["in_lake"], errors="coerce").fillna(0) > 0).to_numpy() if "in_lake" in g else np.zeros(len(g), bool)
    ln = pd.to_numeric(g["len_m"], errors="coerce").fillna(g.length).to_numpy()
    geo = g.geometry.values
    st, en = shapely.get_point(geo, 0), shapely.get_point(geo, -1)
    tree = shapely.STRtree(st)
    down = {}
    for i, e in enumerate(en):
        c = [j for j in tree.query(e, predicate="dwithin", distance=JOIN_M) if j != i]
        if c:
            down[i] = max(c, key=lambda j: big.iat[j])
    lk = lakes.to_crs(crs).reset_index(drop=True)
    lk = lk[lk.geometry.notna() & ~lk.geometry.is_empty]
    lk = lk.assign(ha=lk.area / 1e4)
    stop = shapely.union_all(lk.geometry[lk.ha >= PASS_HA].values) if (lk.ha >= PASS_HA).any() else None
    d = dams.to_crs(crs)
    d = d[pd.to_numeric(d["NID_HEIGHT"], errors="coerce") >= DAM_MIN_FT]
    if "NUMBER_OF_LOCKS" in d:      # a dam with a navigation lock holds a run-of-river pool (Bonneville on the Columbia)
        d = d[~(pd.to_numeric(d["NUMBER_OF_LOCKS"], errors="coerce").fillna(0) > 0)]
    if not len(d):
        return out, pd.DataFrame(rows)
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
        starts = np.flatnonzero(~inl & (big.to_numpy() >= RIVER_MIN_KM2) & (shapely.distance(st, sh) <= OUTLET_M)
                                & (shapely.distance(en, sh) > shapely.distance(st, sh)) & ~shapely.within(en, L))
        for i0 in starts:
            a0 = big.iat[int(i0)]
            if lk.ha.at[k] < MIN_HA_PER_KM2 * a0:
                continue
            path, seen, km, i = [], set(), 0.0, int(i0)
            while i is not None and i not in seen and km < WALK_KM:
                if path and inl[i] and stop is not None and geo[i].intersects(stop) and not geo[i].intersects(L):
                    break
                if big.iat[i] > MAX_GROWTH * a0:
                    break
                seen.add(i)
                if not inl[i]:
                    path.append(i)
                    km += ln[i] / 1000
                i = down.get(i)
            if not path:
                continue
            p = np.array(path)
            cum = np.cumsum(ln[p]) / MI
            first = p[(cum - ln[p] / MI) < FIRST_MI]
            share = ln[first][ev[first]].sum() / max(ln[first].sum(), 1.0)
            hits = np.flatnonzero(ev[p])
            ok = share >= EVIDENCE_SHARE and len(hits)
            tw = p[hits[0]:hits[-1] + 1] if ok else p[:0]
            # the river's braids: a reach that starts at a node of the tailwater (a tributary only ends at one) and
            # its next ones until they meet the tailwater again; and a side channel 05_score.py ties to it (side_sid)
            tws = set(int(j) for j in tw)
            for j in list(tws):
                for b in tree.query(en[j], predicate="dwithin", distance=JOIN_M):
                    b, n_ = int(b), 0
                    while b not in tws and not inl[b] and n_ < BRAID_MAX:
                        tws.add(b); n_ += 1
                        b = down.get(b, b)
            if "side_sid" in g and len(tws):
                on = set(g.sid.iloc[list(tws)])
                tws |= set(np.flatnonzero(g["side_sid"].isin(on).to_numpy() & ~inl).tolist())
            tw = [j for j in tw] + sorted(tws - set(int(j) for j in tw))
            new = [j for j in tw if g.sid.iat[j] not in out]
            for j in new:
                out[g.sid.iat[j]] = name
            rows.append(dict(reservoir=name, dam=dam.get("NAME"), dam_ft=dam.get("NID_HEIGHT"), lake_acres=round(lk.ha.at[k] * 2.47105),
                             river=next((n for n in g["name"].iloc[p] if isinstance(n, str)), ""), first_mi_share=round(share, 2),
                             tailwater_mi=round(ln[np.array(new, int)].sum() / MI, 1) if new else 0.0))
    return out, pd.DataFrame(rows)
