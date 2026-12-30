"""How many brook trout a creek holds by its flow and slope (scripts/troutkinds.native_worth; "amount" in data/trout_kinds.json), fitted to the
East's counted samples, and how often the score puts the creek with more trout first.

    python tools/trout_kinds/amount.py <folder of tables> [<SE_BKT_SampleCounts.csv>] [--save]

One row a creek and agency: the middle of its counts (USGS's southern Appalachian file gives the length sampled: adults per 100 m; the other
agencies' counts are compared within the agency and map alone). The chances are those made without the creek's river basin (fit.py's
pred_East_brook.pkl). The test, on river basins the curve was not fitted on: of two creeks of one agency and map whose counts are 1.5 times
apart or more, how often the one with more has the higher score. The Smokies are left out: their measured densities are the blind test
(notes, round 2)."""
import json, os, pickle, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "scripts")]
os.environ.setdefault("AREA", "lexington_va")
import fit
import troutkinds as K

BLIND, APART, LEAST = ("smokies",), 1.5, 15


def curve(r):
    cfs, g = np.log10(np.clip(K._num(r, "q_ann_cfs"), 0.05, 300)), np.log2(np.clip(K._num(r, "gradient_pct"), 0.2, 30))
    q, g = (np.where(np.isfinite(cfs), cfs, 0.6) - 0.6) / 0.6, (np.where(np.isfinite(g), g, 1.5) - 1.5) / 1.2
    return np.column_stack([q, q ** 2, g, g ** 2])


def counts(folder, areas, samples=None):
    P, out = pd.read_pickle(f"{folder}/pred_East_brook.pkl").drop_duplicates(["area", "e"]).set_index(["area", "e"]), []
    if samples:
        from pyproj import Transformer
        from scipy.spatial import cKDTree
        from config import CRS
        s = pd.read_csv(samples, low_memory=False)
        s = s[s.Latitude.notna() & s.Longitude.notna() & s.StreamLength_m.between(30, 1000) & s.pass1_Adult.notna()].assign(year=lambda d: pd.to_datetime(d.SampleDate, errors="coerce").dt.year)
        xy = np.column_stack(Transformer.from_crs(4326, CRS, always_xy=True).transform(s.Longitude.to_numpy(), s.Latitude.to_numpy()))
        tree, per, year, who = cKDTree(xy), (100 * s.pass1_Adult / s.StreamLength_m).to_numpy(), s.year.to_numpy(), s.Source.to_numpy()
    for a in areas:
        V, T, r = (pickle.load(open(f"{folder}/{a}_{x}.pkl", "rb")) for x in ("V", "T", "reach"))
        t, r = T[T.k.eq("brook") & T.v.eq(1)].drop_duplicates("e").set_index("e"), r.set_index("sid", drop=False)
        v = V[V.index.isin(t.index) & V.sid.isin(r.index) & V.creek.notna()]
        n, src = t.n.reindex(v.index).to_numpy(float).copy(), v.who.str.split(";").str[0].str.replace(", none found", "").to_numpy(object).copy()
        for i, (w, x, y, yr) in enumerate(zip(v.who, v.x, v.y, v.year)):
            if "USGS brook trout survey" in w:
                j = [k for k in tree.query_ball_point([x, y], 60) if year[k] == yr] if samples else []
                n[i], src[i] = (np.mean(per[j]), f"USGS file: {who[j[0]]}") if j else (np.nan, src[i])
        d = r.loc[v.sid].reset_index(drop=True).assign(area=a, agency=src, amount=n, p0=P.p0.reindex(pd.MultiIndex.from_product([[a], v.index])).to_numpy(), basin=(a + "|" + r.loc[v.sid].drainage.astype(str)).to_numpy(),
                                                       creek_=v.creek.to_numpy())
        out.append(d[(d.amount > 0) & d.p0.notna()])
    return pd.concat(out, ignore_index=True)


def creeks(d, model):
    C = curve(d)
    d = d.assign(**{f"c{i}": C[:, i] for i in range(4)}, score=K.native_worth(d, d.p0.to_numpy(float), "East", None, model), fish=pd.to_numeric(d.fish_score, errors="coerce"))
    g = d.groupby(["area", "agency", "creek_"]).agg(amount=("amount", "median"), basin=("basin", "first"), p=("p0", "mean"), score=("score", "mean"), fish=("fish", "mean"), **{f"c{i}": (f"c{i}", "mean") for i in range(4)}).reset_index()
    return g[g.groupby(["area", "agency"]).creek_.transform("size") >= LEAST].reset_index(drop=True)


def weights(g, ridge=5.0):
    C, y, by = g[[f"c{i}" for i in range(4)]], np.log(g.amount), [g.area, g.agency]
    C, y = (C - C.groupby(by).transform("mean")).to_numpy(), (y - y.groupby(by).transform("mean")).to_numpy()
    w = 1 / np.sqrt(g.groupby(["area", "agency"]).creek_.transform("size").to_numpy())
    w = w / w.mean()
    return np.linalg.solve((C * w[:, None]).T @ C + ridge * np.eye(4), (C * w[:, None]).T @ y)


def right(g, score):
    """{map: (share of pairs right, creeks)} and over all pairs."""
    out, s = {}, np.asarray(score, float)
    for (a, _), q in g.groupby(["area", "agency"]):
        n, x = np.log(q.amount.to_numpy()), s[q.index]
        i, j = np.triu_indices(len(q), 1)
        m = np.abs(n[i] - n[j]) >= np.log(APART) - 1e-9
        t = np.sign(n[i] - n[j])[m] * np.sign(x[i] - x[j])[m]
        o = out.setdefault(a, [0, 0, 0])
        out[a] = [o[0] + (t > 0).sum() + (t == 0).sum() / 2, o[1] + m.sum(), o[2] + len(q)]
    return sum(o[0] for o in out.values()) / sum(o[1] for o in out.values()), {a: (round(float(o[0] / o[1]), 3), o[2]) for a, o in out.items() if o[1]}


def main(folder, samples, save):
    m = json.load(open(K.MODEL))
    g = creeks(counts(folder, [a for a in fit.REGIONS["East"] if a not in BLIND], samples), m)
    b, got = np.array(sorted(g.basin.unique())), []
    for seed in range(6):                                                  # (six ways to halve the basins: one alone swings by 0.02)
        half, s = g.basin.map(dict(zip(np.random.default_rng(seed).permutation(b), np.arange(len(b)) % 2))), np.zeros(len(g))
        for h in (0, 1):
            s[half.eq(h)] = np.log(g.p[half.eq(h)]) + g.loc[half.eq(h), [f"c{i}" for i in range(4)]].to_numpy() @ weights(g[half.ne(h)]) / 4
        got.append(right(g, s))
    a = [x for x, _ in got]
    print(f"{len(g)} creeks; pairs right on basins the curve was not fitted on: {np.mean(a):.3f} ({min(a):.3f} to {max(a):.3f});",
          " ".join(f"{m_} {np.mean([x[m_][0] for _, x in got]):.3f}/{got[0][1][m_][1]}" for m_ in got[0][1]), "| today's fish score: %.3f %s" % right(g, g.fish))
    w = [round(float(x), 3) for x in weights(g)]
    print("amount:", w)
    if save:
        json.dump({**m, "amount": w}, open(K.MODEL, "w"), indent=1)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--save"]
    main(a[0], a[1] if len(a) > 1 else None, "--save" in sys.argv)
