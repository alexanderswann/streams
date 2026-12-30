"""A check from outside, never an input: USGS's brook trout occupancy model (ScienceBase 594be372e4b062508e385070, a chance of brook trout for
each NHDPlus catchment, Maine to Georgia) beside troutkinds' chances, on the same surveys, their river basins hidden from ours.

    python tools/trout_kinds/usgs_check.py <folder of tables> <BrookTrout_Occur.zip>"""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd, pyogrio

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit
from config import CRS


def main(folder, path):
    shp = f"/vsizip/{path}/BrookTrout_Occur/brook_trout_prob_occur.shp"
    crs = pyogrio.read_info(shp)["crs"]
    d = pd.read_pickle(f"{folder}/pred_East_brook.pkl")
    out = []
    for a, q in d.groupby("area"):
        import pickle
        V = pickle.load(open(f"{folder}/{a}_V.pkl", "rb"))
        p = gpd.GeoDataFrame(q.reset_index(drop=True), geometry=gpd.points_from_xy(V.x.reindex(q.e), V.y.reindex(q.e)), crs=AREA_CRS.get(a, CRS)).to_crs(crs)
        b = p.total_bounds
        c = pyogrio.read_dataframe(shp, bbox=tuple(b), columns=["occ_curren"])
        j = p.sjoin(c, predicate="within", how="left")
        out.append(pd.DataFrame(j[~j.index.duplicated()].drop(columns="geometry")))
    j = pd.concat(out, ignore_index=True)
    j["usgs"] = pd.to_numeric(j.occ_curren, errors="coerce")
    j = j[j.usgs.between(0, 1)]
    for name, q in (("open surveys", j[j.open]), ("drawn by lot (EPA)", j[j.who.str.contains("(?i)EMAP|NRSA|National Aquatic")]), ("every survey", j)):
        y = q.v.to_numpy(float)
        print(f"{name}: {len(q)} visits, {q.creek.nunique()} creeks, found on {y.mean():.0%}: AUC ours {fit.auc(q.p0.to_numpy(), y):.3f}, USGS's {fit.auc(q.usgs.to_numpy(), y):.3f}, fish score {fit.auc(q.fish.to_numpy(), y):.3f}; "
              f"USGS says 0.9 or more: {q.v[q.usgs >= .9].mean():.0%} of {(q.usgs >= .9).sum()}; 0.1 or less: {q.v[q.usgs <= .1].mean():.0%} of {(q.usgs <= .1).sum()}")
    for a, q in j[j.open].groupby("area"):
        y = q.v.to_numpy(float)
        print(f"   {a:14s} {len(q):5d} visits: ours {fit.auc(q.p0.to_numpy(), y):.3f}, USGS's {fit.auc(q.usgs.to_numpy(), y):.3f}")
    print("agreement of the two chances (rank):", round(j.p0.corr(j.usgs, method="spearman"), 2))


AREA_CRS = {}


if __name__ == "__main__":
    # (each map is in its own metres: config.CRS of its AREA)
    import subprocess
    for a in fit.REGIONS["East"]:
        r = subprocess.run([sys.executable, "-c", "from config import CRS; print(CRS)"], cwd=os.path.join(HERE, "..", "..", "scripts"), env=dict(os.environ, AREA=a), capture_output=True, text=True)
        AREA_CRS[a] = r.stdout.strip().splitlines()[-1]
    main(*sys.argv[1:3])
