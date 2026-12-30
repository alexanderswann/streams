"""West Virginia's own low flow of each stream line (WVDEP's 7Q10 by USGS's regional equations and gauges, inventory rows WV-ec57c081 and
WV-dd8998b9) against our flow class and the cards' late-summer low flow, and both against the places somebody measured:
    AREA=lexington_va python audit/scripts/wv_low_flow.py <project> <the state's lines, a map file>
A 7Q10 (the least mean of seven days in ten years) and a card's figure (a typical summer's least month) are not one number: at 230-650
gauges the second is e^1.03 = 2.8 times the first (handflow.STATS), and is taken so here. The state's lines: tools/flow_lines.py.
2026-12-29: 5,634 mi of our creeks on a line of theirs. The cards say x7.5 what the state's figure comes to; at 42 places measured by hand
the state's is x8.6 too low in the middle, the card with the place hidden x1.82 off and nearer at 35. No card takes the state's.
"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, f"{HERE}/../../scripts"]
from state_flows import TABLE, reaches, said, with_states
NEAR_M, LIKE = 60, np.log(1.35)          # a line of theirs this near, of like drainage, is the reach


def at(points, ln_ka, w):
    """Per point the row of the state's line there (-1: none): the nearest within NEAR_M whose drainage is like its own."""
    import shapely
    out, d = np.full(len(points), -1), np.full(len(points), np.inf)
    i, j = shapely.STRtree(w.geometry.values).query(points, predicate="dwithin", distance=NEAR_M)
    far = shapely.distance(np.asarray(points)[i], w.geometry.values[j])
    ok = np.abs(w.ln_ka.to_numpy(float)[j] - np.asarray(ln_ka)[i]) < LIKE
    for a, b, m in zip(i[ok], j[ok], far[ok]):
        if m < d[a]:
            out[a], d[a] = b, m
    return out


def main(project, lines, states=TABLE):
    import geopandas as gpd
    import handflow as H
    from config import AREA, CRS as crs
    flow = f"{project}/data/raw/{AREA}/_shared/flow"
    w = gpd.read_file(lines).to_crs(crs)
    w["ln_ka"] = np.log(w.DA_sq_mi * 2.58999)
    w = w[np.isfinite(w.ln_ka)].reset_index(drop=True)
    w["low"] = np.log(np.maximum(w.annual_7q10_gage.fillna(w.annual_7q10), H.FLOOR / 2.8)) + H.STATS["M7D10Y"]
    s = reaches(project, AREA, crs)
    s["low_cfs"], s["low_cfs_dry"] = s.dry_cfs, s.dry_cfs_drought
    s = H.on_cards(s, flow)
    ka = s.area_full_km2.fillna(s.area_km2).to_numpy(float)
    k = at(s.geometry.interpolate(.5, normalized=True).values, np.log(ka), w)
    m = s.assign(k=k, ka=ka, mi=s.length / 1609.344)[(k >= 0) & (pd.to_numeric(s.low_cfs) >= 0).to_numpy()]
    v = w.iloc[m.k.to_numpy()]
    m = m.assign(theirs=np.exp(v.low.to_numpy()), q710=v.annual_7q10_gage.fillna(v.annual_7q10).to_numpy(), karst=v.karst_warning.eq("Y").to_numpy(),
                 small=v.drainage_threshold_warning.eq("Y").to_numpy(), regulated=v.regulated.eq("Y").to_numpy())
    print(f"{AREA}: {len(m):,} of our reaches ({m.mi.sum():,.0f} mi) on a line of the state's of like drainage")
    ours = np.log(np.maximum(m.low_cfs.astype(float), H.FLOOR))
    for name, on in (("all", m.sid.notna()), ("its equations' own range, no limestone", ~m.small & ~m.karst & ~m.regulated), ("under their least drainage", m.small), ("limestone", m.karst)):
        d = (ours - np.log(np.maximum(m.theirs, H.FLOOR)))[on]
        print(f"  the card against the state's, {name}: {int(on.sum()):,} reaches, middle x{np.exp(np.median(d)):.2f}, within x2 {np.mean(np.abs(d) < np.log(2)):.0%}, within x4 {np.mean(np.abs(d) < np.log(4)):.0%}")
    m["dry"] = np.where(m.q710 < .01, "under 0.01 cfs", np.where(m.q710 < .1, "0.01 to 0.1", "0.1 or more"))
    print("  miles by our class and the state's 7Q10:\n" + m.pivot_table(index="flow", columns="dry", values="mi", aggfunc="sum", fill_value=0).round(0).astype(int).to_string())
    # who is right, at the places measured: ours with the place hidden, theirs as it is
    if states:
        t = pd.read_csv(states, dtype={"place": str})
        H.pd = with_states(H, flow, t[t["map"].eq(AREA)])
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(crs)
    path = pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    p = H.places(flow, v2, crs)
    H.pd = pd
    r = H.features(s, path, p[p.kind.eq("gauge")])
    q = H.learned(s, r, H.on_reaches(p, r, s.geometry.values), flow)
    q = q[q.use & ~q.aside].reset_index(drop=True)
    g = H.gate(q)
    c = H.hidden(q, "place", g["trend"], g["line"], here=True) if g["trend"] or g["line"] else np.zeros(len(q))
    if g["learned"]:                        # as handflow.gate_learned() judges a place hidden alone
        c = H.with_learned(q, np.clip(c, -H.MOST, H.MOST))
    j = at(q.geometry.values, q.ln_ka, w)
    on = (j >= 0) & q.kind.ne("gauge").to_numpy(bool)
    x = w.iloc[np.maximum(j, 0)]
    theirs, mine = (x.low.to_numpy() - x.ln_ka.to_numpy() + q.ln_ka.to_numpy()), (q.ours + c).to_numpy(float)
    e = q.est.to_numpy(float)
    limy, near = x.karst_warning.eq("Y").to_numpy(), x.gage_stream.eq("Y").to_numpy()
    for name, k in (("all", on), ("3 days or more", on & (q.n >= H.MIN_VISITS).to_numpy()), ("limestone", on & limy), ("no limestone, no gauge of theirs", on & ~limy & ~near)):
        print(f"  measured by hand, {name}: ours (the place hidden) {said((e - mine)[k])}\n    the state's: {said((e - theirs)[k])}; nearer: ours {int((np.abs(e - mine) < np.abs(e - theirs))[k].sum())} of {int(k.sum())}")
    q.drop(columns="geometry").assign(theirs=theirs, mine=mine)[on].to_csv(f"{os.path.dirname(os.path.abspath(lines))}/wv_places.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
