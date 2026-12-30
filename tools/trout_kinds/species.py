"""Tests the scores for one kind of trout alone (scripts/troutkinds.kind_score: Brook, Brown, Rainbow, Cutthroat) as scores.py tests "Native" and
"Bigger", by the same bar, set before: do they order the creeks where surveys found that kind above those where they did not, better than
today's fish score by 0.03 or more over all creeks, and on no map with 30 creeks each way worse by more than 0.02. Hidden: the whole
river basin was kept from the chances they read (p0); with records: only the survey asked about and the later ones (p1), as the map stands.

    python tools/trout_kinds/species.py <folder of tables> [--save: the maps where a kind's score fails go into the model file, "kind_off"]"""
import json, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, scores
import troutkinds as K

NAT = {"East": ("brook",), "Rockies": ("cutthroat",), "Pacific": ("rainbow", "cutthroat")}
COLS = ["sid", "area", "creek", "drainage", "name", "lat", "lon", "fish_score", "water_aug", "tailwater", "area_full_km2", "area_km2", "gradient_pct", "q_ann_cfs", "carb_ws",
        "water_term", "acid_factor", "channel_factor", "burn_factor"]


def clean(d, c):
    q = d[d[c].notna()]
    return scores.creeks(q, q.v, [c, "fish"])


def main(folder, save=False):
    model, fails = json.load(open(K.MODEL)), {}
    for region, areas in fit.REGIONS.items():
        P = {k: pd.read_pickle(f"{folder}/pred_{region}_{k}.pkl") for k in K.KINDS if os.path.exists(f"{folder}/pred_{region}_{k}.pkl")}
        if not P:
            continue
        sids, R = set().union(*(set(q.sid) for q in P.values())), []
        for a in areas:                                             # (one map's table at a time, only the reaches asked about)
            if os.path.exists(f"{folder}/{a}_reach.pkl"):
                q = pd.read_pickle(f"{folder}/{a}_reach.pkl")
                q = q[q.sid.isin(sids)]
                R.append(q[[c for c in COLS if c in q]].assign(area=a))
        R = pd.concat(R).drop_duplicates("sid").set_index("sid", drop=False)
        for k, d in P.items():
            d = d[d.sid.isin(R.index)].copy()
            r = R.loc[d.sid].reset_index(drop=True)
            for c, p, w in (("hidden", "p0", "w0"), ("with_records", "p1", "w1")):     # (with the words the map says, as it does)
                said = d[w].astype(str).map(K.LETTER)
                assert said.notna().all(), d[w].unique()
                d[c] = K.kind_score(r, k, d[p].to_numpy(float), region, NAT[region], None, model, said.to_numpy(object))
                d.loc[said.eq("x"), c] = np.nan                         # "not known": the map gives no score, so none is judged
            print(f"\n{region} {k}: no score, not known, on {d.hidden.isna().mean():.0%} of the visits hidden, {d.with_records.isna().mean():.0%} with records", end="")
            print()
            scores.tell(f"{region} {k}, hidden", clean(d, "hidden"), "hidden")
            if d.open.any():
                scores.tell("    by open surveys alone", clean(d[d.open], "hidden"), "hidden")
            g = clean(d, "with_records")
            scores.tell("    with the creek's earlier records", g, "with_records")
            bad = scores.off(g, "with_records", areas)
            if bad:
                fails[K.CODE[k]] = fails.get(K.CODE[k], []) + bad
    print("\nnot shown:", fails)
    if save:
        json.dump({**model, "kind_off": fails}, open(K.MODEL, "w"), indent=1)


if __name__ == "__main__":
    main([x for x in sys.argv[1:] if x != "--save"][0], save="--save" in sys.argv)
