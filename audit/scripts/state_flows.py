"""The places other agencies' crews measured (handflow.states(); the days: tools/stateflows.py) against the cards' late-summer low flow, one map:
    AREA=<map> python audit/scripts/state_flows.py <project>          (the built map and its flow folder)
    AREA=<map> python audit/scripts/state_flows.py <project> check    (the check set: the programs that count nowhere)
The check set: Idaho's and Wyoming's readings stay out of the cards (data/state_flow_programs.csv), so they can judge every change to them.
Each is brought to the usual low by the gauges of its day, as any other's (handflow.places()), and held against the model, the cards by the
project's code ("today") and by this tree's ("new"), at all its places and at those off the gauged lines, where the trend and the learned
figure speak. First run by the overview, 2026-12-29, on Jackson. A program's own errors stand in all three alike.
Two questions: how far off would the card be at their places, by USGS's places alone; and do USGS's places, hidden, come nearer with
theirs beside them in the fit. Prints one line a question. Whether a program's readings may count at all is tools/stateflow_programs.py's,
against the gauges of the same day.
"""
import glob, os, subprocess, sys, tempfile
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("CODE") or f"{HERE}/../../scripts")           # (CODE: another tree's scripts, for "today")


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
    # (the yearly mean as 06_map.py has it before the cards' step: the finished table's is already the gauges' own where they correct it, and a spring creek then no longer looks fed)
    import streamspecs
    s["q_ann_cfs"] = streamspecs.mean_flow(s.comid.to_numpy(), s.area_full_km2.fillna(s.area_km2).to_numpy(float), streamspecs.nhdplus_flows(f"{project}/data/raw/{area}/_shared/flow"))
    return s


def drawn(project, area):
    """The map's reaches as 06_map.py hands them to handflow.on_cards(): with what cardflow.on_cards() set on them."""
    import config
    raw, derived = f"{project}/data/raw/{area}", f"{project}/data/derived/{area}"
    config.RAW_ROOT, config.SHARED, config.DERIVED_ROOT, config.SHARED_DERIVED = raw, f"{raw}/_shared", derived, f"{derived}/_shared"
    config.MAP_OUT = f"{project}/output/{area}"
    import cardflow
    made = f"{project}/output/{area}"
    s = reaches(project, area, config.CRS)
    t = pd.concat([pd.read_csv(f, low_memory=False, dtype={"gauge_site": str}) for f in glob.glob(f"{made}/*/flow_streams.csv")]).drop_duplicates("sid").set_index("sid")
    for c in t.columns.difference(s.columns):
        s[c] = t[c].reindex(s.sid).to_numpy()
    s = s.drop(columns=[c for c in ("flow_from", "low_cfs", "low_cfs_dry") if c in s])
    gauge = t.gauge_site.dropna().to_dict() if "gauge_site" in t else {}
    return cardflow.on_cards(s, gauge, made, config.has("tnc_flows"))


def cards(project, area, out):
    """The cards' figures by the code of this run (CODE), a row a reach."""
    import handflow as H
    z = H.on_cards(drawn(project, area), f"{project}/data/raw/{area}/_shared/flow")
    pd.DataFrame(z.drop(columns="geometry")).to_pickle(out)


def left_out(project, area, today=None, new=None):
    """The check set's places on the map with what the model, today's card and the new one have there: a table."""
    import geopandas as gpd
    import handflow as H
    from config import CRS as crs
    s = drawn(project, area)
    flow = f"{project}/data/raw/{area}/_shared/flow"
    t = pd.read_csv(H.STATES.replace("state_flows.csv.gz", "state_flow_programs.csv"))
    names = np.array([H.creek(n) for n in s["name"]], object)
    km2, mean = s.area_full_km2.fillna(s.area_km2).to_numpy(float), pd.to_numeric(s.q_ann_cfs).to_numpy(float)
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg").to_crs(crs)
    path = pd.read_csv(f"{flow}/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    rows = []
    for who in t.program[t.counts.eq("no")]:
        more = H.states(names, s.geometry.values, km2, mean, crs, programs=[who])
        if not len(more):
            continue
        p = H.places(flow, v2, crs, more)
        r = H.features(s, path, p[p.kind.eq("gauge")])
        q = H.on_reaches(p, r, s.geometry.values)
        theirs = q.path[q.use & q.kind.ne("state") & q.path.notna()]
        off = (q.free & (q.keep < 0.5) & ~q.path.isin(theirs)).to_numpy(bool)         # (no place of USGS's on its river line)
        k = (q.kind.eq("state") & q.use).to_numpy(bool)
        at = q.row[k].to_numpy(int)
        by = np.log(q.ka[k].to_numpy(float) / r.ka.to_numpy(float)[at])
        x = pd.DataFrame(dict(program=who, site=q.site[k], name=q["name"][k], sq_mi=q.ka[k] / 2.59, elev_ft=pd.to_numeric(s.elev_m).to_numpy(float)[at] * 3.28084,
                              days=q.days[k], off=off[k], row=at, est=q.est[k], ours=q.ours[k]))
        for c, f in (("today", today), ("new", new)):
            if f:
                z = pd.read_pickle(f).set_index("sid")
                x[c] = np.log(np.maximum(pd.to_numeric(z.low_cfs.reindex(s.sid)).to_numpy(float)[at], H.FLOOR)) + by
                x[f"{c}_from"] = z.low_from.reindex(s.sid).to_numpy(object)[at]
        rows.append(x)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def check(project, area, keep=None):
    """The check set against the model, today's cards and the new ones; keep: a folder for the tables."""
    folder = keep or tempfile.mkdtemp()
    f = {c: f"{folder}/cards_{c}_{area}.pkl" for c in ("today", "new")}
    for c, code in (("today", f"{project}/scripts"), ("new", "")):
        env = dict(os.environ, AREA=area, CODE=code, PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run([sys.executable, "-W", "ignore", __file__, project, "cards", f[c]], env=env, capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(done.stderr[-1500:])
    x = left_out(project, area, f["today"], f["new"])
    if not len(x):
        print(f"{area}: no place of a program that counts nowhere")
        return
    for who, y in x.groupby("program"):
        for what, z in (("all", y), ("off the gauged lines", y[y.off])):
            if len(z):
                e = {c: (z.est - z[c]).to_numpy(float) for c in ("ours", "today", "new")}
                nearer = int((np.abs(e["new"]) < np.abs(e["today"]) - 0.05).sum()), int((np.abs(e["new"]) > np.abs(e["today"]) + 0.05).sum())
                print(f"{area} {who} {what}: the model {said(e['ours'])} | today {said(e['today'])} | new {said(e['new'])} | nearer at {nearer[0]}, further at {nearer[1]}")
    if keep:
        x.to_csv(f"{keep}/check_{area}.csv", index=False)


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
    if g.get("learned"):
        like = w.free.to_numpy(bool) & np.isfinite(w.learned.to_numpy(float)) & (H.half_share(w) > 0)
        left = 1 - np.clip(H.measured_share(u, w) / H.MOSTLY, 0, 1) if len(u) else 1.0
        base = np.where(like, H.with_learned(w, base, left), base)
    return H.measured(u, w, base)[0] if len(u) else base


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
    if sys.argv[2:3] == ["cards"]:
        cards(sys.argv[1], os.environ["AREA"], sys.argv[3])
    elif sys.argv[2:3] == ["check"]:
        check(sys.argv[1], os.environ["AREA"], *sys.argv[3:4])
    else:
        main(*sys.argv[1:3])
