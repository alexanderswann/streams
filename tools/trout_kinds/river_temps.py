"""data/rivers_measured.csv: what thermometers read in July and August on the map's rivers of 20 sq mi and more, site by site, from the Water
Quality Portal's daytime readings held on disk (5 days or more; below a dam that the fish score takes for a cold one, tailwaters.py, 3). scripts/troutkinds.summer():
the score for bigger trout takes a river's warmth from them where they stand, not from the estimate: the Smith below its dam 50 °F, the Jackson 60 at the
dam and 72 below Covington, the Pigeon 72 to 74 where the estimate says 67, the Raystown Branch 82.

    python tools/trout_kinds/river_temps.py <data/raw> <output> <folder of tables>        (<map>_reach.pkl; streams_drawn.gpkg)"""
import os, sys
import geopandas as gpd, numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UTM = {"jackson": 26912, "or_cascades": 26910, "shasta_lassen": 26910, "feather_yuba": 26910, "s_sierra": 26911, "la": 26911, "lexington_va": 26917, "w_nc": 26917, "smokies": 26917, "n_georgia": 26917}
LEAST_SQ = 20
SITE, DAY, HOUR, VALUE, UNIT = "MonitoringLocationIdentifier", "ActivityStartDate", "ActivityStartTime/Time", "ResultMeasureValue", "ResultMeasure/MeasureUnitCode"


def readings(cache):
    """The median daytime reading of July and August of each site (°F), and how many days."""
    out = []
    for q in pd.read_csv(f"{cache}/wqp_result_temp.csv", usecols=[SITE, DAY, HOUR, VALUE, UNIT], chunksize=200000, low_memory=False):
        q = q[q[DAY].astype(str).str[5:7].isin(["07", "08"])]
        v, h = pd.to_numeric(q[VALUE], errors="coerce"), pd.to_numeric(q[HOUR].astype(str).str[:2], errors="coerce")
        q = q.assign(F=np.where(q[UNIT].astype(str).str.contains("F"), v, v * 1.8 + 32))
        out.append(q[q.F.between(33, 104) & ~(h < 7) & ~(h > 18)][[SITE, DAY, "F"]])
    q = pd.concat(out).drop_duplicates([SITE, DAY]).groupby(SITE).F.agg(f="median", n="size").reset_index()
    st = pd.read_csv(f"{cache}/wqp_station_temp.csv", usecols=[SITE, "LatitudeMeasure", "LongitudeMeasure"], low_memory=False)
    q = q.merge(st, on=SITE)
    return gpd.GeoDataFrame(q, geometry=gpd.points_from_xy(q.LongitudeMeasure, q.LatitudeMeasure), crs=4326)


def main(raw, output, tables):
    out, miss = [], []
    for f in sorted(os.listdir(tables)):
        a = f[:-len("_reach.pkl")]
        cache = f"{raw}/{a}/_shared/cache"
        if not f.endswith("_reach.pkl") or not os.path.exists(f"{cache}/wqp_result_temp.csv"):
            continue
        r = pd.read_pickle(f"{tables}/{f}")
        r = r[r.name.notna() & pd.to_numeric(r.area_full_km2, errors="coerce").ge(LEAST_SQ * 2.59)]
        g = gpd.read_file(f"{output}/{a}/streams_drawn.gpkg")[["sid", "geometry"]].merge(r[["sid", "creek", "tailwater", "area_full_km2", "water_aug"]], on="sid").to_crs(UTM.get(a, 26918))
        j = gpd.sjoin_nearest(readings(cache).to_crs(g.crs), g, max_distance=60).drop_duplicates(SITE)
        j = j[j.n.ge(5) | j.n.ge(3) & j.tailwater.fillna("").astype(str).str.strip().ne("")].assign(sq=lambda q: (q.area_full_km2 / 2.59).round(0))
        est = j.water_aug * 1.8 + 32                     # (a spot reading 8 °F and more off the estimate, 20 days or fewer: a warm spring, an outfall)
        j = j[(j.f - est).abs().le(8) | j.n.gt(20) | j.tailwater.fillna("").astype(str).str.strip().ne("")]
        for (c, k), q in j.groupby(["creek", "sq"]):
            out.append({"map": a, "creek": c, "sq_mi": int(k), "readings": int(q.n.sum()), "measured_f": round(float(np.average(q.f, weights=q.n)), 1)})
            miss.append((a, out[-1]["measured_f"] - (q.water_aug.mean() * 1.8 + 32)))
    d = pd.DataFrame(out).sort_values(["map", "creek", "sq_mi"])
    d.to_csv(os.path.join(HERE, "..", "..", "data", "rivers_measured.csv"), index=False)
    m = pd.DataFrame(miss, columns=["map", "miss"])
    print(d.groupby("map").agg(sites=("creek", "size"), rivers=("creek", "nunique")).join(m.groupby("map").miss.describe()[["25%", "50%", "75%", "max"]].round(1)).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
