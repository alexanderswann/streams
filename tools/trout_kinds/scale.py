"""The one scale of the scores for "Native" and "Bigger" (scripts/troutkinds.scaled; "scale" in data/trout_kinds.json): the worth of every drawn
mile of all maps together (chance x how many or how big x the water's own factors), and the score each worth stands for: 90 and over for the
best 5 miles in 100, 97 for the best one, 99.5 and over (100 on the map) for 1 mile in 1,000. The same for all maps, never stretched to one.

    python tools/trout_kinds/scale.py <folder of tables> [--save]        (<map>_map.pkl of every map: the chances for_map gave)"""
import json, os, pickle, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "scripts")]
os.environ.setdefault("AREA", "lexington_va")
import fit
import troutkinds as K

# the share of all miles that score more than ...: under a third of the way down the first round's own values, above it no more clipping
TOP = ((0.001, 99.5), (0.01, 97), (0.05, 90), (0.10, 82), (0.15, 74), (0.20, 66), (0.30, 50), (0.40, 34), (0.50, 20), (0.60, 10), (0.70, 5), (0.85, 1))


def worths(folder):
    m, out = json.load(open(K.MODEL)), []
    for reg, areas in fit.REGIONS.items():
        for a in areas:
            r, L, t = (pickle.load(open(f"{folder}/{a}_{x}.pkl", "rb")) for x in ("reach", "lists", "map"))
            r = r.merge(t[["sid"] + [c for c in t if c.startswith("chance_")]], on="sid")
            some = lambda ks: 1 - np.prod([1 - r[f"chance_{k}"].to_numpy(float) for k in ks if f"chance_{k}" in r], axis=0)
            nat = {"East": ["brook"], "Rockies": ["cutthroat"], "Pacific": ["rainbow", "cutthroat"]}[reg]
            rib = [((L.get(s) or {}).get("ribbon") or (None,))[0] for s in r.sid]
            out.append(pd.DataFrame({"area": a, "name": r.name, "drainage": r.drainage, "sid": r.sid, "miles": pd.to_numeric(r["len"], errors="coerce").fillna(0) / 1609.344,
                                     "native": K.native_worth(r, some(nat), reg, rib, m), "bigger": K.bigger_worth(r, some(["brown", "rainbow"]))}))
    return pd.concat(out, ignore_index=True)


def main(folder, save):
    W, scale = worths(folder), {}
    for c in ("native", "bigger"):
        q = W[W[c].notna() & W.miles.gt(0)].sort_values(c, ascending=False)
        s = (q.miles.cumsum() / q.miles.sum()).to_numpy()
        x = [float(q[c].iloc[min(np.searchsorted(s, t), len(q) - 1)]) for t, _ in TOP]
        worth, score = [float(q[c].max()), *x, 0.0], [100.0, *(v for _, v in TOP), 0.0]
        keep = [i for i in range(len(worth)) if i == 0 or worth[i] < worth[i - 1] - 1e-9]
        scale[c] = {"worth": [round(worth[i], 5) for i in keep][::-1], "score": [score[i] for i in keep][::-1]}
        got = q.assign(s=np.round(K.scaled(q[c].to_numpy(), scale[c])))
        print(c, scale[c])
        print("   90 and over:", f"{got[got.s.ge(90)].miles.sum() / got.miles.sum():.1%} of the miles; 100:", f"{got[got.s.ge(100)].miles.sum() / got.miles.sum():.2%};", "by map, 90 and over:",
              " ".join(f"{a} {g[g.s.ge(90)].miles.sum() / g.miles.sum():.0%}" for a, g in got.groupby("area")))
    if save:
        m = json.load(open(K.MODEL))
        json.dump({**m, "scale": scale}, open(K.MODEL, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], "--save" in sys.argv)
