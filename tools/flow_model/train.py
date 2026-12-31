"""Train the flow model for one map and fill every stretch of it: one command, the same for every map.

    <the project's Python> train.py <area> --built output/<area> --out data/today [--hide closed]

reads   the finished map (its stretches), places.npz (the country's natural gauges and the places measured by hand), EPA
        StreamCat for the map's segments (fetched once, kept in --keep), PRISM's grid (--prism), range.json (range.py)
writes  <out>/<area>_flow.csv.gz.b64   a row a stretch: sid; l: 100 x ln cfs of the year's middle; s: which of the year's
                                       shapes; k: how sure (0 surest); x: 1 no figure; y, o, a, t, p: what the news of the
                                       live gauges is weighed by (degrees, 100 x ln km2, warmth x 10, 100 x ln rain); v: the gauged river it lies on, 0 none
        <out>/<area>_flow.json         the shapes, the ranges, the live gauges with their usual flow, the test
and keeps what other steps wrote there about dams, side arms and springs (w, r, g, q, m, f)."""
import argparse, base64, glob, gzip, io, json, os, sys, time
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import describe, flowlearn as FL, rocks, stretches as S

SHAPES, FITTED = 300, dict(miles=60.0, size=6 * np.log(10), warmth=3.1, rain=.36, noise=.08, mean=4.0, reach=60.0, river=.25, river_size=3.0)
KEEP = ["w", "r", "g", "q", "m", "f"]


def held(folder, name):
    """StreamCat's rows kept by steps/a2_streamcat.py"""
    f = sorted(glob.glob(f"{folder}/{name}_[0-9]*.pkl"))
    d = pd.concat([pd.read_pickle(p) for p in f]).drop_duplicates("comid").set_index("comid")
    return d[~d.index.duplicated()]


def own_gauges(P, s, area, out):
    """(place, stretch) of the map's natural gauges and hand-measured places, by the stretch each stands on"""
    at = pd.Series(np.arange(len(s)), index=s.sid)
    i = np.flatnonzero((P.map == area) & ~out & (P.sid != ""))
    j = at.reindex(P.sid[i]).values
    ok = np.isfinite(j)
    return i[ok], j[ok].astype(int)


def fill(P, s, X, four, box, out, area, cold=None, shale=None, spring=None):
    """ln cfs of every stretch at the 24 half-months, how sure (the spread of its like places), and which were measured"""
    km = s.km2.values
    y, q = FL.usual(P, X, four, s.lat, s.lon, km, box, out, FL.limestone(P.names, X, s.carb_ws.values if "carb_ws" in s else None), cold, shale, spring)
    i, j = own_gauges(P, s, area, out)
    fixed = np.zeros(len(s), bool)
    # a place measured by hand brings its late-summer level, the more visits the more of it; a gauge its own year
    h = ~P.gauge[i] & P.known[i]
    share = P.visits[i[h]] / (P.visits[i[h]] + 2)
    y[j[h]] += (share * (P.low[i[h]] - y[j[h]][:, FL.SUMMER].min(1)))[:, None] * FL.LATE
    g = P.full[i] & (P.years[i] >= 3)
    y[j[g]] = P.t24[i[g]]                      # a square km carries what it does at the gauge
    fixed[j[g]] = True
    y, moved = FL.along(y, km, s.down.values, fixed)
    return y + np.log(km)[:, None], q[:, 1] - q[:, 0], fixed, moved


def before(folder, area, s):
    """ln cfs of the table the map had before, stretch by stretch at the 24 half-months; nan where it had none"""
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{folder}/{area}_flow.csv.gz.b64").read()))), dtype={"g": str}).drop_duplicates("sid").set_index("sid").reindex(s.sid)
    c = np.array(json.load(open(f"{folder}/{area}_flow.json"))["shapes"], float) / 100
    if d.l.notna().mean() < .9:
        raise SystemExit(f"{area}: the table before knows {d.l.notna().mean():.0%} of the stretches: another build's numbers")
    return d.l.values[:, None] / 100 + c[d.s.fillna(0).astype(int)]


def wade(folder, area, s, built, R):
    """for the words about wading only: how many times its figure a creek may carry at the most (json wade: top[limestone][size]
    [season][water]), and each stretch's limestone class (c). The range on the card is told on all days; on small creeks its top
    finds fewer of the days on which wading was dangerous than the wider one before it did, and a warning goes only where a
    measurement backs that. So the tops of the table to be replaced stay beside it (else the common ones, range.json), and the
    wider of the two counts: at hidden gauges 90, 92 and 96 of 100 such days (under 5, 5 to 15, over 15 sq mi) against 88, 91
    and 95 (steps/t30_wade.py)"""
    f = f"{built}/stream_reaches_ranked.csv"
    has = "carb_ws" in pd.read_csv(f, nrows=0).columns
    c = (pd.read_csv(f, usecols=["sid", "carb_ws"], low_memory=False).drop_duplicates("sid").set_index("sid").carb_ws.reindex(s.sid).fillna(0).values >= .3 if has else np.zeros(len(s), bool)).astype(int)
    if not (folder and folder != "none" and os.path.exists(f"{folder}/{area}_flow.json")):
        return R["wade"], c
    j = json.load(open(f"{folder}/{area}_flow.json"))
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{folder}/{area}_flow.csv.gz.b64").read())))).drop_duplicates("sid").set_index("sid").reindex(s.sid)
    if "wade" in j:
        return j["wade"], np.where(d.c.notna(), d.c.fillna(0), c).astype(int)
    if len(j["range"]) != 2:
        raise SystemExit(f"{area}: the table before has neither wade nor the two classes of limestone")
    top = [[[[q[1] for q in w] for w in a] for a in k] for k in j["range"]]
    return dict(sq_mi=j["sq_mi"], top=top), np.where(d.k.notna(), d.k.fillna(0), c).astype(int)


def kept(R, j, test):
    """a map that keeps its usual flow keeps the range told for it too: the new one was learned with the new usual flow, and on
    Virginia's creeks under 25 sq mi it held 68 of 100 July-October days round the old one, the old range 85 (steps/t34_ranges.py).
    Its classes are then the old ones: limestone or not. With no live gauge near: the widest of the new ones"""
    if (test or {}).get("usual") != "before" or len(j["range"]) != 2:
        return R, test, False
    return dict(R, range=j["range"], sq_mi=j["sq_mi"], inside=j["inside"], still=[R["still"][-1]] * 2), dict(test, wide=1.0), True


def on_cards(Q, low, keep):
    """the late-summer low the cards show stands (one low flow on a card): the same cfs added or taken all year, never under
    that low. low: cfs, nan where a card has none; keep: stretches with a gauge's own year"""
    l0 = Q[:, FL.SUMMER].min(1)
    lo = np.log(np.where(low >= .03, low, np.nan))
    k = np.flatnonzero(np.isfinite(lo) & ~keep & (abs(lo - l0) > np.log(1.02)))
    Q[k] = np.log(np.maximum(np.exp(Q[k]) + (np.exp(lo[k]) - np.exp(l0[k]))[:, None], np.exp(lo[k])[:, None]))
    return len(k)


def shapes(Q):
    from scipy.cluster.vq import kmeans2, vq
    mid = Q.mean(1)
    d = Q - mid[:, None]
    some = np.random.default_rng(0).permutation(len(d))[:20000]
    c, _ = kmeans2(d[some], min(SHAPES, len(some)), iter=40, minit="++", seed=1)
    at = vq(d, c)[0]
    c = np.array([np.median(d[at == k], 0) if (at == k).any() else c[k] for k in range(len(c))])
    return mid, at, c


def below(file, area, s):
    """the stretches somebody else knows to lie below a dam (columns map, lat, lon, sq_mi, and what: "page: below ..."), found by
    place and size: a list made on another build numbers them otherwise"""
    d = pd.read_csv(file)
    d = d[(d["map"] == area) & d.what.astype(str).str.startswith("page: below")]
    at = S.standing(s, s.line.values, d.lat.values, d.lon.values, d.sq_mi.values.clip(.05) * 2.59, np.full(len(d), ""))
    return s.sid.isin(set(at) - {""}).values


def gauges(P, s, area, box, out, dam):
    """the gauges that still report within 150 miles, with what the news is weighed by and their own usual flow"""
    w_, s_, e_, n_ = box
    near = np.hypot(*(P.xy - FL.plane(np.clip(P.lat, s_, n_), np.clip(P.lon, w_, e_))).T) <= FL.REACH
    k = np.flatnonzero(near & P.full & P.live & ~out)
    nm = list(P.names)
    warm, rain = P.x[:, nm.index("tmean9120")], P.x[:, nm.index("precip9120")]
    k = k[np.isfinite(warm[k]) & np.isfinite(rain[k])]
    mine = pd.Series(np.arange(len(s)), index=s.sid)
    on = {i: mine[P.sid[i]] for i in k if P.map[i] == area and P.sid[i] in mine.index}
    number = {r: n + 1 for n, r in enumerate(sorted({P.river[i] for i in k}))}
    k = np.array([i for i in k if i not in on or not dam[on[i]]], int)      # a gauge below a dam tells what the dam lets out
    river = S.rivers(s.down.values, s.km2.values, [on[i] for i in on if i in set(k)], [number[P.river[i]] for i in on if i in set(k)])
    return river, {str(P.site[i]): [round(float(P.lat[i]), 4), round(float(P.lon[i]), 4), round(float(P.size[i]), 3), round(float(warm[i]), 2), round(float(rain[i]), 3),
                             P.sid[i] if i in on else "", np.round(100 * (P.t24[i] + P.size[i])).astype(int).tolist(), number[P.river[i]]] for i in k}


def alone(test):
    """for a card: under how many sq mi it gives the range without a number (15, unless the small creeks stand their own test),
    and under how many no hidden gauge stood, so that the range is untested there too"""
    t = test or {}
    small = t.get("small") or {}
    good = small.get("gauges", 0) >= 8 and (small.get("within50") or 0) >= 60
    return {**({} if good else dict(alone=15)), **({k: v for k, v in [("untested", t.get("least"))] if v})}


def write(folder, area, s, X, Q, spread, no, dam, G, river, R, wading, test=None, classes=None, about="tools/flow_model"):
    mid, at, c = shapes(Q)
    f, old = f"{folder}/{area}_flow.csv.gz.b64", None
    if os.path.exists(f):
        old = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f).read()))), dtype={"g": str}).drop_duplicates("sid").set_index("sid").reindex(s.sid)
    d = pd.DataFrame(dict(sid=s.sid, l=np.round(100 * mid).astype(int), s=at, k=np.searchsorted(R["spread"], spread, "right") if classes is None else classes, x=no.astype(int),
                          y=np.round(s.lat.astype(float), 3), o=np.round(s.lon.astype(float), 3), a=np.round(100 * np.log(s.km2)).astype(int),
                          t=np.round(10 * X.tmean9120.values), p=np.round(100 * X.precip9120.values)))
    d[["t", "p"]] = d[["t", "p"]].fillna(d[["t", "p"]].median()).astype(int)
    d["v"], d["c"] = river, wading[1]
    if old is not None:
        for k in KEEP:
            if k in old:
                d[k] = old[k].fillna(0).values if k == "f" else old[k].values
    d["w"] = np.where(dam, "d", d.w.values if "w" in d else None)      # why no figure: d below a dam (s a side arm, c clay: the page's own steps)
    b = base64.b64encode(gzip.compress(d.to_csv(index=False).encode(), 9, mtime=1)).decode()
    os.makedirs(folder, exist_ok=True)
    open(f, "w").write("\n".join(b[i:i + 100] for i in range(0, len(b), 100)) + "\n")
    p, extra = f"{folder}/{area}_flow.json", {}
    if os.path.exists(p):
        extra = {k: v for k, v in json.load(open(p)).items() if k in ("big", "river")}
    wide = (test or {}).get("wide", 1.0)       # a map whose hidden gauges fall out of the common range too often: drawn out
    drawn = lambda v, f: np.round(np.clip(np.array(v) ** f, .01, 99), 2).tolist() if f > 1 else v
    share = dict(R["share"], range=drawn(R["share"]["range"], ((test or {}).get("share") or {}).get("wide", 1.0)))
    j = dict(about=f"the usual flow of each stretch through the year, learned from the country's natural gauges and the places measured by hand, and how sure a day's figure is: {about}",
             shapes=np.round(100 * c).astype(int).tolist(), range=drawn(R["range"], wide), still=drawn(R["still"], wide), share=share, sq_mi=R["sq_mi"], water=R["water"], spread=R["spread"], inside=R["inside"],
             like=FITTED, gauges=G, test=test, **alone(test), **extra, wade=wading[0],
             figures=dict(stretches=len(s), without=int(X.isna().any(axis=1).sum())))      # how many are described without the soil and climate figures
    json.dump(j, open(p, "w"), separators=(",", ":"))
    return d


def main():
    a = argparse.ArgumentParser()
    a.add_argument("area"), a.add_argument("--built", required=True), a.add_argument("--out", required=True)
    a.add_argument("--keep", required=True), a.add_argument("--prism", required=True), a.add_argument("--range", default=f"{HERE}/range.json")
    a.add_argument("--before", default="", help="a folder with the map's table before this model: where the hidden rivers show the new usual flow worse (tests.json: usual = third, half, before), it counts a third or half or stands (none: the new one all the same)")
    a.add_argument("--below", default="", help="a list of stretches below dams (map, lat, lon, sq_mi, what) to mark beside the map's own")
    a.add_argument("--cards", action="store_true", help="set on the low flow the map's cards show (until the map is built with this model's)")
    a.add_argument("--places", default=f"{HERE}/places.npz"), a.add_argument("--hide", default="")
    a.add_argument("--springs", default="", help="springs with a flow on record (lat, lon, cfs); else the project's data/spring_flows.csv.gz")
    a.add_argument("--raw", default="", help="the map's data/raw/<map>/_shared (measured water temperatures, river lines); else beside --built")
    o, t0 = a.parse_args(), time.time()
    describe.PRISM = o.prism
    P = FL.Places(o.places)
    s = S.table(o.built)
    on = np.flatnonzero(P.map == o.area)
    was = P.sid[on].astype(str)
    now = S.standing(s, s.line.values, P.lat[on], P.lon[on], np.exp(P.size[on]), was)
    P.sid = P.sid.astype(object)
    P.sid[on] = now
    print(f"{len(on)} gauges and measured places on the map; {int((now == '').sum())} stand on no stretch, {int(((now != was) & (now != '')).sum())} on another number than before")
    X, four, how = S.described(s, held(o.keep, o.area), held(o.keep, f"area_{o.area}"))
    assert list(X.columns) == list(P.names)
    print(f"{o.area}: {len(s):,} stretches; described by their segment's basin {np.mean(how == 0):.0%}, its own land {np.mean(how == 1):.0%}, neither fits {np.mean(how == 2):.1%} ({time.time() - t0:.0f} s)")
    box = (s.lon.min(), s.lat.min(), s.lon.max(), s.lat.max())
    out = np.zeros(P.n, bool)
    if o.hide:                               # "closed": the rivers kept for the last test; or a table of sites (column site), and them too
        out = P.closed.copy()
        if o.hide != "closed":
            out |= np.isin(P.river, np.unique(P.river[np.isin(P.site, pd.read_csv(o.hide, dtype={"site": str}).site)]))
    raw = o.raw or os.path.normpath(f"{os.path.realpath(o.built)}/../../data/raw/{o.area}/_shared")
    cold = S.map_cold(s, o.built, raw)
    print(f"a thermometer on the creek's own line: {(cold != 0).sum():,} stretches, {s.len_m[cold != 0].sum() / s.len_m.sum():.0%} of the miles" if "len_m" in s else f"a thermometer on the creek's own line: {(cold != 0).sum():,} stretches")
    shale = rocks.shale(s.line.values, s.down.values, s.km2.values, f"{o.built}/bedrock.gpkg")
    spring = rocks.fed_by(s.line.values, s.down.values, s.km2.values, o.springs or f"{os.path.normpath(HERE + '/../..')}/data/spring_flows.csv.gz")
    print(f"on shale by over three tenths: {(shale > .3).mean():.0%} of the stretches; below a spring with a flow on record: {(spring > 0).mean():.0%}")
    Q, spread, fixed, moved = fill(P, s, X.values, four, box, out, o.area, cold, shale, spring)
    no = (s.below_dam.notna() & (s.below_dam.astype(str) != "False")).values | s.below_div.notna().values if "below_dam" in s else np.zeros(len(s), bool)
    print(f"filled: {int(fixed.sum())} stretches with a gauge's own year, {int(moved.sum())} lifted by what flows in ({time.time() - t0:.0f} s)")
    test = (json.load(open(f"{HERE}/tests.json")) if os.path.exists(f"{HERE}/tests.json") else {}).get(o.area)
    share = {"before": 1.0, "half": .5, "third": 1 / 3}.get((test or {}).get("usual"), 0)
    if share and o.before != "none":
        if not o.before:
            raise SystemExit(f"{o.area}: the hidden rivers show that the usual flow before counts here: give its folder (--before)")
        q = before(o.before, o.area, s)
        k = np.isfinite(q).all(1) & ~fixed
        Q[k] += share * (q[k] - Q[k])
        print(f"the usual flow the map had before counts {share:.0%} on {int(k.sum()):,} stretches")
    if o.cards:
        print(f"set on the cards' low flow: {on_cards(Q, s.low_cfs.values.astype(float), fixed):,} stretches")
    dam = no.copy()
    f = f"{o.out}/{o.area}_flow.csv.gz.b64"
    if os.path.exists(f):                    # where the page's own steps say why a stretch has no figure, that stands
        old = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f).read())))).drop_duplicates("sid").set_index("sid").reindex(s.sid)
        if "x" in old:
            known = old.x.notna().values         # (a table carried over from another build has no row for a stretch it didn't find: the build's word there)
            no = np.where(known, (old.x == 1).values, no)
            dam = np.where(known, no & (old.w == "d").values, dam) if "w" in old else no
    if o.below:
        more = below(o.below, o.area, s)
        print(f"below a dam by the list given: {int((more & ~no).sum())} stretches more")
        no, dam = no | more, dam | more
    river, G = gauges(P, s, o.area, box, out, dam)
    R = json.load(open(o.range))
    wading, old_range = wade(o.before, o.area, s, o.built, R), False
    if share == 1 and o.before != "none":
        R, test, old_range = kept(R, json.load(open(f"{o.before}/{o.area}_flow.json")), test)
        print("the range told for the usual flow it keeps stays with it" if old_range else "the table before has the new range: that one stays")
    d = write(o.out, o.area, s, X, Q, spread, no, dam, G, river, R, wading, test, wading[1] if old_range else None)
    np.savez_compressed(f"{o.keep}/filled_{o.area}.npz", sid=np.array([str(x) for x in s.sid]), Q=Q.astype("f4"), spread=spread, fixed=fixed, km2=s.km2.values)
    print(f"{len(G)} live gauges; no figure on {int(d.x.sum()):,} stretches; {os.path.getsize(f) / 1e6:.2f} MB ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
