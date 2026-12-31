"""a small table of each drawn reach's properties, from a finished map's map3d_data.js: packs/<map>.pkl (rows in the page's own order = today_data's numbers) and packs/<map>_lbl.json. packs.py <map> <folder>"""
import sys, json, gc, pandas as pd, numpy as np
m, root = sys.argv[1:3]
s = open(f"{root}/output/{m}/map3d_data.js").read(); D = json.JSONDecoder().raw_decode(s, s.index("{"))[0]; del s; gc.collect()
R = []; keep = None
def mid(g):
    L = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
    k = sum(len(c) for c in L); return L
def miles(L):
    t = 0
    for c in L:
        c = np.array(c, float)[:, :2]; k = np.cos(np.radians(c[:, 1].mean())); t += np.hypot(np.diff(c[:, 0]) * 69.17 * k, np.diff(c[:, 1]) * 69.05).sum()
    return t
for lake, key in ((0, "streams"), (1, "streams_lake")):
    for f in (D.get(key) or {}).get("features") or []:
        p = f["properties"]; L = mid(f["geometry"]); q = {k: v for k, v in p.items() if not isinstance(v, (dict,))}
        q["mi"] = miles(L); q["lake_"] = lake; q["x0"], q["y0"] = L[0][0][:2]; q["x1"], q["y1"] = L[-1][-1][:2]; R.append(q)
d = pd.DataFrame(R); d.to_pickle(f"packs/{m}.pkl"); json.dump(D.get("lbl"), open(f"packs/{m}_lbl.json", "w"))
print(m, len(d), d.lake_.sum(), round(d.mi.sum()), sorted(d.columns)); print({k: type(v).__name__ for k, v in D["lbl"].items()})
