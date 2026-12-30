"""Flows the states' crews measured (tools/stateflows.py; inventory row US-585ce187) against USGS's places and the cards' late-summer low flow (handflow.py), one map:
    AREA=<map> python audit/scripts/state_flows.py <project>          (the built map and its flow folder; the days: data/state_flows.csv.gz)
Three questions: does a state's place say what USGS's says beside it; how far off is the card's figure at the states' places, by USGS's
places alone; and do USGS's places, hidden, come nearer with the states' beside them in the fit. Prints one line a question.
2026-12-29, 14 maps: 1,590 places, 556 with a usual July-October low on a drawn creek, 390 of them where USGS has none: there the cards
are x1.66 off in the middle and lean x1.08 high (the flow model alone: x1.88, x1.47); 166 beside USGS's. The learned flow
(learnedlow.py), whose trees never saw these places, speaks at 113 of the 390: x1.61 with it, x1.63 without, nearer at 58.
"""
import glob, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../../scripts")
SAME_M = 300                # two places this near on creeks of like drainage are one


def reaches(project, area, crs):
    """The map's drawn reaches with what handflow.features() reads (as tools/learned_low/places.py has them)."""
    import geopandas as gpd, pyogrio
    made = f"{project}/output/{area}"
    s = gpd.read_file(f"{made}/streams_drawn.gpkg", columns=["sid"]).to_crs(crs).drop_duplicates("sid")
    s = s.merge(pd.read_csv(f"{made}/stream_reaches_ranked.csv", low_memory=False).drop_duplicates("sid"), on="sid").reset_index(drop=True)
    box = [pd.read_csv(f, low_memory=False) for f in glob.glob(f"{made}/*/flow_streams.csv")]
    box += [pyogrio.read_dataframe(f, read_geometry=False) for f in glob.glob(f"{made}/*/streams_scored.gpkg")]
    for c in ("comid", "flow_src", "water_class", "below_dam", "below_div", "area_km2"):
        if c not in s:
            s[c] = pd.concat([z[["sid", c]] for z in box if c in z]).drop_duplicates("sid").set_index("sid")[c].reindex(s.sid).to_numpy()
    if "flow_from" not in s:
        s["flow_from"] = None
    return s


def with_states(H, flow, t):
    """handflow.places() reads the states' days as if USGS had waded there: pandas' reader, for its two tables, with t's rows after them."""
    class pd_:
        def __getattr__(self, k):
            return getattr(pd, k)

        def read_csv(self, f, *a, **k):
            d = pd.read_csv(f, *a, **k)
            if str(f).endswith(H.HAND):
                d = pd.concat([d, t.rename(columns={"place": "site_no"})[["site_no", "date", "cfs"]]], ignore_index=True)
            if str(f).endswith(H.SITES):
                x = t.drop_duplicates("place")
                d = pd.concat([d, pd.DataFrame(dict(site_no=x.place, name=x["name"], lat=x.lat, lon=x.lon, area_km2=pd.to_numeric(x.drainage_sqmi) * 2.58999))], ignore_index=True)
            return d
    return pd_()


def said(e):
    import handflow as H
    e = np.asarray(e, float)
    if not len(e):
        return "none"
    a = H.errors(e)
    return f"{len(e)} places, typical error x{a[0]:.2f}, card / measured x{a[1]:.2f}, rms {a[2]:.2f}"


def card(H, g, m, u, w):
    """The correction handflow.correct() gives the cards at the places w, by the places u alone (m: fit() of them, None without)."""
    base = np.clip(H.predict(m, w), -H.MOST, H.MOST) if m else np.zeros(len(w))
    c, at = H.measured(u, w, base) if len(u) else (base, np.full(len(w), -1))
    if not g.get("learned"):
        return c
    like = (at < 0) & w.free.to_numpy(bool) & np.isfinite(w.learned.to_numpy(float)) & (H.half_share(w) > 0)
    return np.where(like, H.with_learned(w, base), c)


TABLE = f"{HERE}/../../data/state_flows.csv.gz"


def main(project, out=None):
    import geopandas as gpd, shapely
    import handflow as H
    from config import AREA, CRS as crs
    flow = f"{project}/data/raw/{AREA}/_shared/flow"
    t = pd.read_csv(TABLE, dtype={"place": str})
    t = t[t["map"].eq(AREA)]
    s = reaches(project, AREA, crs)
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(crs)
    path = pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    p0 = H.places(flow, v2, crs)
    H.pd = with_states(H, flow, t)
    p1 = H.places(flow, v2, crs)
    H.pd = pd
    r = H.features(s, path, p0[p0.kind.eq("gauge")])
    q1 = H.learned(s, r, H.on_reaches(p1, r, s.geometry.values), flow)       # (the states' places: the trees never saw them)
    q1 = q1[q1.use & ~q1.aside].reset_index(drop=True)
    q1["state"] = q1.site.isin(set(t.place))
    u, w = q1[~q1.state].reset_index(drop=True), q1[q1.state].reset_index(drop=True)
    j = shapely.STRtree(u.geometry.values).query_nearest(w.geometry.values, max_distance=SAME_M, all_matches=False) if len(w) and len(u) else np.zeros((2, 0), int)
    j = j[:, np.abs(w.ln_ka.to_numpy(float)[j[0]] - u.ln_ka.to_numpy(float)[j[1]]) < np.log(1.35)]
    print(f"{AREA}: {t.place.nunique()} places of the states', {len(w)} with a usual July-October low on a drawn creek ({int((w.n >= H.MIN_VISITS).sum())} by 3 days or more); "
          f"USGS has {len(u)}; {len(set(j[0]))} stand at one of USGS's")
    e = (w.est.to_numpy(float) - w.ln_ka)[j[0]].to_numpy(float) - (u.est.to_numpy(float) - u.ln_ka)[j[1]].to_numpy(float)
    print(f"  {AREA} beside USGS's: {said(e)}")                          # (here the "card" is USGS's own figure)
    new = np.setdiff1d(np.arange(len(w)), j[0])
    g = H.gate(u) if len(u) else dict(trend=False, line=False, learned=False)
    m = H.fit(u, g["trend"], g["line"]) if len(u) and (g["trend"] or g["line"]) else None
    c = card(H, g, m, u, w)
    e = (w.est - w.ours).to_numpy(float)
    n3 = np.array([k for k in new if w.n[k] >= H.MIN_VISITS], int)
    if g.get("learned"):
        print(f"  {AREA} new places, the card without what the trees learned: {said((e - card(H, dict(g, learned=False), m, u, w))[new])}")
    print(f"  {AREA} new places, the model: {said(e[new])} | the card: {said((e - c)[new])} | by 3 days or more, the card: {said((e - c)[n3])}")
    # USGS's places hidden, without and with the states' in the fit
    if g["trend"] or g["line"]:
        by, a = ("path", dict(trend=True, line=False)) if g["trend"] else ("place", dict(trend=False, line=True))
        e0 = (u.est - u.ours - H.hidden(u, by, **a)).to_numpy(float)
        z = q1.reset_index(drop=True)
        e1 = (z.est - z.ours - H.hidden(z, by, **a)).to_numpy(float)[~z.state.to_numpy(bool)]
        print(f"  {AREA} USGS's hidden ({by}): {said(e0)} | with the states': {said(e1)}")
    if out:
        w.drop(columns="geometry").assign(new=np.isin(np.arange(len(w)), new), e=e, c=c, c0=card(H, dict(g, learned=False), m, u, w)).to_csv(f"{out}/checked_{AREA}.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
