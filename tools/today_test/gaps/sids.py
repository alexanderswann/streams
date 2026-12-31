import sys, json, io, gzip, base64, pandas as pd, numpy as np
WT="/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c"; sys.path.insert(0, WT+"/scripts"); import todaylive as tl
m, root = sys.argv[1:3]; d = pd.read_pickle(f"packs/{m}.pkl"); O = f"{root}/output/{m}"
d["sid"] = tl.reach_ids(d[["x", "y", "a"]].to_dict("records"), O)
z = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{WT}/data/today/{m}_flow.csv.gz.b64").read()))), dtype={"g": str}, low_memory=False).drop_duplicates("sid").set_index("sid")
for c in "wgqm": d["fl_"+c] = z[c].reindex(d.sid).values
d.to_pickle(f"packs/{m}.pkl"); print(m, len(d), "no sid", d.sid.isna().sum(), d.fl_w.value_counts().to_dict())
