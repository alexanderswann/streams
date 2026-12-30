"""Fits and tests how likely each kind of trout is (scripts/troutkinds.py; data/trout_kinds.json), every number through the function
that fills the map, on the reaches the map draws.

    python tools/trout_kinds/fit.py <folder of tables> [--save]

The folder holds, for each map, <map>_{V,T,H,other,lists,reach}.pkl (troutkinds.surveys(), place(), told(), lists() and the reach
table). Two hidden tests, their bar set before either was looked at (very likely: 9 of 10 surveys find the kind; likely 2 of 3;
unlikely 1 of 10 at most; one creek one vote):
  basins   a tenth of the river basins at a time is hidden, every survey, list, photo and stocking of it: what the map says of a creek
           nobody has a record of
  later    a creek's later survey, hidden, from its earlier ones, with the weights of the other basins; and a survey on a creek that
           its state lists as wild or native water of the kind, by another agency than the list's
The words' limits (cuts) are chosen on the basins the model was fitted on, never on the hidden ones.

Surveys are not made at random, and that is met four ways:
  open     many sources hold the finds alone, or go where the trout are ("USGS brook trout survey": brook trout on every visit). A source
           is open where it has visits to 10 creeks or more and found no trout at all on 1 visit in 10 or more. The others teach the
           model what water the kind lives in, through a term of their own (sought) that is left out when the map is filled; the
           words' limits are set and judged on the open ones
  tells    for a creek that already has a record (the later surveys), a source also counts where it is known to write down that the kind
           was not there: 10 creeks or more, and the kind missing on 1 visit in 20 or more (Pennsylvania's surveys go to trout water,
           and say which trout were not in it)
  weights  each test is also read with the surveys weighted to the map's own mix of reaches (size, warmth, slope)
  lot      and on the EPA's sites, which were drawn by lot
  all      and on every survey, whoever made it"""
import json, os, pickle, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
os.environ.setdefault("AREA", "lexington_va")
import troutkinds as K

REGIONS = {"East": "central_pa se_pa lexington_va w_nc smokies n_georgia ne_ct central_vt".split(),
           "Rockies": ["jackson"], "Pacific": "or_cascades shasta_lassen feather_yuba s_sierra la".split()}
OWN_LIST = r"(?i)VA DWR|PFBC|class a|Vermont|VT ANR|CT DEEP|MassWildlife|WVDNR|NCWRC|grsm|GRSM|National Park|GA DNR|WGFD|IDFG|ODFW|WDFW|CDFW"      # the lists' makers
WANT = (0.90, 2 / 3, 0.10)
FOLDS = 10


def load(folder, areas):
    out = {}
    for a in areas:
        if os.path.exists(f"{folder}/{a}_V.pkl"):
            out[a] = {x: pickle.load(open(f"{folder}/{a}_{x}.pkl", "rb")) for x in ("V", "T", "H", "other", "lists", "reach")}
            out[a]["reach"] = out[a]["reach"].set_index("sid", drop=False)
    return out


def logit(X, y, w, ridge=2.0):
    b, P = np.zeros(X.shape[1]), np.eye(X.shape[1]) * ridge
    P[0, 0] = 1e-6
    for _ in range(60):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        s = np.linalg.solve((X * (w * p * (1 - p))[:, None]).T @ X + P, X.T @ (w * (y - p)) - P @ b)
        b = b + np.clip(s, -3, 3)
        if abs(s).max() < 1e-6:
            break
    return b


def auc(p, y, w=None):
    r = pd.Series(p).rank().to_numpy()
    n1 = y.sum()
    return (r[y > 0].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)) if 0 < n1 < len(y) else np.nan


def open_sources(maps):
    """The sources that also write down the visits without trout: 10 creeks or more, no trout of any kind on 1 visit in 10 or more."""
    rows = []
    for a, m in maps.items():
        none = m["T"].groupby("e").v.agg(lambda q: q.max() == 0 and len(q) >= 3)
        for e, w, c in zip(m["V"].index, m["V"].who, m["V"].creek):
            if isinstance(c, str) and e in none.index:
                rows += [(s, f"{a}|{c}", bool(none[e])) for s in K.source(w)]
    q = pd.DataFrame(rows, columns=["s", "c", "none"]).groupby("s").agg(creeks=("c", "nunique"), none=("none", "mean"), n=("none", "size"))
    return sorted(q.index[(q.creeks >= 10) & (q.none >= 0.10)]), q


def bare(r):
    """Today's fish score without what is on record of trout (its trout_factor taken out): what it would say of a hidden creek."""
    f = lambda c: pd.to_numeric(r[c], errors="coerce") if c in r else pd.Series(1.0, index=r.index)
    return (f("fish_score").fillna(0) / f("trout_factor").fillna(1).clip(lower=0.1)).clip(0, 100).to_numpy()


def telling(maps, k, open_):
    """The sources that say when the kind k was not there: the open ones, and those with 10 creeks or more and k missing on 1 visit in 20."""
    rows = []
    for a, m in maps.items():
        t = m["T"][m["T"].k.eq(k)].merge(m["V"][m["V"].creek.notna()][["creek", "who"]], left_on="e", right_index=True)
        rows += [(s, f"{a}|{c}", v) for c, w, v in zip(t.creek, t.who, t.v) for s in K.source(w)]
    q = pd.DataFrame(rows, columns=["s", "c", "v"]).groupby("s").agg(creeks=("c", "nunique"), v=("v", "mean"))
    return set(open_) | set(q.index[(q.creeks >= 10) & (q.v <= 0.95)])


def table(maps, k, open_):
    """Every visit that can tell of the kind k, with the model's columns: as if its basin had no record (X0), and as the map stands without
    the visit and those after it (X1, O1)."""
    out = []
    v_all = pd.concat([m["T"][m["T"].k.eq(k)].merge(m["V"][m["V"].creek.notna()][["creek", "sid"]], left_on="e", right_index=True).assign(area=a) for a, m in maps.items()])
    rate = float(np.clip(v_all.groupby(["area", "creek"]).v.mean().mean(), 0.02, 0.98))
    tells = telling(maps, k, open_)
    for a, m in maps.items():
        d = v_all[v_all.area.eq(a)].reset_index(drop=True)
        if not len(d):
            continue
        r = m["reach"].loc[d.sid].reset_index(drop=True)
        V, year = m["V"], d.e.map(m["V"].year).to_numpy()
        basin = r.drainage.astype(str).to_numpy()
        # (which of the ten folds a basin falls in: by its name, the same for every kind)
        import zlib
        fold = np.array([zlib.crc32(f"{a}|{b}".encode()) % FOLDS for b in basin])
        c1 = K.columns(r, k, V, m["T"], m["H"], m["other"], m["lists"], rate, now=year, open_=open_)
        X0 = c1["X"].copy()
        vb = V.sid.map(m["reach"].drainage.astype(str))
        vf = np.array([zlib.crc32(f"{a}|{b}".encode()) % FOLDS if isinstance(b, str) else -1 for b in vb])
        for f in np.unique(fold):
            i = fold == f
            X0[i] = K.columns(r[i], k, V, m["T"], m["H"], m["other"], {}, rate, hidden=V.index[vf == f], open_=open_)["X"]
        own_maker = V.who.reindex(d.e).str.contains(OWN_LIST).to_numpy()
        any_ = m["T"].groupby("e").v.max()
        out.append((d.assign(trout=d.e.map(any_).eq(1).to_numpy(), fold=fold, basin=[f"{a}|{b}" for b in basin], year=year, maker=own_maker, who=V.who.reindex(d.e).to_numpy(), open=[bool(K.source(w) & set(open_)) for w in V.who.reindex(d.e)], tell=[bool(K.source(w) & tells) for w in V.who.reindex(d.e)], list=c1["list"], ribbon=[bool((m["lists"].get(s) or {}).get("ribbon")) for s in d.sid],
                             had=c1["O"][:, [1, 3]].any(axis=1) | (np.array([x in ("wild", "native") for x in c1["list"]], bool) & ~own_maker), last=last(c1["surveys"]), steady=K.steady(c1["surveys"]), found=c1["O"][:, 1] > 0, any=c1["O"].any(axis=1), fish=pd.to_numeric(r.fish_score, errors="coerce").fillna(0), bare=bare(r), n=np.arange(len(d))), X0, c1["X"], c1["O"]))
    d = pd.concat([x[0] for x in out], ignore_index=True)
    return d, *(np.vstack([x[i] for x in out]) for i in (1, 2, 3)), rate


def last(s):
    """1 where the last survey on record found the kind, 0 where it did not, -1 without one (columns()'s "surveys")."""
    f = lambda c: s[c].to_numpy(float) if c in s else np.full(len(s), np.nan)
    a, b = np.nan_to_num(f("yes_y"), nan=-1), np.nan_to_num(f("no_y"), nan=-1)
    return np.where((a < 0) & (b < 0), -1, (a >= b).astype(int))


def votes(d):
    n = d.groupby(["area", "creek"]).e.transform("size").to_numpy(float)
    return 1 / np.sqrt(n)


def fit(d, X, O, tr, cut_folds=True):
    """The model of a kind from the visits tr: water's weights on all of them, then the creek's own records' on those with some (a list's
    word from the surveys of others than its maker alone)."""
    y, w = d.v.to_numpy(float), votes(d)
    sought = (~d.open.to_numpy()).astype(float)[:, None]        # (a survey that went where the trout are, or a source of finds alone)
    b = logit(np.c_[X, sought][tr], y[tr], w[tr])
    z = np.c_[X, sought] @ b
    b = b[:-1]
    t2 = tr & d["any"].to_numpy() & ~(d.list.notna() & d.maker).to_numpy()
    if t2.sum() < 30 or y[t2].min() == y[t2].max():
        return {"water": b, "own": np.array([0, 1] + [0.0] * O.shape[1])}
    A = np.c_[np.ones(t2.sum()), z[t2], O[t2]]
    # (pulled to "the water's word as it is, records add": the slope of z is held to 1, not to 0)
    own = logit_to(A, y[t2], w[t2], np.array([0, 1.0] + [0.0] * O.shape[1]))
    return {"water": b, "own": own}


def logit_to(X, y, w, at, ridge=1.0):
    b = at.copy()
    P = np.eye(X.shape[1]) * ridge
    P[0, 0] = 0.05
    for _ in range(80):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        s = np.linalg.solve((X * (w * p * (1 - p))[:, None]).T @ X + P, X.T @ (w * (y - p)) - P @ (b - at))
        b = b + np.clip(s, -3, 3)
        if abs(s).max() < 1e-6:
            break
    return b


def cuts(p, y, creek, w, min_creeks=20):
    """The limits of the words on the visits given: the lowest chance from which very likely (then likely) holds with a margin, the highest up to
    which unlikely does, on the surveys as they are and weighted to the maps (w); None where no limit does."""
    def rate(m):
        q = pd.DataFrame({"c": creek[m], "y": y[m], "w": w[m]})
        q["yw"] = q.y * q.w
        z = q.groupby("c")[["yw", "w"]].sum()
        return q.groupby("c").y.mean(), z.yw.sum() / max(z.w.sum(), 1e-9)
    se = lambda q, v: np.sqrt(v * (1 - v) / max(len(q), 1))
    out = [None, None, None]
    grid = np.round(np.arange(0.5, 0.985, 0.01), 2)
    for n, top in ((0, None), (1, 0)):              # very likely, then likely: the band from its limit up to very likely's
        up = 9 if top is None or out[top] is None else out[top]
        for c in grid[grid < up]:
            q, v = rate((p >= c) & (p < up))
            if len(q) >= min_creeks and q.mean() - se(q, WANT[n]) >= WANT[n] and v >= WANT[n]:
                out[n] = float(c)
                break
    for c in np.round(np.arange(0.30, 0.01, -0.01), 2):
        q, v = rate(p <= c)
        if len(q) >= min_creeks and q.mean() + se(q, WANT[2]) <= WANT[2]:
            out[2] = float(c)
            break
    return out


def say(p, c):
    return np.where(p >= (c[0] or 9), "very likely", np.where(p >= (c[1] or 9), "likely", np.where(p <= (-1 if c[2] is None else c[2]), "unlikely", "possible")))


def by_last(d, y, creek, w, ho):
    """What the creek's last survey says of the next one, no model asked: {"again": the word that holds after a survey that found the kind,
    "gone": after one that would have and did not, "listed": on a creek without one that another agency's list holds as its wild or native
    water, "counted": there and Wyoming classed the stream by its pounds of trout a mile}, each with its rate and creeks; None on fewer than 20 creeks."""
    out = {}
    for n, m in (("again", d["last"].eq(1).to_numpy() & ho), ("gone", d["last"].eq(0).to_numpy() & ho), ("listed", (d["last"].eq(-1) & ~d.ribbon).to_numpy() & ho), ("counted", (d["last"].eq(-1) & d.ribbon).to_numpy() & ho)):
        q = kept(np.where(m, "likely", ""), y, creek)["likely"], kept(np.where(m, "likely", ""), y, creek, w)["likely"]
        lo, hi, c = min(q[0][0], q[1][0]), max(q[0][0], q[1][0]), q[0][1]
        # (nothing is tuned here, so the words' own promises are the test, on the surveys as they are and weighted to the maps; "possible" promises nothing)
        t = None if c < 20 else "v" if lo >= WANT[0] else "l" if lo >= WANT[1] else "u" if hi <= WANT[2] else "p"
        out[n] = [t, round(q[0][0], 3), round(q[1][0], 3), c]
    # three surveys or more, and the kind in 9 of 10 of them: "very likely" where that held, on the maps whose own creeks don't break it
    m = d.steady.to_numpy() & ho
    w_ = np.where(m, "very likely", "")
    a, b = kept(w_, y, creek)["very likely"], kept(w_, y, creek, w)["very likely"]
    off = sorted(swaps(w_, y, creek, d.area.to_numpy(object))) if m.any() else []
    out["steady"] = ["v" if a[1] >= 20 and min(a[0], b[0]) >= WANT[0] else None, round(a[0], 3), round(b[0], 3), a[1], off]
    return out


LEAST_CREEKS = 10


def swaps(word, y, creek, area):
    """{map: {word: the word it reads there}}: a word that a map's own creeks break by more than chance (one side, 5 %) gives way to the one
    they bear out, on 20 creeks or more; on 10 to 19, to "not known"; fewer than 10 creeks overrule nothing."""
    from scipy.stats import binom
    out = {}
    for a in np.unique(area):
        for n, want, low in (("very likely", WANT[0], True), ("likely", WANT[1], True), ("unlikely", WANT[2], False)):
            m = (area == a) & (word == n)
            q = pd.DataFrame({"c": creek[m], "y": y[m]}).groupby("c").y.mean()
            if len(q) < LEAST_CREEKS:
                continue
            k, c = q.sum(), len(q)
            if (binom.cdf(np.floor(k), c, want) if low else 1 - binom.cdf(np.ceil(k) - 1, c, want)) < 0.05 and (q.mean() < want if low else q.mean() > want):
                v = q.mean()
                out.setdefault(str(a), {})[n] = "not known" if c < 20 else "likely" if v >= WANT[1] else "possible"
    return out


SOUGHT = 0.20
BROKEN = {("n_georgia", "brown")}          # missed the same bar on the blind test of Dec 30, 2026 (22 % of 27 creeks): dropped there whatever the rest says


def sought_unlikely(d, y, creek, word):
    """{map: (share, creeks)}: of the creeks that read "unlikely" with their basin hidden and where a survey that goes to trout water found trout
    of some kind, how many had this one. On such water the word is hardest to keep, and there an angler reads it."""
    m = (word == "unlikely") & ~d.open.to_numpy() & d.tell.to_numpy() & d.trout.to_numpy()
    q = pd.DataFrame({"a": d.area[m], "c": creek[m], "y": y[m]}).groupby(["a", "c"]).y.max().groupby("a").agg(["mean", "size"])
    return {a: (float(v), int(n)) for a, v, n in q.itertuples()}


def swapped(word, area, sw):
    return np.array([sw.get(a, {}).get(w, w) for w, a in zip(word, area)], object)


def held(word, y, creek, w):
    """Which words kept their promise on the hidden creeks, as the surveys are and weighted to the maps, on 20 creeks or more."""
    a, b = kept(word, y, creek), kept(word, y, creek, w)
    ok = lambda n, i, low: a[n][1] >= 20 and all((q[n][0] >= WANT[i]) if low else (q[n][0] <= WANT[i]) for q in (a, b))
    return [ok("very likely", 0, True), ok("likely", 1, True), ok("unlikely", 2, False)]


def kept(word, y, creek, w=None):
    out = {}
    for n in ("very likely", "likely", "possible", "unlikely", "not known"):
        m = word == n
        q = pd.DataFrame({"c": creek[m], "y": y[m], "w": np.ones(m.sum()) if w is None else w[m]})
        q = q.assign(yw=q.y * q.w).groupby("c")[["yw", "w"]].sum() if len(q) else q
        out[n] = (float(q.yw.sum() / q.w.sum()) if w is not None and len(q) else float((q.yw / q.w).mean()) if len(q) else np.nan, len(q), int(m.sum()))
    return out


def line(k):
    return " | ".join(f"{n} {v:.0%} of {c} creeks" if c else f"{n} -" for n, (v, c, m) in k.items())


def mix(maps, d):
    """How much each visit stands for on its map: the reaches' miles in its cell of size, warmth, slope and shade over the visits in it."""
    out = np.ones(len(d))
    for a, m in maps.items():
        r = m["reach"]
        cell = lambda q: (pd.cut(pd.to_numeric(q.area_full_km2, errors="coerce").fillna(pd.to_numeric(q.area_km2, errors="coerce")) / 2.59, [0, 1, 3, 10, 40, 1e9], labels=False).fillna(0) * 100
                          + pd.cut(pd.to_numeric(q.water_aug, errors="coerce").fillna(19) * 1.8 + 32, [0, 63, 67, 71, 200], labels=False).fillna(1) * 10
                          + pd.cut(pd.to_numeric(q.gradient_pct, errors="coerce").fillna(2), [-1, 1, 4, 100], labels=False).fillna(1)).astype(int)
        share = r.assign(cell=cell(r)).groupby("cell").len.sum()
        i = d.area.eq(a).to_numpy()
        if i.any():
            c = cell(r.loc[d.sid[i]]).to_numpy()
            n = pd.Series(c).value_counts()
            w = np.array([share.get(x, 0) / n[x] for x in c])
            out[i] = np.clip(w / np.median(w), 0, 20)
    return out


def run(folder, save=False):
    model = {}
    for region, areas in REGIONS.items():
        maps = load(folder, areas)
        if not maps:
            continue
        open_, src = open_sources(maps)
        model["open"] = sorted(set(model.get("open", [])) | set(open_))
        print(f"\n#### {region}: open sources", {s: (int(src.creeks[s]), f"{src.none[s]:.0%} without trout") for s in open_})
        print("     finds alone, or sought:", {s: (int(q.creeks), f"{q.none:.0%}") for s, q in src[src.creeks.ge(10) & ~src.index.isin(open_)].iterrows()})
        for k in K.KINDS:
            got = sum(int((m["T"].k.eq(k) & m["T"].v.eq(1)).sum()) for m in maps.values())
            if got < 40:
                print(f"\n== {region} {k}: found on {got} visits, too few")
                continue
            d, X0, X1, O1, rate = table(maps, k, open_)
            y, creek, fold = d.v.to_numpy(float), (d.area + "|" + d.creek).to_numpy(object), d.fold.to_numpy()
            p0, p1 = np.full(len(d), np.nan), np.full(len(d), np.nan)
            w0, w1 = np.full(len(d), "", object), np.full(len(d), "", object)
            had, op = d.had.to_numpy(), d.open.to_numpy()
            mw, hw, ho = np.ones(len(d)), np.ones(len(d)), had & d.tell.to_numpy()
            mw[op] = mix(maps, d[op].reset_index(drop=True))
            hw[ho] = mix(maps, d[ho].reset_index(drop=True))
            for f in range(FOLDS):
                te, tr = fold == f, fold != f
                if not te.any():
                    continue
                m = fit(d, X0, O1, tr)
                p0[te] = K.chance({"X": X0[te], "O": O1[te] * 0}, m)
                p1[te] = K.chance({"X": X1[te], "O": O1[te]}, m)
                # the words' limits, from the basins it was fitted on: each of them hidden in turn
                q0, q1 = np.full(len(d), np.nan), np.full(len(d), np.nan)
                for g in range(FOLDS):
                    t2, r2 = tr & (fold == g), tr & (fold != g)
                    if t2.any():
                        mm = fit(d, X0, O1, r2)
                        q0[t2], q1[t2] = K.chance({"X": X0[t2], "O": O1[t2] * 0}, mm), K.chance({"X": X1[t2], "O": O1[t2]}, mm)
                a_ = tr & np.isfinite(q0) & d.open.to_numpy()
                h_ = tr & np.isfinite(q1) & d.had.to_numpy() & d.tell.to_numpy()
                ar = d.area.to_numpy(object)
                for w_, p_, q_, i_, m_ in ((w0, p0, q0, a_, mw), (w1, p1, q1, h_, hw)):
                    c_ = cuts(q_[i_], y[i_], creek[i_], m_[i_])
                    w_[te] = swapped(say(p_[te], c_), ar[te], swaps(say(q_[i_], c_), y[i_], creek[i_], ar[i_]))
            print(f"\n== {region} {k}: visits {len(d)}, creeks {len(set(creek))}, found on {y.mean():.0%}")
            print(f"  basins hidden, open surveys ({op.sum()}, found on {y[op].mean():.0%}; AUC {auc(p0[op], y[op]):.3f}, fish score {auc(d.fish.to_numpy()[op], y[op]):.3f}, without its trout records {auc(d.bare.to_numpy()[op], y[op]):.3f}): {line(kept(w0[op], y[op], creek[op]))}")
            print(f"      weighted to the maps' reaches: {line(kept(w0[op], y[op], creek[op], mw[op]))}")
            print(f"      every survey (AUC {auc(p0, y):.3f}; fish score {auc(d.fish.to_numpy(), y):.3f}): {line(kept(w0, y, creek))}")
            lot = d.who.str.contains(r"(?i)EMAP|NRSA|National Aquatic|unassessed").to_numpy()
            print(f"      drawn by lot (EPA): {line(kept(w0[lot], y[lot], creek[lot]))}")
            print(f"  later surveys ({ho.sum()}, AUC {auc(p1[ho], y[ho]):.3f}): {line(kept(w1[ho], y[ho], creek[ho]))}")
            print(f"      weighted: {line(kept(w1[ho], y[ho], creek[ho], hw[ho]))}")
            print(f"      open sources alone ({(ho & op).sum()}): {line(kept(w1[ho & op], y[ho & op], creek[ho & op]))}")
            print(f"      every survey: {line(kept(w1[had], y[had], creek[had]))}")
            for a in maps:
                i = d.area.eq(a).to_numpy() & op
                if i.sum():
                    print(f"    {a:14s} found {y[i].mean():4.0%} AUC {auc(p0[i], y[i]):.2f}/{auc(d.fish.to_numpy()[i], y[i]):.2f} hidden: {line(kept(w0[i], y[i], creek[i]))}")
                i = d.area.eq(a).to_numpy() & ho
                if i.sum():
                    print(f"    {a if not (d.area.eq(a).to_numpy() & op).any() else '':14s} later: {line(kept(w1[i], y[i], creek[i]))}")
            full = fit(d, X0, O1, np.ones(len(d), bool))
            a_ = np.isfinite(p0)
            # (on creeks without a record the chances must tell creeks apart at all: 0.60 or more, half way being a guess)
            blind_ok = bool(auc(p0[op], y[op]) >= 0.60)
            model.setdefault(region, {})[k] = {"rate": rate, "blind_ok": blind_ok, "water": [round(float(x), 4) for x in full["water"]], "own": [round(float(x), 4) for x in full["own"]],
                                               "cuts": cuts(p0[op], y[op], creek[op], mw[op]), "cuts_own": cuts(p1[ho], y[ho], creek[ho], hw[ho])}
            ar, m_ = d.area.to_numpy(object), model[region][k]
            # a word that failed its hidden test is used only on the maps whose own hidden creeks, 20 or more, bore it out
            for n, w_, i_, x_ in (("holds", w0, op, mw), ("holds_own", w1, ho, hw)):
                m_[n] = {"all": [q for q, h_ in zip("vlu", held(w_[i_], y[i_], creek[i_], x_[i_])) if h_]}
                for a in maps:
                    j = i_ & (ar == a)
                    if j.any():
                        m_[n][a] = [q for q, h_ in zip("vlu", held(w_[j], y[j], creek[j], x_[j])) if h_]
            m_.update(by_last(d, y, creek, hw, ho))
            m_["swap"] = swaps(say(p0[op], m_["cuts"]), y[op], creek[op], ar[op])
            # "unlikely" on the creeks where somebody went for trout, found some, and says which: dropped on a map where more than 1 in 5 had the kind
            m_["sought"] = []
            for a, (v_, c_) in sought_unlikely(d, y, creek, say(p0, m_["cuts"])).items():
                off = c_ >= LEAST_CREEKS and v_ > SOUGHT or (a, k) in BROKEN
                print(f"    {a:14s} trout water by the surveys that sought trout, hidden: unlikely {v_:.0%} of {c_} creeks" + (" -> possible" if off else ""))
                m_["sought"] += [a] * off
            m_["swap_own"] = swaps(say(p1[ho], m_["cuts_own"]), y[ho], creek[ho], ar[ho])
            print("   water", dict(zip(K.WATER, model[region][k]["water"])))
            print("   own", dict(zip(("one", "water") + K.OWN_, model[region][k]["own"])), "cuts", model[region][k]["cuts"], model[region][k]["cuts_own"], "| words kept:", m_["holds"], "with records:", m_["holds_own"], "| words changed:", m_["swap"], "with records:", m_["swap_own"], "| found last time:", m_["again"], "not found last time:", m_["gone"], "found nearly every time:", m_["steady"], "listed, no survey:", m_["listed"], m_["counted"])
            d.assign(p0=p0, p1=p1, w0=w0, w1=w1, mw=mw).to_pickle(f"{folder}/pred_{region}_{k}.pkl")
    if save:
        json.dump(model, open(K.MODEL, "w"), indent=1)
    return model


if __name__ == "__main__":
    run(sys.argv[1], "--save" in sys.argv)
