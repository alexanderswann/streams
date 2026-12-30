"""Tests the scores for "Native" and "Bigger" (scripts/troutkinds.native_score, bigger_score) on creeks whose whole river basin was hidden
from the chances they read (fit.py's pred_*.pkl), against today's fish score. The bar, set before: the area under the curve better by
0.03 or more over all creeks, and on no map with 30 creeks each way worse by more than 0.02.

    python tools/trout_kinds/scores.py <folder of tables> [<size samples.pkl>] [--save: the maps where a score fails go into the model file]"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit
import troutkinds as K


def off(g, new, areas):
    """The maps where the score is not shown: those whose own 30 creeks each way it ranks worse than today's score by more than 0.02, and all of
    a region where it isn't better by 0.03 over the whole."""
    f = lambda q: fit.auc(q[new].to_numpy(), q.y.to_numpy(float)) - fit.auc(q.fish.to_numpy(), q.y.to_numpy(float))
    if not f(g) >= 0.03:
        return list(areas)
    return [a for a, q in g.groupby("area") if min(q.y.sum(), len(q) - q.y.sum()) >= 30 and f(q) < -0.02]


def creeks(d, y, cols):
    """One row a creek: whether the thing was found on it by any visit, the scores' middle over its visits."""
    g = d.assign(y=y).groupby(["area", "creek"])
    return g.agg(y=("y", "max"), **{c: (c, "median") for c in cols}).reset_index()


def tell(name, g, new, old="fish"):
    y = g.y.to_numpy(float)
    a, b = fit.auc(g[new].to_numpy(), y), fit.auc(g[old].to_numpy(), y)
    worst = []
    for m, q in g.groupby("area"):
        n1 = int(q.y.sum())
        if n1 >= 30 and len(q) - n1 >= 30:
            worst.append((round(fit.auc(q[new].to_numpy(), q.y.to_numpy(float)) - fit.auc(q[old].to_numpy(), q.y.to_numpy(float)), 3), m))
    rng, dif = np.random.default_rng(1), []
    for _ in range(400):
        i = rng.integers(0, len(g), len(g))
        dif.append(fit.auc(g[new].to_numpy()[i], y[i]) - fit.auc(g[old].to_numpy()[i], y[i]))
    ok = a - b >= 0.03 and all(w >= -0.02 for w, _ in worst)
    of = "the fish score's" if old == "fish" else "the fish score's, its trout records and lists taken out,"
    print(f"{name}: creeks {len(g)}, {int(y.sum())} with; AUC {a:.3f} against {of} {b:.3f} ({a - b:+.3f}, 9 of 10 between {np.quantile(dif, .05):+.3f} and {np.quantile(dif, .95):+.3f}); by map {sorted(worst)}: {'PASS' if ok else 'not better by the bar'}")


def both(name, d, y, new):
    """Against today's fish score, which knows the creek's own records, and against the same score without them (blind.py), as the creek is
    hidden from the new one."""
    tell(name, creeks(d, y, [new, "fish"]), new)
    k = d.blind.notna().to_numpy()
    if k.any():
        tell("      " + name.strip(), creeks(d[k], y[k], [new, "blind"]), new, "blind")


def main(folder, sizes=None, save=False):
    import json
    not_shown, model = {"native_off": [], "bigger_off": []}, json.load(open(K.MODEL))
    for region, areas in fit.REGIONS.items():
        P = {k: pd.read_pickle(f"{folder}/pred_{region}_{k}.pkl") for k in K.KINDS if os.path.exists(f"{folder}/pred_{region}_{k}.pkl")}
        if not P:
            continue
        # (a table whose same run gives other scores than the map's is left out: LA's, whose flows are read from another step)
        B = []
        for a, m in fit.load(folder, areas).items():
            if os.path.exists(f"{folder}/{a}_blind.pkl"):
                q = pd.read_pickle(f"{folder}/{a}_blind.pkl").set_index("sid")
                fish = pd.to_numeric(m["reach"].set_index("sid").fish_score if "sid" in m["reach"] else m["reach"].fish_score, errors="coerce")
                if (q.again - fish.reindex(q.index)).abs().median() < 1:
                    B.append(q.blind)
        B = pd.concat(B) if B else pd.Series(dtype=float)
        for q in P.values():
            q["blind"] = B.reindex(q.sid).to_numpy()
        R = pd.concat([m["reach"].reset_index(drop=True).assign(area=a) for a, m in fit.load(folder, areas).items()]).set_index("sid")
        nat = {"East": "brook", "Rockies": "cutthroat", "Pacific": "rainbow"}[region]
        if nat in P:
            d = P[nat]
            d["native"] = K.native_score(R.loc[d.sid].reset_index(), d.p0.to_numpy(), region)
            both(f"{region} Native ({nat} found)", d, d.v, "native")
            both("    by open surveys alone", d[d.open], d.v[d.open], "native")
            # as the map stands: with the creek's own records, only the survey asked about and the later ones hidden (today's score knows them all)
            d["with_records"] = K.native_score(R.loc[d.sid].reset_index(), d.p1.to_numpy(), region)
            tell("    with the creek's earlier records", creeks(d, d.v, ["with_records", "fish"]), "with_records")
            not_shown["native_off"] += off(creeks(d, d.v, ["with_records", "fish"]), "with_records", areas)
            lot = d.who.str.contains(r"(?i)EMAP|NRSA|National Aquatic")
            both("    drawn by lot (EPA)", d[lot], d.v[lot], "native")
        if "brown" in P and "rainbow" in P:
            chances = {k: P[k].set_index(["area", "e"]) for k in K.bigger_kinds(region, P)}
            big = lambda q, c, own: K.bigger_score(R.loc[q.sid].reset_index(), {k: v[c].reindex(pd.MultiIndex.from_frame(q[["area", "e"]])).to_numpy() for k, v in chances.items()}, region, model, np.full(len(q), own))
            d = P["brown"].merge(P["rainbow"][["area", "e", "v", "p0", "p1"]], on=["area", "e"], suffixes=("", "_r"))
            d["either"] = np.maximum(d.v, d.v_r)
            d["either"] = np.max([v["v"].reindex(pd.MultiIndex.from_frame(d[["area", "e"]])).fillna(0).to_numpy() for v in chances.values()], axis=0)
            d["bigger"] = big(d, "p0", False)
            both(f"{region} Bigger (browns or rainbows found)", d, d.either, "bigger")
            both("    by open surveys alone", d[d.open], d.either[d.open], "bigger")
            d["with_records"] = big(d, "p1", True)
            tell("    with the creek's earlier records", creeks(d, d.either, ["with_records", "fish"]), "with_records")
            not_shown["bigger_off"] += off(creeks(d, d.either, ["with_records", "fish"]), "with_records", areas)
            if sizes and region == "East":
                z = pd.read_pickle(sizes)
                z = z[z.kind.isin(["brown", "rainbow"]) & z.sid.isin(d.sid)]
                large = z.assign(big=(z.mean4 >= 9) | (pd.to_numeric(z.mx, errors="coerce") >= 12)).groupby("sid").big.max()
                q = d[d.sid.isin(pd.read_pickle(sizes).sid)]
                both(f"{region} Bigger (browns or rainbows averaging 9 in or more, or one of 12 in; creeks with measured trout)", q, q.sid.map(large).fillna(False).astype(float), "bigger")


    print("not shown:", not_shown)
    if save:
        m = json.load(open(K.MODEL))
        json.dump({**m, **not_shown}, open(K.MODEL, "w"), indent=1)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--save"]
    main(*a[:2], save="--save" in sys.argv)
