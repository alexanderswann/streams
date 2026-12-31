"""A finished flow table carried over to another build of the same map, by place and never by number: a new build numbers its
stretches again, and the same number then means another creek.

carry.py <map> --table <folder with <map>_flow.*> --old <output folder of the build it was made for> --new <the new build's> --out <folder>

A new stretch takes the old one's row where the middle and both quarter points of its line lie within 100 ft of that old line and the
drainage agrees within 1.5 times; or where each of the three lies on some old line of its size (only the cuts between stretches
moved: the one at its middle counts); or where the river was drawn anew beside its old line: all three within 500 ft of one old line
of the same name, the drainage within 1.3 times; or, on a river over 100 sq mi that moved further (the Snake's braids), its middle
within 3,000 ft of an old line whose drainage agrees within 1 %: its dams and side arms must not get lost. Any other gets no row: train.py fills it and takes its dams from the build.
Stops where under 95 % of the miles find their stretch."""
import argparse, base64, gzip, io, os, shutil, sys
import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

NEAR, FAR, BIG = 30, 150, 900      # metres


def build(folder):
    r = pd.read_csv(f"{folder}/stream_reaches_ranked.csv", usecols=["sid", "name", "area_full_km2", "len_m"], low_memory=False).drop_duplicates("sid").reset_index(drop=True)
    g = gpd.read_file(f"{folder}/streams_drawn.gpkg", columns=["sid"]).to_crs(5070).drop_duplicates("sid").set_index("sid").geometry.reindex(r.sid).values
    return r, g


def match(old, new):
    """for each stretch of the new build the row of the old one, -1 where there is none. old, new: (table, lines)"""
    (a, ga), (b, gb) = old, new
    A, B = (np.maximum(v.area_full_km2.fillna(0).values.astype(float), .01) for v in (a, b))
    tree, on = shapely.STRtree(ga), np.flatnonzero(~pd.isna(gb))
    pts = [shapely.line_interpolate_point(gb[on], q, normalized=True) for q in (.25, .5, .75)]
    out = np.full(len(b), -1)

    def near(within, times, who):
        """{(new, old): distances} of the three points, for the pairs of like size"""
        c, mid, every = {}, {}, [set() for _ in pts]
        for q, p in enumerate(pts):
            i, j = tree.query(p[who], predicate="dwithin", distance=within)
            i = who[i]
            k = np.abs(np.log(B[on[i]] / A[j])) < np.log(times)
            d = shapely.distance(p[i[k]], ga[j[k]])
            for u, v, e in zip(on[i[k]], j[k], d):
                c.setdefault((u, v), []).append(e)
                every[q].add(u)
                if q == 1:
                    mid.setdefault(u, []).append((e / within + 3 * abs(np.log(B[u] / A[v])), v))
        return c, mid, every

    c, mid, every = near(NEAR, 1.5, np.arange(len(on)))
    for _, u, v in sorted((np.mean(d) / NEAR + 3 * abs(np.log(B[u] / A[v])), u, v) for (u, v), d in c.items() if len(d) == 3):
        if out[u] < 0:
            out[u] = v
    for u in every[0] & every[1] & every[2]:
        if out[u] < 0:
            out[u] = min(mid[u])[1]
    na, nb = a["name"].fillna("").values, b["name"].fillna("").values
    left = np.flatnonzero(out[on] < 0)
    if len(left):
        c, _, _ = near(FAR, 1.3, left)
        for _, u, v in sorted((np.mean(d) / FAR + 3 * abs(np.log(B[u] / A[v])), u, v) for (u, v), d in c.items() if len(d) == 3 and na[v] == nb[u]):
            if out[u] < 0:
                out[u] = v
    left = np.flatnonzero((out[on] < 0) & (B[on] > 259))
    if len(left):
        i, j = tree.query(pts[1][left], predicate="dwithin", distance=BIG)
        i = left[i]
        k = (np.abs(np.log(B[on[i]] / A[j])) < .01) & ((na[j] == nb[on[i]]) | (nb[on[i]] == ""))
        for _, u, v in sorted(zip(shapely.distance(pts[1][i[k]], ga[j[k]]), on[i[k]], j[k])):
            if out[u] < 0:
                out[u] = v
    return out


def carry(area, table, old, new, out):
    f = f"{area}_flow.csv.gz.b64"
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{table}/{f}").read()))), dtype={"g": str}).drop_duplicates("sid").set_index("sid")
    a, b = build(old), build(new)
    if not a[0].sid.isin(d.index).mean() > .99:
        raise SystemExit(f"{area}: the table isn't the old build's")
    m = match(a, b)
    mi, ok = b[0].len_m.fillna(0).values / 1609, m >= 0
    same = a[0].sid.values[m[ok]] == b[0].sid.values[ok]
    print(f"{area}: {len(m):,} stretches, before {len(a[0]):,}; found again {ok.mean():.1%}, {mi[ok].sum() / mi.sum():.1%} of the miles; {int(same.sum()):,} have the number they had")
    if mi[ok].sum() < .95 * mi.sum():
        raise SystemExit("STOP: too few found again")
    e = d.reindex(a[0].sid.values[m[ok]]).reset_index(drop=True)
    e.insert(0, "sid", b[0].sid.values[ok])
    e = e[e.l.notna()]
    for k in ("l", "s", "k", "x", "f", "q", "m", "keep", "keepq", "a", "t", "p", "v", "c"):
        if k in e:
            e[k] = e[k].astype("Int64")
    os.makedirs(out, exist_ok=True)
    z = base64.b64encode(gzip.compress(e.to_csv(index=False).encode(), 9, mtime=1)).decode()
    open(f"{out}/{f}", "w").write("\n".join(z[i:i + 100] for i in range(0, len(z), 100)) + "\n")
    shutil.copy(f"{table}/{area}_flow.json", f"{out}/{area}_flow.json")
    return e, b[0], ok


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("area")
    for k in ("table", "old", "new", "out"):
        p.add_argument("--" + k, required=True)
    o = p.parse_args()
    if os.path.abspath(o.table) == os.path.abspath(o.out):
        sys.exit("the table before must stay as it is: another folder")
    carry(o.area, o.table, o.old, o.new, o.out)
