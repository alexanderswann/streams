"""Today's fish score of every reach with every trout record and trout list taken out: what it would say of a creek nobody has told it of, the
fair measure beside a chance made with the creek's basin hidden (scores.py). scoring.score() run on the map's own table; "again" is the same
run with the records, to see that it gives the score on the map.

    python tools/trout_kinds/blind.py <area> <folder of tables>        writes <folder>/<area>_blind.pkl"""
import os, sys
import geopandas as gpd, numpy as np, pandas as pd, pyogrio

a, folder = sys.argv[1], os.path.abspath(sys.argv[2])
os.environ["AREA"] = a
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../scripts"))
import scoring

O = os.path.join(os.environ.get("TROUT_KINDS_OUTPUT", os.path.join(os.path.dirname(scoring.__file__), "../output")), a)
r = pd.read_csv(f"{O}/stream_reaches_ranked.csv", low_memory=False)
s = pyogrio.read_dataframe(f"{O}/streams_traced.gpkg", columns=["sid"]).drop_duplicates("sid").merge(r, on="sid")
was = pd.to_numeric(s.fish_score, errors="coerce")
records = [c for c in s.columns if c.startswith(("trout_", "brook_", "spp_", "stock_")) or c in ("state_class", "crit_habitat", "native_found")]
base = s.drop(columns=[c for c in ("fish_score", "trout_factor", "brook_size", "area_rank_pct", "fx") if c in s])
again = scoring.score(base.copy()).fish_score
print(a, len(s), "reaches; the same run is off by more than 1 on", int(((again - was).abs() > 1).sum()), "median", (again - was).abs().median())
for c in records:
    if c in base:
        base[c] = np.nan if pd.api.types.is_numeric_dtype(base[c]) else pd.Series([None] * len(base), index=base.index, dtype=object)
blind = scoring.score(base).fish_score
pd.DataFrame({"sid": s.sid, "again": again, "blind": blind}).to_pickle(f"{folder}/{a}_blind.pkl")
