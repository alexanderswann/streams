"""How often the next survey finds a kind on a creek whose own evidence is strong (troutkinds.firm(): a count of MANY or more, or the state's
list of wild trout streams), by the chance the model gave it with that evidence and without its river basin (fit.py's pred_*.pkl).

    python tools/trout_kinds/own.py <folder of tables>"""
import glob, os, pickle, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "scripts")]
os.environ.setdefault("AREA", "lexington_va")
import fit
import troutkinds as K


def earlier(folder, areas):
    """Each visit that could tell of a kind (v: found) with what the earlier ones on its reach had said: most, yes_y, no_y; how: the list."""
    out = []
    for a in areas:
        V, T, H, L = (pickle.load(open(f"{folder}/{a}_{x}.pkl", "rb")) for x in ("V", "T", "H", "lists"))
        V = V[V.creek.notna() & V.year.notna() & V.sid.notna()]
        h = H.merge(V[["year"]].rename(columns={"year": "y0"}), left_on="c", right_index=True)
        for k, t in T[T.v.ge(0)].groupby("k"):
            t = t.drop_duplicates("e").set_index("e")
            q = V[V.index.isin(t.index)].assign(v=lambda d: t.v.reindex(d.index), e=lambda d: d.index)
            m = q[["e", "sid", "year"]].merge(h[h.c.isin(t.index)], on="sid")
            m = m[m.y0 < m.year].assign(v0=lambda d: d.c.map(t.v), n0=lambda d: d.c.map(t.n))
            yes, no = m[m.v0.eq(1)].groupby("e"), m[m.v0.eq(0)].groupby("e")
            out.append(q.assign(area=a, k=k, most=q.e.map(yes.n0.max()), yes_y=q.e.map(yes.y0.max()), no_y=q.e.map(no.y0.max()),
                                how=[(L.get(s) or {}).get("kinds", {}).get(k) for s in q.sid]))
    return pd.concat(out, ignore_index=True)


def main(folder):
    for reg, areas in fit.REGIONS.items():
        E = earlier(folder, areas)
        for f in sorted(glob.glob(f"{folder}/pred_{reg}_*.pkl")):
            k = f[:-4].split("_")[-1]
            d = pd.read_pickle(f)[["e", "area", "p1"]].merge(E[E.k.eq(k)], on=["e", "area"])
            fresh = ~(d.no_y.notna() & (d.yes_y.isna() | (d.no_y > d.yes_y)))
            for n, m in (("a count of 10 or more", d.most.ge(K.MANY)), ("the state's list of wild trout streams", d.how.eq("wild"))):
                a, b = (d[m & fresh & x].groupby(["area", "creek"]).v.mean() for x in (d.p1.ge(K.LEAST), d.p1.lt(K.LEAST)))
                if len(a) + len(b):
                    print(f"{reg} {k}, {n}: the next survey finds it on {a.mean():.0%} of {len(a)} creeks; where the chance is under {K.LEAST:.0%}: {b.mean():.0%} of {len(b)} |",
                          " ".join(f"{x} {q.mean():.0%}/{len(q)}" for x, q in a.groupby("area")))


if __name__ == "__main__":
    main(sys.argv[1])
