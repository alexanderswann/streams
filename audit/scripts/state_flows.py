"""The places other agencies' crews measured (handflow.states(); the days: tools/stateflows.py) against the cards' late-summer low flow, one map:
    AREA=<map> python audit/scripts/state_flows.py <project>          (the built map and its flow folder)
Two questions: how far off would the card be at their places, by USGS's places alone; and do USGS's places, hidden, come nearer with
theirs beside them in the fit. Prints one line a question. Whether a program's readings may count at all is tools/stateflow_programs.py's,
against the gauges of the same day.
"""
import glob, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../../scripts")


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


def all_places(H, flow, v2, crs, s):
    """handflow.places() of the map's reaches s, USGS's and the other agencies'."""
    names = np.array([H.creek(n) for n in s["name"]], object)
    return H.places(flow, v2, crs, H.states(names, s.geometry.values, s.area_full_km2.fillna(s.area_km2).to_numpy(float), pd.to_numeric(s.q_ann_cfs).to_numpy(float), crs))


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


def main(project, out=None):
    import geopandas as gpd
    import handflow as H
    from config import AREA, CRS as crs
    flow = f"{project}/data/raw/{AREA}/_shared/flow"
    s = reaches(project, AREA, crs)
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(crs)
    path = pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    p = all_places(H, flow, v2, crs, s)
    r = H.features(s, path, p[p.kind.eq("gauge")])
    q = H.learned(s, r, H.on_reaches(p, r, s.geometry.values), flow)
    q = q[q.use & ~q.aside].reset_index(drop=True)
    state = q.kind.eq("state").to_numpy(bool)
    u, w = q[~state].reset_index(drop=True), q[state].reset_index(drop=True)
    print(f"{AREA}: {len(w)} places of other agencies' with a usual July-October low ({int((w.n >= H.MIN_VISITS).sum())} by 3 days or more); USGS has {len(u)}; "
          f"not read: {'; '.join(f'{n} ({k})' for k, n in p.attrs['left'].items()) or 'none'}")
    if not len(w) or not len(u):
        return
    g = H.gate(u)
    c = card(H, g, H.fit(u, g["trend"], g["line"]) if g["trend"] or g["line"] else None, u, w)
    e, n3 = (w.est - w.ours).to_numpy(float), (w.n >= H.MIN_VISITS).to_numpy()
    print(f"  {AREA} their places, by USGS's alone: the model {said(e)} | the card: {said(e - c)} | by 3 days or more, the card: {said((e - c)[n3])}")
    if g["trend"] or g["line"]:             # USGS's places hidden, without and with theirs in the fit
        by, a = ("path", dict(trend=True, line=False)) if g["trend"] else ("place", dict(trend=False, line=True))
        e0 = (u.est - u.ours - H.hidden(u, by, **a)).to_numpy(float)
        e1 = (q.est - q.ours - H.hidden(q, by, **a)).to_numpy(float)[~state]
        print(f"  {AREA} USGS's hidden ({by}): {said(e0)} | with theirs: {said(e1)}")
    if out:
        w.drop(columns="geometry").assign(e=e, c=c).to_csv(f"{out}/checked_{AREA}.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
