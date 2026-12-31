"""does a flow table (data/today/<map>_flow.*) belong to a build of its map? fitcheck.py <map> <map's output folder> <folder with the table>
A new build of a map numbers its stretches again: the same number then means another creek, and every flow on the cards would be another
creek's. Stops (exit 1) unless the table holds every stretch of the map and none besides, and its late-summer flow is the card's own (within
1.15 times, from 0.03 cfs up, not where springs or a dam set it) on BELONGS of the stretches. The right table: 86 to 99 in 100; one of another
build: 20 (Central Vermont, 2026-12-30). Under ONE it says that cards may show two late-summer flows: fit.sh or tocard.py puts it right.
And the table must say on how many stretches its trees had to do without the soil and climate figures they had learned with (the about file's
figures: lexuse.py, claypack.py), at most LACK of them: 98 in 100 of Central Vermont's lacked them until 2026-12-30, its spring flows came out a
third too low, and 332 stretches had no word on big water, without a word in any log.
And it must carry the warnings on big water that stood online before and that no gauge has taken back (keep, keepq: keepwords.py).
The spring map's two files (<map>_springs.csv.gz.b64, <map>_curves.json) go by the stretch's number as well: springs() asks that they hold the
map's stretches, each with its own name and drainage. With another build's (Lexington, 2026-12-31: 16 in 100 kept their number) the cards would
call other creeks spring-fed. springfit.py carries them over."""
import base64, gzip, io, json, os, sys

import numpy as np
import pandas as pd

BELONGS, ONE, LACK = 0.6, 0.97, 0.1


def check(m, out, folder):
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{folder}/{m}_flow.csv.gz.b64").read()))), dtype={"g": str}).set_index("sid")
    about = json.load(open(f"{folder}/{m}_flow.json"))
    shapes, fig = np.array(about["shapes"]), about.get("figures")
    r = pd.read_csv(f"{out}/stream_reaches_ranked.csv", usecols=lambda c: c in ("sid", "low_cfs"), low_memory=False).drop_duplicates("sid").set_index("sid")
    a, b = set(d.index), set(r.index)
    say = f"{m}: map {len(b)}, flow table {len(a)}, in both {len(a & b)}"
    if a != b:
        return False, say + ". NOT THIS MAP'S TABLE"
    if not fig:
        return False, say + ". It doesn't say on how many stretches the soil figures were missing: make it again (fit.sh)"
    if fig["without"] > LACK * fig["stretches"]:
        return False, say + f". THE SOIL FIGURES WERE MISSING on {fig['without']} of {fig['stretches']} stretches: load them (scmap.py), then fit.sh"
    if not {"keep", "keepq"} <= set(d.columns):
        return False, say + ". It doesn't say which earlier warnings on big water stay: keepwords.py (fit.sh runs it)"
    low = np.exp((d.l.values[:, None] + shapes[d.s.values])[:, 12:20].min(1) / 100)
    card = r.low_cfs.reindex(d.index).values
    k = (card >= 0.03) & (d.f.values == 0) & (d.w.fillna("").values != "d" if "w" in d else True)
    e = np.abs(np.log(low[k] / card[k]))
    same = float((e < np.log(1.15)).mean()) if k.any() else 0.0
    say += f" | its late-summer flow is the card's own on {100 * same:.1f} % of {int(k.sum())} stretches, over 1.5 times apart on {int((e > np.log(1.5)).sum())}"
    return same >= BELONGS, say + (". NOT THIS MAP'S TABLE" if same < BELONGS else ". ok" if same >= ONE else ". It belongs to the map, but some cards may show two late-summer flows")


def springs(m, out, folder):
    """(yes or no, what it says) of the spring map's files; (True, "") where the map has none."""
    path = f"{folder}/{m}_springs.csv.gz.b64"
    if not os.path.exists(path):
        return True, ""
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(path).read()))), usecols=["sid", "name", "sq_mi"], low_memory=False).drop_duplicates("sid").set_index("sid")
    r = pd.read_csv(f"{out}/stream_reaches_ranked.csv", usecols=lambda c: c in ("sid", "name", "area_full_km2"), low_memory=False).drop_duplicates("sid").set_index("sid")
    cv = f"{folder}/{m}_curves.json"
    reach = set(json.load(open(cv))["reach"]) if os.path.exists(cv) else set()
    say = f"{m}: springs' rows {len(d)}, in both {len(set(d.index) & set(r.index))}, creeks with a thermometer {len(reach)}"
    if set(d.index) != set(r.index) or not reach <= set(r.index):
        return False, say + ". NOT THIS MAP'S SPRINGS: springfit.py"
    r = r.reindex(d.index)
    own = (d["name"].fillna("") == r["name"].fillna("")) & (np.abs(np.log(d.sq_mi.clip(lower=.01) / (r.area_full_km2 / 2.589988).clip(lower=.01))) < np.log(1.5))
    say += f" | the same name and size on {100 * own.mean():.1f} %"
    return bool(own.mean() >= 0.95), say + (". ok" if own.mean() >= 0.95 else ". NOT THIS MAP'S SPRINGS: springfit.py")


if __name__ == "__main__":
    got = [f(*sys.argv[1:4]) for f in (check, springs)]
    print("\n".join(say for _, say in got if say))
    sys.exit(0 if all(ok for ok, _ in got) else 1)
