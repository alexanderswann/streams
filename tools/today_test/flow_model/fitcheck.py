"""does a flow table (data/today/<map>_flow.*) belong to a build of its map? fitcheck.py <map> <map's output folder> <folder with the table>
A new build of a map numbers its stretches again: the same number then means another creek, and every flow on the cards would be another
creek's. Stops (exit 1) unless the table holds every stretch of the map and none besides, and its late-summer flow is the card's own (within
1.15 times, from 0.03 cfs up, not where springs or a dam set it) on BELONGS of the stretches. The right table: 86 to 99 in 100; one of another
build: 20 (Central Vermont, 2026-12-30). Under ONE it says that cards may show two late-summer flows: fit.sh or tocard.py puts it right."""
import base64, gzip, io, json, sys

import numpy as np
import pandas as pd

BELONGS, ONE = 0.6, 0.97


def check(m, out, folder):
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{folder}/{m}_flow.csv.gz.b64").read()))), dtype={"g": str}).set_index("sid")
    shapes = np.array(json.load(open(f"{folder}/{m}_flow.json"))["shapes"])
    r = pd.read_csv(f"{out}/stream_reaches_ranked.csv", usecols=lambda c: c in ("sid", "low_cfs"), low_memory=False).drop_duplicates("sid").set_index("sid")
    a, b = set(d.index), set(r.index)
    say = f"{m}: map {len(b)}, flow table {len(a)}, in both {len(a & b)}"
    if a != b:
        return False, say + ". NOT THIS MAP'S TABLE"
    low = np.exp((d.l.values[:, None] + shapes[d.s.values])[:, 12:20].min(1) / 100)
    card = r.low_cfs.reindex(d.index).values
    k = (card >= 0.03) & (d.f.values == 0) & (d.w.fillna("").values != "d" if "w" in d else True)
    e = np.abs(np.log(low[k] / card[k]))
    same = float((e < np.log(1.15)).mean()) if k.any() else 0.0
    say += f" | its late-summer flow is the card's own on {100 * same:.1f} % of {int(k.sum())} stretches, over 1.5 times apart on {int((e > np.log(1.5)).sum())}"
    return same >= BELONGS, say + (". NOT THIS MAP'S TABLE" if same < BELONGS else ". ok" if same >= ONE else ". It belongs to the map, but some cards may show two late-summer flows")


if __name__ == "__main__":
    ok, say = check(*sys.argv[1:4])
    print(say)
    sys.exit(0 if ok else 1)
